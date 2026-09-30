from src.pgx.annotations import (
    normalize_chemical,
    normalize_connection,
    normalize_gene,
    normalize_guideline_annotation,
    normalize_label_annotation,
    normalize_summary_annotation,
    normalize_variant,
    normalize_variant_annotation,
)

def test_normalize_variant_annotation():
    response = {
        "id": 1444608112,
        "accessionId": "PA166149556",
        "geneSymbol": "CYP2C9",
        "alleleGenotype": "AT + TT",
        "comparison": "AA",
        "objCls": "Variant Functional Assay Annotation",
        "location": {
            "rsid": "rs7089580",
            "variant": {
                "id": "PA166154078",
                "symbol": "rs7089580",
            },
            "genes": [
                {
                    "id": "PA126",
                    "symbol": "CYP2C9",
                }
            ],
        },
        "phenotypeCategories": [
            {
                "term": "Other",
            }
        ],
        "polarity": {
            "term": "increased",
        },
        "significance": {
            "term": "yes",
        },
        "sentence": (
            "Genotypes AT + TT is associated with "
            "increased expression of CYP2C9 as compared "
            "to genotype AA."
        ),
        "literature": {
            "title": (
                "Novel single nucleotide polymorphism in CYP2C9 "
                "is associated with changes in warfarin clearance "
                "and CYP2C9 expression levels in African Americans."
            )
        },
    }

    normalized = normalize_variant_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "VariantAnnotation"

    assert normalized["clinpgx_id"] == 1444608112
    assert normalized["accession_id"] == "PA166149556"

    assert normalized["gene"]["symbol"] == "CYP2C9"
    assert normalized["gene"]["records"][0]["clinpgx_id"] == "PA126"

    assert normalized["variant"]["symbol"] == "rs7089580"
    assert normalized["variant"]["rsid"] == "rs7089580"

    assert normalized["genotype"]["allele_genotype"] == "AT + TT"
    assert normalized["genotype"]["comparison"] == "AA"

    assert normalized["phenotype_categories"] == ["Other"]

    assert normalized["assertion"]["polarity"] == "increased"
    assert normalized["assertion"]["significance"] == "yes"

    assert "increased expression of CYP2C9" in (
        normalized["assertion"]["sentence"]
    )

    assert normalized["raw"] == response

def test_normalize_variant_drug_subtype():
    response = {
        "id": 1184472932,
        "accessionId": "PA166146894",
        "alleleGenotype": "T",
        "comparison": "A",

        "literature": {
            "id": 15077085,
            "title": (
                "VKORC1 and CYP2C9 genotypes are predictors "
                "of warfarin-related outcomes in children."
            ),
        },

        "location": {
            "id": 1184472936,
            "chromosomeName": "chr10",
            "genes": [
                {
                    "objCls": "Gene",
                    "id": "PA126",
                    "symbol": "CYP2C9",
                    "name": (
                        "cytochrome P450 family 2 "
                        "subfamily C member 9"
                    ),
                }
            ],
            "linkedObjects": [
                {
                    "objCls": "Variant",
                    "id": "PA166154078",
                    "symbol": "rs7089580",
                    "name": "rs7089580",
                }
            ],
            "rsid": "rs7089580",
            "type": "SNP",
            "variant": {
                "objCls": "Variant",
                "id": "PA166154078",
                "symbol": "rs7089580",
                "name": "rs7089580",
            },
        },

        "metabolizers1": [],
        "metabolizers2": [],

        "objCls": "Variant Drug Annotation",

        "phenotypeCategories": [
            {
                "id": 769229933,
                "resource": "Phenotype Categories",
                "term": "Dosage",
                "termId": "secondaryCat:769229933",
            }
        ],

        "polarity": {
            "id": 769229640,
            "resource": "Polarity",
            "term": "decreased",
            "termId": "variantAnnotationPolarity:769229640",
        },

        "populationPhenotypes": [],

        "populationTerm": {
            "id": 827700060,
            "resource": "Population",
            "term": "in children",
            "termId": "connWords3:827700060",
        },

        "score": 1.75,

        "scoreDetails": {
            "step5A": 1,
            "step5B": 1,
            "chosenSpId": 1184472934,
            "step1Score": 1,
            "step2Score": 0.5,
            "step3Score": 0.25,
            "step4Score": 0,
            "totalScore": 1.75,
        },

        "sentence": (
            "Allele T is associated with decreased dose "
            "of warfarin in children as compared to allele A."
        ),

        "sequenceLocation": {
            "id": 1448003666
        },

        "significance": {
            "id": 769229666,
            "resource": "Association Significance",
            "term": "yes",
            "termId": "variantAnnotationSignificance:769229666",
        },

        "studyParameters": [
            {
                "id": 1184472934
            }
        ],

        "useForCaScoring": True,
    }

    normalized = normalize_variant_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "VariantAnnotation"

    # The subtype comes directly from the ClinPGx objCls.
    assert normalized["annotation_type"] == "Variant Drug Annotation"

    assert normalized["clinpgx_id"] == 1184472932
    assert normalized["accession_id"] == "PA166146894"

    assert normalized["gene"]["symbol"] == "CYP2C9"

    assert normalized["variant"]["symbol"] == "rs7089580"
    assert normalized["variant"]["rsid"] == "rs7089580"

    assert normalized["genotype"]["allele_genotype"] == "T"
    assert normalized["genotype"]["comparison"] == "A"

    assert normalized["phenotype_categories"] == ["Dosage"]

    assert normalized["assertion"]["polarity"] == "decreased"
    assert normalized["assertion"]["significance"] == "yes"

    assert normalized["population"]["term"] == "in children"

    assert normalized["scoring"]["score"] == 1.75
    assert normalized["scoring"]["use_for_ca_scoring"] is True

    assert normalized["raw"] == response

def test_guideline_annotation_normalization():
    sample = {
        "objCls": "Guideline Annotation",
        "id": "PA166182842",
        "name": "Annotation of DPWG Guideline for warfarin and CYP2C9",

        "alternateDrugAvailable": False,
        "cancerGenome": False,
        "dosingInformation": True,
        "hasTestingInfo": False,
        "otherPrescribingGuidance": False,
        "pediatric": False,
        "recommendation": True,

        "source": "DPWG",
        "version": 3,

        "relatedAlleles": [],

        "relatedChemicals": [
            {
                "objCls": "Chemical",
                "id": "PA451906",
                "name": "warfarin",
                "version": 21,
            }
        ],

        "relatedGenes": [
            {
                "objCls": "Gene",
                "id": "PA126",
                "symbol": "CYP2C9",
                "name": "cytochrome P450 family 2 subfamily C member 9",
                "version": 7877,
            }
        ],

        "summaryMarkdown": {
            "id": 1450415238,
            "html": "<p>Reduce warfarin dose in CYP2C9 poor and intermediate metabolizers.</p>",
            "version": 3,
        },

        "textMarkdown": {
            "id": 1450415239,
            "html": "<h3>November 2018 Guideline</h3>",
            "version": 3,
        },

        "pediatricMarkdown": None,

        "literature": [
            {
                "id": 1450415575,
                "title": "Example DPWG literature",
                "_sameAs": "https://example.com",
                "crossReferences": [
                    {
                        "id": 1001,
                        "resource": "URL",
                        "resourceId": "https://example.com",
                        "_url": "https://example.com",
                    }
                ],
                "objCls": "Literature",
                "terms": [
                    {
                        "id": 2001,
                        "resource": "PMID",
                        "term": "warfarin",
                        "termId": "12345678",
                    }
                ],
                "type": "Literature",
            }
        ],

        "history": [
            {
                "id": 1450415240,
                "date": "2019-05-27T00:00:00-07:00",
                "description": "Annotation current with November 2018 DPWG Guideline release",
                "type": "Create",
                "version": 0,
            }
        ],

        "terms": [],

        "crossReferences": [],

        "descriptiveVideoId": None,
    }

    normalized = normalize_guideline_annotation(sample)

    # -----------------------------------------------------
    # Core identity
    # -----------------------------------------------------

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "GuidelineAnnotation"
    assert normalized["clinpgx_id"] == "PA166182842"
    assert normalized["name"] == (
        "Annotation of DPWG Guideline for warfarin and CYP2C9"
    )

    # -----------------------------------------------------
    # Source metadata
    # -----------------------------------------------------

    assert normalized["source_organization"] == "DPWG"
    assert normalized["version"] == 3

    # -----------------------------------------------------
    # Flags
    # -----------------------------------------------------

    assert normalized["flags"]["alternate_drug_available"] is False
    assert normalized["flags"]["cancer_genome"] is False
    assert normalized["flags"]["dosing_information"] is True
    assert normalized["flags"]["has_testing_info"] is False
    assert normalized["flags"]["other_prescribing_guidance"] is False
    assert normalized["flags"]["pediatric"] is False
    assert normalized["flags"]["has_recommendation"] is True

    # -----------------------------------------------------
    # Related chemicals
    # -----------------------------------------------------

    assert len(normalized["related_chemicals"]) == 1
    assert normalized["related_chemicals"][0]["object_class"] == "Chemical"
    assert normalized["related_chemicals"][0]["clinpgx_id"] == "PA451906"
    assert normalized["related_chemicals"][0]["name"] == "warfarin"
    assert normalized["related_chemicals"][0]["version"] == 21

    # -----------------------------------------------------
    # Related genes
    # -----------------------------------------------------

    assert len(normalized["related_genes"]) == 1
    assert normalized["related_genes"][0]["object_class"] == "Gene"
    assert normalized["related_genes"][0]["clinpgx_id"] == "PA126"
    assert normalized["related_genes"][0]["symbol"] == "CYP2C9"
    assert normalized["related_genes"][0]["name"] == (
        "cytochrome P450 family 2 subfamily C member 9"
    )
    assert normalized["related_genes"][0]["version"] == 7877

    # -----------------------------------------------------
    # Related alleles
    # -----------------------------------------------------

    assert normalized["related_alleles"] == []

    # -----------------------------------------------------
    # Summary Markdown
    # -----------------------------------------------------

    assert normalized["summary_markdown"]["clinpgx_id"] == 1450415238
    assert normalized["summary_markdown"]["html"] is not None
    assert normalized["summary_markdown"]["version"] == 3

    # -----------------------------------------------------
    # Text Markdown
    # -----------------------------------------------------

    assert normalized["text_markdown"]["clinpgx_id"] == 1450415239
    assert normalized["text_markdown"]["html"] is not None
    assert normalized["text_markdown"]["version"] == 3

    # -----------------------------------------------------
    # Pediatric Markdown
    # -----------------------------------------------------

    assert normalized["pediatric_markdown"] is None

    # -----------------------------------------------------
    # Literature
    # -----------------------------------------------------

    assert len(normalized["literature"]) == 1

    literature = normalized["literature"][0]

    assert literature["clinpgx_id"] == 1450415575
    assert literature["title"] == "Example DPWG literature"
    assert literature["same_as"] == "https://example.com"
    assert literature["object_class"] == "Literature"
    assert literature["type"] == "Literature"

    assert len(literature["cross_references"]) == 1
    assert literature["cross_references"][0]["resource"] == "URL"
    assert literature["cross_references"][0]["resource_id"] == (
        "https://example.com"
    )

    assert len(literature["terms"]) == 1
    assert literature["terms"][0]["resource"] == "PMID"
    assert literature["terms"][0]["term"] == "warfarin"
    assert literature["terms"][0]["term_id"] == "12345678"

    # -----------------------------------------------------
    # History
    # -----------------------------------------------------

    assert len(normalized["history"]) == 1

    history = normalized["history"][0]

    assert history["clinpgx_id"] == 1450415240
    assert history["date"] == "2019-05-27T00:00:00-07:00"
    assert history["type"] == "Create"
    assert history["version"] == 0

    # -----------------------------------------------------
    # Other metadata
    # -----------------------------------------------------

    assert normalized["terms"] == []
    assert normalized["cross_references"] == []
    assert normalized["descriptive_video_id"] is None

    # -----------------------------------------------------
    # Raw source preservation
    # -----------------------------------------------------

    assert normalized["raw"] == sample

def test_normalize_chemical():
    response = {
        "objCls": "Chemical",
        "id": "PA451906",
        "name": "warfarin",
        "inChi": (
            "InChI=1S/C19H16O4/c1-12(20)11-15(13-7-3-2-4-8-13)17-18(21)"
            "14-9-5-6-10-16(14)23-19(17)22/h2-10,15,22H,1H2,1H3"
        ),
        "pediatric": True,
        "smiles": "CC(=O)CC(C1=CC=CC=C1)C2=C(OC3=CC=CC=C32)O",
        "types": [
            "Drug"
        ],
    }

    normalized = normalize_chemical(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "Chemical"

    assert normalized["clinpgx_id"] == "PA451906"
    assert normalized["name"] == "warfarin"

    assert normalized["inchi"] == response["inChi"]
    assert normalized["smiles"] == response["smiles"]

    assert normalized["pediatric"] is True
    assert normalized["types"] == ["Drug"]

    assert normalized["raw"] == response

def test_normalize_gene():
    response = {
        "objCls": "Gene",
        "id": "PA126",
        "symbol": "CYP2C9",
        "name": (
            "cytochrome P450 family 2 "
            "subfamily C member 9"
        ),
        "alleleFile": "CYP2C9_allele_definition_table.xlsx",
        "alleleFunctionSource": "CPIC",
        "alleleType": "Named Alleles",
        "amp": True,
        "buildVersion": "GRCh38.p7",
        "cbStart": "q23.33",
        "cbStop": "q23.33",
        "chr": {
            "objCls": "Chromosome",
            "id": "PA504",
            "name": "chr10",
        },
        "chrStartPosB37": 96698350,
        "chrStartPosB38": 94905867,
        "chrStopPosB37": 96749486,
        "chrStopPosB38": 94989395,
        "cpicGene": True,
        "hasNonStandardHaplotypes": False,
        "hideHaplotypes": False,
        "history": [],
        "pharmVarGene": True,
        "strand": "plus",
        "vipId": "PA166169913",
        "vipTier": "Tier 1",
        "vipCitation": {
            "id": 7160454,
            "title": "Cytochrome P450 2C9-CYP2C9.",
        },
        "vipSummary": {
            "id": 1448821553,
            "html": (
                "<p>CYP2C9 is one of the key pharmacogenes "
                "involved in implementation of pharmacogenomics.</p>"
            ),
        },
    }

    normalized = normalize_gene(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "Gene"

    assert normalized["clinpgx_id"] == "PA126"
    assert normalized["symbol"] == "CYP2C9"

    assert normalized["name"] == (
        "cytochrome P450 family 2 "
        "subfamily C member 9"
    )

    assert normalized["allele"]["file"] == (
        "CYP2C9_allele_definition_table.xlsx"
    )

    assert normalized["allele"]["function_source"] == "CPIC"
    assert normalized["allele"]["type"] == "Named Alleles"

    assert normalized["pharmacogenomics"]["cpic_gene"] is True
    assert normalized["pharmacogenomics"]["pharmvar_gene"] is True
    assert normalized["pharmacogenomics"]["amp"] is True

    assert normalized["genomic_location"]["build_version"] == "GRCh38.p7"

    assert normalized["genomic_location"]["chromosome"]["clinpgx_id"] == (
        "PA504"
    )

    assert normalized["genomic_location"]["chromosome"]["name"] == "chr10"

    assert normalized["genomic_location"]["coordinates"]["grch37"]["start"] == (
        96698350
    )

    assert normalized["genomic_location"]["coordinates"]["grch38"]["start"] == (
        94905867
    )

    assert normalized["genomic_location"]["strand"] == "plus"

    assert normalized["vip"]["id"] == "PA166169913"
    assert normalized["vip"]["tier"] == "Tier 1"

    assert normalized["raw"] == response

def test_normalize_variant():
    response = {
        "objCls": "Variant",
        "id": "PA166154078",
        "symbol": "rs7089580",
        "name": "rs7089580",
        "changeClassification": "Intronic",
        "history": [],
        "lastUpdatedFromDbsnp": "2020-06-18T22:09:59.799459",
        "obsolete": False,
        "rare": False,
        "raritySource": "gnomAD v4",
        "terms": [],
        "type": "SNP",
    }

    normalized = normalize_variant(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "Variant"

    assert normalized["clinpgx_id"] == "PA166154078"
    assert normalized["symbol"] == "rs7089580"
    assert normalized["name"] == "rs7089580"

    assert normalized["classification"]["change"] == "Intronic"
    assert normalized["classification"]["type"] == "SNP"

    assert normalized["database"]["last_updated_from_dbsnp"] == (
        "2020-06-18T22:09:59.799459"
    )

    assert normalized["database"]["rarity_source"] == "gnomAD v4"

    assert normalized["population"]["rare"] is False

    assert normalized["status"]["obsolete"] is False

    assert normalized["terms"] == []
    assert normalized["history"] == []

    assert normalized["raw"] == response

def test_normalize_summary_annotation_snp():
    response = {
        "id": 1043858892,
        "accessionId": "PA166134805",
        "levelOfEvidence": {
            "id": 827923056,
            "resource": "Level of Evidence",
            "term": "3",
            "termId": "levelsOfEvidence:827923056",
        },
        "location": {
            "id": 1451289420,
            "buildVersion": "GRCh38.p7",
            "chromosomeId": "PA504",
            "chromosomeName": "chr10",
            "copyNumber": "1",
            "diplotypes": [],
            "displayName": "rs7089580",
            "genes": [
                {
                    "objCls": "Gene",
                    "id": "PA126",
                    "symbol": "CYP2C9",
                    "name": (
                        "cytochrome P450 family 2 "
                        "subfamily C member 9"
                    ),
                }
            ],
            "gpPosition": 94945466,
            "haplotypes": [],
            "linkedObjects": [
                {
                    "objCls": "Variant",
                    "id": "PA166154078",
                    "symbol": "rs7089580",
                    "name": "rs7089580",
                }
            ],
            "refSeqCrossReference": {
                "id": 1446906616,
                "resource": "RefSeq DNA",
                "resourceId": "NC_000010.11",
                "_url": (
                    "https://www.ncbi.nlm.nih.gov/"
                    "nuccore/NC_000010.11"
                ),
            },
            "refSeqPosition": 94945466,
            "rsid": "rs7089580",
            "tagGene": False,
            "type": "SNP",
            "variant": {
                "objCls": "Variant",
                "id": "PA166154078",
                "symbol": "rs7089580",
                "name": "rs7089580",
            },
        },
        "name": (
            "rs7089580 (CYP2C9); "
            "warfarin (level 3 Dosage)"
        ),
        "relatedChemicals": [
            {
                "objCls": "Chemical",
                "id": "PA451906",
                "name": "warfarin",
            }
        ],
        "relatedChemicalsLogic": "Or",
        "relatedGuidelines": [],
        "relatedLabels": [],
        "types": ["Dosage"],
    }

    normalized = normalize_summary_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "SummaryAnnotation"

    assert normalized["clinpgx_id"] == 1043858892
    assert normalized["accession_id"] == "PA166134805"

    assert normalized["level_of_evidence"]["term"] == "3"

    assert normalized["location"]["type"] == "SNP"
    assert normalized["location"]["rsid"] == "rs7089580"

    assert normalized["location"]["genes"][0]["symbol"] == "CYP2C9"

    assert normalized["location"]["variant"]["clinpgx_id"] == (
        "PA166154078"
    )

    assert normalized["related_chemicals"][0]["clinpgx_id"] == (
        "PA451906"
    )
    assert normalized["related_chemicals"][0]["name"] == "warfarin"

    assert normalized["related_chemicals_logic"] == "Or"

    assert normalized["related_guidelines"] == []
    assert normalized["related_labels"] == []

    assert normalized["types"] == ["Dosage"]

    assert normalized["raw"] == response

def test_normalize_summary_annotation_haplotype():
    response = {
        "id": 981238341,
        "accessionId": "PA166134599",
        "levelOfEvidence": {
            "id": 827923052,
            "resource": "Level of Evidence",
            "term": "1A",
            "termId": "levelsOfEvidence:827923052",
        },
        "location": {
            "id": 1451516068,
            "copyNumber": "1",
            "diplotypes": [],
            "displayName": (
                "CYP2C9*1, CYP2C9*2, CYP2C9*3, "
                "CYP2C9*4, CYP2C9*5, CYP2C9*6, "
                "CYP2C9*8, CYP2C9*11"
            ),
            "genes": [
                {
                    "objCls": "Gene",
                    "id": "PA126",
                    "symbol": "CYP2C9",
                    "name": (
                        "cytochrome P450 family 2 "
                        "subfamily C member 9"
                    ),
                }
            ],
            "gpPosition": -1,
            "haplotypes": [
                {
                    "objCls": "Haplotype",
                    "id": "PA165816542",
                    "symbol": "CYP2C9*1",
                    "name": "*1",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816543",
                    "symbol": "CYP2C9*2",
                    "name": "*2",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816544",
                    "symbol": "CYP2C9*3",
                    "name": "*3",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816545",
                    "symbol": "CYP2C9*4",
                    "name": "*4",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816546",
                    "symbol": "CYP2C9*5",
                    "name": "*5",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816547",
                    "symbol": "CYP2C9*6",
                    "name": "*6",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816549",
                    "symbol": "CYP2C9*8",
                    "name": "*8",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816552",
                    "symbol": "CYP2C9*11",
                    "name": "*11",
                },
            ],
            "linkedObjects": [
                {
                    "objCls": "Haplotype",
                    "id": "PA165816542",
                    "symbol": "CYP2C9*1",
                    "name": "*1",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816552",
                    "symbol": "CYP2C9*11",
                    "name": "*11",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816543",
                    "symbol": "CYP2C9*2",
                    "name": "*2",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816544",
                    "symbol": "CYP2C9*3",
                    "name": "*3",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816545",
                    "symbol": "CYP2C9*4",
                    "name": "*4",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816546",
                    "symbol": "CYP2C9*5",
                    "name": "*5",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816547",
                    "symbol": "CYP2C9*6",
                    "name": "*6",
                },
                {
                    "objCls": "Haplotype",
                    "id": "PA165816549",
                    "symbol": "CYP2C9*8",
                    "name": "*8",
                },
            ],
            "refSeqPosition": -1,
            "tagGene": False,
            "type": "haplotype",
        },
        "name": (
            "CYP2C9*1, CYP2C9*2, CYP2C9*3, "
            "CYP2C9*4, CYP2C9*5, CYP2C9*6, "
            "CYP2C9*8, CYP2C9*11; warfarin; "
            "Cardiovascular Diseases (level 1A Dosage)"
        ),
        "relatedChemicals": [
            {
                "objCls": "Chemical",
                "id": "PA451906",
                "name": "warfarin",
            }
        ],
        "relatedChemicalsLogic": "Or",
        "relatedGuidelines": [
            {
                "objCls": "Guideline Annotation",
                "id": "PA166104949",
                "name": (
                    "Annotation of CPIC Guideline for warfarin "
                    "and CYP2C9, CYP4F2, VKORC1"
                ),
            },
            {
                "objCls": "Guideline Annotation",
                "id": "PA166182842",
                "name": (
                    "Annotation of DPWG Guideline for warfarin "
                    "and CYP2C9"
                ),
            },
        ],
        "relatedLabels": [
            {
                "objCls": "Label Annotation",
                "id": "PA166104776",
                "name": (
                    "Annotation of FDA Label for warfarin "
                    "and CYP2C9, VKORC1"
                ),
            }
        ],
        "types": ["Dosage"],
    }

    normalized = normalize_summary_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "SummaryAnnotation"

    assert normalized["clinpgx_id"] == 981238341
    assert normalized["accession_id"] == "PA166134599"

    assert normalized["level_of_evidence"]["term"] == "1A"

    assert normalized["location"]["type"] == "haplotype"

    assert normalized["location"]["variant"] is None

    assert len(normalized["location"]["haplotypes"]) == 8

    assert normalized["location"]["haplotypes"][0]["symbol"] == (
        "CYP2C9*1"
    )

    assert normalized["location"]["haplotypes"][7]["symbol"] == (
        "CYP2C9*11"
    )

    assert normalized["related_chemicals"][0]["name"] == "warfarin"

    assert len(normalized["related_guidelines"]) == 2

    assert normalized["related_guidelines"][0]["clinpgx_id"] == (
        "PA166104949"
    )

    assert normalized["related_guidelines"][1]["clinpgx_id"] == (
        "PA166182842"
    )

    assert len(normalized["related_labels"]) == 1

    assert normalized["related_labels"][0]["clinpgx_id"] == (
        "PA166104776"
    )

    assert normalized["types"] == ["Dosage"]

    assert normalized["raw"] == response

def test_normalize_fda_label_annotation():
    response = {
        "objCls": "Label Annotation",
        "id": "PA166104776",
        "name": "Annotation of FDA Label for warfarin and CYP2C9, VKORC1",
        "source": "FDA",

        "alternateDrugAvailable": False,
        "biomarkerStatus": "On FDA Biomarker List",
        "cancerGenome": False,
        "dosingInformation": True,
        "indication": False,
        "labelDocumentAvailable": True,
        "otherPrescribingGuidance": False,
        "pediatric": False,
        "pgxRelated": True,

        "highlightedLabelLink": "Warfarin_03_01_19_FDA.pdf",

        "labelApplications": [],

        "prescribingGenes": [
            {
                "objCls": "Gene",
                "id": "PA126",
                "symbol": "CYP2C9",
                "name": (
                    "cytochrome P450 family 2 subfamily C "
                    "member 9"
                ),
                "version": 7877,
            },
            {
                "objCls": "Gene",
                "id": "PA133787052",
                "symbol": "VKORC1",
                "name": (
                    "vitamin K epoxide reductase complex "
                    "subunit 1"
                ),
                "version": 16,
            },
        ],

        "relatedAlleles": [
            {
                "objCls": "Haplotype",
                "id": "PA165816542",
                "symbol": "CYP2C9*1",
                "name": "*1",
                "version": 26,
            },
            {
                "objCls": "Haplotype",
                "id": "PA165816543",
                "symbol": "CYP2C9*2",
                "name": "*2",
                "version": 26,
            },
            {
                "objCls": "Haplotype",
                "id": "PA165816544",
                "symbol": "CYP2C9*3",
                "name": "*3",
                "version": 29,
            },
            {
                "objCls": "Variant",
                "id": "PA166155091",
                "symbol": "rs9923231",
                "name": "rs9923231",
                "version": 6,
            },
        ],

        "relatedChemicals": [
            {
                "objCls": "Chemical",
                "id": "PA451906",
                "name": "warfarin",
                "version": 21,
            }
        ],

        "relatedGenes": [
            {
                "objCls": "Gene",
                "id": "PA126",
                "symbol": "CYP2C9",
                "name": (
                    "cytochrome P450 family 2 subfamily C "
                    "member 9"
                ),
                "version": 7877,
            },
            {
                "objCls": "Gene",
                "id": "PA133787052",
                "symbol": "VKORC1",
                "name": (
                    "vitamin K epoxide reductase complex "
                    "subunit 1"
                ),
                "version": 16,
            },
        ],

        "prescribingMarkdown": {
            "id": 1450384944,
            "html": (
                "<p>Table 1 in the drug label provides ranges "
                "of expected maintenance daily doses of warfarin "
                "(COUMADIN) based on CYP2C9*2, CYP2C9*3 and "
                "&quot;VKORC1−1639G&gt;A (rs9923231)&quot; "
                "genotypes.</p>"
            ),
            "version": 1,
        },

        "summaryMarkdown": {
            "id": 1447981534,
            "html": (
                "<p>Warfarin (COUMADIN) is an anticoagulant "
                "used as a prophylaxis and to treat venous "
                "thrombosis, pulmonary embolism, thromboembolic "
                "complications from atrial fibrillation and "
                "cardiac valve replacement.</p>"
            ),
            "version": 3,
        },

        "testing": {
            "id": 1183672111,
            "description": (
                "The label does not discuss genetic or other "
                "testing for gene/protein/chromosomal variants."
            ),
            "parents": [],
            "resource": "Genetic Testing Level",
            "synonyms": [],
            "term": "Actionable PGx",
            "termId": "geneTestLevel:1183672111",
            "valid": True,
            "version": 2,
        },

        "terms": [],
        "crossReferences": [],

        "version": 36,
    }

    normalized = normalize_label_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "LabelAnnotation"

    assert normalized["clinpgx_id"] == "PA166104776"
    assert normalized["name"] == (
        "Annotation of FDA Label for warfarin and CYP2C9, VKORC1"
    )
    assert normalized["source_organization"] == "FDA"
    assert normalized["version"] == 36

    # Flags
    assert normalized["flags"]["alternate_drug_available"] is False
    assert normalized["flags"]["biomarker_status"] == (
        "On FDA Biomarker List"
    )
    assert normalized["flags"]["dosing_information"] is True
    assert normalized["flags"]["pgx_related"] is True

    # Label metadata
    assert normalized["highlighted_label_link"] == (
        "Warfarin_03_01_19_FDA.pdf"
    )
    assert normalized["label_applications"] == []

    # Prescribing genes
    assert len(normalized["prescribing_genes"]) == 2
    assert normalized["prescribing_genes"][0]["clinpgx_id"] == "PA126"
    assert normalized["prescribing_genes"][0]["symbol"] == "CYP2C9"

    # Related alleles
    assert len(normalized["related_alleles"]) == 4
    assert normalized["related_alleles"][0]["object_class"] == "Haplotype"
    assert normalized["related_alleles"][3]["object_class"] == "Variant"
    assert normalized["related_alleles"][3]["symbol"] == "rs9923231"

    # Chemical
    assert len(normalized["related_chemicals"]) == 1
    assert normalized["related_chemicals"][0]["clinpgx_id"] == "PA451906"
    assert normalized["related_chemicals"][0]["name"] == "warfarin"

    # Related genes
    assert len(normalized["related_genes"]) == 2
    assert normalized["related_genes"][0]["symbol"] == "CYP2C9"

    # Markdown
    assert normalized["prescribing_markdown"]["clinpgx_id"] == 1450384944
    assert normalized["prescribing_markdown"]["version"] == 1

    assert normalized["summary_markdown"]["clinpgx_id"] == 1447981534
    assert normalized["summary_markdown"]["version"] == 3

    # Testing
    assert normalized["testing"]["term"] == "Actionable PGx"
    assert normalized["testing"]["term_id"] == (
        "geneTestLevel:1183672111"
    )
    assert normalized["testing"]["valid"] is True

    # Raw source preservation
    assert normalized["raw"] == response

def test_normalize_hcsc_label_annotation_optional_fields():
    response = {
        "objCls": "Label Annotation",
        "id": "PA166127732",
        "name": "Annotation of HCSC Label for warfarin and CYP2C9, VKORC1",
        "source": "HCSC",

        "alternateDrugAvailable": False,
        "cancerGenome": False,
        "crossReferences": [],
        "dosingInformation": True,
        "indication": False,
        "labelApplications": [],
        "labelDocumentAvailable": True,
        "otherPrescribingGuidance": False,
        "pediatric": False,
        "pgxRelated": True,

        "prescribingGenes": [
            {
                "objCls": "Gene",
                "id": "PA126",
                "symbol": "CYP2C9",
                "name": (
                    "cytochrome P450 family 2 subfamily C "
                    "member 9"
                ),
                "version": 7877,
            }
        ],

        "relatedAlleles": [
            {
                "objCls": "Haplotype",
                "id": "PA165816543",
                "symbol": "CYP2C9*2",
                "name": "*2",
                "version": 26,
            }
        ],

        "relatedChemicals": [
            {
                "objCls": "Chemical",
                "id": "PA451906",
                "name": "warfarin",
                "version": 21,
            }
        ],

        "relatedGenes": [
            {
                "objCls": "Gene",
                "id": "PA126",
                "symbol": "CYP2C9",
                "name": (
                    "cytochrome P450 family 2 subfamily C "
                    "member 9"
                ),
                "version": 7877,
            }
        ],

        "terms": [],
        "version": 16,
    }

    normalized = normalize_label_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "LabelAnnotation"

    assert normalized["clinpgx_id"] == "PA166127732"
    assert normalized["source_organization"] == "HCSC"
    assert normalized["version"] == 16

    assert normalized["flags"]["dosing_information"] is True
    assert normalized["flags"]["pgx_related"] is True

    # HCSC does not provide biomarkerStatus.
    assert normalized["flags"]["biomarker_status"] is None

    # HCSC does not provide highlightedLabelLink.
    assert normalized["highlighted_label_link"] is None

    assert normalized["related_chemicals"][0]["clinpgx_id"] == (
        "PA451906"
    )

    assert normalized["related_chemicals"][0]["name"] == "warfarin"

    assert normalized["raw"] == response

def test_normalize_connection_guideline():
    response = {
        "associated": True,
        "obj1Id": "PA451906",
        "obj1Name": "warfarin",
        "obj1Type": "Chemical",
        "obj2Id": "PA126",
        "obj2Name": "CYP2C9",
        "obj2Type": "Gene",
        "pd": False,
        "pk": False,
        "pmid": [],
        "relId": "PA166104949",
        "relType": "Guideline Annotation",
    }

    normalized = normalize_connection(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "Connection"

    assert normalized["object_1"] == {
        "clinpgx_id": "PA451906",
        "name": "warfarin",
        "object_type": "Chemical",
    }

    assert normalized["object_2"] == {
        "clinpgx_id": "PA126",
        "name": "CYP2C9",
        "object_type": "Gene",
    }

    assert normalized["relationship"] == {
        "clinpgx_id": "PA166104949",
        "type": "Guideline Annotation",
    }

    assert normalized["associated"] is True
    assert normalized["pd"] is False
    assert normalized["pk"] is False
    assert normalized["pmid"] == []

    assert normalized["raw"] == response

def test_normalize_connection_clinical_annotation():
    response = {
        "associated": True,
        "obj1Id": "PA451906",
        "obj1Name": "warfarin",
        "obj1Type": "Chemical",
        "obj2Id": "PA126",
        "obj2Name": "CYP2C9",
        "obj2Type": "Gene",
        "pd": True,
        "pk": False,
        "pmid": [
            "18535201",
            "18574025",
            "25126975",
        ],
        "relId": "1043880397",
        "relType": "Clinical Annotation",
    }

    normalized = normalize_connection(response)

    assert normalized["relationship"]["clinpgx_id"] == "1043880397"
    assert normalized["relationship"]["type"] == "Clinical Annotation"

    assert normalized["pd"] is True
    assert normalized["pk"] is False

    assert normalized["pmid"] == [
        "18535201",
        "18574025",
        "25126975",
    ]

    assert normalized["raw"] == response

def test_normalize_connection_unassociated_variant_annotation():
    response = {
        "associated": False,
        "obj1Id": "PA451906",
        "obj1Name": "warfarin",
        "obj1Type": "Chemical",
        "obj2Id": "PA126",
        "obj2Name": "CYP2C9",
        "obj2Type": "Gene",
        "pd": False,
        "pk": False,
        "pmid": [
            "24602049",
        ],
        "relId": "1444608341",
        "relType": "Variant Annotation",
    }

    normalized = normalize_connection(response)

    assert normalized["associated"] is False
    assert normalized["relationship"]["type"] == "Variant Annotation"
    assert normalized["relationship"]["clinpgx_id"] == "1444608341"
    assert normalized["pmid"] == ["24602049"]

    assert normalized["raw"] == response

def test_normalize_connection_label_annotation():
    response = {
        "associated": True,
        "obj1Id": "PA451906",
        "obj1Name": "warfarin",
        "obj1Type": "Chemical",
        "obj2Id": "PA126",
        "obj2Name": "CYP2C9",
        "obj2Type": "Gene",
        "pd": False,
        "pk": False,
        "pmid": [],
        "relId": "PA166104776",
        "relType": "Label Annotation",
    }

    normalized = normalize_connection(response)

    assert normalized["relationship"] == {
        "clinpgx_id": "PA166104776",
        "type": "Label Annotation",
    }

    assert normalized["pmid"] == []
    assert normalized["raw"] == response

def test_normalize_connection_multilink_annotation():
    response = {
        "associated": True,
        "obj1Id": "PA451906",
        "obj1Name": "warfarin",
        "obj1Type": "Chemical",
        "obj2Id": "PA126",
        "obj2Name": "CYP2C9",
        "obj2Type": "Gene",
        "pd": False,
        "pk": False,
        "pmid": [],
        "relId": "1184654464",
        "relType": "Multilink Annotation",
    }

    normalized = normalize_connection(response)

    assert normalized["relationship"]["clinpgx_id"] == "1184654464"
    assert normalized["relationship"]["type"] == "Multilink Annotation"

    assert normalized["associated"] is True
    assert normalized["pd"] is False
    assert normalized["pk"] is False
    assert normalized["pmid"] == []

    assert normalized["raw"] == response

if __name__ == "__main__":
    test_normalize_variant_annotation()
    test_normalize_variant_drug_subtype()
    test_guideline_annotation_normalization()
    test_normalize_chemical()
    test_normalize_gene()
    test_normalize_variant()
    test_normalize_summary_annotation_snp()
    test_normalize_summary_annotation_haplotype()
    test_normalize_fda_label_annotation()
    test_normalize_hcsc_label_annotation_optional_fields()
    test_normalize_connection_guideline()
    test_normalize_connection_clinical_annotation()
    test_normalize_connection_unassociated_variant_annotation()
    test_normalize_connection_label_annotation()
    test_normalize_connection_multilink_annotation()

    
    print("=== NORMALIZATION TEST ===")
    print("Variant annotation normalization: PASSED")
    print("Variant drug annotation subtype: PASSED")
    print("Guideline annotation normalization: PASSED") 
    print("Chemical normalization: PASSED")
    print("Gene normalization: PASSED")
    print("Variant normalization: PASSED")
    print("Summary annotation SNP normalization: PASSED")
    print("Summary annotation haplotype normalization: PASSED")
    print("FDA label annotation normalization: PASSED")
    print("HCSC label annotation normalization (optional fields): PASSED")
    print("Connection guideline normalization: PASSED")
    print("Connection clinical annotation normalization: PASSED")
    print("Connection unassociated variant annotation normalization: PASSED")
    print("Connection label annotation normalization: PASSED")
    print("Connection multilink annotation normalization: PASSED")
    print("All normalization tests passed.")