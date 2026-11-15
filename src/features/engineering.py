"""Small, explicit validation helpers; no supervised features are defined."""
from __future__ import annotations

from typing import Any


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
