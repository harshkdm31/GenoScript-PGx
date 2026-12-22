import json
from pathlib import Path

import pytest

from src.data.ingestion import IngestionError, ingest_manifest


def test_ingestion_writes_provenanced_records_and_reports_duplicates(tmp_path):
    source = tmp_path / "source.tsv"
    source.write_text("Summary Annotation ID\tGene\n001\tCYP2C9\n001\tCYP2C9\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"manifest_version": "test", "datasets": [{
        "dataset_id": "summary_annotations_tsv", "format": "tsv", "raw_path": "source.tsv",
        "canonical_ingestion": True,
    }]}), encoding="utf-8")
    output = tmp_path / "processed"
    output.mkdir()
    report = ingest_manifest(tmp_path, manifest_path=manifest, output_dir=output, verify_hashes=False)
    rows = [json.loads(line) for line in (output / "summary_annotations_tsv.jsonl").read_text().splitlines()]
    assert len(rows) == 2
    assert rows[0]["clinpgx_id"] == "001"
    assert rows[0]["source_row_number"] == 1
    assert rows[0]["raw"] == {"Summary Annotation ID": "001", "Gene": "CYP2C9"}
    assert report["datasets"][0]["extra_duplicate_instances"] == 1
    assert report["datasets"][0]["duplicate_examples"] == [
        {"source_row_number": 2, "duplicate_of_source_row": 1}
    ]


def test_ingestion_refuses_existing_outputs_unless_force_is_explicit(tmp_path):
    source = tmp_path / "source.tsv"
    source.write_text("id\n1\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"datasets": [{"dataset_id": "genes_tsv", "format": "tsv",
        "raw_path": "source.tsv", "canonical_ingestion": True}]}), encoding="utf-8")
    output = tmp_path / "processed"
    output.mkdir()
    (output / "genes_tsv.jsonl").write_text("user data", encoding="utf-8")
    with pytest.raises(IngestionError, match="already exist"):
        ingest_manifest(tmp_path, manifest_path=manifest, output_dir=output, verify_hashes=False)


def test_ingestion_refuses_outputs_outside_project(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"datasets": []}), encoding="utf-8")
    with pytest.raises(IngestionError, match="inside the project"):
        ingest_manifest(tmp_path, manifest_path=manifest, output_dir=tmp_path.parent)
