"""Rebuild part 5, the combined PDF and the zip (parts 1-4 and the part 3 addendum stay as they are)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.modules.pop("build", None)

import build as B
import build_v2 as V

V.OUT = Path(sys.argv[1]).resolve()
TITLES = {1: "Project Planning", 2: "Stakeholder Analysis", 3: "Database Design", 4: "UI/UX Design"}
built = [(p, TITLES[p["num"]], V.OUT / p["folder"] / f"{p['name']}.pdf") for p in B.PARTS]
B.TMP.mkdir(exist_ok=True)
built.append(V.build_part5())
V.combined(built)
B.ROOT = V.OUT
B.build_zip()
