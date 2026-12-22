import os
import pytest

if os.getenv("RUN_CLINPGX_INTEGRATION") != "1":
    pytest.skip("Live ClinPGx API integration; set RUN_CLINPGX_INTEGRATION=1 to enable.", allow_module_level=True)

from src.pgx.clinpgx_client import ClinPGxClient


client = ClinPGxClient()

result = client.get_summary_annotations(
    gene_symbol="CYP2C9",
    chemical_name="warfarin",
)

assert result["status"] == "success"

annotations = result["data"]

assert len(annotations) > 0

for annotation in annotations:
    genes = annotation.get("location", {}).get("genes", [])
    chemicals = annotation.get("relatedChemicals", [])

    assert any(
        gene.get("symbol") == "CYP2C9"
        for gene in genes
    )

    assert any(
        chemical.get("name", "").lower() == "warfarin"
        for chemical in chemicals
    )

print(f"Successfully retrieved {len(annotations)} CYP2C9/warfarin annotations.")

for annotation in annotations:
    evidence = annotation.get("levelOfEvidence", {}).get("term")
    annotation_type = annotation.get("types", [])

    print(
        f"{annotation.get('accessionId')} | "
        f"Evidence: {evidence} | "
        f"Type: {annotation_type}"
    )
