"""Validated API contracts; clinical interpretation remains conservative."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InterpretationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gene: str = Field(min_length=1, max_length=32, description="ClinPGx gene symbol")
    drug: str = Field(min_length=1, max_length=200, description="Drug/chemical display name")
    genotype: str | None = Field(default=None, max_length=200)
    phenotype: str | None = Field(default=None, max_length=120)

    @field_validator("gene")
    @classmethod
    def normalize_gene(cls, value: str) -> str:
        value = value.strip()
        if not value or not all(character.isalnum() or character == "-" for character in value):
            raise ValueError("gene must be a non-empty symbol containing letters, digits, or hyphens")
        return value.upper()

    @field_validator("drug", "genotype", "phenotype")
    @classmethod
    def trim_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("drug")
    @classmethod
    def require_nonempty_drug(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("drug must not be blank")
        return value.strip()


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="allow")


class InterpretationResponse(BaseModel):
    status: Literal["evidence_found", "indeterminate", "insufficient_evidence"]
    evidence_status: Literal["supported", "indeterminate", "unsupported"]
    patient_interpretation_status: Literal["not_assessed", "indeterminate", "phenotype_translated"]
    gene: str
    drug: str
    genotype_provided: str | None
    phenotype_provided: str | None
    interpretation: str
    diplotype_translation: dict[str, Any] | None = None
    drug_record: dict[str, Any] | None
    evidence: list[dict[str, Any]]
    guidelines: list[dict[str, Any]]
    guideline_status: str
    retrieval_method: str
    retrieved_record_count: int
    uncertainties: list[str]
    disclaimer: str
    ai_explanation: dict[str, Any]


class DrugRecord(BaseModel):
    model_config = ConfigDict(extra="allow")


class DrugSearchResponse(BaseModel):
    results: list[dict[str, Any]]
    count: int


class PredictionStatus(BaseModel):
    available: bool = False
    status: Literal["available", "unavailable"] = "unavailable"
    reason: str | None = "No research cell-line model is registered."
    model_version: str | None = None
    dataset: dict[str, Any] | None = None
    target: str | None = None
    observations: int | None = None
    feature_count: int | None = None
    train_observations: int | None = None
    test_observations: int | None = None
    evaluation: dict[str, Any] = Field(default_factory=dict)
    shap_plot: str | None = None
    limitations: list[str] = Field(default_factory=list)
