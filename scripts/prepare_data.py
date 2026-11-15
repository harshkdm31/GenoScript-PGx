"""Build reproducible processed JSONL files from canonical ClinPGx snapshots."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.ingestion import ingest_manifest  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="data/manifests/dataset_manifest.json")
    parser.add_argument("--output-dir", default="data/processed")
    parser.add_argument("--exclude-workbooks", action="store_true")
    parser.add_argument("--no-hash-check", action="store_true")
    parser.add_argument("--force", action="store_true", help="Replace generated outputs in the selected output directory.")
    args = parser.parse_args()
    report = ingest_manifest(
        ROOT,
        manifest_path=args.manifest,
        output_dir=args.output_dir,
        include_workbooks=not args.exclude_workbooks,
        verify_hashes=not args.no_hash_check,
        force=args.force,
    )
    print(f"Datasets: {len(report['datasets'])}; records: {report['record_count']}")
    print(f"Exact duplicate instances retained and reported: {sum(x['extra_duplicate_instances'] for x in report['datasets'])}")
    print(f"Foreign-key references checked: {report['foreign_key_check_count']}; unresolved: {report['foreign_key_orphan_count']}")
    print(f"CYP3A4 gap documented: {', '.join(report['documented_gaps']) or 'no'}")
    print(f"Report: {ROOT / args.output_dir / 'ingestion_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
