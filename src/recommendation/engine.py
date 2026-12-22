"""Shared conservative interpretation orchestration for API and Streamlit."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.drugs.drug_data import lookup_drug
from src.genoscript.config import PROJECT_ROOT
from src.gemini.client import explanation_status
from src.pgx.guidelines import get_guideline_records
from src.pgx.knowledge import load_local_evidence
from src.rag.retriever import retrieve_evidence


def interpret_request(
    gene: str, drug: str, *, genotype: str | None = None, phenotype: str | None = None,
    records: list[dict[str, Any]] | None = None, project_root: str | Path = PROJECT_ROOT,
    include_local_relationships: bool = True,
    evidence_trusted: bool = True,
) -> dict[str, Any]:
    """Return evidence availability separately from patient interpretation."""
    corpus = records if records is not None else load_local_evidence(project_root)
    evidence = retrieve_evidence(
        gene, drug, genotype=genotype, phenotype=phenotype, records=corpus,
        project_root=project_root, include_local_relationships=include_local_relationships,
    )
    guidelines = get_guideline_records(
        gene, drug, evidence=corpus,
        project_root=project_root,
    )
    patient_data_provided = bool((genotype and genotype.strip()) or (phenotype and phenotype.strip()))
    patient_status = "indeterminate" if patient_data_provided else "not_assessed"
    if patient_data_provided:
        interpretation = "Patient genetic information was provided but is not translated by this system; review the source evidence with a clinician."
    elif evidence["status"] == "supported":
        interpretation = "Reference gene-drug evidence is available. No patient-specific phenotype or dosing conclusion was assessed."
    elif evidence["status"] == "indeterminate":
        interpretation = "A ClinPGx relationship record exists but its association is ambiguous or non-positive; no supported interpretation is made."
    else:
        interpretation = "No matching record was found in the loaded local evidence; this does not establish global absence of evidence."
    result = {
        "status": "evidence_found" if evidence["status"] == "supported" else "indeterminate" if evidence["status"] == "indeterminate" else "insufficient_evidence",
        "evidence_status": evidence["status"],
        "patient_interpretation_status": patient_status,
        "gene": evidence["gene"],
        "drug": evidence["drug"],
        "genotype_provided": genotype.strip() if genotype and genotype.strip() else None,
        "phenotype_provided": phenotype.strip() if phenotype and phenotype.strip() else None,
        "interpretation": interpretation,
        "drug_record": lookup_drug(drug, project_root=project_root),
        "evidence": evidence["evidence"],
        "guidelines": guidelines["records"],
        "guideline_status": guidelines["status"],
        "retrieval_method": evidence["retrieval_method"],
        "retrieved_record_count": evidence["retrieved_record_count"],
        "uncertainties": evidence["uncertainties"],
        "disclaimer": evidence["disclaimer"],
        "evidence_trusted": evidence_trusted,
    }
    # Analysis requests never make a Gemini call; generation is user-triggered in the UI.
    result["ai_explanation"] = explanation_status()
    return result
