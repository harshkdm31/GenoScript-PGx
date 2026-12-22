"""Shared conservative interpretation orchestration for API and Streamlit."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.drugs.drug_data import lookup_drug
from src.genoscript.config import PROJECT_ROOT
from src.gemini.client import explanation_status
from src.pgx.diplotypes import translate_diplotype
from src.pgx.guidelines import get_guideline_records
from src.pgx.knowledge import load_local_evidence
from src.rag.retriever import retrieve_evidence


def _translate_genotype(gene: str, genotype: str, project_root: str | Path) -> dict[str, Any]:
    """Run the deterministic source-table lookup; never raise into the request."""
    try:
        return translate_diplotype(gene, genotype, project_root=project_root)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        return {
            "gene": (gene or "").strip().upper(), "input": genotype, "status": "table_unavailable",
            "matched_diplotype": None, "allele_order_swapped": False, "activity_score": None,
            "phenotype": None, "ehr_priority": None, "source": None,
            "message": f"The diplotype source table could not be loaded ({type(exc).__name__}); no phenotype is inferred.",
        }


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
    # The retrieval above already matched this gene and drug over the corpus,
    # so the guideline lookup reuses that result instead of scanning it again.
    guidelines = get_guideline_records(
        gene, drug, evidence=corpus,
        project_root=project_root,
        matched_evidence=evidence,
    )
    patient_data_provided = bool((genotype and genotype.strip()) or (phenotype and phenotype.strip()))
    patient_status = "indeterminate" if patient_data_provided else "not_assessed"
    diplotype_result = _translate_genotype(gene, genotype, project_root) if genotype and genotype.strip() else None
    extra_uncertainties: list[str] = []
    if diplotype_result and diplotype_result["status"] == "mapped":
        patient_status = "phenotype_translated"
        source = diplotype_result["source"]
        interpretation = (
            f"The ClinPGx/CPIC diplotype table assigns {diplotype_result['gene']} {diplotype_result['matched_diplotype']} "
            f"to '{diplotype_result['phenotype']}' (activity score as written in the source: {diplotype_result['activity_score']}; "
            f"{source['source_file']}, row {source['source_row_number']}). This is a source-table phenotype lookup only: "
            "no dose or drug-selection recommendation is made. Review the drug-specific guideline evidence with a clinician."
        )
        if diplotype_result["allele_order_swapped"]:
            extra_uncertainties.append("The diplotype was matched with the alleles in the order the source table lists them.")
        if phenotype and phenotype.strip() and phenotype.strip().lower() not in diplotype_result["phenotype"].lower():
            extra_uncertainties.append(
                f"The supplied phenotype '{phenotype.strip()}' differs from the source-table phenotype for this diplotype; "
                "the source-table value is shown and the discrepancy needs clinical review."
            )
    elif diplotype_result:
        interpretation = (
            f"Patient genetic information was provided but not translated: {diplotype_result['message']} "
            "Review the source evidence with a clinician."
        )
    elif patient_data_provided:
        interpretation = "A phenotype was supplied without a genotype; it is retained as user input and not verified. Review the source evidence with a clinician."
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
        "diplotype_translation": diplotype_result,
        "uncertainties": [*evidence["uncertainties"], *extra_uncertainties],
        "disclaimer": evidence["disclaimer"],
        "evidence_trusted": evidence_trusted,
    }
    # Analysis requests never make a Gemini call; generation is user-triggered in the UI.
    result["ai_explanation"] = explanation_status()
    return result
