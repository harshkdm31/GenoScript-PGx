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

def normalize_guideline_annotation(obj: dict) -> dict:
    """
    Normalize a ClinPGx Guideline Annotation object.

    The normalizer preserves ClinPGx source structure and does not attempt
    to interpret recommendation text or extract relationships from free text.
    """

    def normalize_related_objects(items):
        normalized = []

        for item in items or []:
            normalized.append(
                {
                    "object_class": item.get("objCls"),
                    "clinpgx_id": item.get("id"),
                    "symbol": item.get("symbol"),
                    "name": item.get("name"),
                    "version": item.get("version"),
                }
            )

        return normalized

    def normalize_markdown(markdown):
        if not markdown:
            return None

        return {
            "clinpgx_id": markdown.get("id"),
            "html": markdown.get("html"),
            "version": markdown.get("version"),
        }

    def normalize_literature(items):
        normalized = []

        for item in items or []:
            normalized_cross_references = []

            for ref in item.get("crossReferences") or []:
                normalized_cross_references.append(
                    {
                        "clinpgx_id": ref.get("id"),
                        "resource": ref.get("resource"),
                        "resource_id": ref.get("resourceId"),
                        "url": ref.get("_url"),
                    }
                )

            normalized_terms = []

            for term in item.get("terms") or []:
                normalized_terms.append(
                    {
                        "clinpgx_id": term.get("id"),
                        "resource": term.get("resource"),
                        "term": term.get("term"),
                        "term_id": term.get("termId"),
                    }
                )

            normalized.append(
                {
                    "clinpgx_id": item.get("id"),
                    "title": item.get("title"),
                    "same_as": item.get("_sameAs"),
                    "publication_date": item.get("pubDate"),
                    "cross_references": normalized_cross_references,
                    "terms": normalized_terms,
                    "object_class": item.get("objCls"),
                    "type": item.get("type"),
                }
            )

        return normalized

    def normalize_history(items):
        normalized = []

        for item in items or []:
            normalized.append(
                {
                    "clinpgx_id": item.get("id"),
                    "date": item.get("date"),
                    "description": item.get("description"),
                    "type": item.get("type"),
                    "version": item.get("version"),
                }
            )

        return normalized

    return {
        "source": "ClinPGx",
        "object_type": "GuidelineAnnotation",

        # Identity
        "clinpgx_id": obj.get("id"),
        "name": obj.get("name"),
        "source_organization": obj.get("source"),
        "version": obj.get("version"),

        # Capability / availability flags
        "flags": {
            "alternate_drug_available": obj.get("alternateDrugAvailable"),
            "cancer_genome": obj.get("cancerGenome"),
            "dosing_information": obj.get("dosingInformation"),
            "has_testing_info": obj.get("hasTestingInfo"),
            "other_prescribing_guidance": obj.get(
                "otherPrescribingGuidance"
            ),
            "pediatric": obj.get("pediatric"),
            "has_recommendation": obj.get("recommendation"),
        },

        # Explicit ClinPGx relationships
        "related_alleles": normalize_related_objects(
            obj.get("relatedAlleles")
        ),
        "related_chemicals": normalize_related_objects(
            obj.get("relatedChemicals")
        ),
        "related_genes": normalize_related_objects(
            obj.get("relatedGenes")
        ),

        # Guideline content
        "summary_markdown": normalize_markdown(
            obj.get("summaryMarkdown")
        ),
        "text_markdown": normalize_markdown(
            obj.get("textMarkdown")
        ),
        "pediatric_markdown": normalize_markdown(
            obj.get("pediatricMarkdown")
        ),

        # Evidence provenance / history
        "literature": normalize_literature(
            obj.get("literature")
        ),
        "history": normalize_history(
            obj.get("history")
        ),

        # Additional metadata
        "terms": obj.get("terms") or [],
        "cross_references": obj.get("crossReferences") or [],
        "descriptive_video_id": obj.get("descriptiveVideoId"),

        # Preserve original ClinPGx object
        "raw": obj,
    }

def normalize_label_annotation(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx Label Annotation object without
    inferring pharmacogenomic meaning.

    FDA, HCSC, and other Label Annotation sources are handled
    through this same normalization path. Source-specific
    optional fields are preserved when supplied by ClinPGx.
    """

    def normalize_related_objects(items):
        normalized = []

        for item in items or []:
            normalized.append(
                {
                    "object_class": item.get("objCls"),
                    "clinpgx_id": item.get("id"),
                    "symbol": item.get("symbol"),
                    "name": item.get("name"),
                    "version": item.get("version"),
                }
            )

        return normalized

    def normalize_markdown(markdown):
        if not markdown:
            return None

        return {
            "clinpgx_id": markdown.get("id"),
            "html": markdown.get("html"),
            "version": markdown.get("version"),
        }

    def normalize_literature(items):
        normalized = []

        for item in items or []:
            normalized_cross_references = []

            for ref in item.get("crossReferences") or []:
                normalized_cross_references.append(
                    {
                        "clinpgx_id": ref.get("id"),
                        "resource": ref.get("resource"),
                        "resource_id": ref.get("resourceId"),
                        "url": ref.get("_url"),
                    }
                )

            normalized_terms = []

            for term in item.get("terms") or []:
                normalized_terms.append(
                    {
                        "clinpgx_id": term.get("id"),
                        "resource": term.get("resource"),
                        "term": term.get("term"),
                        "term_id": term.get("termId"),
                    }
                )

            normalized.append(
                {
                    "clinpgx_id": item.get("id"),
                    "title": item.get("title"),
                    "same_as": item.get("_sameAs"),
                    "publication_date": item.get("pubDate"),
                    "cross_references": normalized_cross_references,
                    "terms": normalized_terms,
                    "object_class": item.get("objCls"),
                    "type": item.get("type"),
                }
            )

        return normalized

    def normalize_history(items):
        normalized = []

        for item in items or []:
            normalized.append(
                {
                    "clinpgx_id": item.get("id"),
                    "date": item.get("date"),
                    "description": item.get("description"),
                    "type": item.get("type"),
                    "version": item.get("version"),
                }
            )

        return normalized

    def normalize_testing(testing):
        if not testing:
            return None

        return {
            "clinpgx_id": testing.get("id"),
            "description": testing.get("description"),
            "parents": testing.get("parents") or [],
            "resource": testing.get("resource"),
            "synonyms": testing.get("synonyms") or [],
            "term": testing.get("term"),
            "term_id": testing.get("termId"),
            "valid": testing.get("valid"),
            "version": testing.get("version"),
        }

    return {
        "source": "ClinPGx",
        "object_type": "LabelAnnotation",

        # -----------------------------------------------------
        # Identity
        # -----------------------------------------------------

        "clinpgx_id": obj.get("id"),
        "name": obj.get("name"),
        "source_organization": obj.get("source"),
        "version": obj.get("version"),

        # -----------------------------------------------------
        # Capability / availability flags
        # -----------------------------------------------------

        "flags": {
            "alternate_drug_available": obj.get(
                "alternateDrugAvailable"
            ),
            "biomarker_status": obj.get("biomarkerStatus"),
            "cancer_genome": obj.get("cancerGenome"),
            "dosing_information": obj.get("dosingInformation"),
            "indication": obj.get("indication"),
            "label_document_available": obj.get(
                "labelDocumentAvailable"
            ),
            "other_prescribing_guidance": obj.get(
                "otherPrescribingGuidance"
            ),
            "pediatric": obj.get("pediatric"),
            "pgx_related": obj.get("pgxRelated"),
        },

        # -----------------------------------------------------
        # Label metadata
        # -----------------------------------------------------

        "label_applications": obj.get("labelApplications") or [],
        "highlighted_label_link": obj.get("highlightedLabelLink"),

        # -----------------------------------------------------
        # Explicit ClinPGx relationships
        # -----------------------------------------------------

        "prescribing_genes": normalize_related_objects(
            obj.get("prescribingGenes")
        ),

        "related_alleles": normalize_related_objects(
            obj.get("relatedAlleles")
        ),

        "related_chemicals": normalize_related_objects(
            obj.get("relatedChemicals")
        ),

        "related_genes": normalize_related_objects(
            obj.get("relatedGenes")
        ),

        # -----------------------------------------------------
        # Label content
        # -----------------------------------------------------

        "prescribing_markdown": normalize_markdown(
            obj.get("prescribingMarkdown")
        ),

        "summary_markdown": normalize_markdown(
            obj.get("summaryMarkdown")
        ),

        "text_markdown": normalize_markdown(
            obj.get("textMarkdown")
        ),

        # -----------------------------------------------------
        # Genetic testing metadata
        # -----------------------------------------------------

        "testing": normalize_testing(
            obj.get("testing")
        ),

        # -----------------------------------------------------
        # Evidence provenance / history
        # -----------------------------------------------------

        "literature": normalize_literature(
            obj.get("literature")
        ),

        "history": normalize_history(
            obj.get("history")
        ),

        # -----------------------------------------------------
        # Additional metadata
        # -----------------------------------------------------

        "terms": obj.get("terms") or [],
        "cross_references": obj.get("crossReferences") or [],

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

        "raw": obj,
    }

def normalize_connection(obj: dict) -> dict:
    """
    Normalize a ClinPGx Connection record.

    A Connection record links two ClinPGx objects and identifies
    the relationship connecting them. The relationship type may
    be Variant Annotation, Clinical Annotation, Guideline Annotation,
    Label Annotation, Literature, Multilink Annotation, or another
    ClinPGx relationship type.

    The normalizer preserves the source fields without interpreting
    their clinical meaning.
    """

    return {
        "source": "ClinPGx",
        "object_type": "Connection",

        # -----------------------------------------------------
        # Object 1
        # -----------------------------------------------------

        "object_1": {
            "clinpgx_id": obj.get("obj1Id"),
            "name": obj.get("obj1Name"),
            "object_type": obj.get("obj1Type"),
        },

        # -----------------------------------------------------
        # Object 2
        # -----------------------------------------------------

        "object_2": {
            "clinpgx_id": obj.get("obj2Id"),
            "name": obj.get("obj2Name"),
            "object_type": obj.get("obj2Type"),
        },

        # -----------------------------------------------------
        # Relationship
        # -----------------------------------------------------

        "relationship": {
            "clinpgx_id": obj.get("relId"),
            "type": obj.get("relType"),
        },

        # -----------------------------------------------------
        # Connection metadata
        # -----------------------------------------------------

        "associated": obj.get("associated"),
        "pd": obj.get("pd"),
        "pk": obj.get("pk"),
        "pmid": obj.get("pmid"),

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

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

def normalize_gene(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx Gene object without inferring
    pharmacogenomic meaning.
    """

    chromosome = obj.get("chr") or {}
    vip_citation = obj.get("vipCitation") or {}
    vip_summary = obj.get("vipSummary") or {}

    return {
        "source": "ClinPGx",
        "object_type": "Gene",

        # -----------------------------------------------------
        # Gene identity
        # -----------------------------------------------------

        "clinpgx_id": obj.get("id"),
        "symbol": obj.get("symbol"),
        "name": obj.get("name"),

        # -----------------------------------------------------
        # Allele / pharmacogenomic metadata
        # -----------------------------------------------------

        "allele": {
            "file": obj.get("alleleFile"),
            "function_source": obj.get("alleleFunctionSource"),
            "type": obj.get("alleleType"),
        },

        "pharmacogenomics": {
            "cpic_gene": obj.get("cpicGene"),
            "pharmvar_gene": obj.get("pharmVarGene"),
            "amp": obj.get("amp"),
            "has_non_standard_haplotypes": obj.get(
                "hasNonStandardHaplotypes"
            ),
            "hide_haplotypes": obj.get("hideHaplotypes"),
        },

        # -----------------------------------------------------
        # Genomic location
        # -----------------------------------------------------

        "genomic_location": {
            "build_version": obj.get("buildVersion"),

            "chromosome": {
                "clinpgx_id": chromosome.get("id"),
                "name": chromosome.get("name"),
            },

            "cytoband": {
                "start": obj.get("cbStart"),
                "stop": obj.get("cbStop"),
            },

            "coordinates": {
                "grch37": {
                    "start": obj.get("chrStartPosB37"),
                    "stop": obj.get("chrStopPosB37"),
                },
                "grch38": {
                    "start": obj.get("chrStartPosB38"),
                    "stop": obj.get("chrStopPosB38"),
                },
            },

            "strand": obj.get("strand"),
        },

        # -----------------------------------------------------
        # VIP / curated information
        # -----------------------------------------------------

        "vip": {
            "id": obj.get("vipId"),
            "tier": obj.get("vipTier"),
            "citation": vip_citation,
            "summary": vip_summary,
        },

        # -----------------------------------------------------
        # History
        # -----------------------------------------------------

        "history": obj.get("history") or [],

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

        "raw": obj,
    }

def normalize_variant(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx Variant object without inferring
    pharmacogenomic meaning.
    """

    return {
        "source": "ClinPGx",
        "object_type": "Variant",

        # -----------------------------------------------------
        # Variant identity
        # -----------------------------------------------------

        "clinpgx_id": obj.get("id"),
        "symbol": obj.get("symbol"),
        "name": obj.get("name"),

        # -----------------------------------------------------
        # Variant classification
        # -----------------------------------------------------

        "classification": {
            "change": obj.get("changeClassification"),
            "type": obj.get("type"),
        },

        # -----------------------------------------------------
        # Database / population metadata
        # -----------------------------------------------------

        "database": {
            "last_updated_from_dbsnp": obj.get(
                "lastUpdatedFromDbsnp"
            ),
            "rarity_source": obj.get("raritySource"),
        },

        "population": {
            "rare": obj.get("rare"),
        },

        # -----------------------------------------------------
        # Status
        # -----------------------------------------------------

        "status": {
            "obsolete": obj.get("obsolete"),
        },

        # -----------------------------------------------------
        # Terms and history
        # -----------------------------------------------------

        "terms": obj.get("terms") or [],
        "history": obj.get("history") or [],

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

        "raw": obj,
    }

def normalize_summary_annotation(
    obj: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize a ClinPGx Summary Annotation without
    inferring pharmacogenomic meaning.

    This preserves the structured relationships supplied by
    ClinPGx, including related chemicals, guidelines, and
    labels.
    """

    location = obj.get("location") or {}

    # ---------------------------------------------------------
    # Gene records
    # ---------------------------------------------------------

    gene_records = [
        {
            "obj_cls": gene.get("objCls"),
            "clinpgx_id": gene.get("id"),
            "symbol": gene.get("symbol"),
            "name": gene.get("name"),
        }
        for gene in (location.get("genes") or [])
        if isinstance(gene, dict)
    ]

    # ---------------------------------------------------------
    # Haplotype records
    # ---------------------------------------------------------

    haplotype_records = [
        {
            "obj_cls": haplotype.get("objCls"),
            "clinpgx_id": haplotype.get("id"),
            "symbol": haplotype.get("symbol"),
            "name": haplotype.get("name"),
        }
        for haplotype in (location.get("haplotypes") or [])
        if isinstance(haplotype, dict)
    ]

    # ---------------------------------------------------------
    # Linked objects
    # ---------------------------------------------------------

    linked_objects = [
        {
            "obj_cls": linked.get("objCls"),
            "clinpgx_id": linked.get("id"),
            "symbol": linked.get("symbol"),
            "name": linked.get("name"),
        }
        for linked in (location.get("linkedObjects") or [])
        if isinstance(linked, dict)
    ]

    # ---------------------------------------------------------
    # Variant
    # ---------------------------------------------------------

    variant = location.get("variant") or {}

    variant_record = (
        {
            "obj_cls": variant.get("objCls"),
            "clinpgx_id": variant.get("id"),
            "symbol": variant.get("symbol"),
            "name": variant.get("name"),
        }
        if isinstance(variant, dict) and variant
        else None
    )

    # ---------------------------------------------------------
    # Reference sequence cross-reference
    # ---------------------------------------------------------

    refseq = location.get("refSeqCrossReference") or {}

    refseq_record = (
        {
            "clinpgx_id": refseq.get("id"),
            "resource": refseq.get("resource"),
            "resource_id": refseq.get("resourceId"),
            "url": refseq.get("_url"),
        }
        if isinstance(refseq, dict) and refseq
        else None
    )

    # ---------------------------------------------------------
    # Related chemicals
    # ---------------------------------------------------------

    related_chemicals = [
        {
            "obj_cls": chemical.get("objCls"),
            "clinpgx_id": chemical.get("id"),
            "name": chemical.get("name"),
        }
        for chemical in (obj.get("relatedChemicals") or [])
        if isinstance(chemical, dict)
    ]

    # ---------------------------------------------------------
    # Related guidelines
    # ---------------------------------------------------------

    related_guidelines = [
        {
            "obj_cls": guideline.get("objCls"),
            "clinpgx_id": guideline.get("id"),
            "name": guideline.get("name"),
        }
        for guideline in (obj.get("relatedGuidelines") or [])
        if isinstance(guideline, dict)
    ]

    # ---------------------------------------------------------
    # Related labels
    # ---------------------------------------------------------

    related_labels = [
        {
            "obj_cls": label.get("objCls"),
            "clinpgx_id": label.get("id"),
            "name": label.get("name"),
        }
        for label in (obj.get("relatedLabels") or [])
        if isinstance(label, dict)
    ]

    # ---------------------------------------------------------
    # Return normalized representation
    # ---------------------------------------------------------

    return {
        "source": "ClinPGx",
        "object_type": "SummaryAnnotation",

        # -----------------------------------------------------
        # Identity
        # -----------------------------------------------------

        "clinpgx_id": obj.get("id"),
        "accession_id": obj.get("accessionId"),
        "name": obj.get("name"),

        # -----------------------------------------------------
        # Evidence
        # -----------------------------------------------------

        "level_of_evidence": {
            "clinpgx_id": (
                obj.get("levelOfEvidence") or {}
            ).get("id"),
            "resource": (
                obj.get("levelOfEvidence") or {}
            ).get("resource"),
            "term": (
                obj.get("levelOfEvidence") or {}
            ).get("term"),
            "term_id": (
                obj.get("levelOfEvidence") or {}
            ).get("termId"),
        },

        # -----------------------------------------------------
        # Location
        # -----------------------------------------------------

        "location": {
            "clinpgx_id": location.get("id"),
            "build_version": location.get("buildVersion"),
            "chromosome_id": location.get("chromosomeId"),
            "chromosome_name": location.get("chromosomeName"),
            "copy_number": location.get("copyNumber"),
            "display_name": location.get("displayName"),
            "gp_position": location.get("gpPosition"),
            "refseq_position": location.get("refSeqPosition"),
            "rsid": location.get("rsid"),
            "tag_gene": location.get("tagGene"),
            "type": location.get("type"),

            "genes": gene_records,
            "haplotypes": haplotype_records,
            "diplotypes": location.get("diplotypes") or [],
            "linked_objects": linked_objects,

            "variant": variant_record,
            "refseq_cross_reference": refseq_record,
        },

        # -----------------------------------------------------
        # Explicit ClinPGx relationships
        # -----------------------------------------------------

        "related_chemicals": related_chemicals,
        "related_chemicals_logic": obj.get(
            "relatedChemicalsLogic"
        ),

        "related_guidelines": related_guidelines,

        "related_labels": related_labels,

        # -----------------------------------------------------
        # Annotation categories
        # -----------------------------------------------------

        "types": [
            item
            for item in (obj.get("types") or [])
            if item is not None
        ],

        # -----------------------------------------------------
        # Preserve original ClinPGx object
        # -----------------------------------------------------

        "raw": obj,
    }