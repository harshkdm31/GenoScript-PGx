"""Tests for the source-backed diplotype-to-phenotype lookup.

These tests read the local ClinPGx diplotype tables. They are skipped when the
ignored raw/processed data is not present (for example on a fresh clone).
"""
from __future__ import annotations

import pytest

from src.genoscript.config import PROJECT_ROOT
from src.pgx.diplotypes import (
    SUPPORTED_GENES,
    normalize_diplotype,
    processed_path,
    translate_diplotype,
    workbook_path,
)

DATA_AVAILABLE = all(processed_path(g).is_file() or workbook_path(g).is_file() for g in SUPPORTED_GENES)
needs_data = pytest.mark.skipif(not DATA_AVAILABLE, reason="local ClinPGx diplotype tables not installed")


def test_normalization_is_notation_only():
    assert normalize_diplotype("CYP2D6", " CYP2D6 *1 / *1x>=3 ") == "*1/*1x≥3"
    assert normalize_diplotype("CYP2C19", "*2/*2") == "*2/*2"


def test_unsupported_gene_is_not_inferred():
    result = translate_diplotype("CYP3A4", "*1/*22")
    assert result["status"] == "unsupported_gene"
    assert result["phenotype"] is None
    assert "CYP3A4" in result["message"]


def test_rsid_genotype_is_rejected_as_invalid_format():
    result = translate_diplotype("CYP2C19", "rs4244285 AG")
    assert result["status"] == "invalid_format"
    assert result["phenotype"] is None


@needs_data
@pytest.mark.parametrize(
    "gene, diplotype, phenotype, activity",
    [
        ("CYP2C9", "*1/*3", "CYP2C9 Intermediate Metabolizer", "1.0"),
        ("CYP2C19", "*2/*2", "CYP2C19 Poor Metabolizer", "n/a"),
        ("CYP2D6", "*1/*4", "CYP2D6 Intermediate Metabolizer", "1.0"),
    ],
)
def test_demonstration_cases_match_source_rows(gene, diplotype, phenotype, activity):
    result = translate_diplotype(gene, diplotype, project_root=PROJECT_ROOT)
    assert result["status"] == "mapped"
    assert result["phenotype"] == phenotype
    # Activity score is returned verbatim, including "n/a" for CYP2C19.
    assert result["activity_score"] == activity
    assert result["source"]["sheet"] == "Diplotypes"
    assert result["source"]["source_row_number"] >= 2
    assert gene in result["source"]["source_file"]


@needs_data
def test_reversed_allele_order_matches_once_and_is_flagged():
    result = translate_diplotype("CYP2C19", "*2/*1")
    assert result["status"] == "mapped"
    assert result["matched_diplotype"] == "*1/*2"
    assert result["allele_order_swapped"] is True


@needs_data
def test_source_indeterminate_is_preserved():
    result = translate_diplotype("CYP2C9", "*1/*7")
    assert result["status"] == "indeterminate"
    assert result["phenotype"] == "CYP2C9 Indeterminate"


@needs_data
def test_cyp2d6_copy_number_is_exact_match_not_parsed():
    result = translate_diplotype("CYP2D6", "*1/*1x>=3")
    assert result["status"] == "mapped"
    assert result["matched_diplotype"] == "*1/*1x≥3"
    assert result["phenotype"] == "CYP2D6 Ultrarapid Metabolizer"


@needs_data
def test_well_formed_but_unlisted_diplotype_is_not_in_table():
    result = translate_diplotype("CYP2C19", "*999/*998")
    assert result["status"] == "not_in_table"
    assert result["phenotype"] is None
