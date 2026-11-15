# Methodology

## Source integrity and ingestion

The pipeline validates the JSON manifest, resolves each source path within the repository root, verifies declared SHA-256 checksums, and streams tabular records. CSV/TSV values stay strings and source data-row numbers are retained. Excel sheets are inspected without flattening transposed matrices. Raw files are read-only inputs.

The preparation step selects only manifest entries marked `canonical_ingestion`. It writes source-specific JSONL records and an audit report. Exact duplicate records remain in output and are counted. Foreign keys are checked for selected relationships; the current report recorded 592,816 records, 3,120 extra exact duplicate instances, and zero unresolved references for 87,832 checked references in the prepared local snapshot. These counts describe this local snapshot, not a permanent ClinPGx total.

## Evidence retrieval and interpretation boundary

Queries use exact normalized gene symbols and drug/chemical names, with explicit splitting only for known list separators in source display fields. Matches are ordered with the CPIC pair index and summary records first. Returned records retain the ClinPGx identifier, source file, source row, citation fields, and raw fields. If only an ambiguous/non-positive relationship row exists, the result is indeterminate. No match means no matching row was found in the loaded local bundle; it is not proof of global evidence absence.

The shared recommendation function separates **reference evidence status** from **patient interpretation status**. Reference evidence may be found while patient interpretation remains not assessed (no genotype/phenotype) or indeterminate (patient genetic data supplied). There is no star-allele parsing, gene-specific diplotype translation, activity-score calculation, or dose recommendation in the current MVP. A clinician must review the evidence.

## API, UI, and optional AI

FastAPI and Streamlit call the same interpretation service, which uses local knowledge, drug metadata, guideline index rows, and exact-match retrieval. Gemini generation is disabled until generated claims can be verified against source records; the app reports the unavailable state without changing structured status.

## ML and evaluation

No supervised model is trained. The curated knowledge exports do not establish participant-level genotype, drug exposure, and measured response labels. The model registry, prediction adapter, and SHAP path report unavailable. No outcome metrics are claimed.
