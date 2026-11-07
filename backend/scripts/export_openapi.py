"""Write the API description to backend/openapi.json, so the frontend can generate its types from it.
    python scripts/export_openapi.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("ENABLE_SCHEDULER", "false")

from app.main import create_app  # noqa: E402

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "openapi.json"
    out.write_text(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out.name}: {len(create_app().openapi()['paths'])} paths")
