"""Structured, source-traceable guideline and drug-label lookups."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.genoscript.config import PROJECT_ROOT
from src.pgx.knowledge import load_local_evidence, query_evidence


def get_guideline_records(
    gene: str, drug: str, *, evidence: list[dict[str, Any]] | None = None,
    project_root: str | Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Return only explicit matching guideline-index/label source rows.

    The snapshot stores CPIC levels and guideline links, not full normalized
    recommendations. This function therefore returns the authored references
    and never parses or rewrites recommendation prose.
    """
    records = evidence if evidence is not None else load_local_evidence(project_root)
    match = query_evidence(gene, drug, records)
    guidelines = [row for row in match["evidence"] if row["annotation_type"] in {
        "CPIC guideline pair index", "drug label annotation"
    }]
    return {
        "status": "available" if guidelines else "unavailable_for_pair",
        "gene": match["gene"],
        "drug": match["drug"],
        "records": guidelines,
        "limitation": "Snapshot references and evidence levels are shown verbatim; full guideline text is not inferred.",
    }
