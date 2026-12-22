"""Manifest-driven ingestion to local JSONL snapshots with audit reports."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.data.manifest import load_manifest, resolve_dataset_path
from src.data.pipeline import iter_dataset_records, load_dataset
from src.data.preprocessing import preprocess_record
from src.genoscript.config import MANIFEST_PATH, PROCESSED_DATA_ROOT, PROJECT_ROOT


class IngestionError(RuntimeError):
    """Raised when a safe, complete ingestion run cannot be produced."""


def ingest_manifest(
    project_root: str | Path = PROJECT_ROOT,
    *,
    manifest_path: str | Path | None = None,
    output_dir: str | Path = PROCESSED_DATA_ROOT,
    include_workbooks: bool = True,
    verify_hashes: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    """Ingest canonical manifest entries; never edit or discard raw records.

    Generated per-dataset JSONL and a JSON report are written atomically. Existing
    outputs are protected unless the caller explicitly passes ``force=True``.
    """
    root = Path(project_root).resolve()
    manifest_file = Path(manifest_path) if manifest_path else MANIFEST_PATH
    if not manifest_file.is_absolute():
        manifest_file = root / manifest_file
    manifest = load_manifest(manifest_file)
    destination = Path(output_dir)
    if not destination.is_absolute():
        destination = root / destination
    destination = destination.resolve()
    try:
        destination.relative_to(root)
    except ValueError as exc:
        raise IngestionError(f"Processed output must remain inside the project: {destination}") from exc
    raw_root = (root / "data" / "raw").resolve()
    try:
        destination.relative_to(raw_root)
    except ValueError:
        pass
    else:
        raise IngestionError("Processed output must not be written under data/raw/.")
    if not destination.is_dir():
        raise IngestionError(f"Processed output directory must already exist: {destination}")

    selected = [
        entry for entry in manifest["datasets"]
        if entry.get("canonical_ingestion") and entry.get("format") != "gap_record"
        and (include_workbooks or entry.get("format") not in {"xlsx", "xlsm"})
    ]
    output_paths = [destination / f"{entry['dataset_id']}.jsonl" for entry in selected]
    report_path = destination / "ingestion_report.json"
    collisions = [path for path in [*output_paths, report_path] if path.exists()]
    if collisions and not force:
        raise IngestionError(
            "Processed outputs already exist; use force=True only when replacing generated outputs: "
            + ", ".join(str(path) for path in collisions[:5])
        )

    report: dict[str, Any] = {
        "manifest_path": str(manifest_file),
        "manifest_version": manifest.get("manifest_version"),
        "canonical_dataset_count": len(selected),
        "datasets": [],
        "documented_gaps": [e["dataset_id"] for e in manifest["datasets"] if e.get("format") == "gap_record"],
        "foreign_key_checks": [],
    }
    id_indexes: dict[str, set[str]] = defaultdict(set)
    pending_references: list[dict[str, Any]] = []

    for entry in selected:
        dataset_id = entry["dataset_id"]
        source_path = resolve_dataset_path(entry, root)
        output_path = destination / f"{dataset_id}.jsonl"
        source_type = entry["format"].lower()
        duplicate_hashes: dict[str, int | None] = {}
        duplicates = 0
        row_count = 0
        samples: list[dict[str, Any]] = []

        def emit_row(stream, fields: dict[str, Any], row_number: int | None) -> None:
            nonlocal row_count, duplicates
            row_count += 1
            serialized = json.dumps(fields, ensure_ascii=False, sort_keys=True, default=str)
            digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
            if digest in duplicate_hashes:
                duplicates += 1
                if len(samples) < 20:
                    samples.append({
                        "source_row_number": row_number,
                        "duplicate_of_source_row": duplicate_hashes[digest],
                    })
            else:
                duplicate_hashes[digest] = row_number
            record = preprocess_record(
                dataset_id, fields, source_file=entry["raw_path"], source_row_number=row_number
            )
            stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            key = _primary_id(dataset_id, fields)
            if key:
                id_indexes[dataset_id].add(key)
            pending_references.extend(_references(dataset_id, fields, row_number))

        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", dir=destination,
                prefix=f".{dataset_id}.", suffix=".tmp", delete=False,
            ) as out:
                temporary_path = Path(out.name)
                if source_type in {"tsv", "csv"}:
                    for item in iter_dataset_records(entry, root, verify_hash=verify_hashes):
                        emit_row(out, item["fields"], item["source_row_number"])
                else:
                    loaded = load_dataset(entry, root, verify_hash=verify_hashes)
                    if source_type in {"xlsx", "xlsm"}:
                        loaded["path"] = entry["raw_path"]
                        emit_row(out, loaded, None)
                    elif isinstance(loaded, list):
                        for index, fields in enumerate(loaded, start=1):
                            emit_row(out, fields if isinstance(fields, dict) else {"value": fields}, index)
                    else:
                        emit_row(out, loaded if isinstance(loaded, dict) else {"value": loaded}, None)
            os.replace(temporary_path, output_path)
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise

        report["datasets"].append({
            "dataset_id": dataset_id,
            "source_path": str(source_path),
            "output_path": str(output_path),
            "format": source_type,
            "row_count": row_count,
            "extra_duplicate_instances": duplicates,
            "duplicate_examples": samples,
            "sha256_verified": bool(verify_hashes and entry.get("sha256")),
        })

    annotation_ids = set().union(*(
        id_indexes.get(dataset, set())
        for dataset in ("var_drug_ann_tsv", "var_pheno_ann_tsv", "var_fa_ann_tsv")
    ))
    for ref in pending_references:
        parent = ref["parent_dataset_id"]
        if parent == "variant_annotation_families":
            parent_ids = annotation_ids
        else:
            parent_ids = id_indexes.get(parent, set())
        exists = ref["reference_id"] in parent_ids
        ref["resolved"] = exists
        if not exists:
            report["foreign_key_checks"].append(ref)
    report["foreign_key_check_count"] = len(pending_references)
    report["foreign_key_orphan_count"] = len(report["foreign_key_checks"])
    report["record_count"] = sum(item["row_count"] for item in report["datasets"])
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination, prefix=".ingestion-report.",
        suffix=".tmp", delete=False,
    ) as report_tmp:
        report_tmp.write(json.dumps(report, indent=2, ensure_ascii=False))
        temporary_report = Path(report_tmp.name)
    os.replace(temporary_report, report_path)
    return report


def _primary_id(dataset_id: str, fields: dict[str, Any]) -> str | None:
    key_map = {
        "genes_tsv": "PharmGKB Accession Id", "chemicals_tsv": "PharmGKB Accession Id",
        "drugs_tsv": "PharmGKB Accession Id", "variants_tsv": "Variant ID",
        "phenotypes_tsv": "PharmGKB Accession Id", "summary_annotations_tsv": "Summary Annotation ID",
        "druglabels_tsv": "PharmGKB ID", "var_drug_ann_tsv": "Variant Annotation ID",
        "var_pheno_ann_tsv": "Variant Annotation ID", "var_fa_ann_tsv": "Variant Annotation ID",
    }
    field = key_map.get(dataset_id)
    value = fields.get(field) if field else None
    return str(value) if value not in (None, "") else None


def _references(dataset_id: str, fields: dict[str, Any], row_number: int | None) -> list[dict[str, Any]]:
    if dataset_id in {"summary_ann_alleles_tsv", "summary_ann_evidence_tsv", "summary_ann_history_tsv"}:
        return [_ref(dataset_id, row_number, "Summary Annotation ID", "summary_annotations_tsv", value)
                for value in [fields.get("Summary Annotation ID", "")] if value]
    if dataset_id == "drugs_tsv":
        return [_ref(dataset_id, row_number, "PharmGKB Accession Id", "chemicals_tsv", fields.get("PharmGKB Accession Id", ""))]
    if dataset_id == "druglabels_bygene_tsv":
        refs = [_ref(dataset_id, row_number, "Gene ID", "genes_tsv", fields.get("Gene ID", ""))]
        refs.extend(_ref(dataset_id, row_number, "Label IDs", "druglabels_tsv", item.strip())
                    for item in fields.get("Label IDs", "").split(";") if item.strip())
        return refs
    if dataset_id == "study_parameters_tsv":
        value = fields.get("Variant Annotation ID", "")
        if value:
            return [{"dataset_id": dataset_id, "source_row_number": row_number,
                     "field": "Variant Annotation ID", "parent_dataset_id": "variant_annotation_families",
                     "reference_id": value}]
    return []


def _ref(dataset_id: str, row_number: int | None, field: str, parent: str, value: Any) -> dict[str, Any]:
    return {"dataset_id": dataset_id, "source_row_number": row_number, "field": field,
            "parent_dataset_id": parent, "reference_id": str(value)}
