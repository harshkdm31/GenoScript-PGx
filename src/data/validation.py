"""Reusable, source-agnostic validation checks for normalized tabular records."""
from __future__ import annotations

from collections import Counter
from typing import Any, Iterable, Mapping, Sequence

Record = Mapping[str, Any]


def duplicate_values(records: Iterable[Record], field: str) -> dict[str, int]:
    """Count duplicate non-empty values while retaining their source string form."""
    counts = Counter(str(row[field]) for row in records if row.get(field) not in (None, ""))
    return {value: count for value, count in counts.items() if count > 1}


def validate_unique_ids(records: Sequence[Record], field: str) -> dict[str, Any]:
    """Report missing identifiers and duplicate identifiers; never drop rows."""
    missing_rows = [index for index, row in enumerate(records, start=1) if row.get(field) in (None, "")]
    duplicates = duplicate_values(records, field)
    return {
        "valid": not missing_rows and not duplicates,
        "field": field,
        "record_count": len(records),
        "missing_id_row_numbers": missing_rows,
        "duplicate_values": duplicates,
    }


def validate_foreign_keys(
    child_records: Sequence[Record],
    child_field: str,
    parent_records: Sequence[Record],
    parent_field: str,
    *,
    allow_blank: bool = False,
) -> dict[str, Any]:
    """Report unresolved child references using exact string comparisons."""
    parent_values = {
        str(row[parent_field]) for row in parent_records
        if row.get(parent_field) not in (None, "")
    }
    blank_rows: list[int] = []
    orphan_rows: list[dict[str, Any]] = []
    for row_number, row in enumerate(child_records, start=1):
        value = row.get(child_field)
        if value in (None, ""):
            blank_rows.append(row_number)
        elif str(value) not in parent_values:
            orphan_rows.append({"row_number": row_number, "value": str(value)})
    return {
        "valid": not orphan_rows and (allow_blank or not blank_rows),
        "child_field": child_field,
        "parent_field": parent_field,
        "child_record_count": len(child_records),
        "blank_reference_row_numbers": blank_rows,
        "orphan_references": orphan_rows,
    }


def exact_duplicate_row_count(records: Sequence[Record]) -> dict[str, Any]:
    """Count exact duplicate record instances without removing them."""
    seen: set[tuple[tuple[str, str], ...]] = set()
    duplicate_count = 0
    for row in records:
        fingerprint = tuple(sorted((str(key), repr(value)) for key, value in row.items()))
        if fingerprint in seen:
            duplicate_count += 1
        else:
            seen.add(fingerprint)
    return {
        "record_count": len(records),
        "unique_exact_rows": len(seen),
        "extra_duplicate_instances": duplicate_count,
    }
