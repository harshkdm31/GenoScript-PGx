import os
import pytest

if os.getenv("RUN_CLINPGX_INTEGRATION") != "1":
    pytest.skip("Live ClinPGx API integration; set RUN_CLINPGX_INTEGRATION=1 to enable.", allow_module_level=True)

from src.pgx.clinpgx_client import ClinPGxClient


client = ClinPGxClient()


print("=== VARIANT RETRIEVAL TEST ===")

variant = client.get_variant_record("rs7089580")

if variant:
    print("Variant retrieved successfully:")
    print(variant)
else:
    print("Variant not found")


print("\n=== INVALID VARIANT TEST ===")

invalid_variant = client.get_variant_record("rs999999999999")

if invalid_variant is None:
    print("Invalid variant handled correctly.")
else:
    print("Unexpected variant returned.")


print("\n=== VARIANT ANNOTATION TEST ===")

annotations = client.get_variant_annotation_records(
    gene_symbol="CYP2C9",
    variant_fingerprint="rs7089580"
)

print(f"Number of annotations: {len(annotations)}")

for annotation in annotations:
    print(
        annotation["gene"],
        "|",
        annotation["variant"],
        "|",
        annotation["annotation_type"],
        "|",
        annotation["phenotype_categories"],
        "|",
        annotation["polarity"]
    )
