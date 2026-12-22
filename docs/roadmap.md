# Roadmap

## Completed

- Manifest-driven streaming ingestion and JSONL preparation with source provenance, exact duplicate reporting, and selected foreign-key validation.
- Source-aware entity/annotation projections that retain original fields; all canonical CYP2C9, CYP2C19, and CYP2D6 workbook sheets are preserved.
- Drug/chemical lookup, summary child linkage, exact gene-drug evidence retrieval, CPIC pair and label index lookup.
- Shared evidence interpretation service connected to Streamlit and FastAPI.
- Supported, unmatched, missing-genotype, indeterminate-genotype, and model-unavailable cases.
- Unit, integration, API, and Streamlit workflow tests.
- Source-backed CPIC diplotype-to-phenotype lookup for CYP2C9, CYP2C19 and CYP2D6, shown in the UI and API with source rows.
- Research-only GDSC2 cisplatin regression comparison (Ridge, Random Forest, optional XGBoost) with grouped CV, registry and TreeSHAP.
- Optional Gemini explanations restricted to locally verified source values, with a model-listing helper.

## Not in current MVP

- Dose recommendations or drug-specific guideline recommendation text derived from a phenotype.
- Full structured guideline recommendation bodies in the local snapshots; the local pair index provides source links and levels.
- A live, end-to-end verified Gemini request (requires the user's own API key).
- Patient-level outcome prediction (no suitable labelled dataset).
- CYP3A4 diplotype translation (no source table supplied).
- rsID/variant-level genotype translation, Limited/Conflicting evidence grading, vector retrieval (RAG), lab-report extraction, DrugBank and ABDM integration.

## Future work

1. Acquire/verify source-approved full guideline objects and version their data.
2. Extend the diplotype lookup to further genes only when their source tables are added to the manifest.
3. Add a suitable licensed patient-level labelled dataset before considering ML.
4. Validate optional Gemini output against adversarial evidence prompts and clinician review criteria before presenting it beyond a prototype.
5. Add API pagination integration tests against a permitted ClinPGx endpoint when network access is available.
