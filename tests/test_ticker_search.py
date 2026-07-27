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
        {
            "ticker": "BTC-USD",
            "name": "Bitcoin USD",
            "market": "CRYPTO",
            "unit": "fractional",
            "exchange": "CCC",
        }
    ]


def test_search_tickers_defaults_to_us_market_for_other_exchanges():
    quotes = [_quote("TSLA", "EQUITY", exchange="NMS", shortname="Tesla, Inc.")]
    with patch("portfolio.ticker_search.yf.Search") as mock_search:
        mock_search.return_value.quotes = quotes
        results = search_tickers("test")

    assert results == [
        {
            "ticker": "TSLA",
            "name": "Tesla, Inc.",
            "market": "US",
            "unit": "integer",
            "exchange": "NMS",
        }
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
