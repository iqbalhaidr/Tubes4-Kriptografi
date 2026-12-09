import json
import os
from pathlib import Path

os.environ.setdefault("SHOP_DB", ":memory:")

from .app import app

OUT = Path(__file__).resolve().parent.parent / "docs" / "api" / "openapi.json"


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Ditulis ke {OUT}")
