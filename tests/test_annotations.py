from src.pgx.annotations import (
    normalize_chemical,
    normalize_gene,
    normalize_guideline_annotation,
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

def test_normalize_guideline_annotation():
    response = {
        "objCls": "Guideline Annotation",
        "id": "PA166104949",
        "name": (
            "Annotation of CPIC Guideline for warfarin and "
            "CYP2C9, CYP4F2, VKORC1"
        ),
        "crossReferences": [],
    }

    normalized = normalize_guideline_annotation(response)

    assert normalized["source"] == "ClinPGx"
    assert normalized["object_type"] == "GuidelineAnnotation"

    assert normalized["clinpgx_id"] == "PA166104949"

    assert normalized["name"] == (
        "Annotation of CPIC Guideline for warfarin and "
        "CYP2C9, CYP4F2, VKORC1"
    )

    assert normalized["cross_references"] == []

    assert normalized["raw"] == response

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

if __name__ == "__main__":
    test_normalize_variant_annotation()
    test_normalize_variant_drug_subtype()
    test_normalize_guideline_annotation()
    test_normalize_chemical()
    test_normalize_gene()
    test_normalize_variant()

    
    print("=== NORMALIZATION TEST ===")
    print("Variant annotation normalization: PASSED")
    print("Variant drug annotation subtype: PASSED")
    print("Guideline annotation normalization: PASSED") 
    print("Chemical normalization: PASSED")
    print("Gene normalization: PASSED")
    print("Variant normalization: PASSED")
    print("All normalization tests passed.")