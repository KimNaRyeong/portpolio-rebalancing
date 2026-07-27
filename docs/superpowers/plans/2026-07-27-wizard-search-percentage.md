# Wizard Ticker Search + Percentage Weight Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the config wizard in `rebalance.py` find tickers by company/fund name or numeric code (via `yfinance.Search`) instead of requiring an exact ticker, and accept target weights as percentages instead of decimals.

**Architecture:** A new standalone module `portfolio/ticker_search.py` wraps `yfinance.Search`, filters results to relevant quote types, and infers `market`/`unit` from the result metadata — pure enough to unit-test with a mocked `yf.Search`. `rebalance.py`'s `run_config_wizard` is rewired to call it and pick from candidates, with a manual-entry fallback; `read_float` is extended to accept a trailing `%`.

**Tech Stack:** Python 3.10+, `yfinance.Search` (already a transitive dependency via `yfinance`, no new package needed), `pytest`.

## Global Constraints

- Ticker search must never crash the program — any exception from `yfinance.Search` is caught and treated as "no results" (same principle as `portfolio/pricing.py`'s price-fetch failure handling).
- Market inference rule (from spec, verified against real `yfinance.Search` output): `quoteType == "CRYPTOCURRENCY"` → `"CRYPTO"`; `exchange in ("KSC", "KOE")` (KOSPI/KOSDAQ) → `"KR"`; anything else → `"US"`.
- Only quotes with `quoteType` in `{"EQUITY", "ETF", "CRYPTOCURRENCY"}` are relevant candidates — futures, mutual funds, and other types are filtered out.
- Weights are entered and displayed as percentages in the wizard (`30` or `30%` meaning 30%), but stored internally on `Target.weight` as a 0–1 fraction, matching `config.json`'s existing schema — no changes to `portfolio/config_store.py` or `portfolio/models.py`.
- At the candidate-picking prompt: blank input re-searches, `0` falls back to manual entry, an out-of-range/non-numeric choice re-prompts the same candidate list (does not re-search), and a valid number selects that candidate.
- This is a CLI wizard change (interactive I/O) — per existing project convention (see Task 6 of the original implementation plan), it has no automated pytest suite; it's verified via a manual/scripted smoke test instead. Only `portfolio/ticker_search.py` gets automated tests.

---

## File Layout

```
stocks/
├── rebalance.py                     # Modify: read_float, run_config_wizard, imports
├── portfolio/
│   └── ticker_search.py             # Create: search_tickers()
└── tests/
    └── test_ticker_search.py        # Create
```

---

### Task 1: Ticker search module

**Files:**
- Create: `portfolio/ticker_search.py`
- Test: `tests/test_ticker_search.py`

**Interfaces:**
- Produces (used by Task 2):
  ```python
  # portfolio/ticker_search.py
  def search_tickers(query: str, max_results: int = 5) -> list[dict]:
      """Each dict: {"ticker": str, "name": str, "market": str, "unit": str}.
      Returns [] on any failure (network error, bad query, etc.)."""
  ```

- [ ] **Step 1: Write failing tests**

```python
# tests/test_ticker_search.py
from unittest.mock import patch

from portfolio.ticker_search import search_tickers


def _quote(symbol, quote_type, exchange=None, shortname=None, longname=None):
    quote = {"symbol": symbol, "quoteType": quote_type}
    if exchange is not None:
        quote["exchange"] = exchange
    if shortname is not None:
        quote["shortname"] = shortname
    if longname is not None:
        quote["longname"] = longname
    return quote


def test_search_tickers_filters_out_irrelevant_quote_types():
    quotes = [
        _quote("TSLA", "EQUITY", exchange="NMS", shortname="Tesla, Inc."),
        _quote("MBT=F", "FUTURE", exchange="CME", shortname="Micro Bitcoin Futures"),
        _quote("SPY", "ETF", exchange="PCX", shortname="SPDR S&P 500 ETF"),
    ]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert [r["ticker"] for r in results] == ["TSLA", "SPY"]


def test_search_tickers_infers_kr_market_from_kospi_kosdaq_exchange():
    quotes = [
        _quote("005930.KS", "EQUITY", exchange="KSC", shortname="SamsungElec"),
        _quote("293490.KQ", "EQUITY", exchange="KOE", shortname="Kakao Games"),
    ]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert all(r["market"] == "KR" and r["unit"] == "integer" for r in results)


def test_search_tickers_infers_crypto_market_from_quote_type():
    quotes = [_quote("BTC-USD", "CRYPTOCURRENCY", exchange="CCC", shortname="Bitcoin USD")]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert results == [
        {"ticker": "BTC-USD", "name": "Bitcoin USD", "market": "CRYPTO", "unit": "fractional"}
    ]


def test_search_tickers_defaults_to_us_market_for_other_exchanges():
    quotes = [_quote("TSLA", "EQUITY", exchange="NMS", shortname="Tesla, Inc.")]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert results == [
        {"ticker": "TSLA", "name": "Tesla, Inc.", "market": "US", "unit": "integer"}
    ]


def test_search_tickers_falls_back_through_name_fields():
    quotes = [
        _quote("A", "EQUITY", exchange="NMS", shortname="Short Name A"),
        _quote("B", "EQUITY", exchange="NMS", longname="Long Name B"),
        _quote("C", "EQUITY", exchange="NMS"),
    ]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert [r["name"] for r in results] == ["Short Name A", "Long Name B", "C"]


def test_search_tickers_returns_empty_list_on_exception():
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.side_effect = Exception("network error")
        results = search_tickers("test")

    assert results == []


def test_search_tickers_respects_max_results():
    quotes = [
        _quote(f"T{i}", "EQUITY", exchange="NMS", shortname=f"Ticker {i}") for i in range(10)
    ]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test", max_results=3)

    assert len(results) == 3
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_ticker_search.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.ticker_search'`

- [ ] **Step 3: Implement ticker_search.py**

```python
# portfolio/ticker_search.py
import yfinance as yf

RELEVANT_QUOTE_TYPES = {"EQUITY", "ETF", "CRYPTOCURRENCY"}


def search_tickers(query: str, max_results: int = 5) -> list[dict]:
    try:
        quotes = yf.Search(query, max_results=max_results * 2).quotes
    except Exception:
        return []

    candidates = []
    for quote in quotes:
        if quote.get("quoteType") not in RELEVANT_QUOTE_TYPES:
            continue
        candidates.append(_to_candidate(quote))
        if len(candidates) == max_results:
            break
    return candidates


def _to_candidate(quote: dict) -> dict:
    ticker = quote.get("symbol")
    name = quote.get("shortname") or quote.get("longname") or ticker

    if quote.get("quoteType") == "CRYPTOCURRENCY":
        market = "CRYPTO"
    elif quote.get("exchange") in ("KSC", "KOE"):
        market = "KR"
    else:
        market = "US"

    unit = "fractional" if market == "CRYPTO" else "integer"
    return {"ticker": ticker, "name": name, "market": market, "unit": unit}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_ticker_search.py -v`
Expected: PASS (7 tests)

- [ ] **Step 5: Commit**

```bash
git add portfolio/ticker_search.py tests/test_ticker_search.py
git commit -m "feat: add ticker search wrapping yfinance.Search"
```

---

### Task 2: Wire search + percentage input into the config wizard

**Files:**
- Modify: `rebalance.py`

**Interfaces:**
- Consumes: `search_tickers(query, max_results=5) -> list[dict]` from Task 1 (`portfolio.ticker_search`); `Target` from `portfolio.models` (pre-existing)
- Produces: no new public interface — `run_config_wizard(existing) -> list[Target]` keeps its existing signature; this task only changes its internals and adds two private helpers (`prompt_direct_entry`, `search_and_pick_target`) used only within `rebalance.py`.

This task is interactive I/O with a live network call (via `search_tickers`), so per the Global Constraints there is no pytest suite for it — verify with the scripted smoke test in Step 2 below, consistent with how the original CLI entry point (rebalance.py) was verified.

- [ ] **Step 1: Make the code changes**

Add the import at the top of `rebalance.py`, alongside the existing `portfolio.*` imports:

```python
from portfolio.ticker_search import search_tickers
```

Replace the body of `read_float` (currently at `rebalance.py:16-24`) so it also strips `%`:

```python
def read_float(prompt: str, default: float | None = None) -> float:
    while True:
        raw = input(prompt).strip()
        if not raw and default is not None:
            return default
        try:
            return float(raw.replace(",", "").replace("%", ""))
        except ValueError:
            print(f"숫자로 입력해주세요 (입력값: '{raw}')")
```

Add these two new functions directly above `run_config_wizard` (currently at `rebalance.py:27`):

```python
def prompt_direct_entry() -> Target:
    ticker = input("티커 직접 입력 (예: TSLA, 069500.KS, BTC-USD): ").strip()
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
                print(f"  {i}) {c['ticker']} - {c['name']} ({c['market']})")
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
```

Replace the entire body of `run_config_wizard` (currently `rebalance.py:27-57`) with:

```python
def run_config_wizard(existing: list[Target] | None) -> list[Target]:
    print("목표 종목/비중을 설정합니다. 완료하려면 검색어에 빈 값을 입력하세요.")
    targets: list[Target] = []
    while True:
        target = search_and_pick_target(len(targets) + 1)
        if target is None:
            break
        weight_percent = read_float(f"{target.name} 목표 비중 (%, 예: 30): ")
        target.weight = weight_percent / 100
        targets.append(target)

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
            for t in targets:
                t.weight = read_float(f"{t.name} 목표 비중 재입력 (%, 예: 30): ") / 100
    return targets
```

Everything else in `rebalance.py` (`prompt_seed_money`, `resolve_price_krw`, `prompt_current_holdings`, `main`) is unchanged.

- [ ] **Step 2: Run the full existing test suite to confirm no regressions**

Run: `pytest`
Expected: PASS (34 tests — the 27 pre-existing plus the 7 new ones from Task 1; `rebalance.py` itself still has no tests of its own)

- [ ] **Step 3: Run a scripted smoke test**

Since this is interactive I/O plus a live network call, verify with a piped-input run using a real, well-known query. From the project root:

```bash
printf 'Samsung Electronics\n1\n50\nTesla\n1\n50\n\ny\n' | python rebalance.py
```

This simulates: searching "Samsung Electronics", picking candidate 1, entering 50% weight, searching "Tesla", picking candidate 1, entering 50% weight, finishing ticker entry (blank), then confirming "y" if prompted to review (adjust the piped sequence if the exact number of prompts differs once you see the real output — the point is to reach a saved `config.json` without a crash).

Confirm:
- Both searches return real candidates with plausible names/exchanges printed
- The picked tickers, names, and inferred markets end up correct in the resulting `config.json` (inspect it after the run)
- No traceback occurs
- Delete the generated `config.json`/`state.json` afterward if you don't want to keep this test data (they're gitignored either way)

Also do one quick manual check (interactively, not piped) that typing `30%` (with the percent sign) at a weight prompt works the same as typing `30`.

- [ ] **Step 4: Commit**

```bash
git add rebalance.py
git commit -m "feat: search tickers by name/code and accept percentage weights in config wizard"
```

---

## Self-Review Notes

- **Spec coverage:** `ticker_search.py` module with filtering + market inference + name fallback + failure handling ✓ (Task 1); wizard search-and-pick flow with blank/0/invalid-number/valid-number branching exactly as specified ✓ (Task 2); percentage weight input and percentage-based validation error message ✓ (Task 2); manual-entry fallback preserves existing market-validation loop ✓ (Task 2, `prompt_direct_entry` reuses the same reprompt-until-valid pattern as the pre-existing code); out-of-scope items (pre-fill on edit, caching, Korean-text search support) untouched ✓.
- **Placeholder scan:** no TBD/TODO; all code blocks are complete and runnable.
- **Type consistency:** `search_tickers` returns `list[dict]` with keys `ticker`/`name`/`market`/`unit` — Task 2's `search_and_pick_target` and `prompt_direct_entry` both construct `Target` using exactly those field names, matching the pre-existing `Target` dataclass from `portfolio/models.py` (`ticker, market, name, weight, unit`).
