"""Small helpers shared by the readers."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from ..recording import DATA


def raw_dir(folder: str) -> Path:
    """data/<folder>/raw, with a clear message if the dataset was not downloaded."""
    path = DATA / folder / "raw"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Download it first:  python data/download_data.py")
    return path


def read_table(path: Path) -> np.ndarray:
    """A text table of numbers -> [rows, cols]. Works with commas OR spaces (UI-PRMD mixes both)
    and ignores blank lines and trailing commas (IntelliRehabDS, KIMORE)."""
    lines = [ln for ln in Path(path).read_text().splitlines() if ln.strip()]
    values = " ".join(lines).replace(",", " ").split()
    table = np.array(values, dtype=np.float64)
    if table.size % len(lines):
        raise ValueError(f"{path}: rows have different lengths")
    return table.reshape(len(lines), -1)


class Log:
    """Collects warnings (problems in the data) so they end up in the report."""

    def __init__(self, dataset: str):
        self.dataset = dataset
        self.items: list[str] = []

    def warn(self, msg: str):
        self.items.append(msg)

    def summary(self, limit: int = 15) -> list[str]:
        if len(self.items) <= limit:
            return self.items
        return self.items[:limit] + [f"... and {len(self.items) - limit} more of the same kind"]
