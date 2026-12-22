import os
import pytest

if os.getenv("RUN_CLINPGX_INTEGRATION") != "1":
    pytest.skip("Live ClinPGx API integration; set RUN_CLINPGX_INTEGRATION=1 to enable.", allow_module_level=True)

from src.pgx.clinpgx_client import ClinPGxClient


client = ClinPGxClient()

gene = client.get_gene_record("CYP2C9")

invalid_gene = client.get_gene_record("CYP9999")

print("ClinPGx Gene Record")
print("--------------------")
print(f"ClinPGx ID: {gene['clinpgx_id']}")
print(f"Symbol: {gene['symbol']}")
print(f"Name: {gene['name']}")
print(f"Object Class: {gene['object_class']}")

print("\nInvalid Gene Test")
print("-----------------")

if invalid_gene is None:
    print("Gene not found in ClinPGx.")
else:
    print(invalid_gene)

print("\nDrug Retrieval Test")
print("-------------------")

drug = client.get_drug_record("warfarin")

if drug is None:
    print("Drug not found in ClinPGx.")
else:
    print(f"ClinPGx ID: {drug['clinpgx_id']}")
    print(f"Name: {drug['name']}")
    print(f"Symbol: {drug['symbol']}")
    print(f"Object Class: {drug['object_class']}")

invalid_drug = client.get_drug_record("NotARealDrug123")

print("\nInvalid Drug Test")
print("-----------------")

if invalid_drug is None:
    print("Drug not found in ClinPGx.")
else:
    print(invalid_drug)
