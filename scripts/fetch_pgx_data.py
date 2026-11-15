"""Fetch a selected ClinPGx API response to a new local snapshot file."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pgx.clinpgx_client import ClinPGxClient  # noqa: E402
from src.genoscript.config import PROCESSED_DATA_ROOT  # noqa: E402

ENDPOINTS = {
    "gene", "chemical", "variant", "summaryAnnotation", "variantAnnotation",
    "guidelineAnnotation", "label", "connection",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint", choices=sorted(ENDPOINTS))
    parser.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--output", required=True, help="New snapshot path; raw datasets are never overwritten.")
    parser.add_argument("--force", action="store_true", help="Replace only the selected output snapshot.")
    parser.add_argument("--max-pages", type=int, default=100)
    args = parser.parse_args()
    params = {}
    for item in args.param:
        if "=" not in item:
            parser.error(f"Invalid --param {item!r}; expected KEY=VALUE")
        key, value = item.split("=", 1)
        if key in params:
            parser.error(f"Duplicate parameter: {key}")
        params[key] = value
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    output = output.resolve()
    try:
        output.relative_to(ROOT.resolve())
    except ValueError:
        parser.error(f"Output must remain inside the project: {output}")
    try:
        output.relative_to(PROCESSED_DATA_ROOT.resolve())
    except ValueError:
        parser.error("API snapshots must be written in the existing data/processed/ directory.")
    if output.exists() and not args.force:
        parser.error(f"Output exists; choose another path or pass --force: {output}")
    if not output.parent.is_dir():
        parser.error(f"Output directory must already exist: {output.parent}")
    response = ClinPGxClient().get_all(args.endpoint, params, max_pages=args.max_pages)
    snapshot = {
        "source": "ClinPGx API",
        "endpoint": args.endpoint,
        "parameters": params,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "pages_fetched": response.get("pages_fetched", 0),
        "response": response,
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                     prefix=f".{output.stem}.", suffix=".tmp", delete=False) as temporary:
        temporary.write(json.dumps(snapshot, indent=2, ensure_ascii=False))
        temporary_path = Path(temporary.name)
    temporary_path.replace(output)
    print(f"Records: {len(response.get('data', []))}; pages: {snapshot['pages_fetched']}; output: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
