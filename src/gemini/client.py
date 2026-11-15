"""Gemini availability boundary; generation remains disabled in the MVP."""
from __future__ import annotations

from typing import Any

from src.genoscript.config import get_api_key


def explain_evidence(result: dict[str, Any], *, api_key: str | None = None) -> dict[str, Any]:
    """Report unavailable until generated claims can be checked against sources."""
    key = api_key or get_api_key("GEMINI_API_KEY")
    if not key:
        return {"available": False, "reason": "GEMINI_API_KEY is not configured.", "text": None}
    return {
        "available": False,
        "reason": "Gemini is disabled until generated clinical claims can be verified against retrieved source records.",
        "text": None,
    }
