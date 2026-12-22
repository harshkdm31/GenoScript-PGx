"""Validated data preparation for the research-only GDSC cell-line task."""
from __future__ import annotations

import csv
import hashlib
import math
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.genoscript.config import PROJECT_ROOT

GDSC_DRUG = "Cisplatin"
GDSC_TARGET = "LN_IC50"
GDSC_EXPRESSION_MEMBER = "rnaseq_fpkm_20191101.csv"
GDSC_DATASET_URLS = {
    "dose_response": "https://cog.sanger.ac.uk/cancerrxgene/GDSC_release8.5/GDSC2_fitted_dose_response_27Oct23.xlsx",
    "expression": "https://cog.sanger.ac.uk/cmp/download/rnaseq_20191101.zip",
}


class DatasetUnavailableError(RuntimeError):
    """Raised when the public GDSC source files cannot form a valid cohort."""


def load_gdsc_cisplatin_dataset(
    *,
    project_root: str | Path | None = None,
    dose_response_path: str | Path | None = None,
    expression_path: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.Series, pd.Series, pd.DataFrame, dict[str, Any]]:
    """Load matched Sanger RNA-seq and GDSC2 Cisplatin LN_IC50 observations.

    Each returned row is one unique Sanger cell model. The workbook's incorrect
    worksheet dimension is reset while streaming; its contents are not changed.
    Only the Sanger RNA-seq columns are used to avoid pooling assay sources.
    """
    root = Path(project_root) if project_root else PROJECT_ROOT
    external = root / "data" / "external"
    dose_path = Path(dose_response_path) if dose_response_path else external / "gdsc2_dose_response.xlsx"
    expr_path = Path(expression_path) if expression_path else external / "gdsc_rnaseq.zip"
    if not dose_path.is_file() or not expr_path.is_file():
        raise DatasetUnavailableError(
            "GDSC data is missing. Place gdsc2_dose_response.xlsx and gdsc_rnaseq.zip in data/external; see README for official sources."
        )

    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise DatasetUnavailableError("Install the repository dependency openpyxl to read GDSC dose-response data.") from exc

    workbook = load_workbook(dose_path, read_only=True, data_only=True)
    try:
        sheet = workbook.active
        # The official sheet declares A1:A1 despite containing the full table.
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True)
        header = next(rows, None)
        if not header:
            raise DatasetUnavailableError("GDSC dose-response workbook contains no header row.")
        columns = {str(name): index for index, name in enumerate(header) if name is not None}
        required = {"DRUG_NAME", "SANGER_MODEL_ID", "CELL_LINE_NAME", GDSC_TARGET}
        if not required.issubset(columns):
            raise DatasetUnavailableError("GDSC dose-response workbook is missing required columns.")
        responses: dict[str, list[dict[str, Any]]] = {}
        source_rows = 0
        for row in rows:
            if len(row) <= max(columns.values()) or row[columns["DRUG_NAME"]] != GDSC_DRUG:
                continue
            source_rows += 1
            model_id = row[columns["SANGER_MODEL_ID"]]
            raw_target = row[columns[GDSC_TARGET]]
            try:
                target = float(raw_target)
            except (TypeError, ValueError):
                continue
            if not model_id or not math.isfinite(target):
                continue
            responses.setdefault(str(model_id), []).append({
                "cell_line": str(row[columns["CELL_LINE_NAME"]] or model_id),
                "target": target,
            })
    finally:
        workbook.close()

    try:
        archive = zipfile.ZipFile(expr_path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise DatasetUnavailableError("GDSC RNA-seq archive is unreadable or incomplete.") from exc
    with archive:
        if GDSC_EXPRESSION_MEMBER not in archive.namelist():
            raise DatasetUnavailableError(f"GDSC expression archive lacks {GDSC_EXPRESSION_MEMBER}.")
        with archive.open(GDSC_EXPRESSION_MEMBER) as handle:
            reader = csv.reader(line.decode("utf-8-sig") for line in handle)
            model_header = next(reader, None)
            model_names = next(reader, None)
            dataset_names = next(reader, None)
            gene_header = next(reader, None)
            if not model_header or not model_names or not dataset_names or not gene_header:
                raise DatasetUnavailableError("GDSC expression matrix is missing metadata rows.")
            selected_columns = [
                (index, str(model_id))
                for index, model_id in enumerate(model_header)
                if index >= 2
                and model_id
                and dataset_names[index] == "Sanger RNASeq"
                and str(model_id) in responses
            ]
            if not selected_columns:
                raise DatasetUnavailableError("No Cisplatin cell models match the Sanger RNA-seq data.")
            indices = [index for index, _ in selected_columns]
            matched_ids = [model_id for _, model_id in selected_columns]
            feature_names: list[str] = []
            feature_rows: list[list[float]] = []
            seen_gene_ids: set[str] = set()
            for row in reader:
                if len(row) <= max(indices) or not row[0] or row[0] in seen_gene_ids:
                    continue
                if row[0] in {"model_id", "model_name", "dataset_name", "gene_id"}:
                    continue
                seen_gene_ids.add(row[0])
                symbol = row[1].strip() if len(row) > 1 and row[1] else "unknown"
                feature_names.append(f"{symbol} [{row[0]}]")
                values = []
                for index in indices:
                    try:
                        value = float(row[index])
                    except (TypeError, ValueError):
                        value = float("nan")
                    values.append(value if math.isfinite(value) else float("nan"))
                feature_rows.append(values)
    if not feature_rows:
        raise DatasetUnavailableError("No gene expression features were read from the GDSC archive.")

    matrix = np.asarray(feature_rows, dtype=np.float32).T
    matrix[ matrix < 0 ] = np.nan
    expression = pd.DataFrame(matrix, index=matched_ids, columns=feature_names)
    sample_records = []
    for model_id in matched_ids:
        measurements = responses[model_id]
        # Replicate fitted curves for the same cell model/drug are collapsed by
        # median; keep one independent row per biological cell model.
        sample_records.append({
            "sanger_model_id": model_id,
            "cell_line": measurements[0]["cell_line"],
            GDSC_TARGET: float(np.median([item["target"] for item in measurements])),
            "source_curve_count": len(measurements),
        })
    samples = pd.DataFrame(sample_records).set_index("sanger_model_id")
    expression = expression.loc[samples.index]
    y = samples[GDSC_TARGET].astype(float).rename(GDSC_TARGET)
    groups = pd.Series(samples.index, index=samples.index, name="cell_line_group")
    metadata = samples.drop(columns=GDSC_TARGET)
    info = {
        "dataset": "GDSC2 fitted dose response + Sanger RNA-seq FPKM",
        "dataset_release": "GDSC release 8.5 dose response; Sanger RNA-seq 2019-11-01",
        "drug": GDSC_DRUG,
        "target": GDSC_TARGET,
        "source_response_rows": source_rows,
        "observations": int(len(expression)),
        "input_features": int(expression.shape[1]),
        "cell_line_groups": int(groups.nunique()),
        "expression_assay": "Sanger RNASeq only",
        "aggregation": "Median LN_IC50 per Sanger model, after finite-value and exact source matching",
        "dose_response_url": GDSC_DATASET_URLS["dose_response"],
        "expression_url": GDSC_DATASET_URLS["expression"],
        "data_usage": "Research and educational use under the Sanger data-use policy; redistribution is excluded.",
        "source_file_sha256": {
            "dose_response": hashlib.sha256(dose_path.read_bytes()).hexdigest(),
            "expression": hashlib.sha256(expr_path.read_bytes()).hexdigest(),
        },
        "access_date": "2026-11-16",
    }
    if len(expression) < 50 or expression.shape[1] < 1:
        raise DatasetUnavailableError("Matched GDSC cohort is too small for the planned research demonstration.")
    return expression, y, groups, metadata, info


def validate_patient_input(payload: dict[str, Any]) -> dict[str, Any]:
    """Preserve supplied PGx values without deriving features or phenotype."""
    allowed = {"gene", "drug", "genotype", "phenotype"}
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"Unsupported patient input fields: {', '.join(unknown)}")
    gene = payload.get("gene")
    drug = payload.get("drug")
    if not isinstance(gene, str) or not gene.strip():
        raise ValueError("gene is required")
    if not isinstance(drug, str) or not drug.strip():
        raise ValueError("drug is required")
    return {
        "gene": gene.strip().upper(), "drug": drug.strip(),
        "genotype": _optional_text(payload.get("genotype")),
        "phenotype": _optional_text(payload.get("phenotype")),
        "derived_features": [],
    }


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("genotype and phenotype must be strings")
    return value.strip() or None
