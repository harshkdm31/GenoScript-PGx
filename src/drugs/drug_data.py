"""ClinPGx drug and chemical lookup against local manifest snapshots."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from src.data.manifest import load_manifest
from src.data.pipeline import iter_dataset_records
from src.genoscript.config import MANIFEST_PATH, PROJECT_ROOT


def _entry(root: Path, dataset_id: str) -> dict[str, Any]:
    manifest = load_manifest(root / MANIFEST_PATH.relative_to(PROJECT_ROOT))
    for entry in manifest["datasets"]:
        if entry["dataset_id"] == dataset_id:
            return entry
    raise KeyError(f"Dataset {dataset_id!r} is not in the manifest.")


def search_drugs(query: str, *, limit: int = 25, project_root: str | Path = PROJECT_ROOT) -> list[dict[str, Any]]:
    """Search the drug-focused master snapshot by exact/partial visible names."""
    query = query.strip().casefold()
    if not query:
        return []
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    root = Path(project_root).resolve()
    entry = _entry(root, "drugs_tsv")
    ranked = []
    for row in iter_dataset_records(entry, root):
        fields = row["fields"]
        name = fields.get("Name", "").casefold()
        aliases = [value.casefold() for key in ("Generic Names", "Trade Names")
                   for value in _alias_values(fields.get(key, ""))]
        searchable = [name, *aliases]
        matching = [value for value in searchable if query in value]
        if not matching:
            continue
        score = 0 if name == query else 1 if name.startswith(query) else 2 if query in name else 3 if query in aliases else 4
        ranked.append((score, {
            "clinpgx_id": fields.get("PharmGKB Accession Id"),
            "name": fields.get("Name"),
            "generic_names_raw": fields.get("Generic Names"),
            "trade_names_raw": fields.get("Trade Names"),
            "source_dataset": entry["dataset_id"],
            "source_row_number": row["source_row_number"],
            "raw": fields,
        }))
    ranked.sort(key=lambda item: (item[0], item[1]["name"].casefold() if item[1]["name"] else ""))
    return [item[1] for item in ranked[:limit]]


def lookup_drug(identifier_or_name: str, *, project_root: str | Path = PROJECT_ROOT) -> dict[str, Any] | None:
    """Resolve an exact ClinPGx chemical ID, name, generic name or trade name."""
    term = identifier_or_name.strip().casefold()
    if not term:
        return None
    root = Path(project_root).resolve()
    entry = _entry(root, "chemicals_tsv")
    for row in iter_dataset_records(entry, root):
        fields = row["fields"]
        aliases = _alias_values(fields.get("Generic Names", "")) + _alias_values(fields.get("Trade Names", ""))
        if term not in {
            fields.get("PharmGKB Accession Id", "").casefold(),
            fields.get("Name", "").casefold(),
            *(alias.casefold() for alias in aliases),
        }:
            continue
        return {
            "clinpgx_id": fields.get("PharmGKB Accession Id"),
            "name": fields.get("Name"),
            "generic_names_raw": fields.get("Generic Names"),
            "trade_names_raw": fields.get("Trade Names"),
            "object_type": fields.get("Type"),
            "source_dataset": entry["dataset_id"],
            "source_row_number": row["source_row_number"],
            "raw": fields,
        }
    return None


def _alias_values(raw_value: str) -> list[str]:
    if not raw_value:
        return []
    try:
        values = next(csv.reader([raw_value], skipinitialspace=True))
    except csv.Error:
        values = raw_value.split(",")
    return [value.strip().strip('"').strip() for value in values if value.strip()]
