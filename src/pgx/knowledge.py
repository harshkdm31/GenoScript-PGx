"""Evidence matching for normalized ClinPGx annotation records.

This module reports source records that explicitly connect a gene and drug. It
does not translate genotype into function or turn evidence into a prescription.
"""
from __future__ import annotations

from typing import Any, Iterable
from pathlib import Path
from functools import lru_cache


def _named(items: Any, key: str = "name") -> list[str]:
    if not isinstance(items, list):
        return []
    return [str(item.get(key, "")).strip() for item in items if isinstance(item, dict) and item.get(key)]


def _gene_symbols(record: dict[str, Any]) -> set[str]:
    symbols = set()
    for key in ("related_genes", "prescribing_genes"):
        symbols.update(value.upper() for value in _named(record.get(key), "symbol"))
    location = record.get("location") or {}
    if isinstance(location, dict):
        symbols.update(value.upper() for value in _named(location.get("genes"), "symbol"))
    gene = record.get("gene")
    if isinstance(gene, dict) and gene.get("symbol"):
        symbols.add(str(gene["symbol"]).upper())
    if record.get("gene_symbol"):
        symbols.update(value.upper() for value in _split_values(record["gene_symbol"]))
    for key in ("gene_symbols_raw",):
        symbols.update(value.upper() for value in _split_values(record.get(key, "")))
    return symbols


def _drug_names(record: dict[str, Any]) -> set[str]:
    values = set()
    for key in ("related_chemicals", "chemicals"):
        values.update(value.casefold() for value in _named(record.get(key)))
    chemical = record.get("chemical")
    if isinstance(chemical, dict) and chemical.get("name"):
        values.add(str(chemical["name"]).casefold())
    if record.get("drug_name"):
        values.update(value.casefold() for value in _split_values(record["drug_name"]))
    if record.get("drug_names_raw"):
        values.update(value.casefold() for value in _split_values(record["drug_names_raw"]))
    return values


def _split_values(value: Any) -> list[str]:
    """Split only common ClinPGx list separators; retain the original in raw."""
    if not isinstance(value, str):
        return []
    parts = [value]
    for delimiter in (";", ", "):
        parts = [fragment for part in parts for fragment in part.split(delimiter)]
    return [part.strip() for part in parts if part.strip()]


def query_evidence(
    gene: str,
    drug: str,
    annotations: Iterable[dict[str, Any]],
    *,
    genotype: str | None = None,
    phenotype: str | None = None,
) -> dict[str, Any]:
    """Match exact normalized gene/drug relationships and preserve citations."""
    gene = gene.strip().upper()
    drug = drug.strip().casefold()
    if not gene or not drug:
        raise ValueError("Gene and drug are required.")

    matches = []
    priority = {"CPIC guideline pair index": 0, "summary annotation": 1, "drug label annotation": 2}
    for item in annotations:
        if not isinstance(item, dict) or gene not in _gene_symbols(item) or drug not in _drug_names(item):
            continue
        raw = item.get("raw") if isinstance(item.get("raw"), dict) else {}
        matches.append({
            "annotation_type": item.get("object_type") or item.get("annotation_type") or "ClinPGx annotation",
            "clinpgx_id": item.get("clinpgx_id") or item.get("accession_id"),
            "name": item.get("name"),
            "source": item.get("source", "ClinPGx"),
            "source_url": item.get("source_url"),
            "source_dataset": item.get("source_dataset"),
            "source_row_number": item.get("source_row_number"),
            "evidence_level": (item.get("level_of_evidence") or {}).get("term") if isinstance(item.get("level_of_evidence"), dict) else None,
            "association_raw": item.get("association_raw"),
            "literature": item.get("literature") or raw.get("literature") or [],
            "related_guidelines": item.get("related_guidelines", []),
            "related_labels": item.get("related_labels", []),
            "summary_alleles": item.get("summary_alleles", []),
            "summary_evidence_records": item.get("summary_evidence_records", []),
            "summary_history_records": item.get("summary_history_records", []),
            "raw": raw,
        })
    matches.sort(key=lambda item: priority.get(item["annotation_type"], 3))
    source_assertions = [
        item for item in matches
        if item["annotation_type"] != "ClinPGx entity relationship"
    ]
    if source_assertions or any(item["association_raw"] == "associated" for item in matches):
        status = "supported"
    elif matches:
        status = "indeterminate"
    else:
        status = "unsupported"

    phenotype_known = bool(phenotype and phenotype.strip())
    return {
        "status": status,
        "gene": gene,
        "drug": drug,
        "genotype": genotype.strip() if genotype and genotype.strip() else None,
        "phenotype": phenotype.strip() if phenotype_known else None,
        "evidence": matches,
        "uncertainties": [
            "Genotype and phenotype are not translated into an activity score or dose.",
            "A clinician must review the cited primary ClinPGx source before acting.",
        ] + ([] if phenotype_known else ["No phenotype was supplied."]),
        "disclaimer": "Educational decision-support demonstration; not a diagnosis or prescribing recommendation.",
    }


def load_local_evidence(project_root: str | Path) -> list[dict[str, Any]]:
    """Build query records from manifest-declared, canonical ClinPGx TSVs."""
    return _load_local_evidence_cached(str(Path(project_root).resolve()))


@lru_cache(maxsize=1)
def _load_local_evidence_cached(root_value: str) -> list[dict[str, Any]]:
    from src.data.manifest import load_manifest
    from src.data.pipeline import iter_dataset_records

    root = Path(root_value)
    manifest = load_manifest(root / "data" / "manifests" / "dataset_manifest.json")
    wanted = {
        "var_drug_ann_tsv": "variant drug annotation",
        "var_pheno_ann_tsv": "variant phenotype annotation",
        "var_fa_ann_tsv": "variant functional annotation",
        "summary_annotations_tsv": "summary annotation",
        "cpic_genes_drugs_tsv": "CPIC guideline pair index",
        "druglabels_tsv": "drug label annotation",
        "pharmgkb_gene_drug_pairs_2026_10_12_tsv": "ClinPGx gene-drug pair evaluation",
    }
    children: dict[str, dict[str, list[dict[str, Any]]]] = {
        name: {} for name in ("summary_ann_alleles_tsv", "summary_ann_evidence_tsv", "summary_ann_history_tsv")
    }
    entries = {entry["dataset_id"]: entry for entry in manifest["datasets"]}
    for dataset_id in children:
        entry = entries.get(dataset_id)
        if not entry or not entry.get("canonical_ingestion"):
            continue
        for row in iter_dataset_records(entry, root):
            fields = row["fields"]
            parent = fields.get("Summary Annotation ID", "")
            if parent:
                children[dataset_id].setdefault(parent, []).append({
                    "source_row_number": row["source_row_number"], "raw": fields,
                })
    records: list[dict[str, Any]] = []
    for entry in manifest["datasets"]:
        dataset_id = entry["dataset_id"]
        if dataset_id not in wanted or not entry.get("canonical_ingestion"):
            continue
        for row in iter_dataset_records(entry, root):
            fields = row["fields"]
            gene = fields.get("Gene") or fields.get("Gene Symbol") or fields.get("Genes") or ""
            drug = fields.get("Drug(s)") or fields.get("Drug") or fields.get("Chemicals") or ""
            if dataset_id == "pharmgkb_gene_drug_pairs_2026_10_12_tsv":
                pair = fields.get("Pair", "").split(" | ")
                if len(pair) == 2:
                    gene, drug = pair
            if not gene.strip() or not drug.strip():
                continue
            annotation_id = (
                fields.get("Variant Annotation ID")
                or fields.get("Summary Annotation ID")
                or fields.get("PharmGKB ID")
            )
            pmids = fields.get("PMID") or fields.get("CPIC Publications (PMID)") or ""
            record = {
                "object_type": wanted[entry["dataset_id"]],
                "clinpgx_id": annotation_id,
                "gene": {"symbol": gene.strip()},
                "chemical": {"name": drug.strip()},
                "level_of_evidence": {"term": fields.get("Level of Evidence") or fields.get("CPIC Level") or fields.get("ClinPGx Level of Evidence") or fields.get("Testing Level")},
                "name": fields.get("Guideline") or fields.get("Name") or fields.get("Sentence") or fields.get("Drug") or "",
                "literature": [{"id": token.strip(), "resource": "PubMed"} for token in pmids.split(",") if token.strip()],
                "source_url": fields.get("URL") or fields.get("Guideline") or (f"https://www.clinpgx.org/variantAnnotation/{annotation_id}" if annotation_id and "variant annotation" in wanted[dataset_id] else None),
                "association_raw": fields.get("Association"),
                "source": "ClinPGx",
                "source_dataset": dataset_id,
                "source_row_number": row["source_row_number"],
                "raw": fields,
            }
            if dataset_id == "summary_annotations_tsv" and annotation_id:
                record["summary_alleles"] = children["summary_ann_alleles_tsv"].get(annotation_id, [])
                record["summary_evidence_records"] = children["summary_ann_evidence_tsv"].get(annotation_id, [])
                record["summary_history_records"] = children["summary_ann_history_tsv"].get(annotation_id, [])
            records.append(record)
    return records


@lru_cache(maxsize=128)
def load_pair_relationships(gene: str, drug: str, project_root: str | Path) -> tuple[dict[str, Any], ...]:
    """Stream only the requested explicit gene/chemical edge from relationships.tsv."""
    from src.data.manifest import load_manifest
    from src.data.pipeline import iter_dataset_records

    root = Path(project_root).resolve()
    manifest = load_manifest(root / "data" / "manifests" / "dataset_manifest.json")
    entry = next(item for item in manifest["datasets"] if item["dataset_id"] == "relationships_tsv")
    gene_key, drug_key = gene.strip().casefold(), drug.strip().casefold()
    matches = []
    for row in iter_dataset_records(entry, root):
        fields = row["fields"]
        left_type, right_type = fields.get("Entity1_type", "").casefold(), fields.get("Entity2_type", "").casefold()
        if left_type == "gene" and right_type in {"chemical", "drug"}:
            source_gene, source_drug = fields.get("Entity1_name", ""), fields.get("Entity2_name", "")
        elif right_type == "gene" and left_type in {"chemical", "drug"}:
            source_gene, source_drug = fields.get("Entity2_name", ""), fields.get("Entity1_name", "")
        else:
            continue
        if source_gene.casefold() != gene_key or source_drug.casefold() != drug_key:
            continue
        matches.append({
            "object_type": "ClinPGx entity relationship",
            "gene": {"symbol": source_gene},
            "chemical": {"name": source_drug},
            "association_raw": fields.get("Association"),
            "source": "ClinPGx",
            "source_dataset": entry["dataset_id"],
            "source_row_number": row["source_row_number"],
            "raw": fields,
        })
    return tuple(matches)
