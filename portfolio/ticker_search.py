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
    return {
        "ticker": ticker,
        "name": name,
        "market": market,
        "unit": unit,
        "exchange": quote.get("exchange"),
    }
