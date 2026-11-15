# Requirements and implementation status

## Functional requirements

1. Load only manifest-selected datasets, verify checksums, and retain source values and row provenance. **Implemented.**
2. Process canonical TSV/CSV/JSON and pharmacogene workbooks without modifying raw inputs. **Implemented with raw-preserving workbook matrices.**
3. Report exact duplicate rows without deleting them and validate selected foreign-key relationships. **Implemented.**
4. Search ClinPGx drug/chemical references and exact gene-drug evidence. **Implemented.**
5. Display source IDs, source rows, raw fields, guideline index/label references, and missing-data uncertainty. **Implemented.**
6. Keep patient genotype/phenotype interpretation separate from reference evidence. **Implemented as not-assessed/indeterminate; mapping rules are not available.**
7. Expose shared behavior through Streamlit and FastAPI. **Implemented; both use `src/recommendation/engine.py`.**
8. Provide Gemini explanations when configured and safe. **Disabled because generated claim-to-source verification is not implemented; reports unavailable.**
9. Provide patient-response predictions and SHAP. **Unavailable: no suitable labelled dataset/model.**

## Non-functional requirements

- Offline local evidence use; no API key required for core workflow.
- No raw source mutation and no secret in source.
- String-preserving IDs and source tokens.
- Deterministic exact matching and auditable source provenance.
- Explicit API validation and unavailable model responses.
- Clinician review warning; no autonomous prescribing.
