"""Writing the phase reports (markdown in models/reports/)."""
from __future__ import annotations

import pandas as pd

from .data import REPORTS


def md_table(df: pd.DataFrame, index: bool = False) -> str:
    return df.to_markdown(index=index) if len(df) else "_(empty)_"


def write(name: str, lines: list[str]) -> str:
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{name}.md"
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return str(out)
