# Roadmap

## Completed

- Manifest-driven streaming ingestion and JSONL preparation with source provenance, exact duplicate reporting, and selected foreign-key validation.
- Source-aware entity/annotation projections that retain original fields; all canonical CYP2C9, CYP2C19, and CYP2D6 workbook sheets are preserved.
- Drug/chemical lookup, summary child linkage, exact gene-drug evidence retrieval, CPIC pair and label index lookup.
- Shared evidence interpretation service connected to Streamlit and FastAPI.
- Supported, unmatched, missing-genotype, indeterminate-genotype, and model-unavailable cases.
- Unit, integration, API, and Streamlit workflow tests.

## Not in current MVP

- Gene-specific genotype-to-phenotype translation or dose recommendations.
- Full structured guideline recommendation bodies in the local snapshots; the local pair index provides source links and levels.
- Validated Gemini explanation with a configured key and installed optional SDK.
- Patient-level outcome prediction, model evaluation, model artifacts, and SHAP.
- CYP3A4-specific workbook interpretation.

## Future work

1. Acquire/verify source-approved full guideline objects and version their data.
2. Add gene-specific interpretation only from validated source-defined tables, with explicit CYP2D6 structural handling.
3. Add a suitable licensed patient-level labelled dataset before considering ML.
4. Validate optional Gemini output against adversarial evidence prompts and clinician review criteria before presenting it beyond a prototype.
5. Add API pagination integration tests against a permitted ClinPGx endpoint when network access is available.
