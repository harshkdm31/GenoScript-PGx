from pathlib import Path

import pytest

from src.pgx.knowledge import query_evidence


@pytest.fixture
def annotations():
    return [{
        "object_type": "SummaryAnnotation",
        "clinpgx_id": "TEST-ANNOTATION-1",
        "location": {"genes": [{"symbol": "CYP2C9"}]},
        "related_chemicals": [{"name": "warfarin", "clinpgx_id": "PA451906"}],
        "related_guidelines": [{"name": "CPIC warfarin"}],
        "raw": {"id": "TEST-ANNOTATION-1", "literature": [{"id": "TEST-REFERENCE"}]},
    }]


def test_query_matches_explicit_gene_drug_and_preserves_source(annotations):
    result = query_evidence("cyp2c9", "Warfarin", annotations, genotype="*1/*2")
    assert result["status"] == "supported"
    assert result["genotype"] == "*1/*2"
    assert result["evidence"][0]["clinpgx_id"] == "TEST-ANNOTATION-1"
    assert result["evidence"][0]["raw"]["literature"][0]["id"] == "TEST-REFERENCE"


def test_query_reports_nonmatching_pair_without_claiming_global_absence(annotations):
    result = query_evidence("CYP2C9", "apixaban", annotations)
    assert result["status"] == "unsupported"
    assert result["evidence"] == []


def test_query_rejects_missing_required_inputs(annotations):
    with pytest.raises(ValueError, match="required"):
        query_evidence("", "warfarin", annotations)


def test_ambiguous_relationship_only_is_indeterminate():
    result = query_evidence("CYP2C9", "warfarin", [{
        "object_type": "ClinPGx entity relationship",
        "gene": {"symbol": "CYP2C9"},
        "chemical": {"name": "warfarin"},
        "association_raw": "ambiguous",
        "raw": {"Association": "ambiguous"},
    }])
    assert result["status"] == "indeterminate"


def test_actual_clinpgx_bundle_has_warfarin_evidence_and_retains_source_rows():
    from pathlib import Path

    from src.rag.retriever import retrieve_evidence

    root = Path(__file__).resolve().parents[1]
    result = retrieve_evidence("CYP2C9", "warfarin", project_root=root)
    assert result["status"] == "supported"
    summaries = [row for row in result["evidence"] if row["annotation_type"] == "summary annotation"]
    assert summaries
    assert summaries[0]["clinpgx_id"]
    assert "clinpgx.org/summaryAnnotation/" in summaries[0]["source_url"]
    relationship_rows = [row for row in result["evidence"] if row["source_dataset"] == "relationships_tsv"]
    assert relationship_rows
    assert relationship_rows[0]["association_raw"] in {"ambiguous", "associated", "not associated", ""}
    assert relationship_rows[0]["raw"]["Association"] == relationship_rows[0]["association_raw"]


def test_actual_clinpgx_bundle_returns_no_evidence_for_unmatched_pair():
    from pathlib import Path

    from src.pgx.knowledge import load_local_evidence

    root = Path(__file__).resolve().parents[1]
    result = query_evidence("CYP999", "not-a-clinpgx-drug", load_local_evidence(root))
    assert result["status"] == "unsupported"
    assert result["evidence"] == []


def test_shared_interpretation_keeps_patient_result_indeterminate():
    from src.recommendation.engine import interpret_request

    result = interpret_request(
        "CYP2C9", "warfarin", genotype="*1/*2", records=[{
            "object_type": "summary annotation", "clinpgx_id": "TEST-2",
            "gene": {"symbol": "CYP2C9"}, "chemical": {"name": "warfarin"},
        }], project_root=".",
    )
    assert result["evidence_status"] == "supported"
    assert result["patient_interpretation_status"] == "phenotype_translated"
    assert result["diplotype_translation"]["phenotype"] == "CYP2C9 Intermediate Metabolizer"
    assert "no dose" in result["interpretation"]
    assert result["guidelines"] == []


def test_shared_interpretation_does_not_assess_missing_genotype():
    from src.recommendation.engine import interpret_request

    result = interpret_request("CYP2C9", "warfarin", records=[{
        "object_type": "summary annotation", "clinpgx_id": "TEST-3",
        "gene": {"symbol": "CYP2C9"}, "chemical": {"name": "warfarin"},
    }], project_root=".")
    assert result["patient_interpretation_status"] == "not_assessed"
    assert result["genotype_provided"] is None


def test_patient_input_with_only_phenotype_stays_indeterminate():
    from src.recommendation.engine import interpret_request

    result = interpret_request("CYP2C9", "warfarin", phenotype="Intermediate metabolizer", records=[{
        "object_type": "summary annotation", "clinpgx_id": "TEST-4",
        "gene": {"symbol": "CYP2C9"}, "chemical": {"name": "warfarin"},
    }], project_root=".")
    assert result["patient_interpretation_status"] == "indeterminate"
    assert result["genotype_provided"] is None
    assert result["phenotype_provided"] == "Intermediate metabolizer"


def test_unparseable_genotype_stays_indeterminate():
    from src.recommendation.engine import interpret_request

    result = interpret_request("CYP2C9", "warfarin", genotype="rs1799853 CT", records=[{
        "object_type": "summary annotation", "clinpgx_id": "TEST-5",
        "gene": {"symbol": "CYP2C9"}, "chemical": {"name": "warfarin"},
    }], project_root=".")
    assert result["patient_interpretation_status"] == "indeterminate"
    assert result["genotype_provided"] == "rs1799853 CT"
    assert result["diplotype_translation"]["status"] == "invalid_format"
    assert result["phenotype_provided"] is None


def test_uploaded_bundle_trust_flag_survives_interpretation_and_blocks_gemini():
    from src.gemini.client import explain_evidence
    from src.recommendation.engine import interpret_request

    result = interpret_request(
        "CYP2C9", "warfarin", records=[{
            "object_type": "summary annotation", "clinpgx_id": "UPLOADED-1",
            "gene": {"symbol": "CYP2C9"}, "chemical": {"name": "warfarin"},
        }],
        include_local_relationships=False,
        evidence_trusted=False,
    )
    assert result["evidence_status"] == "supported"
    assert result["evidence_trusted"] is False
    calls = []
    response = explain_evidence(
        result, api_key="test-key",
        request_fn=lambda *args, **kwargs: calls.append(args),
    )
    assert response["available"] is False
    assert "uploaded evidence" in response["reason"]
    assert calls == []


def test_local_drug_lookup_and_guideline_index_keep_clinpgx_references():
    from src.drugs.drug_data import lookup_drug, search_drugs
    from src.pgx.guidelines import get_guideline_records
    from src.pgx.knowledge import load_local_evidence

    root = Path(__file__).resolve().parents[1]
    drug = lookup_drug("warfarin", project_root=root)
    assert drug is not None
    assert drug["clinpgx_id"]
    assert search_drugs("warfarin", project_root=root)[0]["source_row_number"]
    assert lookup_drug("Coumadin", project_root=root)["name"] == "warfarin"
    records = load_local_evidence(root)
    guideline_result = get_guideline_records("CYP2C9", "warfarin", evidence=records, project_root=root)
    assert guideline_result["status"] == "available"
    assert any(record["source_url"] for record in guideline_result["records"])


def test_supplied_phenotype_conflicting_with_source_table_is_flagged():
    from src.recommendation.engine import interpret_request

    result = interpret_request("CYP2C19", "clopidogrel", genotype="*2/*2", phenotype="Normal metabolizer", records=[{
        "object_type": "summary annotation", "clinpgx_id": "TEST-6",
        "gene": {"symbol": "CYP2C19"}, "chemical": {"name": "clopidogrel"},
    }], project_root=".")
    assert result["patient_interpretation_status"] == "phenotype_translated"
    assert result["diplotype_translation"]["phenotype"] == "CYP2C19 Poor Metabolizer"
    assert any("differs from the source-table phenotype" in note for note in result["uncertainties"])


def test_unsupported_gene_genotype_is_not_translated():
    from src.recommendation.engine import interpret_request

    result = interpret_request("CYP3A4", "simvastatin", genotype="*1/*22", records=[], project_root=".")
    assert result["patient_interpretation_status"] == "indeterminate"
    assert result["diplotype_translation"]["status"] == "unsupported_gene"


def test_guideline_reuse_of_matched_evidence_matches_a_full_scan():
    """The engine's reuse path must select exactly the rows a full scan selects."""
    from src.pgx.guidelines import get_guideline_records
    from src.pgx.knowledge import load_local_evidence, query_evidence

    root = Path(__file__).resolve().parents[1]
    if not (root / "data" / "processed").is_dir():
        pytest.skip("local ClinPGx snapshots are not installed")
    records = load_local_evidence(root)
    full_scan = get_guideline_records("CYP2C19", "clopidogrel", evidence=records, project_root=root)
    reused = get_guideline_records(
        "CYP2C19", "clopidogrel", project_root=root,
        matched_evidence=query_evidence("CYP2C19", "clopidogrel", records),
    )
    assert reused["records"] == full_scan["records"]
    assert reused["status"] == full_scan["status"]
