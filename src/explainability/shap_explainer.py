"""SHAP for a validated preclinical regressor and deterministic PGx traceability."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.models.registry import ModelUnavailableError, load_registered_model


def compute_tree_shap(
    pipeline: Any,
    features: pd.DataFrame,
    *,
    sample_ids: list[str] | None = None,
    plot_path: str | Path | None = None,
    max_samples: int = 120,
) -> dict[str, Any]:
    """Compute actual TreeSHAP values from the fitted Random Forest pipeline."""
    if features.empty:
        raise ValueError("SHAP requires at least one feature row.")
    if not hasattr(pipeline, "named_steps") or "select" not in pipeline.named_steps or "regressor" not in pipeline.named_steps:
        raise ValueError("A fitted feature-selection and tree-regression pipeline is required for SHAP.")
    try:
        import shap
    except ImportError as exc:
        raise RuntimeError("Install the declared SHAP dependency to compute model explanations.") from exc

    count = min(len(features), max_samples)
    sampled = features.iloc[:count]
    transformed = pipeline[:-1].transform(sampled)
    selector = pipeline.named_steps["select"]
    selected_names = np.asarray(features.columns, dtype=object)[selector.get_support()].tolist()
    tree_model = pipeline.named_steps["regressor"]
    explainer = shap.TreeExplainer(tree_model)
    explanation = explainer(transformed, check_additivity=False)
    values = np.asarray(explanation.values)
    if values.ndim == 3 and values.shape[-1] == 1:
        values = values[..., 0]
    if values.ndim != 2 or values.shape[1] != len(selected_names):
        raise RuntimeError("SHAP returned values with an unexpected shape.")

    means = np.mean(np.abs(values), axis=0)
    order = np.argsort(means)[::-1]
    summary = [
        {"feature": selected_names[index], "mean_abs_shap": float(means[index])}
        for index in order[:20]
    ]
    detail_rows = []
    ids = sample_ids or [str(index) for index in sampled.index]
    for row_index, sample_id in enumerate(ids[:count]):
        contribution_order = np.argsort(np.abs(values[row_index]))[::-1][:5]
        detail_rows.append({
            "sample_id": str(sample_id),
            "contributions": [
                {
                    "feature": selected_names[index],
                    "shap_value": float(values[row_index, index]),
                    "feature_value": float(transformed[row_index, index]),
                }
                for index in contribution_order
            ],
        })

    if plot_path:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        output = Path(plot_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        shap.summary_plot(values, transformed, feature_names=selected_names, max_display=20, show=False)
        plt.tight_layout()
        plt.savefig(output, dpi=140, bbox_inches="tight")
        plt.close()
    return {"summary": summary, "holdout_explanations": detail_rows, "sample_count": count}


def explain_prediction(
    features: dict[str, Any] | pd.DataFrame | None = None,
    *,
    model_name: str = "random_forest",
    project_root: str | Path | None = None,
) -> dict[str, Any]:
    """Explain one supplied in-vitro cell-model feature row with TreeSHAP.

    The generic inputs are cell-line expression features and must never be a
    patient's clinical fields. This does not explain ClinPGx evidence.
    """
    try:
        bundle = load_registered_model(project_root=project_root)
    except ModelUnavailableError as exc:
        return {"available": False, "status": "unavailable", "reason": str(exc), "values": None}
    if model_name != "random_forest":
        return {"available": False, "status": "unavailable", "reason": "TreeSHAP is registered only for the Random Forest cell-line model.", "values": None}
    if features is None:
        return {"available": False, "status": "unavailable", "reason": "Supply a cell-line expression feature row to compute model SHAP values.", "values": None}
    feature_names = bundle.get("feature_names", [])
    if isinstance(features, pd.DataFrame):
        frame = features
    elif isinstance(features, dict):
        if set(features) != set(feature_names):
            return {"available": False, "status": "invalid_input", "reason": "Input must contain exactly the registered expression features.", "values": None}
        frame = pd.DataFrame([{name: features[name] for name in feature_names}], columns=feature_names)
    else:
        return {"available": False, "status": "invalid_input", "reason": "SHAP input must be a cell-line expression feature object.", "values": None}
    if list(frame.columns) != feature_names or frame.shape[0] != 1:
        return {"available": False, "status": "invalid_input", "reason": "SHAP requires one row with the registered expression features in training order.", "values": None}
    try:
        values = frame.astype(float)
        if not np.isfinite(values.to_numpy()).all() or (values.to_numpy() < 0).any():
            raise ValueError("Expression values must be finite and nonnegative.")
        explanation = compute_tree_shap(bundle["models"][model_name], values)
    except (TypeError, ValueError, RuntimeError, KeyError) as exc:
        return {"available": False, "status": "invalid_input", "reason": str(exc), "values": None}
    predicted = float(bundle["models"][model_name].predict(values)[0])
    return {
        "available": True,
        "status": "available",
        "reason": None,
        "prediction": predicted,
        "target": bundle.get("metadata", {}).get("target"),
        "values": explanation["holdout_explanations"][0]["contributions"],
        "method": "TreeSHAP (model feature contributions; not causal and not a clinical interpretation)",
    }


def explain_evidence_contributions(result: dict[str, Any]) -> dict[str, Any]:
    """Describe exact records behind a result; this is not a score or SHAP value."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in result.get("evidence", []):
        if not isinstance(record, dict):
            continue
        grouped[str(record.get("annotation_type") or "ClinPGx annotation")].append({
            "clinpgx_id": record.get("clinpgx_id"),
            "source_dataset": record.get("source_dataset"),
            "source_row_number": record.get("source_row_number"),
            "association_raw": record.get("association_raw"),
            "source_url": record.get("source_url"),
        })
    genotype_provided = bool(result.get("genotype_provided"))
    phenotype_provided = bool(result.get("phenotype_provided"))
    if result.get("patient_interpretation_status") == "not_assessed":
        patient_reason = "Patient interpretation was not assessed because no genotype or phenotype was supplied."
    else:
        patient_reason = "Patient interpretation remains indeterminate because this application does not translate genotype or phenotype into a clinical phenotype or dose."
    missing_fields = []
    if not genotype_provided:
        missing_fields.append("genotype/star allele")
    if not phenotype_provided:
        missing_fields.append("phenotype")
    return {
        "method": "Deterministic evidence contribution (not SHAP)",
        "retrieval_method": result.get("retrieval_method"),
        "evidence_status": result.get("evidence_status"),
        "patient_interpretation_status": result.get("patient_interpretation_status"),
        "annotation_groups": [
            {"annotation_type": name, "record_count": len(rows), "records": rows}
            for name, rows in sorted(grouped.items())
        ],
        "guidelines": [{
            "annotation_type": record.get("annotation_type"),
            "clinpgx_id": record.get("clinpgx_id"),
            "evidence_level": record.get("evidence_level"),
            "source_url": record.get("source_url"),
        } for record in result.get("guidelines", []) if isinstance(record, dict)],
        "genotype_provided": genotype_provided,
        "phenotype_provided": phenotype_provided,
        "missing_patient_fields": missing_fields,
        "patient_reason": patient_reason,
        "explanation": "Every listed item is a directly retrieved source record. Counts describe returned records; they are not evidence scores or patient-specific predictions.",
    }
