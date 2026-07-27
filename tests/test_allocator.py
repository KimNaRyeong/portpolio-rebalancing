import pytest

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


def test_allocate_does_not_swallow_leftover_when_all_crypto_weights_are_zero():
    targets = [
        Target(ticker="A", market="KR", name="A", weight=1.0, unit="integer"),
        Target(ticker="BTC-USD", market="CRYPTO", name="BTC", weight=0.0, unit="fractional"),
    ]
    prices = {"A": 500_000, "BTC-USD": 100_000_000}

    holdings, leftover = allocate(targets, prices, total_krw=900_000)

    assert holdings["A"] == 1
    assert leftover == 400_000.0


def test_allocate_raises_on_non_positive_stock_price():
    targets = [Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer")]
    prices = {"TSLA": 0}

    with pytest.raises(ValueError, match="invalid price for TSLA"):
        allocate(targets, prices, total_krw=800_000)
