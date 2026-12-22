"""Manifest loading and integrity checks for the Step 31 data pipeline."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class ManifestError(ValueError):
    """Raised when a dataset manifest is malformed or internally inconsistent."""


def load_manifest(path: str | Path) -> dict[str, Any]:
    """Load a JSON manifest and validate its minimum structural contract."""
    manifest_path = Path(path)
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"Unable to read manifest {manifest_path}: {exc}") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("datasets"), list):
        raise ManifestError("Manifest must be an object containing a 'datasets' list.")

    seen: set[str] = set()
    for index, entry in enumerate(payload["datasets"]):
        if not isinstance(entry, dict):
            raise ManifestError(f"Dataset entry {index} must be an object.")
        dataset_id = entry.get("dataset_id")
        if not isinstance(dataset_id, str) or not dataset_id.strip():
            raise ManifestError(f"Dataset entry {index} has no valid dataset_id.")
        if dataset_id in seen:
            raise ManifestError(f"Duplicate dataset_id: {dataset_id}")
        seen.add(dataset_id)
        if entry.get("format") == "gap_record":
            if entry.get("raw_path") is not None:
                raise ManifestError(f"Gap record {dataset_id} must not claim a raw_path.")
            continue
        if entry.get("format") not in {"tsv", "xlsx", "xlsm", "csv", "json"}:
            raise ManifestError(f"Unsupported format for {dataset_id}: {entry.get('format')!r}")
        if not isinstance(entry.get("raw_path"), str) or not entry["raw_path"].strip():
            raise ManifestError(f"Dataset {dataset_id} has no raw_path.")
    return payload


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Calculate SHA-256 without loading a potentially large dataset into memory."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_dataset_path(entry: dict[str, Any], project_root: str | Path) -> Path:
    """Resolve a manifest raw_path relative to project_root, not the process CWD."""
    root = Path(project_root).resolve()
    candidate = (root / entry["raw_path"]).resolve()
    if candidate != root and root not in candidate.parents:
        raise ManifestError(f"Dataset path escapes project root: {entry['raw_path']}")
    return candidate


def verify_dataset_file(
    entry: dict[str, Any], project_root: str | Path, *, verify_hash: bool = True
) -> dict[str, Any]:
    """Report existence, size, and optional hash comparison for a manifest entry."""
    path = resolve_dataset_path(entry, project_root)
    report: dict[str, Any] = {
        "dataset_id": entry["dataset_id"],
        "path": str(path),
        "exists": path.is_file(),
        "expected_sha256": entry.get("sha256"),
        "actual_sha256": None,
        "hash_matches": None,
        "size_bytes": path.stat().st_size if path.is_file() else None,
    }
    if path.is_file() and verify_hash and entry.get("sha256"):
        report["actual_sha256"] = sha256_file(path)
        report["hash_matches"] = report["actual_sha256"].lower() == str(entry["sha256"]).lower()
    return report
