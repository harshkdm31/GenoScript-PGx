"""Source-aware, lossless adapters from ClinPGx TSV rows to query records."""
from __future__ import annotations

from typing import Any, Mapping


def preprocess_record(
    dataset_id: str,
    fields: Mapping[str, Any],
    *,
    source_file: str,
    source_row_number: int | None,
) -> dict[str, Any]:
    """Add explicit semantic fields while retaining every original value.

    Identifiers and source tokens stay strings. This adapter does not parse
    free-text recommendations or infer missing relationships.
    """
    raw = dict(fields)
    base: dict[str, Any] = {
        "dataset_id": dataset_id,
        "source": "ClinPGx",
        "source_file": source_file,
        "source_row_number": source_row_number,
        "raw": raw,
    }
    if dataset_id == "genes_tsv":
        return base | {"entity_type": "gene", "clinpgx_id": raw.get("PharmGKB Accession Id"), "symbol": raw.get("Symbol"), "name": raw.get("Name")}
    if dataset_id in {"chemicals_tsv", "drugs_tsv"}:
        return base | {"entity_type": "chemical" if dataset_id == "chemicals_tsv" else "drug", "clinpgx_id": raw.get("PharmGKB Accession Id"), "name": raw.get("Name"), "generic_names_raw": raw.get("Generic Names"), "trade_names_raw": raw.get("Trade Names")}
    if dataset_id == "variants_tsv":
        return base | {"entity_type": "variant", "clinpgx_id": raw.get("Variant ID"), "symbol": raw.get("Variant Name"), "gene_ids_raw": raw.get("Gene IDs"), "gene_symbols_raw": raw.get("Gene Symbols")}
    if dataset_id == "phenotypes_tsv":
        return base | {"entity_type": "phenotype", "clinpgx_id": raw.get("PharmGKB Accession Id"), "name": raw.get("Name")}
    if dataset_id == "summary_annotations_tsv":
        return base | {"entity_type": "summary_annotation", "clinpgx_id": raw.get("Summary Annotation ID"), "gene_symbol": raw.get("Gene"), "drug_names_raw": raw.get("Drug(s)"), "phenotypes_raw": raw.get("Phenotype(s)"), "evidence_level_raw": raw.get("Level of Evidence"), "source_url": raw.get("URL")}
    if dataset_id in {"var_drug_ann_tsv", "var_pheno_ann_tsv", "var_fa_ann_tsv"}:
        return base | {"entity_type": dataset_id.removesuffix("_tsv"), "clinpgx_id": raw.get("Variant Annotation ID"), "gene_symbol": raw.get("Gene"), "variant_raw": raw.get("Variant/Haplotypes"), "drug_names_raw": raw.get("Drug(s)"), "phenotype_raw": raw.get("Phenotype"), "sentence_raw": raw.get("Sentence"), "pmids_raw": raw.get("PMID")}
    if dataset_id == "relationships_tsv":
        return base | {"entity_type": "entity_relationship", "object_1": {"id": raw.get("Entity1_id"), "name": raw.get("Entity1_name"), "type": raw.get("Entity1_type")}, "object_2": {"id": raw.get("Entity2_id"), "name": raw.get("Entity2_name"), "type": raw.get("Entity2_type")}, "relationship_type": raw.get("Evidence"), "association_raw": raw.get("Association")}
    if dataset_id.startswith("summary_ann_"):
        return base | {"entity_type": "summary_annotation_child", "parent_summary_id": raw.get("Summary Annotation ID")}
    if dataset_id == "study_parameters_tsv":
        return base | {"entity_type": "study_parameter", "annotation_id": raw.get("Variant Annotation ID")}
    if dataset_id == "druglabels_tsv":
        return base | {"entity_type": "drug_label", "clinpgx_id": raw.get("PharmGKB ID"), "drug_names_raw": raw.get("Chemicals"), "gene_symbols_raw": raw.get("Genes"), "source_organization": raw.get("Source"), "testing_level_raw": raw.get("Testing Level")}
    if dataset_id == "druglabels_bygene_tsv":
        return base | {"entity_type": "gene_label_bridge", "gene_id": raw.get("Gene ID"), "gene_symbol": raw.get("Gene Symbol"), "label_ids_raw": raw.get("Label IDs")}
    if dataset_id == "cpic_genes_drugs_tsv":
        return base | {"entity_type": "guideline_pair", "gene_symbol": raw.get("Gene"), "drug_name": raw.get("Drug"), "guideline_url": raw.get("Guideline"), "evidence_level_raw": raw.get("ClinPGx Level of Evidence"), "cpic_level_raw": raw.get("CPIC Level")}
    return base | {"entity_type": "source_record"}
