"""Validated inference boundary for GDSC cancer cell-line expression rows."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.models.registry import ModelUnavailableError, load_registered_model


def predict(
    features: dict[str, Any],
    *,
    model_name: str = "random_forest",
    project_root: str | Path | None = None,
) -> dict[str, Any]:
    """Predict in-vitro Cisplatin LN_IC50 from a complete cell-line RNA-seq row."""
    if not isinstance(features, dict):
        raise ValueError("Prediction input must be an object of cell-line expression features.")
    try:
        bundle = load_registered_model(project_root=project_root)
    except ModelUnavailableError as exc:
        return {"available": False, "status": "unavailable", "reason": str(exc), "prediction": None}
    if model_name not in bundle["models"]:
        return {"available": False, "status": "invalid_model", "reason": "Select a registered model: " + ", ".join(sorted(bundle["models"])) + ".", "prediction": None}
    feature_names = bundle["feature_names"]
    if set(features) != set(feature_names):
        missing = len(set(feature_names) - set(features))
        extra = len(set(features) - set(feature_names))
        return {
            "available": False,
            "status": "invalid_input",
            "reason": f"Expression input must match the registered feature set (missing={missing}, unexpected={extra}).",
            "prediction": None,
        }
    try:
        row = pd.DataFrame([{name: features[name] for name in feature_names}], columns=feature_names).astype(float)
    except (TypeError, ValueError):
        return {"available": False, "status": "invalid_input", "reason": "Every expression feature must be numeric.", "prediction": None}
    values = row.to_numpy()
    if not np.isfinite(values).all() or (values < 0).any():
        return {"available": False, "status": "invalid_input", "reason": "Expression feature values must be finite and nonnegative.", "prediction": None}
    prediction = float(bundle["models"][model_name].predict(row)[0])
    return {
        "available": True,
        "status": "available",
        "reason": None,
        "prediction": prediction,
        "target": bundle.get("metadata", {}).get("target", "LN_IC50"),
        "model": model_name,
        "interpretation": "Research-only estimate of an in-vitro cancer cell-line assay. Not a patient outcome, clinical recommendation, or dose prediction.",
    }
