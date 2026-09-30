print("FILE LOADED — __name__ =", __name__)

from src.pgx.schema_validator import ClinPGxSchemaValidator


def test_variant_annotation_schema():
    response = {
        "data": [
            {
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
        ],
        "status": "success",
    }

    validator = ClinPGxSchemaValidator()
    report = validator.inspect(response)

    assert report["valid_structure"] is True
    assert report["object_count"] == 1

    annotation = report["objects"][0]

    assert annotation["object_class"] == (
        "Variant Functional Assay Annotation"
    )

    schema = annotation["schema"]

    assert schema["required_fields"]["geneSymbol"] is True
    assert schema["required_fields"]["alleleGenotype"] is True
    assert schema["required_fields"]["location.rsid"] is True
    assert schema["required_fields"]["phenotypeCategories"] is True
    assert schema["required_fields"]["polarity.term"] is True
    assert schema["required_fields"]["sentence"] is True
    assert schema["required_fields"]["literature"] is True

    assert schema["gene_symbols"] == ["CYP2C9"]
    assert schema["variant_symbol"] == "rs7089580"


def test_guideline_annotation_schema():
    response = {
        "data": [
            {
                "objCls": "Guideline Annotation",
                "id": "PA166104949",
                "name": (
                    "Annotation of CPIC Guideline for warfarin and "
                    "CYP2C9, CYP4F2, VKORC1"
                ),
                "crossReferences": [],
            }
        ],
        "status": "success",
    }

    validator = ClinPGxSchemaValidator()
    report = validator.inspect(response)

    assert report["valid_structure"] is True

    guideline = report["objects"][0]

    assert guideline["object_class"] == "Guideline Annotation"
    assert guideline["schema"]["required_fields"]["objCls"] is True
    assert guideline["schema"]["required_fields"]["id"] is True
    assert guideline["schema"]["required_fields"]["name"] is True


def test_data_annotation_schema():
    response = {
        "data": [
            {
                "id": 981481888,
                "type": "Haplotype Overview",
            },
            {
                "id": 1452578923,
                "type": "PGx Testing",
            },
        ],
        "status": "success",
    }

    validator = ClinPGxSchemaValidator()
    report = validator.inspect(response)

    assert report["valid_structure"] is True
    assert report["object_count"] == 2

    assert report["objects"][0]["schema"]["required_fields"]["id"] is True
    assert report["objects"][0]["schema"]["required_fields"]["type"] is True

if __name__ == "__main__":
    test_variant_annotation_schema()
    test_guideline_annotation_schema()
    test_data_annotation_schema()

    print("=== SCHEMA VALIDATION TESTS ===")
    print("Variant annotation schema: PASSED")
    print("Guideline annotation schema: PASSED")
    print("Data annotation schema: PASSED")
    print("All schema validation tests passed.")