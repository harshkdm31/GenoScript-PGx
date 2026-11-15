"""Transparent local evidence retrieval; no vector store or generated claims."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from src.genoscript.config import PROJECT_ROOT
from src.pgx.knowledge import load_local_evidence, load_pair_relationships, query_evidence


def retrieve_evidence(
    gene: str, drug: str, *, genotype: str | None = None, phenotype: str | None = None,
    records: list[dict[str, Any]] | None = None, project_root: str | Path = PROJECT_ROOT,
    include_local_relationships: bool = True,
) -> dict[str, Any]:
    """Retrieve exact gene/drug matches and return their original citations."""
    corpus = records if records is not None else load_local_evidence(project_root)
    relationships = load_pair_relationships(gene, drug, project_root) if include_local_relationships else ()
    result = query_evidence(gene, drug, [*corpus, *relationships], genotype=genotype, phenotype=phenotype)
    return result | {
        "retrieval_method": "exact structured gene and chemical match",
        "retrieved_record_count": len(result["evidence"]),
        "candidate_record_count": len(corpus) + len(relationships),
    }
