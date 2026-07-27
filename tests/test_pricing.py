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
