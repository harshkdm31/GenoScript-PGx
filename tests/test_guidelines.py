import os
import pytest

if os.getenv("RUN_CLINPGX_INTEGRATION") != "1":
    pytest.skip("Live ClinPGx API integration; set RUN_CLINPGX_INTEGRATION=1 to enable.", allow_module_level=True)

from src.pgx.clinpgx_client import ClinPGxClient


client = ClinPGxClient()

print("=== CPIC GUIDELINE TEST ===")

result = client.get_guideline_annotations(
    gene_accession_id="PA126",
    chemical_accession_id="PA451906",
    source="cpic",
    view="min"
)

annotations = result.get("data", [])

print(f"Number of guideline annotations: {len(annotations)}")

for annotation in annotations:
    print(
        annotation.get("id"),
        "|",
        annotation.get("name"),
        "|",
        annotation.get("objCls")
    )
