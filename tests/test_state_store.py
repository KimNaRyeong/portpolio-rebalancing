from portfolio.models import State
from portfolio.state_store import load_state, save_state


def test_load_state_returns_none_when_file_missing(tmp_path):
    result = load_state(tmp_path / "state.json")
    assert result is None


def test_save_and_load_state_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    state = State(
        last_seed_money_krw=1_000_000,
        last_updated="2026-07-27",
        holdings={"TSLA": 2, "BTC-USD": 0.002, "069500.KS": 0},
    )

    save_state(path, state)
    loaded = load_state(path)

    assert loaded == state
