from pathlib import Path

import pytest

from src.data.tabular import (
    TabularDataError, inspect_delimited_file, iter_delimited_rows, read_delimited_records
)


def test_tsv_preserves_ids_and_source_tokens(tmp_path):
    path = tmp_path / "source.tsv"
    path.write_text(
        "Accession Id\tstatus\tcount\tflag\tblank\n"
        "00123\tn/a\t0\tfalse\t\n"
        "PA126\t--\t\tunknown\tnot associated\n",
        encoding="utf-8",
    )
    records = read_delimited_records(path)
    assert records[0] == {
        "Accession Id": "00123", "status": "n/a", "count": "0", "flag": "false", "blank": ""
    }
    assert records[1]["status"] == "--"
    assert records[1]["flag"] == "unknown"
    assert records[1]["blank"] == "not associated"
    assert inspect_delimited_file(path)["row_count"] == 2


def test_tsv_rejects_wrong_row_width(tmp_path):
    path = tmp_path / "bad.tsv"
    path.write_text("a\tb\n1\t2\t3\n", encoding="utf-8")
    with pytest.raises(TabularDataError, match="expected 2"):
        read_delimited_records(path)


def test_tsv_rejects_duplicate_headers(tmp_path):
    path = tmp_path / "bad.tsv"
    path.write_text("id\tid\n1\t2\n", encoding="utf-8")
    with pytest.raises(TabularDataError, match="duplicate column"):
        read_delimited_records(path)


def test_tsv_supports_utf8_bom(tmp_path):
    path = tmp_path / "bom.tsv"
    path.write_text("\ufeffid\tname\n001\tCYP2C19\n", encoding="utf-8")
    assert read_delimited_records(path)[0]["id"] == "001"


def test_iter_delimited_rows_attaches_source_row_provenance(tmp_path):
    path = tmp_path / "source.tsv"
    path.write_text("id\tstatus\n001\tambiguous\n", encoding="utf-8")
    row = next(iter_delimited_rows(path))
    assert row["source_row_number"] == 1
    assert row["raw_record"]["id"] == "001"
    assert row["fields"]["status"] == "ambiguous"


def test_tsv_accepts_large_clinpgx_text_fields(tmp_path):
    path = tmp_path / "large.tsv"
    value = "x" * 150_000
    path.write_text(f"id\ttext\n1\t{value}\n", encoding="utf-8")
    rows = read_delimited_records(path)
    assert len(rows[0]["text"]) == len(value)
