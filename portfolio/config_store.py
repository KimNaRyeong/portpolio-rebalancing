import json
from dataclasses import asdict
from pathlib import Path

from portfolio.models import Target


def load_config(path: Path) -> list[Target] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    return [Target(**item) for item in data["targets"]]


def save_config(path: Path, targets: list[Target]) -> None:
    total_weight = sum(t.weight for t in targets)
    if abs(total_weight - 1.0) > 1e-6:
        raise ValueError(f"target weights must sum to 1.0, got {total_weight}")

    data = {"targets": [asdict(t) for t in targets]}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
