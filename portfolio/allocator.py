from portfolio.models import Target


def allocate(
    targets: list[Target],
    prices_krw: dict[str, float],
    total_krw: float,
) -> tuple[dict[str, float], float]:
    for t in targets:
        if prices_krw[t.ticker] <= 0:
            raise ValueError(f"invalid price for {t.ticker}: {prices_krw[t.ticker]}")

    holdings: dict[str, float] = {t.ticker: 0 for t in targets}
    remaining_budget = total_krw

    while True:
        candidates = [
            t for t in targets
            if (t.unit == "integer" and prices_krw[t.ticker] <= remaining_budget)
            or (t.unit == "fractional" and remaining_budget > 0)
        ]
        if not candidates:
            break

        def gap(t: Target) -> float:
            current_value = holdings[t.ticker] * prices_krw[t.ticker]
            return t.weight - (current_value / total_krw)

        best = max(candidates, key=gap)
        if gap(best) <= 0:
            break

        if best.unit == "integer":
            holdings[best.ticker] += 1
            remaining_budget -= prices_krw[best.ticker]
        else:
            current_value = holdings[best.ticker] * prices_krw[best.ticker]
            target_value = best.weight * total_krw
            amount = min(target_value - current_value, remaining_budget)
            holdings[best.ticker] += amount / prices_krw[best.ticker]
            remaining_budget -= amount

    return holdings, remaining_budget


def compute_diff(
    target_holdings: dict[str, float],
    current_holdings: dict[str, float],
) -> dict[str, float]:
    return {
        ticker: quantity - current_holdings.get(ticker, 0)
        for ticker, quantity in target_holdings.items()
    }
