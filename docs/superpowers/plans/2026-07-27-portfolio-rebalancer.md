# Portfolio Rebalancer CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI that recommends how many shares/units of each portfolio asset (stocks, KR ETFs, crypto) to buy or sell each run, so actual holdings track target weights as closely as whole-share trading allows.

**Architecture:** A pure, network-free allocation function (`portfolio/allocator.py`) implements the core greedy rebalancing algorithm and is the most heavily tested piece. Thin modules wrap file persistence (`config_store.py`, `state_store.py`) and price lookup (`pricing.py`, via yfinance). `rebalance.py` is the interactive entry point that wires everything together following the CLI flow in the spec.

**Tech Stack:** Python 3.10+ (uses `X | None` type hints), `yfinance` (price/FX data), `pytest` (tests). No web framework, no DB — two JSON files (`config.json`, `state.json`) are the only persistence.

## Global Constraints

- All monetary values are unified into KRW (원화) before comparison — spec section "가격 조회".
- `market` is one of `"US"`, `"KR"`, `"CRYPTO"`; `unit` is one of `"integer"` (stocks/ETFs) or `"fractional"` (crypto) — spec "config.json".
- Target weights (`weight` across all targets) must sum to 1.0 (tolerance 1e-6) — spec "config.json" / "에러 처리 요약".
- Both buying and selling are allowed during rebalancing; the ideal allocation is recomputed from scratch from total seed money `T` every run, never path-dependent on prior holdings — spec "매도 허용".
- Price lookups must never crash the program on failure — fall back to manual input — spec "가격 조회" / "에러 처리 요약".
- No automated matching/execution of real trades; the tool only recommends buy/sell quantities — spec "범위".

---

## File Layout

```
stocks/
├── requirements.txt
├── .gitignore                    # excludes config.json, state.json (personal financial data)
├── rebalance.py                  # Task 6: interactive CLI entry point
├── portfolio/
│   ├── __init__.py
│   ├── models.py                 # Task 1: Target, State dataclasses shared by all modules
│   ├── allocator.py              # Task 1: core greedy allocation algorithm (pure)
│   ├── config_store.py           # Task 2: load/save config.json
│   ├── state_store.py            # Task 3: load/save state.json
│   ├── pricing.py                # Task 4: yfinance price/FX lookup + KRW conversion
│   └── recommend.py              # Task 5: table/text formatting for CLI output
└── tests/
    ├── test_allocator.py
    ├── test_config_store.py
    ├── test_state_store.py
    ├── test_pricing.py
    └── test_recommend.py
```

---

### Task 1: Core allocation algorithm (models + allocator)

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `portfolio/__init__.py`
- Create: `portfolio/models.py`
- Create: `portfolio/allocator.py`
- Test: `tests/test_allocator.py`

**Interfaces:**
- Produces (used by every later task):
  ```python
  # portfolio/models.py
  @dataclass
  class Target:
      ticker: str
      market: str   # "US" | "KR" | "CRYPTO"
      name: str
      weight: float
      unit: str     # "integer" | "fractional"

  @dataclass
  class State:
      last_seed_money_krw: float
      last_updated: str            # "YYYY-MM-DD"
      holdings: dict[str, float]   # ticker -> quantity held
  ```
  ```python
  # portfolio/allocator.py
  def allocate(
      targets: list[Target],
      prices_krw: dict[str, float],   # ticker -> price in KRW
      total_krw: float,
  ) -> tuple[dict[str, float], float]:
      """Returns (ticker -> ideal holding quantity, leftover_cash_krw)."""

  def compute_diff(
      target_holdings: dict[str, float],
      current_holdings: dict[str, float],
  ) -> dict[str, float]:
      """Returns ticker -> delta quantity (positive = buy, negative = sell)."""
  ```

- [ ] **Step 1: Create project scaffolding**

```bash
mkdir -p portfolio tests
touch portfolio/__init__.py
```

`requirements.txt`:
```
yfinance>=0.2.40
pytest>=8.0.0
```

`.gitignore`:
```
config.json
state.json
__pycache__/
*.pyc
.pytest_cache/
```

`portfolio/models.py`:
```python
from dataclasses import dataclass


@dataclass
class Target:
    ticker: str
    market: str   # "US" | "KR" | "CRYPTO"
    name: str
    weight: float
    unit: str     # "integer" | "fractional"


@dataclass
class State:
    last_seed_money_krw: float
    last_updated: str
    holdings: dict[str, float]
```

- [ ] **Step 2: Write failing tests for `allocate()`**

```python
# tests/test_allocator.py
from portfolio.models import Target
from portfolio.allocator import allocate, compute_diff


def test_allocate_prioritizes_underweight_asset_over_cheap_one():
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="KODEX", market="KR", name="KODEX 200", weight=0.4, unit="integer"),
    ]
    prices = {"TSLA": 300_000, "KODEX": 100_000}

    holdings, leftover = allocate(targets, prices, total_krw=800_000)

    assert holdings == {"TSLA": 2, "KODEX": 2}
    assert leftover == 0.0


def test_allocate_carries_over_when_expensive_asset_unaffordable():
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.7, unit="integer"),
        Target(ticker="KODEX", market="KR", name="KODEX 200", weight=0.3, unit="integer"),
    ]
    prices = {"TSLA": 500_000, "KODEX": 60_000}

    holdings, leftover = allocate(targets, prices, total_krw=200_000)

    assert holdings == {"TSLA": 0, "KODEX": 1}
    assert leftover == 140_000.0


def test_allocate_lets_crypto_absorb_integer_rounding_leftover():
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="KODEX", market="KR", name="KODEX 200", weight=0.2, unit="integer"),
        Target(ticker="BTC-USD", market="CRYPTO", name="BTC", weight=0.2, unit="fractional"),
    ]
    prices = {"TSLA": 300_000, "KODEX": 100_000, "BTC-USD": 100_000_000}

    holdings, leftover = allocate(targets, prices, total_krw=800_000)

    assert holdings == {"TSLA": 2, "KODEX": 0, "BTC-USD": 0.002}
    assert leftover == 0.0


def test_allocate_single_asset_full_weight():
    targets = [Target(ticker="SOLO", market="KR", name="Solo", weight=1.0, unit="integer")]
    prices = {"SOLO": 250_000}

    holdings, leftover = allocate(targets, prices, total_krw=1_000_000)

    assert holdings == {"SOLO": 4}
    assert leftover == 0.0


def test_compute_diff_returns_buy_and_sell_deltas():
    target_holdings = {"TSLA": 2, "KODEX": 0}
    current_holdings = {"TSLA": 0, "KODEX": 2}

    diff = compute_diff(target_holdings, current_holdings)

    assert diff == {"TSLA": 2, "KODEX": -2}


def test_compute_diff_treats_missing_current_holding_as_zero():
    target_holdings = {"TSLA": 1}
    current_holdings = {}

    diff = compute_diff(target_holdings, current_holdings)

    assert diff == {"TSLA": 1}
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/test_allocator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.allocator'`

- [ ] **Step 4: Implement `allocate()` and `compute_diff()`**

```python
# portfolio/allocator.py
from portfolio.models import Target


def allocate(
    targets: list[Target],
    prices_krw: dict[str, float],
    total_krw: float,
) -> tuple[dict[str, float], float]:
    crypto_targets = [t for t in targets if t.unit == "fractional"]
    stock_targets = [t for t in targets if t.unit == "integer"]

    crypto_target_value = {t.ticker: total_krw * t.weight for t in crypto_targets}
    stock_budget = total_krw - sum(crypto_target_value.values())

    stock_shares: dict[str, float] = {t.ticker: 0 for t in stock_targets}
    remaining_budget = stock_budget

    while True:
        candidates = [t for t in stock_targets if prices_krw[t.ticker] <= remaining_budget]
        if not candidates:
            break

        def gap(t: Target) -> float:
            current_value = stock_shares[t.ticker] * prices_krw[t.ticker]
            return t.weight - (current_value / total_krw)

        best = max(candidates, key=gap)
        if gap(best) <= 0:
            break

        stock_shares[best.ticker] += 1
        remaining_budget -= prices_krw[best.ticker]

    stock_spent = sum(stock_shares[t.ticker] * prices_krw[t.ticker] for t in stock_targets)
    leftover = stock_budget - stock_spent

    total_crypto_weight = sum(t.weight for t in crypto_targets)
    result: dict[str, float] = dict(stock_shares)

    if crypto_targets:
        for t in crypto_targets:
            share_of_leftover = (t.weight / total_crypto_weight) if total_crypto_weight > 0 else 0
            final_value = crypto_target_value[t.ticker] + leftover * share_of_leftover
            result[t.ticker] = final_value / prices_krw[t.ticker]
        leftover = 0.0

    return result, leftover


def compute_diff(
    target_holdings: dict[str, float],
    current_holdings: dict[str, float],
) -> dict[str, float]:
    return {
        ticker: quantity - current_holdings.get(ticker, 0)
        for ticker, quantity in target_holdings.items()
    }
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_allocator.py -v`
Expected: PASS (6 tests)

- [ ] **Step 6: Commit**

```bash
git add requirements.txt .gitignore portfolio/__init__.py portfolio/models.py portfolio/allocator.py tests/test_allocator.py
git commit -m "feat: add core greedy allocation algorithm"
```

---

### Task 2: Config store (target weights persistence)

**Files:**
- Create: `portfolio/config_store.py`
- Test: `tests/test_config_store.py`

**Interfaces:**
- Consumes: `Target` from `portfolio.models` (Task 1)
- Produces:
  ```python
  # portfolio/config_store.py
  def load_config(path: Path) -> list[Target] | None:
      """Returns None if the file doesn't exist."""

  def save_config(path: Path, targets: list[Target]) -> None:
      """Raises ValueError if weights don't sum to ~1.0."""
  ```

- [ ] **Step 1: Write failing tests**

```python
# tests/test_config_store.py
import pytest
from portfolio.models import Target
from portfolio.config_store import load_config, save_config


def test_load_config_returns_none_when_file_missing(tmp_path):
    result = load_config(tmp_path / "config.json")
    assert result is None


def test_save_and_load_config_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="BTC-USD", market="CRYPTO", name="BTC", weight=0.2, unit="fractional"),
        Target(ticker="069500.KS", market="KR", name="KODEX 200", weight=0.2, unit="integer"),
    ]

    save_config(path, targets)
    loaded = load_config(path)

    assert loaded == targets


def test_save_config_rejects_weights_not_summing_to_one(tmp_path):
    path = tmp_path / "config.json"
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="069500.KS", market="KR", name="KODEX 200", weight=0.3, unit="integer"),
    ]

    with pytest.raises(ValueError):
        save_config(path, targets)

    assert not path.exists()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.config_store'`

- [ ] **Step 3: Implement config_store.py**

```python
# portfolio/config_store.py
import json
from dataclasses import asdict
from pathlib import Path

from portfolio.models import Target


def load_config(path: Path) -> list[Target] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    return [Target(**item) for item in data["targets"]]


def save_config(path: Path, targets: list[Target]) -> None:
    total_weight = sum(t.weight for t in targets)
    if abs(total_weight - 1.0) > 1e-6:
        raise ValueError(f"target weights must sum to 1.0, got {total_weight}")

    data = {"targets": [asdict(t) for t in targets]}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_config_store.py -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add portfolio/config_store.py tests/test_config_store.py
git commit -m "feat: add config.json load/save with weight validation"
```

---

### Task 3: State store (holdings + seed money persistence)

**Files:**
- Create: `portfolio/state_store.py`
- Test: `tests/test_state_store.py`

**Interfaces:**
- Consumes: `State` from `portfolio.models` (Task 1)
- Produces:
  ```python
  # portfolio/state_store.py
  def load_state(path: Path) -> State | None:
      """Returns None if the file doesn't exist."""

  def save_state(path: Path, state: State) -> None: ...
  ```

- [ ] **Step 1: Write failing tests**

```python
# tests/test_state_store.py
from portfolio.models import State
from portfolio.state_store import load_state, save_state


def test_load_state_returns_none_when_file_missing(tmp_path):
    result = load_state(tmp_path / "state.json")
    assert result is None


def test_save_and_load_state_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    state = State(
        last_seed_money_krw=1_000_000,
        last_updated="2026-07-27",
        holdings={"TSLA": 2, "BTC-USD": 0.002, "069500.KS": 0},
    )

    save_state(path, state)
    loaded = load_state(path)

    assert loaded == state
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_state_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.state_store'`

- [ ] **Step 3: Implement state_store.py**

File format on disk matches the spec's `state.json` example (`holdings` as a list of `{ticker, shares}` objects), converted to/from a `dict` on the `State` object for convenience in code.

```python
# portfolio/state_store.py
import json
from pathlib import Path

from portfolio.models import State


def load_state(path: Path) -> State | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    holdings = {item["ticker"]: item["shares"] for item in data["holdings"]}
    return State(
        last_seed_money_krw=data["last_seed_money_krw"],
        last_updated=data["last_updated"],
        holdings=holdings,
    )


def save_state(path: Path, state: State) -> None:
    data = {
        "last_seed_money_krw": state.last_seed_money_krw,
        "last_updated": state.last_updated,
        "holdings": [
            {"ticker": ticker, "shares": shares}
            for ticker, shares in state.holdings.items()
        ],
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_state_store.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add portfolio/state_store.py tests/test_state_store.py
git commit -m "feat: add state.json load/save for holdings and seed money"
```

---

### Task 4: Pricing (yfinance lookup + KRW conversion)

**Files:**
- Create: `portfolio/pricing.py`
- Test: `tests/test_pricing.py`

**Interfaces:**
- Consumes: `Target` from `portfolio.models` (Task 1)
- Produces:
  ```python
  # portfolio/pricing.py
  def fetch_last_close(ticker: str) -> float | None:
      """Native-currency last close via yfinance. None on any failure."""

  def fetch_fx_rate() -> float | None:
      """USD->KRW rate. None on failure."""

  def get_price_krw(
      target: Target,
      native_price: float | None,
      fx_rate: float | None,
  ) -> float | None:
      """Converts a native price to KRW for the given target's market.
      Returns None if a required input is missing."""
  ```

- [ ] **Step 1: Write failing tests**

```python
# tests/test_pricing.py
from unittest.mock import patch, MagicMock
import pandas as pd

from portfolio.models import Target
from portfolio.pricing import fetch_last_close, fetch_fx_rate, get_price_krw


def test_get_price_krw_kr_market_returns_native_price_unconverted():
    target = Target(ticker="069500.KS", market="KR", name="KODEX 200", weight=0.2, unit="integer")
    assert get_price_krw(target, native_price=36_500, fx_rate=None) == 36_500


def test_get_price_krw_us_market_converts_using_fx_rate():
    target = Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer")
    assert get_price_krw(target, native_price=300.0, fx_rate=1_400.0) == 420_000.0


def test_get_price_krw_returns_none_when_native_price_missing():
    target = Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer")
    assert get_price_krw(target, native_price=None, fx_rate=1_400.0) is None


def test_get_price_krw_returns_none_when_fx_rate_missing_for_us_market():
    target = Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer")
    assert get_price_krw(target, native_price=300.0, fx_rate=None) is None


def test_fetch_last_close_returns_value_on_success():
    fake_history = pd.DataFrame({"Close": [100.0, 105.5]})
    with patch("portfolio.pricing.yf.Ticker") as mock_ticker:
        mock_ticker.return_value.history.return_value = fake_history
        result = fetch_last_close("TSLA")
    assert result == 105.5


def test_fetch_last_close_returns_none_on_empty_history():
    with patch("portfolio.pricing.yf.Ticker") as mock_ticker:
        mock_ticker.return_value.history.return_value = pd.DataFrame({"Close": []})
        result = fetch_last_close("BADTICKER")
    assert result is None


def test_fetch_last_close_returns_none_on_exception():
    with patch("portfolio.pricing.yf.Ticker") as mock_ticker:
        mock_ticker.return_value.history.side_effect = Exception("network error")
        result = fetch_last_close("TSLA")
    assert result is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_pricing.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.pricing'`

- [ ] **Step 3: Implement pricing.py**

```python
# portfolio/pricing.py
import yfinance as yf

from portfolio.models import Target


def fetch_last_close(ticker: str) -> float | None:
    try:
        history = yf.Ticker(ticker).history(period="5d")
        closes = history["Close"].dropna()
        if closes.empty:
            return None
        return float(closes.iloc[-1])
    except Exception:
        return None


def fetch_fx_rate() -> float | None:
    return fetch_last_close("USDKRW=X")


def get_price_krw(
    target: Target,
    native_price: float | None,
    fx_rate: float | None,
) -> float | None:
    if native_price is None:
        return None
    if target.market == "KR":
        return native_price
    if fx_rate is None:
        return None
    return native_price * fx_rate
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_pricing.py -v`
Expected: PASS (7 tests)

- [ ] **Step 5: Commit**

```bash
git add portfolio/pricing.py tests/test_pricing.py
git commit -m "feat: add yfinance price lookup and KRW conversion"
```

---

### Task 5: Recommendation formatting

**Files:**
- Create: `portfolio/recommend.py`
- Test: `tests/test_recommend.py`

**Interfaces:**
- Consumes: `Target` from `portfolio.models`; output of `allocate()`/`compute_diff()` from `portfolio.allocator` (Task 1)
- Produces:
  ```python
  # portfolio/recommend.py
  def format_holdings_table(
      targets: list[Target],
      prices_krw: dict[str, float],
      current_holdings: dict[str, float],
      total_krw: float,
  ) -> str: ...

  def format_recommendation_table(
      targets: list[Target],
      diff: dict[str, float],
      prices_krw: dict[str, float],
  ) -> str: ...

  def format_leftover(leftover_krw: float) -> str: ...
  ```

- [ ] **Step 1: Write failing tests**

```python
# tests/test_recommend.py
from portfolio.models import Target
from portfolio.recommend import (
    format_holdings_table,
    format_recommendation_table,
    format_leftover,
)


def test_format_holdings_table_includes_name_price_and_weights():
    targets = [Target(ticker="TSLA", market="US", name="테슬라", weight=0.7, unit="integer")]
    prices = {"TSLA": 500_000}
    current_holdings = {"TSLA": 2}

    output = format_holdings_table(targets, prices, current_holdings, total_krw=1_000_000)

    assert "테슬라" in output
    assert "500,000" in output
    assert "70.0%" in output  # target weight
    assert "100.0%" in output  # actual weight (2*500000/1000000)


def test_format_recommendation_table_shows_buy_and_sell():
    targets = [
        Target(ticker="TSLA", market="US", name="테슬라", weight=0.6, unit="integer"),
        Target(ticker="KODEX", market="KR", name="KODEX 200", weight=0.4, unit="integer"),
    ]
    diff = {"TSLA": 2, "KODEX": -1}
    prices = {"TSLA": 300_000, "KODEX": 100_000}

    output = format_recommendation_table(targets, diff, prices)

    assert "테슬라" in output
    assert "매수 2" in output
    assert "KODEX 200" in output
    assert "매도 1" in output


def test_format_recommendation_table_shows_no_action_for_zero_diff():
    targets = [Target(ticker="TSLA", market="US", name="테슬라", weight=1.0, unit="integer")]
    diff = {"TSLA": 0}
    prices = {"TSLA": 300_000}

    output = format_recommendation_table(targets, diff, prices)

    assert "-" in output


def test_format_leftover_reports_amount():
    assert "140,000" in format_leftover(140_000.0)


def test_format_leftover_reports_fully_invested_when_zero():
    output = format_leftover(0.0)
    assert "140,000" not in output
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_recommend.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'portfolio.recommend'`

- [ ] **Step 3: Implement recommend.py**

```python
# portfolio/recommend.py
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_recommend.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add portfolio/recommend.py tests/test_recommend.py
git commit -m "feat: add CLI table formatting for holdings and recommendations"
```

---

### Task 6: Interactive CLI entry point

**Files:**
- Create: `rebalance.py`

**Interfaces:**
- Consumes everything from Tasks 1-5: `Target`, `State` (models), `allocate`, `compute_diff` (allocator), `load_config`, `save_config` (config_store), `load_state`, `save_state` (state_store), `fetch_last_close`, `fetch_fx_rate`, `get_price_krw` (pricing), `format_holdings_table`, `format_recommendation_table`, `format_leftover` (recommend)
- Produces: `main()` — no other module depends on this; it is the program's entry point.

This task is interactive I/O + live network calls, which per the spec's testing plan is verified manually rather than with automated tests ("CLI 흐름 자체는 개인용 스크립트 특성상 수동 실행으로 확인").

- [ ] **Step 1: Implement the CLI flow**

```python
# rebalance.py
from datetime import date
from pathlib import Path

from portfolio.models import Target, State
from portfolio.allocator import allocate, compute_diff
from portfolio.config_store import load_config, save_config
from portfolio.state_store import load_state, save_state
from portfolio.pricing import fetch_last_close, fetch_fx_rate, get_price_krw
from portfolio.recommend import format_holdings_table, format_recommendation_table, format_leftover

CONFIG_PATH = Path("config.json")
STATE_PATH = Path("state.json")


def run_config_wizard(existing: list[Target] | None) -> list[Target]:
    print("목표 종목/비중을 설정합니다. 완료하려면 티커에 빈 값을 입력하세요.")
    targets: list[Target] = []
    while True:
        ticker = input(f"티커 (예: TSLA, 069500.KS, BTC-USD) [{len(targets) + 1}]: ").strip()
        if not ticker:
            break
        name = input("표시 이름: ").strip()
        market = input("시장 (US/KR/CRYPTO): ").strip().upper()
        unit = "fractional" if market == "CRYPTO" else "integer"
        weight = float(input("목표 비중 (0~1, 예: 0.3): ").strip())
        targets.append(Target(ticker=ticker, market=market, name=name, weight=weight, unit=unit))

    while True:
        try:
            save_config(CONFIG_PATH, targets)
            break
        except ValueError as e:
            print(f"오류: {e}. 비중을 다시 확인해주세요.")
            for t in targets:
                t.weight = float(input(f"{t.name} 목표 비중 재입력: ").strip())
    return targets


def prompt_seed_money(previous: float | None) -> float:
    default_text = f" (Enter=이전 값 {previous:,.0f}원 유지)" if previous is not None else ""
    raw = input(f"현재 총 seed money(원){default_text}: ").strip()
    if not raw and previous is not None:
        return previous
    return float(raw.replace(",", ""))


def resolve_price_krw(target: Target, fx_rate: float | None) -> float:
    native = fetch_last_close(target.ticker)
    price = get_price_krw(target, native, fx_rate)
    if price is not None:
        confirm = input(f"{target.name} 현재가: {price:,.0f}원. 맞나요? (Enter=예, 값 입력=수정): ").strip()
        if not confirm:
            return price
        return float(confirm.replace(",", ""))
    manual = input(f"{target.name} 가격 조회 실패. 직접 입력(원): ").strip()
    return float(manual.replace(",", ""))


def prompt_current_holdings(targets: list[Target], recorded: dict[str, float]) -> dict[str, float]:
    holdings = {}
    for t in targets:
        recorded_qty = recorded.get(t.ticker, 0)
        raw = input(f"{t.name} 실제 보유수량 (Enter={recorded_qty} 유지): ").strip()
        holdings[t.ticker] = float(raw) if raw else recorded_qty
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

    choice = input("\n이 추천대로 실행하셨나요? (실행함/직접조정/취소): ").strip()
    if choice == "취소":
        print("변경사항을 저장하지 않았습니다.")
        return

    if choice == "직접조정":
        final_holdings = {t.ticker: float(input(f"{t.name} 최종 보유수량: ").strip()) for t in targets}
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
```

- [ ] **Step 2: Manual smoke test**

Run:
```bash
pip install -r requirements.txt
python rebalance.py
```

Walk through with a small real config, e.g.:
- ticker `AAPL`, name `애플`, market `US`, weight `0.5`
- ticker `069500.KS`, name `KODEX 200`, market `KR`, weight `0.5`
- seed money `1000000`
- confirm fetched prices look like real current AAPL/KODEX 200 prices
- confirm the recommendation table shows non-negative integer share counts and the math checks out (`매수 N` amount ≈ `N × price`)
- choose `취소` first to confirm nothing is written, then re-run and choose `실행함` to confirm `state.json` is created with the recommended holdings

Expected: script runs without crashing at each prompt, `config.json` and `state.json` are created and readable JSON, values are internally consistent.

- [ ] **Step 3: Commit**

```bash
git add rebalance.py
git commit -m "feat: add interactive CLI entry point wiring rebalancer together"
```

---

## Self-Review Notes

- **Spec coverage:** file layout ✓ (Tasks 1-3), price fetch + confirm/fallback ✓ (Task 4 + Task 6 `resolve_price_krw`), CLI flow steps 1-5 ✓ (Task 6 `main()`), allocation algorithm incl. crypto leftover absorption ✓ (Task 1), sell-allowed full re-optimization ✓ (Task 1 `allocate` recomputes from scratch every call), error handling table ✓ (config weight validation in Task 2, price fallback in Task 6, missing state.json in Task 3, unaffordable-asset carryover in Task 1), testing plan ✓ (Tasks 1-5 automated, Task 6 manual per spec), out-of-scope items left untouched ✓.
- **Placeholder scan:** no TBD/TODO; all code blocks are complete, runnable.
- **Type consistency:** `Target`/`State` fields used identically across `config_store`, `state_store`, `pricing`, `recommend`, `rebalance.py`. `allocate()` returns `tuple[dict[str, float], float]` consistently consumed in Task 6. `compute_diff()` signature matches its one call site in Task 6.
