import pytest
from portfolio.models import Target
from portfolio.config_store import load_config, save_config


def test_load_config_returns_none_when_file_missing(tmp_path):
    result = load_config(tmp_path / "config.json")
    assert result is None


def test_save_and_load_config_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="BTC-USD", market="CRYPTO", name="BTC", weight=0.2, unit="fractional"),
        Target(ticker="069500.KS", market="KR", name="KODEX 200", weight=0.2, unit="integer"),
    ]

    save_config(path, targets)
    loaded = load_config(path)

    assert loaded == targets


def test_save_config_rejects_weights_not_summing_to_one(tmp_path):
    path = tmp_path / "config.json"
    targets = [
        Target(ticker="TSLA", market="US", name="Tesla", weight=0.6, unit="integer"),
        Target(ticker="069500.KS", market="KR", name="KODEX 200", weight=0.3, unit="integer"),
    ]

    with pytest.raises(ValueError):
        save_config(path, targets)

    assert not path.exists()
