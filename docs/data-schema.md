# Data schema and provenance

GenoScript-PGx keeps ClinPGx exports source-shaped. `data/manifests/dataset_manifest.json` is authoritative for source path, format, checksum, canonical-ingestion choice, tier, and known gaps. IDs remain strings, including numeric-looking accessions. The adapters do not coerce `n/a`, `--`, `false`, blank, `not associated`, `ambiguous`, or `indeterminate`.

## Ingested records

`src/data/preprocessing.py` adds a small semantic projection for known source families while preserving every original source field in `raw`:

- **Entities:** genes, chemicals, drugs, variants, phenotypes, with ClinPGx accession IDs and source names. Drug and chemical master views remain separate.
- **Annotations:** variant drug, phenotype, and functional annotations; summary annotations; guideline pair rows; drug-label rows. Source IDs, row numbers, raw text and references remain attached.
- **Relationships:** source object IDs, names, types, relationship kind, and raw association value. Object order is preserved.
- **Children:** summary annotation allele, evidence, and history tables retain their parent summary ID. Study parameters retain annotation IDs and remain study-level evidence.
- **Workbooks:** each workbook output retains all worksheet names and source matrices; the MVP does not infer a common allele-table layout.

## Processed format

`python scripts/prepare_data.py` writes one JSONL file per canonical manifest dataset plus `data/processed/ingestion_report.json`. Each JSONL row contains `dataset_id`, `source`, `source_file`, `source_row_number` (when tabular), a source-specific semantic projection, and `raw`. Exact duplicate rows are preserved and counted. The report includes record counts, duplicate examples, documented gaps, and selected foreign-key checks. The generated directory is ignored by Git. Existing outputs require `--force` before replacement.

## Validation

The current ingestion report checks drug IDs against chemical IDs; summary child IDs against summary parents; label gene/label bridges against their master files; and study-parameter annotation IDs against variant annotation families. Missing values are not treated as valid IDs. CYP3A4 remains an explicit documented workbook gap; CYP3A5 is not substituted.
