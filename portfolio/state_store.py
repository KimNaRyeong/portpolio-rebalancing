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
