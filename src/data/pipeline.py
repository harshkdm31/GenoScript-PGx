"""Manifest-driven discovery and loading helpers for Step 31."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.data.manifest import load_manifest, resolve_dataset_path, verify_dataset_file
from src.data.tabular import iter_delimited_rows, read_delimited_records
from src.data.workbooks import inspect_workbook


def audit_manifest(manifest_path: str | Path, project_root: str | Path) -> list[dict[str, Any]]:
    """Check all files listed in a manifest without loading their contents."""
    manifest = load_manifest(manifest_path)
    return [
        ({"dataset_id": entry["dataset_id"], "exists": None, "status": "documented_gap"}
         if entry.get("format") == "gap_record"
         else verify_dataset_file(entry, project_root))
        for entry in manifest["datasets"]
    ]


def iter_dataset_records(
    entry: dict[str, Any], project_root: str | Path, *, verify_hash: bool = True
) -> Any:
    """Stream TSV/CSV records with source row numbers and exact parsed values."""
    if entry.get("format") == "gap_record":
        raise ValueError(f"{entry['dataset_id']} documents a resource gap and is not loadable.")
    if entry.get("format", "").lower() not in {"tsv", "csv"}:
        raise ValueError("Streaming is supported only for TSV and CSV datasets.")
    path = resolve_dataset_path(entry, project_root)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset {entry['dataset_id']} not found at {path}")
    expected_hash = entry.get("sha256")
    if verify_hash and expected_hash:
        from src.data.manifest import sha256_file
        actual_hash = sha256_file(path)
        if actual_hash.lower() != str(expected_hash).lower():
            raise ValueError(
                f"SHA-256 mismatch for {entry['dataset_id']}: "
                f"expected {expected_hash}, got {actual_hash}"
            )
    delimiter = "\t" if entry["format"].lower() == "tsv" else ","
    return iter_delimited_rows(path, delimiter=delimiter)


def load_dataset(
    entry: dict[str, Any], project_root: str | Path, *, verify_hash: bool = True
) -> Any:
    """Load one eligible dataset using its declared file format.

    Raw inputs remain unmodified. Callers must use ``canonical_ingestion`` to
    decide whether a manifest entry is part of the canonical processing path.
    """
    if entry.get("format") == "gap_record":
        raise ValueError(f"{entry['dataset_id']} documents a resource gap and is not loadable.")
    path = resolve_dataset_path(entry, project_root)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset {entry['dataset_id']} not found at {path}")
    expected_hash = entry.get("sha256")
    if verify_hash and expected_hash:
        from src.data.manifest import sha256_file
        actual_hash = sha256_file(path)
        if actual_hash.lower() != str(expected_hash).lower():
            raise ValueError(
                f"SHA-256 mismatch for {entry['dataset_id']}: "
                f"expected {expected_hash}, got {actual_hash}"
            )

    file_format = entry["format"].lower()
    if file_format == "tsv":
        return read_delimited_records(path, delimiter="\t")
    if file_format == "csv":
        return read_delimited_records(path, delimiter=",")
    if file_format in {"xlsx", "xlsm"}:
        return inspect_workbook(path)
    if file_format == "json":
        import json
        return json.loads(path.read_text(encoding="utf-8-sig"))
    raise ValueError(f"Unsupported format: {file_format}")
