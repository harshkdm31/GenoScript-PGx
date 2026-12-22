"""Conservative Excel workbook adapter for ClinPGx pharmacogene tables.

This adapter preserves worksheet matrices. It deliberately does not flatten
transposed allele matrices or infer biological meaning from worksheet layout.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any


class WorkbookDataError(ValueError):
    """Raised when an Excel workbook cannot be inspected safely."""


def inspect_workbook(path: str | Path, *, data_only: bool = False) -> dict[str, Any]:
    """Return sheet names, dimensions, and raw cell matrices for every worksheet.

    ``openpyxl`` is imported lazily so TSV-only installations do not require it.
    Empty cells are represented as ``None``; original cell values are otherwise
    retained. Formula cells are preserved unless ``data_only=True`` is requested.
    """
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise WorkbookDataError(
            "Workbook ingestion requires openpyxl. Install it with `pip install openpyxl`."
        ) from exc

    file_path = Path(path)
    try:
        workbook = load_workbook(file_path, read_only=True, data_only=data_only)
    except Exception as exc:
        raise WorkbookDataError(f"Unable to read workbook {file_path}: {exc}") from exc

    sheets: list[dict[str, Any]] = []
    try:
        for worksheet in workbook.worksheets:
            rows = [list(row) for row in worksheet.iter_rows(values_only=True)]
            while rows and all(value is None for value in rows[-1]):
                rows.pop()
            width = max((len(row) for row in rows), default=0)
            sheets.append({
                "title": worksheet.title,
                "max_row_reported": worksheet.max_row,
                "max_column_reported": worksheet.max_column,
                "row_count_nontrailing": len(rows),
                "column_count_nontrailing": width,
                "rows": rows,
            })
    finally:
        workbook.close()

    return {"path": str(file_path), "sheet_count": len(sheets), "sheets": sheets}
