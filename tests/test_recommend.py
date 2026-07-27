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
