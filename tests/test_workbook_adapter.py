from pathlib import Path

openpyxl = __import__("pytest").importorskip("openpyxl")
Workbook = openpyxl.Workbook

from src.data.workbooks import inspect_workbook


def test_workbook_adapter_preserves_sheet_names_and_raw_matrix(tmp_path):
    path = tmp_path / "gene.xlsx"
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Allele definitions"
    ws.append(["Allele", "*1", "*2"])
    ws.append(["Function", "Normal", "Decreased"])
    notes = workbook.create_sheet("Notes")
    notes.append(["Method", "Source-faithful"])
    workbook.save(path)

    result = inspect_workbook(path)
    assert result["sheet_count"] == 2
    assert result["sheets"][0]["title"] == "Allele definitions"
    assert result["sheets"][0]["rows"][1] == ["Function", "Normal", "Decreased"]
    assert result["sheets"][1]["title"] == "Notes"
