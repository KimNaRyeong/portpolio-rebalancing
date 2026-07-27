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
