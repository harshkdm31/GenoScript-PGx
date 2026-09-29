from __future__ import annotations

from typing import Any


def normalize_variant_annotation(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx variant annotation without
    inferring pharmacogenomic meaning.

    Variant Drug Annotation, Variant Functional Assay Annotation,
    and other variant annotation subtypes are handled through
    this same normalization path. The original ClinPGx object
    class is preserved in `annotation_type`.
    """

    location = obj.get("location") or {}

    variant = location.get("variant") or {}
    genes = location.get("genes") or []

    # ---------------------------------------------------------
    # Gene records
    # ---------------------------------------------------------

    gene_records = [
        {
            "clinpgx_id": gene.get("id"),
            "symbol": gene.get("symbol"),
            "name": gene.get("name"),
        }
        for gene in genes
        if isinstance(gene, dict)
    ]

    # ---------------------------------------------------------
    # Phenotype categories
    # ---------------------------------------------------------

    phenotype_categories = [
        item.get("term")
        for item in (obj.get("phenotypeCategories") or [])
        if isinstance(item, dict)
        and item.get("term") is not None
    ]

    # ---------------------------------------------------------
    # Population
    # ---------------------------------------------------------

    population_term = obj.get("populationTerm") or {}

    # ---------------------------------------------------------
    # Assertion / association information
    # ---------------------------------------------------------

    polarity = obj.get("polarity") or {}
    significance = obj.get("significance") or {}

    # ---------------------------------------------------------
    # Return normalized representation
    # ---------------------------------------------------------

    return {
        "source": "ClinPGx",

        # Preserve the actual ClinPGx object class.
        # Examples:
        # - Variant Drug Annotation
        # - Variant Functional Assay Annotation
        "annotation_type": obj.get("objCls"),

        "object_type": "VariantAnnotation",

        "clinpgx_id": obj.get("id"),
        "accession_id": obj.get("accessionId"),

        # -----------------------------------------------------
        # Gene
        # -----------------------------------------------------

        "gene": {
            "symbol": (
                obj.get("geneSymbol")
                or (
                    gene_records[0]["symbol"]
                    if gene_records
                    else None
                )
            ),
            "records": gene_records,
        },

        # -----------------------------------------------------
        # Variant
        # -----------------------------------------------------

        "variant": {
            "clinpgx_id": variant.get("id"),
            "symbol": variant.get("symbol"),
            "name": variant.get("name"),
            "rsid": location.get("rsid"),
        },

        # -----------------------------------------------------
        # Chemical / drug
        # -----------------------------------------------------
        # Do not infer a drug from the annotation sentence.
        # This will be resolved through explicit ClinPGx
        # chemical/drug data later.

        "chemical": None,

        # -----------------------------------------------------
        # Genotype
        # -----------------------------------------------------

        "genotype": {
            "allele_genotype": obj.get("alleleGenotype"),
            "comparison": obj.get("comparison"),
        },

        # -----------------------------------------------------
        # Phenotype
        # -----------------------------------------------------

        "phenotype_categories": phenotype_categories,

        # -----------------------------------------------------
        # Assertion
        # -----------------------------------------------------

        "assertion": {
            "polarity": polarity.get("term"),
            "significance": significance.get("term"),
            "sentence": obj.get("sentence"),
        },

        # -----------------------------------------------------
        # Population
        # -----------------------------------------------------

        "population": {
            "term": population_term.get("term"),
            "term_id": population_term.get("termId"),
        },

        # -----------------------------------------------------
        # Evidence
        # -----------------------------------------------------

        "evidence": {
            "literature": obj.get("literature"),
            "study_parameters": obj.get("studyParameters") or [],
        },

        # -----------------------------------------------------
        # Scoring
        # -----------------------------------------------------

        "scoring": {
            "score": obj.get("score"),
            "details": obj.get("scoreDetails"),
            "use_for_ca_scoring": obj.get("useForCaScoring"),
        },

        # -----------------------------------------------------
        # Additional ClinPGx fields
        # -----------------------------------------------------

        "metabolizers": {
            "group_1": obj.get("metabolizers1") or [],
            "group_2": obj.get("metabolizers2") or [],
        },

        "sequence_location": obj.get("sequenceLocation"),

        "format_version": obj.get("formatVersion"),

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

        "raw": obj,
    }

def normalize_guideline_annotation(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx guideline annotation without
    inferring clinical recommendations.

    This function preserves only information explicitly
    supplied by the ClinPGx Guideline Annotation object.
    """

    return {
        "source": "ClinPGx",
        "object_type": "GuidelineAnnotation",

        "clinpgx_id": obj.get("id"),
        "name": obj.get("name"),

        "cross_references": obj.get("crossReferences") or [],

        "raw": obj,
    }

def normalize_chemical(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx Chemical object without
    inferring pharmacological meaning.
    """

    return {
        "source": "ClinPGx",
        "object_type": "Chemical",

        "clinpgx_id": obj.get("id"),
        "name": obj.get("name"),

        "inchi": obj.get("inChi"),
        "smiles": obj.get("smiles"),

        "pediatric": obj.get("pediatric"),

        "types": [
            item
            for item in (obj.get("types") or [])
            if item is not None
        ],

        "raw": obj,
    }