"""Deterministic CPIC/ClinPGx diplotype-to-phenotype lookup.

This module translates a user-supplied diplotype (for example ``*2/*2``) into
the phenotype that the ClinPGx/CPIC "Diplotype_Phenotype_Table" workbook
assigns to that exact diplotype. It is a lookup, not an algorithm:

* Only CYP2C9, CYP2C19 and CYP2D6 are supported, because only those
  workbooks are declared in the dataset manifest. CYP3A4 is a documented gap.
* The source table is read as-is (``Diplotypes`` worksheet). Activity score,
  phenotype and EHR priority strings are returned exactly as written in the
  source, including ``n/a`` and ``Indeterminate``.
* No activity score is calculated, no allele is split into sub-alleles and no
  copy-number notation (``x2``, ``x≥3``) is interpreted. A CYP2D6 diplotype is
  only matched if the full string exists in the table.
* The only input normalisation is: trimming whitespace, removing a leading
  gene symbol, and writing ``>=`` as ``≥`` (the symbol the source uses). If an
  exact match fails, the reversed allele order is tried once, because the
  source lists each unordered pair in one orientation only.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.genoscript.config import PROJECT_ROOT

SUPPORTED_GENES: tuple[str, ...] = ("CYP2C9", "CYP2C19", "CYP2D6")
DIPLOTYPE_SHEET = "Diplotypes"
EXPECTED_HEADER = ("Diplotype", "Activity Score", "Coded Diplotype/Phenotype Summary", "EHR Priority Notation")

# Each side must start with "*" and use only characters that appear in the source
# tables (CYP2D6 uses "+" for tandem/hybrid alleles and "x2"/"x≥3" for copy number).
# The side is matched as an opaque string; it is never parsed into sub-alleles.
_SIDE = r"\*[0-9A-Za-z.*+≥]+"
_DIPLOTYPE_PATTERN = re.compile(rf"^({_SIDE})/({_SIDE})$")


def workbook_path(gene: str, project_root: str | Path = PROJECT_ROOT) -> Path:
    """Path of the manifest-declared raw ClinPGx workbook for ``gene``."""
    return Path(project_root) / "data" / "raw" / "clinpgx" / "pharmacogene_tables" / gene / f"{gene}_Diplotype_Phenotype_Table.xlsx"


def processed_path(gene: str, project_root: str | Path = PROJECT_ROOT) -> Path:
    """Path of the JSONL snapshot written by ``scripts/prepare_data.py``."""
    return Path(project_root) / "data" / "processed" / f"{gene.lower()}_diplotype_phenotype_table_xlsx.jsonl"


def _load_rows(gene: str, project_root: Path) -> tuple[list[list[Any]], str]:
    """Return the raw ``Diplotypes`` matrix and the source file it came from.

    The prepared JSONL snapshot is preferred because it is fast to read; the raw
    workbook is read through the existing workbook adapter if it is missing.
    """
    snapshot = processed_path(gene, project_root)
    if snapshot.is_file():
        with snapshot.open(encoding="utf-8") as handle:
            record = json.loads(handle.readline())
        workbook = record["raw"]
        source_file = record.get("source_file") or str(workbook_path(gene, project_root))
    else:
        from src.data.workbooks import inspect_workbook

        raw = workbook_path(gene, project_root)
        if not raw.is_file():
            raise FileNotFoundError(f"No diplotype table found for {gene} at {raw} or {snapshot}")
        workbook = inspect_workbook(raw, data_only=True)
        source_file = str(raw.relative_to(project_root)).replace("\\", "/")
    for sheet in workbook["sheets"]:
        if sheet["title"] == DIPLOTYPE_SHEET:
            return sheet["rows"], source_file
    raise ValueError(f"{source_file} has no '{DIPLOTYPE_SHEET}' worksheet")


@lru_cache(maxsize=8)
def load_diplotype_table(gene: str, project_root: str = str(PROJECT_ROOT)) -> dict[str, Any]:
    """Load the source table for one gene into an exact-match index.

    Returns ``{"gene", "source_file", "sheet", "header", "index"}`` where
    ``index`` maps each diplotype string to its source row (1-based worksheet
    row number) and the three source columns.
    """
    gene = gene.strip().upper()
    if gene not in SUPPORTED_GENES:
        raise ValueError(f"{gene} has no diplotype table in the manifest")
    rows, source_file = _load_rows(gene, Path(project_root))
    header = tuple("" if cell is None else str(cell).strip() for cell in rows[0][:4])
    if header[0] != f"{gene} {EXPECTED_HEADER[0]}" or header[1:] != EXPECTED_HEADER[1:]:
        raise ValueError(f"Unexpected header in {source_file}: {header}")
    index: dict[str, dict[str, Any]] = {}
    for offset, row in enumerate(rows[1:], start=2):
        if not row or row[0] is None:
            continue
        values = ["" if cell is None else str(cell).strip() for cell in (list(row) + [None] * 4)[:4]]
        # Keep the first occurrence; later exact duplicates would be source duplicates.
        index.setdefault(values[0], {
            "source_row_number": offset,
            "diplotype": values[0],
            "activity_score": values[1],
            "phenotype": values[2],
            "ehr_priority": values[3],
        })
    return {"gene": gene, "source_file": source_file, "sheet": DIPLOTYPE_SHEET, "header": list(header), "index": index}


def normalize_diplotype(gene: str, diplotype: str) -> str:
    """Apply the documented, notation-only normalisation to user input."""
    text = (diplotype or "").strip()
    if text.upper().startswith(gene.upper()):
        text = text[len(gene):]
    text = re.sub(r"\s+", "", text).replace(">=", "≥")
    return text


def translate_diplotype(gene: str, diplotype: str, *, project_root: str | Path = PROJECT_ROOT) -> dict[str, Any]:
    """Translate one diplotype using only the gene's source table.

    ``status`` is one of:

    * ``mapped`` – the source assigns a phenotype to this diplotype.
    * ``indeterminate`` – the source row exists but its phenotype is Indeterminate.
    * ``not_in_table`` – well-formed input that the source table does not list.
    * ``invalid_format`` – input is not a ``*A/*B`` star-allele diplotype.
    * ``unsupported_gene`` – no source table is available for the gene.
    """
    gene_symbol = (gene or "").strip().upper()
    result: dict[str, Any] = {
        "gene": gene_symbol,
        "input": diplotype,
        "normalized_input": None,
        "status": None,
        "matched_diplotype": None,
        "allele_order_swapped": False,
        "activity_score": None,
        "phenotype": None,
        "ehr_priority": None,
        "source": None,
        "message": "",
    }
    if gene_symbol not in SUPPORTED_GENES:
        result["status"] = "unsupported_gene"
        result["message"] = (
            f"No ClinPGx diplotype-to-phenotype table is loaded for {gene_symbol or 'this gene'}. "
            "Supported genes: " + ", ".join(SUPPORTED_GENES) + ". "
            "CYP3A4 is a documented data gap; no translation is inferred."
        )
        return result

    normalized = normalize_diplotype(gene_symbol, diplotype)
    result["normalized_input"] = normalized
    if not _DIPLOTYPE_PATTERN.match(normalized):
        result["status"] = "invalid_format"
        result["message"] = "Enter a star-allele diplotype such as *1/*2. rsID genotypes are not translated."
        return result

    table = load_diplotype_table(gene_symbol, str(project_root))
    row = table["index"].get(normalized)
    if row is None:
        first, second = normalized.split("/")
        row = table["index"].get(f"{second}/{first}")
        result["allele_order_swapped"] = row is not None
    if row is None:
        result["status"] = "not_in_table"
        result["message"] = (
            f"{normalized} is not listed in the {gene_symbol} source table. "
            "No phenotype is inferred; this is not evidence of normal function."
        )
        return result

    result.update({
        "matched_diplotype": row["diplotype"],
        "activity_score": row["activity_score"],
        "phenotype": row["phenotype"],
        "ehr_priority": row["ehr_priority"],
        "source": {
            "source_file": table["source_file"],
            "sheet": table["sheet"],
            "source_row_number": row["source_row_number"],
            "source_name": "ClinPGx / CPIC Diplotype_Phenotype_Table",
        },
    })
    if "indeterminate" in row["phenotype"].lower():
        result["status"] = "indeterminate"
        result["message"] = "The source table lists this diplotype as Indeterminate; no phenotype is assigned."
    else:
        result["status"] = "mapped"
        result["message"] = f"Source table assigns: {row['phenotype']}."
    return result
