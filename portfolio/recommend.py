from portfolio.models import Target


def format_holdings_table(
    targets: list[Target],
    prices_krw: dict[str, float],
    current_holdings: dict[str, float],
    total_krw: float,
) -> str:
    lines = [f"{'종목':<12}{'현재가':>14}{'보유수량':>10}{'평가금액':>14}{'실제비중':>10}{'목표비중':>10}"]
    for t in targets:
        price = prices_krw[t.ticker]
        qty = current_holdings.get(t.ticker, 0)
        value = price * qty
        actual_weight = (value / total_krw * 100) if total_krw else 0.0
        lines.append(
            f"{t.name:<12}{price:>14,.0f}{qty:>10}{value:>14,.0f}"
            f"{actual_weight:>9.1f}%{t.weight * 100:>9.1f}%"
        )
    return "\n".join(lines)


def format_recommendation_table(
    targets: list[Target],
    diff: dict[str, float],
    prices_krw: dict[str, float],
) -> str:
    lines = [f"{'종목':<12}{'액션':>20}"]
    for t in targets:
        delta = diff.get(t.ticker, 0)
        amount = abs(delta) * prices_krw[t.ticker]
        if delta > 0:
            action = f"매수 {delta:g} ({amount:,.0f}원)"
        elif delta < 0:
            action = f"매도 {abs(delta):g} ({amount:,.0f}원)"
        else:
            action = "-"
        lines.append(f"{t.name:<12}{action:>20}")
    return "\n".join(lines)


def format_leftover(leftover_krw: float) -> str:
    if leftover_krw <= 0:
        return "미투자 현금 없음 (전액 투자됨)"
    return f"미투자 현금: {leftover_krw:,.0f}원 (다음 실행 시 seed money에 자연 반영)"
