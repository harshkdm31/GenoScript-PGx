"""Model registry boundary. The current project has no validated model."""
from __future__ import annotations

from pathlib import Path
from typing import Any


class ModelUnavailableError(RuntimeError):
    """Raised when a caller requests an unregistered model."""


def get_model_status(project_root: str | Path | None = None) -> dict[str, Any]:
    root = Path(project_root) if project_root else Path(__file__).resolve().parents[2]
    registry = root / "models" / "registry.json"
    if not registry.is_file():
        return {"available": False, "status": "unavailable", "reason": "No validated model registry exists; no suitable patient-level training dataset is established."}
    return {"available": False, "status": "unavailable", "reason": "Registry metadata is not trusted until a validated model artifact and provenance are registered."}


def load_registered_model(*, project_root: str | Path | None = None):
    status = get_model_status(project_root)
    if not status["available"]:
        raise ModelUnavailableError(status["reason"])
    raise ModelUnavailableError("No compatible model loader is configured.")
