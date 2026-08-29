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