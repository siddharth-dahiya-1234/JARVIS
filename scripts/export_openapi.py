from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "backend"))

from jarvis.app import app  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the JARVIS FastAPI OpenAPI schema.")
    parser.add_argument("--output", type=Path, help="Write UTF-8 JSON to this path instead of stdout.")
    args = parser.parse_args()
    payload = json.dumps(app.openapi(), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.write(payload)


if __name__ == "__main__":
    main()
