"""Loss-aware TSV/CSV adapters for downloaded ClinPGx exports."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterator


class TabularDataError(ValueError):
    """Raised when a delimited text file cannot be parsed safely."""


def iter_delimited_records(
    path: str | Path, *, delimiter: str = "\t", strict_width: bool = True
) -> Iterator[dict[str, str]]:
    """Yield source rows as string dictionaries, preserving identifiers and tokens.

    Empty cells remain empty strings. Values such as ``n/a``, ``--``, ``false``,
    ``0`` and ``not associated`` are never coerced or normalized here.
    """
    file_path = Path(path)
    try:
        stream = file_path.open("r", encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise TabularDataError(f"Unable to open {file_path}: {exc}") from exc

    with stream:
        # ClinPGx export cells can contain long comma-delimited link lists and
        # annotation text beyond Python's conservative 128 KiB default.
        if csv.field_size_limit() < 10_000_000:
            csv.field_size_limit(10_000_000)
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        try:
            headers = next(reader)
        except StopIteration:
            raise TabularDataError(f"Delimited file is empty: {file_path}")
        except csv.Error as exc:
            raise TabularDataError(f"Invalid header in {file_path}: {exc}") from exc

        if not headers or any(header == "" for header in headers):
            raise TabularDataError(f"Header contains an empty column name: {file_path}")
        if len(set(headers)) != len(headers):
            raise TabularDataError(f"Header contains duplicate column names: {file_path}")

        try:
            for row_number, row in enumerate(reader, start=2):
                if strict_width and len(row) != len(headers):
                    raise TabularDataError(
                        f"Row {row_number} in {file_path} has {len(row)} cells; "
                        f"expected {len(headers)}."
                    )
                # With strict_width=False, retain available cells and fill absent
                # trailing cells with empty strings; excess cells remain an error.
                if len(row) > len(headers):
                    raise TabularDataError(
                        f"Row {row_number} in {file_path} has more cells than the header."
                    )
                if len(row) < len(headers):
                    row = row + [""] * (len(headers) - len(row))
                yield dict(zip(headers, row))
        except csv.Error as exc:
            raise TabularDataError(f"Malformed delimited data in {file_path}: {exc}") from exc


def read_delimited_records(
    path: str | Path, *, delimiter: str = "\t", strict_width: bool = True
) -> list[dict[str, str]]:
    """Materialize a delimited file; use the iterator for large exports."""
    return list(iter_delimited_records(path, delimiter=delimiter, strict_width=strict_width))


def inspect_delimited_file(path: str | Path, *, delimiter: str = "\t") -> dict[str, Any]:
    """Return header and row-count diagnostics without coercing field values."""
    records = read_delimited_records(path, delimiter=delimiter)
    return {
        "path": str(Path(path)),
        "row_count": len(records),
        "columns": list(records[0].keys()) if records else [],
        "column_count": len(records[0]) if records else 0,
    }


def iter_delimited_rows(
    path: str | Path, *, delimiter: str = "\t", strict_width: bool = True
) -> Iterator[dict[str, Any]]:
    """Yield each source record with its 1-based data-row number and raw fields.

    Row numbers exclude the header (the first data row is 1). ``raw_record`` is
    the exact parsed field sequence, not a reconstructed string; this preserves
    empty cells and source tokens while making provenance explicit.
    """
    for row_number, fields in enumerate(
        iter_delimited_records(path, delimiter=delimiter, strict_width=strict_width),
        start=1,
    ):
        yield {
            "source_row_number": row_number,
            "raw_record": dict(fields),
            "fields": dict(fields),
        }
