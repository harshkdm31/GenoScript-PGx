"""Integrity-checked registry for the locally trained GDSC research model."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.genoscript.config import PROJECT_ROOT

MODEL_VERSION = "gdsc-cisplatin-v1"
REGISTRY_FILENAME = f"{MODEL_VERSION}-registry.json"


class ModelUnavailableError(RuntimeError):
    """Raised when no validated model artifact is registered."""


def _registry_path(root: Path) -> Path:
    return root / "data" / "processed" / REGISTRY_FILENAME


def _read_valid_registry(root: Path) -> tuple[dict[str, Any] | None, str | None]:
    registry_path = _registry_path(root)
    if not registry_path.is_file():
        return None, "No trained GDSC cell-line model is registered. Download the documented dataset and run python -m src.models.train."
    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, "The model registry is unreadable or invalid. Retrain the research model."
    if not isinstance(registry, dict) or registry.get("model_version") != MODEL_VERSION:
        return None, "The registered model version is unsupported. Retrain using the current project code."
    artifact_name = registry.get("artifact")
    if not isinstance(artifact_name, str) or Path(artifact_name).name != artifact_name or not artifact_name.endswith(".joblib"):
        return None, "The registered model artifact path is invalid."
    artifact_path = root / "data" / "processed" / artifact_name
    if not artifact_path.is_file():
        return None, "The registered model artifact is missing. Retrain the model."
    expected_hash = registry.get("artifact_sha256")
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    if not isinstance(expected_hash, str) or digest != expected_hash:
        return None, "The model artifact failed its integrity check. Retrain the model."
    return registry, None


def get_model_status(project_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root) if project_root else PROJECT_ROOT
    registry, reason = _read_valid_registry(root)
    if registry is None:
        return {"available": False, "status": "unavailable", "reason": reason}
    return {
        "available": True,
        "status": "available",
        "reason": None,
        "model_version": registry["model_version"],
        "dataset": registry.get("dataset", {}),
        "target": registry.get("target"),
        "observations": registry.get("observations"),
        "feature_count": registry.get("feature_count"),
        "train_observations": registry.get("train_observations"),
        "test_observations": registry.get("test_observations"),
        "evaluation": registry.get("evaluation", {}),
        "shap_plot": registry.get("shap_plot"),
        "limitations": registry.get("limitations", []),
    }


def load_registered_model(*, project_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root) if project_root else PROJECT_ROOT
    registry, reason = _read_valid_registry(root)
    if registry is None:
        raise ModelUnavailableError(reason or "No valid model is registered.")
    try:
        import joblib
    except ImportError as exc:
        raise ModelUnavailableError("Install the declared joblib dependency to load the model.") from exc
    artifact = root / "data" / "processed" / registry["artifact"]
    try:
        bundle = joblib.load(artifact)
    except Exception as exc:
        raise ModelUnavailableError(f"The registered model could not be loaded ({type(exc).__name__}). Retrain it.") from exc
    if (
        not isinstance(bundle, dict)
        or bundle.get("metadata", {}).get("model_version") != MODEL_VERSION
        or not isinstance(bundle.get("models"), dict)
        or not {"ridge", "random_forest"}.issubset(bundle["models"])
        or not isinstance(bundle.get("feature_names"), list)
        or not bundle["feature_names"]
    ):
        raise ModelUnavailableError("The model artifact structure is invalid. Retrain the model.")
    return bundle
