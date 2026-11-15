import hashlib
import json
from pathlib import Path

import pytest

from src.data.pipeline import iter_dataset_records, load_dataset


def test_load_dataset_checks_hash_before_parsing(tmp_path):
    data = tmp_path / "genes.tsv"
    data.write_text("id\tsymbol\nPA126\tCYP2C9\n", encoding="utf-8")
    entry = {
        "dataset_id": "genes", "format": "tsv", "raw_path": "genes.tsv",
        "sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
    }
    records = load_dataset(entry, tmp_path)
    assert records == [{"id": "PA126", "symbol": "CYP2C9"}]


def test_load_dataset_fails_on_hash_mismatch(tmp_path):
    (tmp_path / "genes.tsv").write_text("id\nPA126\n", encoding="utf-8")
    entry = {"dataset_id": "genes", "format": "tsv", "raw_path": "genes.tsv", "sha256": "0" * 64}
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_dataset(entry, tmp_path)


def test_streaming_preserves_source_rows_and_raw_values(tmp_path):
    data = tmp_path / "annotations.tsv"
    data.write_text("id\tvalue\n001\tn/a\n002\t--\n", encoding="utf-8")
    entry = {"dataset_id": "annotations", "format": "tsv", "raw_path": "annotations.tsv"}
    rows = list(iter_dataset_records(entry, tmp_path))
    assert rows[0]["source_row_number"] == 1
    assert rows[0]["raw_record"] == {"id": "001", "value": "n/a"}
    assert rows[1]["source_row_number"] == 2


def test_schema_spec_records_cyp3a4_gap_and_cyp3a5_separately():
    root = Path(__file__).resolve().parents[1]
    spec = json.loads((root / "docs/specs/source_to_schema.json").read_text(encoding="utf-8"))
    notes = spec["workbook_rules"]["cyp3a4"].lower()
    assert "no cyp3a4-specific" in notes
    assert "cyp3a5" in notes
    assert "do not infer" in notes
    assert "CYP3A5" in spec["workbook_rules"]["source_genes_seen_in_supplied_workbooks"]
