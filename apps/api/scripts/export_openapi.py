"""Write the OpenAPI 3.1 contract to apps/api/openapi.json.

Run from apps/api: `uv run python scripts/export_openapi.py`
"""

import json
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_ROOT))

from app.main import create_app  # noqa: E402

# Dev-only routes (e.g. /dev/login) never go into the published contract.
app = create_app(dev_routes=False)
out = API_ROOT / "openapi.json"
out.write_text(json.dumps(app.openapi(), indent=2) + "\n")
print(f"Wrote {out}")
