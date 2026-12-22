from src.data.validation import (
    exact_duplicate_row_count,
    validate_foreign_keys,
    validate_unique_ids,
)


def test_unique_id_validation_preserves_string_ids():
    rows = [{"id": "001"}, {"id": "002"}]
    report = validate_unique_ids(rows, "id")
    assert report["valid"] is True
    assert report["record_count"] == 2


def test_unique_id_validation_reports_duplicates_and_missing():
    rows = [{"id": "PA126"}, {"id": "PA126"}, {"id": ""}]
    report = validate_unique_ids(rows, "id")
    assert report["valid"] is False
    assert report["duplicate_values"] == {"PA126": 2}
    assert report["missing_id_row_numbers"] == [3]


def test_foreign_key_validation_reports_orphans_and_blank_separately():
    children = [{"parent_id": "A"}, {"parent_id": "missing"}, {"parent_id": ""}]
    parents = [{"id": "A"}]
    report = validate_foreign_keys(children, "parent_id", parents, "id", allow_blank=True)
    assert report["valid"] is False
    assert report["orphan_references"] == [{"row_number": 2, "value": "missing"}]
    assert report["blank_reference_row_numbers"] == [3]


def test_exact_duplicate_rows_are_counted_not_removed():
    rows = [{"id": "1", "status": "ambiguous"}, {"id": "1", "status": "ambiguous"}]
    report = exact_duplicate_row_count(rows)
    assert report["record_count"] == 2
    assert report["extra_duplicate_instances"] == 1
