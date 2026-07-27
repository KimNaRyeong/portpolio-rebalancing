from portfolio.models import Target


def allocate(
    targets: list[Target],
    prices_krw: dict[str, float],
    total_krw: float,
) -> tuple[dict[str, float], float]:
    crypto_targets = [t for t in targets if t.unit == "fractional"]
    stock_targets = [t for t in targets if t.unit == "integer"]

    # Validate prices for all targets
    for t in stock_targets:
        if prices_krw[t.ticker] <= 0:
            raise ValueError(f"invalid price for {t.ticker}: {prices_krw[t.ticker]}")
    for t in crypto_targets:
        if prices_krw[t.ticker] <= 0:
            raise ValueError(f"invalid price for {t.ticker}: {prices_krw[t.ticker]}")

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
        if total_crypto_weight > 0:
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
