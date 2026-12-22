# Requirements and implementation status

## Functional requirements

1. Load only manifest-selected datasets, verify checksums, and retain source values and row provenance. **Implemented.**
2. Process canonical TSV/CSV/JSON and pharmacogene workbooks without modifying raw inputs. **Implemented with raw-preserving workbook matrices.**
3. Report exact duplicate rows without deleting them and validate selected foreign-key relationships. **Implemented.**
4. Search ClinPGx drug/chemical references and exact gene-drug evidence. **Implemented.**
5. Display source IDs, source rows, raw fields, guideline index/label references, and missing-data uncertainty. **Implemented.**
6. Keep patient genotype/phenotype interpretation separate from reference evidence. **Implemented.** Star-allele diplotypes for CYP2C9, CYP2C19 and CYP2D6 are translated by exact lookup in the ClinPGx/CPIC diplotype tables (`src/pgx/diplotypes.py`); indeterminate, unlisted, malformed and unsupported-gene inputs stay indeterminate. No dose is recommended.
7. Expose shared behavior through Streamlit and FastAPI. **Implemented; both use `src/recommendation/engine.py`.**
8. Provide Gemini explanations when configured and safe. **Implemented, optional.** Gemini may only select exact field values from supplied source records; every identifier and value is verified locally before display, and any mismatch suppresses the output. Verified with mocked responses in tests; a live request requires the user's own valid API key.
9. Provide patient-response predictions and SHAP. **Not provided for patients** (no suitable patient-level labelled dataset). A separate research-only GDSC2 cell-line model (Ridge, Random Forest and optional XGBoost regression of cisplatin LN_IC50) is trained with group-isolated splits, and TreeSHAP explains the Random Forest.

## Non-functional requirements

- Offline local evidence use; no API key required for core workflow.
- No raw source mutation and no secret in source.
- String-preserving IDs and source tokens.
- Deterministic exact matching and auditable source provenance.
- Explicit API validation and unavailable model responses.
- Clinician review warning; no autonomous prescribing.
