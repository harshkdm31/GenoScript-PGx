"""SHAP is unavailable until the repository has a valid predictive model."""
from __future__ import annotations

from typing import Any

from src.models.registry import ModelUnavailableError, load_registered_model


def explain_prediction(*args: Any, **kwargs: Any) -> dict[str, Any]:
    try:
        load_registered_model()
    except ModelUnavailableError as exc:
        return {"available": False, "status": "unavailable", "reason": str(exc), "values": None}
    return {"available": False, "status": "unavailable", "reason": "No compatible SHAP explainer is registered.", "values": None}
