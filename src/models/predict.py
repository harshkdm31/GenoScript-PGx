"""Prediction boundary that fails clearly while no validated model exists."""
from __future__ import annotations

from typing import Any

from src.models.registry import ModelUnavailableError, load_registered_model


def predict(features: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(features, dict):
        raise ValueError("Prediction input must be an object.")
    try:
        model = load_registered_model()
    except ModelUnavailableError as exc:
        return {"available": False, "status": "unavailable", "reason": str(exc), "prediction": None}
    return {"available": True, "status": "unavailable", "reason": "Prediction adapter is not configured.", "prediction": None, "model": str(model)}
