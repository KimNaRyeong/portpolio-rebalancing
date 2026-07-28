# rebalance.py
from datetime import date
from pathlib import Path

from portfolio.models import Target, State
from portfolio.allocator import allocate, compute_diff
from portfolio.config_store import load_config, save_config
from portfolio.state_store import load_state, save_state
from portfolio.pricing import fetch_last_close, fetch_fx_rate, get_price_krw
from portfolio.recommend import format_holdings_table, format_recommendation_table, format_leftover
from portfolio.ticker_search import search_tickers

CONFIG_PATH = Path("config.json")
STATE_PATH = Path("state.json")


def read_float(prompt: str, default: float | None = None) -> float:
    while True:
        raw = input(prompt).strip()
        if not raw and default is not None:
            return default
        try:
            return float(raw.replace(",", "").replace("%", ""))
        except ValueError:
            print(f"숫자로 입력해주세요 (입력값: '{raw}')")


def prompt_direct_entry() -> Target:
    ticker = input("티커 직접 입력 (예: TSLA, 069500.KS, BTC-USD): ").strip()
    while not ticker:
        ticker = input("티커를 입력해주세요: ").strip()
    name = input("표시 이름: ").strip()
    market = input("시장 (US/KR/CRYPTO): ").strip().upper()
    while market not in ("US", "KR", "CRYPTO"):
        market = input("US, KR, CRYPTO 중 하나로 입력해주세요: ").strip().upper()
    unit = "fractional" if market == "CRYPTO" else "integer"
    return Target(ticker=ticker, market=market, name=name, weight=0.0, unit=unit)


def search_and_pick_target(index: int) -> Target | None:
    while True:
        query = input(f"종목명, 티커, 또는 종목코드 [{index}] (완료하려면 Enter): ").strip()
        if not query:
            return None

        candidates = search_tickers(query)
        if not candidates:
            print("검색 결과가 없습니다.")

        while True:
            for i, c in enumerate(candidates, start=1):
                print(f"  {i}) {c['ticker']} - {c['name']} ({c['market']}, {c['exchange']})")
            print("  0) 직접 티커 입력")

            choice = input("번호를 선택하세요 (Enter=다시 검색): ").strip()
            if not choice:
                break
            if choice == "0":
                return prompt_direct_entry()
            try:
                selected = candidates[int(choice) - 1]
            except (ValueError, IndexError):
                print("올바른 번호를 입력하세요.")
                continue
            return Target(
                ticker=selected["ticker"],
                market=selected["market"],
                name=selected["name"],
                weight=0.0,
                unit=selected["unit"],
            )


def add_targets_interactively(targets: list[Target]) -> None:
    while True:
        target = search_and_pick_target(len(targets) + 1)
        if target is None:
            break
        weight_percent = read_float(f"{target.name} 목표 비중 (%, 예: 30): ")
        target.weight = weight_percent / 100
        targets.append(target)


def run_config_wizard(existing: list[Target] | None) -> list[Target]:
    print("목표 종목/비중을 설정합니다. 완료하려면 검색어에 빈 값을 입력하세요.")
    targets: list[Target] = []
    add_targets_interactively(targets)

    if not targets:
        if existing is not None:
            print("입력된 종목이 없어 기존 설정을 유지합니다.")
            return existing
        print("최소 1개 종목이 필요합니다. 처음부터 다시 입력해주세요.")
        return run_config_wizard(existing)

    while True:
        try:
            save_config(CONFIG_PATH, targets)
            break
        except ValueError:
            total_percent = sum(t.weight for t in targets) * 100
            print(f"오류: 목표 비중 합계가 100%가 아닙니다 (현재 합계: {total_percent:.1f}%). 다시 확인해주세요.")
            add_more = input("빠뜨린 종목을 추가하시겠어요? (y/N): ").strip().lower()
            if add_more == "y":
                add_targets_interactively(targets)
            for t in targets:
                t.weight = read_float(f"{t.name} 목표 비중 재입력 (%, 예: 30): ") / 100
    return targets


def prompt_seed_money(previous: float | None) -> float:
    default_text = f" (Enter=이전 값 {previous:,.0f}원 유지)" if previous is not None else ""
    return read_float(f"현재 총 seed money(원){default_text}: ", default=previous)


def resolve_price_krw(target: Target, fx_rate: float | None) -> float:
    native = fetch_last_close(target.ticker)
    price = get_price_krw(target, native, fx_rate)
    if price is not None:
        return read_float(
            f"{target.name} 현재가: {price:,.0f}원. 맞나요? (Enter=예, 값 입력=수정): ",
            default=price,
        )
    return read_float(f"{target.name} 가격 조회 실패. 직접 입력(원): ")


def prompt_current_holdings(targets: list[Target], recorded: dict[str, float]) -> dict[str, float]:
    holdings = {}
    for t in targets:
        recorded_qty = recorded.get(t.ticker, 0)
        holdings[t.ticker] = read_float(
            f"{t.name} 실제 보유수량 (Enter={recorded_qty} 유지): ", default=recorded_qty
        )
    return holdings


def main() -> None:
    targets = load_config(CONFIG_PATH)
    if targets is None:
        targets = run_config_wizard(None)
    else:
        edit = input("현재 목표 비중을 수정하시겠어요? (y/N): ").strip().lower()
        if edit == "y":
            targets = run_config_wizard(targets)

    state = load_state(STATE_PATH)
    previous_seed = state.last_seed_money_krw if state else None
    recorded_holdings = state.holdings if state else {}

    orphaned = set(recorded_holdings) - {t.ticker for t in targets}
    if orphaned:
        print("\n⚠ 목표 목록에서 제외됐지만 보유 기록이 남아있는 종목이 있습니다 (직접 매도 여부를 확인하세요):")
        for ticker in sorted(orphaned):
            print(f"  - {ticker}: {recorded_holdings[ticker]}주(개) 기록됨")

    total_krw = prompt_seed_money(previous_seed)

    fx_rate = fetch_fx_rate()
    prices_krw = {t.ticker: resolve_price_krw(t, fx_rate) for t in targets}

    current_holdings = prompt_current_holdings(targets, recorded_holdings)

    print("\n=== 현재 보유 현황 ===")
    print(format_holdings_table(targets, prices_krw, current_holdings, total_krw))

    target_holdings, leftover = allocate(targets, prices_krw, total_krw)
    diff = compute_diff(target_holdings, current_holdings)

    print("\n=== 리밸런싱 추천 ===")
    print(format_recommendation_table(targets, diff, prices_krw))
    print(format_leftover(leftover))

    print("\n1) 실행함  2) 직접조정  3) 취소")
    while True:
        choice = input("선택: ").strip()
        if choice in ("1", "2", "3"):
            break
        print("1, 2, 3 중 하나를 입력해주세요.")

    if choice == "3":
        print("변경사항을 저장하지 않았습니다.")
        return

    if choice == "2":
        final_holdings = {t.ticker: read_float(f"{t.name} 최종 보유수량: ") for t in targets}
    else:
        final_holdings = target_holdings

    save_state(
        STATE_PATH,
        State(
            last_seed_money_krw=total_krw,
            last_updated=date.today().isoformat(),
            holdings=final_holdings,
        ),
    )
    print("state.json을 갱신했습니다.")


if __name__ == "__main__":
    main()
