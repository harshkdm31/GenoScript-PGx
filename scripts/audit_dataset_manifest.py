"""Audit manifest paths and hashes without loading source data into memory.

Usage:
    python scripts/audit_dataset_manifest.py
    python scripts/audit_dataset_manifest.py --manifest data/manifests/dataset_manifest.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.pipeline import audit_manifest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", default="data/manifests/dataset_manifest.json",
        help="Manifest path relative to the repository root (default: %(default)s)",
    )
    args = parser.parse_args()
    manifest_path = (ROOT / args.manifest).resolve()
    report = audit_manifest(manifest_path, ROOT)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    missing = [row for row in report if row.get("exists") is False]
    mismatched = [row for row in report if row.get("hash_matches") is False]
    print(f"\nEntries: {len(report)} | Missing source files: {len(missing)} | Hash mismatches: {len(mismatched)}")
    return 1 if mismatched else 0


if __name__ == "__main__":
    raise SystemExit(main())
