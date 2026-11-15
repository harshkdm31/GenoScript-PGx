# Data sources and use

ClinPGx is the primary reference source. The 48-entry manifest includes local TSV/XLSX snapshots, canonical-ingestion decisions, duplicate/validation-only views, and one documented CYP3A4 workbook gap. The source files are present locally under ignored `data/raw/clinpgx/`; they are not committed by this project.

The local query reads canonical ClinPGx/PharmGKB exports for variant drug annotations, variant phenotype annotations, functional annotations, summary annotations and child tables, CPIC gene-drug index rows, drug-label rows, and chemical/drug master data. The preparation pipeline additionally processes canonical relationship, entity, study-parameter, occurrence, and pharmacogene workbook sources.

Compact views identified as noncanonical by the manifest are not added as duplicate evidence. `all-data_general-guidelines.tsv` contains nested `[object Object]` content in this snapshot and is not used as a clinical recommendation source. The compact guideline table is not parsed to infer gene-drug relationships from prose. The CPIC pair index supplies source-authored levels and guideline links, not a reconstructed guideline recommendation.

The manifest records the license review and notes that resource-specific redistribution terms should be verified, especially for PharmVar-derived content. Keep attribution and license conditions with any redistributed derived data. API snapshots fetched by `scripts/fetch_pgx_data.py` are written only to a new, caller-selected project path and never to `data/raw/clinpgx/`.

The reference data are not patient-level labelled outcomes. Study case/control statistics, allele frequencies, diplotype frequencies, functional assays, and guideline assertions are not treated as individual patient response records.
