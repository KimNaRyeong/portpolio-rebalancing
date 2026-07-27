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
