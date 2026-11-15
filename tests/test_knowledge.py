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


def test_actual_clinpgx_bundle_has_warfarin_evidence_and_retains_source_rows():
    from pathlib import Path

    from src.pgx.knowledge import load_local_evidence

    root = Path(__file__).resolve().parents[1]
    result = query_evidence("CYP2C9", "warfarin", load_local_evidence(root))
    assert result["status"] == "supported"
    summaries = [row for row in result["evidence"] if row["annotation_type"] == "summary annotation"]
    assert summaries
    assert summaries[0]["clinpgx_id"]
    assert "clinpgx.org/summaryAnnotation/" in summaries[0]["source_url"]


def test_actual_clinpgx_bundle_returns_no_evidence_for_unmatched_pair():
    from pathlib import Path

    from src.pgx.knowledge import load_local_evidence

    root = Path(__file__).resolve().parents[1]
    result = query_evidence("CYP999", "not-a-clinpgx-drug", load_local_evidence(root))
    assert result["status"] == "unsupported"
    assert result["evidence"] == []
