# Repository inventory and architecture

Inventory captured before this implementation on 2026-11-16. This list covers tracked source/documentation/configuration files, all manifest-listed raw source files present locally, and the pre-existing untracked local audit/backup artifacts. Runtime caches, `.venv`, and `.git` internals are excluded.

## Classification key

- **Fully implemented**: complete for the stated current responsibility; does not imply full product completion.
- **Partially implemented**: useful working behavior exists, but the intended responsibility is incomplete.
- **Empty**: zero-byte placeholder at audit time.
- **Not required or redundant**: a local backup/audit artifact, optional functionality not justified for the MVP, or a manifest-marked duplicate/validation-only data view. It is preserved where applicable and not selected for the application.

## File-by-file inventory

| Existing file | Classification | Audit finding / role |
|---|---|---|
| `.env.example` | Partially implemented | Declares optional ClinPGx/Gemini/DrugBank variables; not consumed consistently yet. |
| `.gitignore` | Fully implemented | Ignores raw/external data, environments, local artifacts. |
| `LICENSE` | Fully implemented | Repository license file. |
| `README.md` | Partially implemented | MVP setup and workflow documented; detailed architecture docs were empty. |
| `api/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `api/main.py` | Empty | FastAPI application entrypoint. |
| `api/routes/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `api/routes/drugs.py` | Empty | Drug lookup/search endpoints. |
| `api/routes/pharmacogenomics.py` | Empty | PGx evidence/interpretation endpoints. |
| `api/routes/prediction.py` | Empty | Prediction-unavailable contract; no fake model endpoint. |
| `api/schemas.py` | Empty | Request/response contracts and validation. |
| `app/streamlit_app.py` | Partially implemented | Working evidence query UI; standalone data access and no shared recommendation service yet. |
| `data/local_dataset_inventory.csv` | Not required or redundant | Pre-existing local inventory/audit artifact; do not commit without review. |
| `data/manifests/dataset_manifest.csv` | Fully implemented | Tabular manifest counterpart. |
| `data/manifests/dataset_manifest.csv.bak` | Not required or redundant | Pre-existing local manifest backup; preserve, do not ingest. |
| `data/manifests/dataset_manifest.json` | Fully implemented | Authoritative 48-entry source manifest with canonical-ingestion flags and gap record. |
| `data/manifests/dataset_manifest.json.bak` | Not required or redundant | Pre-existing local manifest backup; preserve, do not ingest. |
| `data/raw/clinpgx/entities/chemicals.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/entities/drugs.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/entities/genes.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/entities/phenotypes.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/entities/variants.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/gene_drug_pairs/cpic-genes-drugs.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/gene_drug_pairs/pharmgkb-gene-drug-pairs-2026-10-12.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/guideline_annotations/all-data_actionable-pharmacogenes.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/guideline_annotations/all-data_general-guidelines.tsv` | Not required or redundant | Manifest marks this lossy_general_guideline_export source as noncanonical/validation-only. Raw source is preserved. |
| `data/raw/clinpgx/guideline_annotations/guidelineAnnotationTable-all-data.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/label_annotations/all-data.tsv` | Not required or redundant | Manifest marks this drug_label_compact_view source as noncanonical/validation-only. Raw source is preserved. |
| `data/raw/clinpgx/label_annotations/all-data_drug-label-annotations.tsv` | Not required or redundant | Manifest marks this drug_label_compact_view_duplicate source as noncanonical/validation-only. Raw source is preserved. |
| `data/raw/clinpgx/label_annotations/drugLabels.byGene.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/label_annotations/drugLabels.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19-Gene_Resource_Mappings.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_CDS.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_Diplotype_Phenotype_Table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_allele_definition_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_allele_functionality_reference.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_frequency_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C19/CYP2C19_phenotypes.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9-Gene_Resource_Mappings.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_CDS.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_Diplotype_Phenotype_Table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_allele_definition_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_allele_functionality_reference.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_frequency_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2C9/CYP2C9_phenotypes.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6-Gene_Resource_Mappings.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_CDS.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_Diplotype_Phenotype_Table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_allele_definition_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_allele_functionality_reference.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_frequency_table.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/pharmacogene_tables/CYP2D6/CYP2D6_phenotypes.xlsx` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/relationships/clinicalVariants.tsv` | Not required or redundant | Manifest marks this clinical_variant_compact_view source as noncanonical/validation-only. Raw source is preserved. |
| `data/raw/clinpgx/relationships/occurrences.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/relationships/relationships.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/summary_annotations/clinpgx-summary-annotations.tsv` | Not required or redundant | Manifest marks this summary_annotation_compact_view source as noncanonical/validation-only. Raw source is preserved. |
| `data/raw/clinpgx/summary_annotations/summary_ann_alleles.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/summary_annotations/summary_ann_evidence.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/summary_annotations/summary_ann_history.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/summary_annotations/summary_annotations.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/variant_annotations/study_parameters.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/variant_annotations/var_drug_ann.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/variant_annotations/var_fa_ann.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data/raw/clinpgx/variant_annotations/var_pheno_ann.tsv` | Fully implemented | Canonical ClinPGx snapshot; consumed by existing manifest/table adapters. Raw data is ignored by Git. |
| `data_manifest_audit.json` | Not required or redundant | Pre-existing local audit output; do not commit without review. |
| `docs/architecture.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/data-schema.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/data-sources.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/methodology.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/requirements.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/roadmap.md` | Empty | Zero-byte placeholder at inventory time. |
| `docs/specs/source_to_schema.json` | Empty | Documentation placeholder at inventory time. |
| `docs/specs/source_to_schema_spec.md` | Fully implemented | Detailed source-to-schema and data-preservation specification. |
| `models/.gitkeep` | Not required or redundant | Directory placeholder only; no validated model exists. |
| `notebooks/01_data_exploration.ipynb` | Empty | Zero-byte placeholder at inventory time. |
| `notebooks/02_pgx_mapping.ipynb` | Empty | Zero-byte placeholder at inventory time. |
| `notebooks/03_feature_engineering.ipynb` | Empty | Zero-byte placeholder at inventory time. |
| `notebooks/04_model_training.ipynb` | Empty | Zero-byte placeholder at inventory time. |
| `notebooks/05_model_evaluation.ipynb` | Empty | Zero-byte placeholder at inventory time. |
| `pyproject.toml` | Empty | No package/build/test configuration. |
| `requirements.txt` | Partially implemented | Dependency list exists; optional and app dependencies need alignment. |
| `scripts/audit_dataset_manifest.py` | Fully implemented | Read-only manifest/hash audit command. |
| `scripts/fetch_pgx_data.py` | Empty | Intended safe API/snapshot acquisition CLI. |
| `scripts/fix_manifest_paths.py` | Partially implemented | One-off reconciliation utility; performs copy/path changes and should not be routine ingestion. |
| `scripts/prepare_data.py` | Empty | Intended manifest-to-processed-pipeline entrypoint. |
| `src/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/data/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/data/ingestion.py` | Empty | Intended multi-source orchestration module. |
| `src/data/manifest.py` | Fully implemented | Manifest validation, safe path resolution, SHA-256 checks. |
| `src/data/pipeline.py` | Partially implemented | Manifest audit/load and TSV streaming; no full orchestration. |
| `src/data/preprocessing.py` | Empty | Intended source-aware non-lossy normalization module. |
| `src/data/tabular.py` | Fully implemented | String-preserving CSV/TSV readers with row provenance. |
| `src/data/validation.py` | Fully implemented | ID, FK and duplicate reporting primitives. |
| `src/data/workbooks.py` | Fully implemented | Loss-aware workbook/sheet matrix reader. |
| `src/drugs/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/drugs/drug_data.py` | Empty | Intended ClinPGx drug/chemical lookup layer. |
| `src/explainability/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/explainability/shap_explainer.py` | Empty | SHAP is not applicable without a valid model. |
| `src/features/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/features/engineering.py` | Empty | Optional predictive feature work; no valid label dataset. |
| `src/gemini/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/gemini/client.py` | Empty | Optional AI; not required for evidence MVP. |
| `src/genoscript/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/genoscript/config.py` | Empty | Intended shared path/environment configuration. |
| `src/models/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/models/predict.py` | Empty | No registered/validated model. |
| `src/models/registry.py` | Empty | No model artifacts or model metadata. |
| `src/models/train.py` | Empty | No legitimate supervised target currently established. |
| `src/pgx/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/pgx/annotations.py` | Fully implemented | Typed/structured ClinPGx normalizers preserve source objects. |
| `src/pgx/clinpgx_client.py` | Partially implemented | Existing API calls and normalizers; no retry/pagination abstraction. |
| `src/pgx/guidelines.py` | Empty | Intended guideline/index lookup layer. |
| `src/pgx/knowledge.py` | Partially implemented | Evidence bundle loader and exact gene/drug matching; limited normalization/integration. |
| `src/pgx/schema_validator.py` | Fully implemented | Conservative API response schema inspection. |
| `src/rag/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/rag/retriever.py` | Empty | Intended transparent evidence retrieval/ranking. |
| `src/recommendation/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `src/recommendation/engine.py` | Empty | Intended shared interpretation orchestration and structured result. |
| `tests/__init__.py` | Not required or redundant | Intentionally empty Python package marker. |
| `tests/test_annotations.py` | Fully implemented | Existing focused test module. |
| `tests/test_api.py` | Empty | API test placeholder. |
| `tests/test_app_workflow.py` | Fully implemented | Existing focused test module. |
| `tests/test_data.py` | Empty | Ingestion/orchestration test placeholder. |
| `tests/test_data_validation.py` | Fully implemented | Existing focused test module. |
| `tests/test_dataset_manifest.py` | Fully implemented | Existing focused test module. |
| `tests/test_dataset_pipeline.py` | Fully implemented | Existing focused test module. |
| `tests/test_guidelines.py` | Fully implemented | Existing focused test module. |
| `tests/test_knowledge.py` | Fully implemented | Existing focused test module. |
| `tests/test_models.py` | Empty | Model-availability test placeholder. |
| `tests/test_pgx.py` | Fully implemented | Existing focused test module. |
| `tests/test_schema_validator.py` | Fully implemented | Existing focused test module. |
| `tests/test_summary_annotation.py` | Fully implemented | Existing focused test module. |
| `tests/test_tabular_adapter.py` | Fully implemented | Existing focused test module. |
| `tests/test_variants.py` | Fully implemented | Existing focused test module. |
| `tests/test_workbook_adapter.py` | Fully implemented | Existing focused test module. |

## Dependency map and implementation order

Dependencies are intentionally directed toward one shared implementation; the UI and API should call the same recommendation function.

```text
manifest + raw snapshot files
  -> src/data/pipeline.py -> src/data/ingestion.py -> src/data/preprocessing.py
  -> src/pgx/knowledge.py + src/drugs/drug_data.py + src/pgx/guidelines.py
  -> src/rag/retriever.py -> src/recommendation/engine.py
  -> api/routes/* and app/streamlit_app.py
  -> tests and existing docs
```

Recommended order: (1) central config and manifest ingestion, (2) source-aware preprocessing and validation, (3) entity/drug/guideline access, (4) knowledge retrieval, (5) conservative interpretation orchestration, (6) API contracts/routes and Streamlit integration, (7) tests/docs. Gemini and ML/SHAP remain optional and are not dependencies of this evidence workflow.

## Audit conclusions

- Existing complete source pieces include ClinPGx annotation normalization, schema inspection, manifest/hash/path checks, tabular readers, workbook matrix preservation, and generic validation helpers.
- The Streamlit MVP and `src/pgx/knowledge.py` already work for direct evidence matching, but business logic should move behind the existing recommendation layer and be shared with API routes.
- `src/data/ingestion.py`, `preprocessing.py`, `src/genoscript/config.py`, `src/drugs/drug_data.py`, `src/pgx/guidelines.py`, `src/recommendation/engine.py`, `src/rag/retriever.py`, Gemini/model/explainability modules, FastAPI files, preparation/fetch scripts, and several test modules were empty.
- No FastAPI package is installed in the active `.venv` at baseline; make API dependencies explicit and keep Streamlit/core services usable independently.
- The manifest has 48 entries including the documented CYP3A4 gap record. Canonical versus validation-only views are recorded in the manifest. Raw files remain unchanged.
- No patient-level labelled outcome dataset or trained model is present. Model training, prediction and SHAP should report unavailable instead of fabricating results.

## Post-inventory implementation status

The table above is a frozen pre-change inventory, so its Empty/Partial labels describe the state before implementation. The following existing placeholders have since been implemented: `src/genoscript/config.py`, `src/data/ingestion.py`, `src/data/preprocessing.py`, `src/drugs/drug_data.py`, `src/pgx/guidelines.py`, `src/rag/retriever.py`, `src/recommendation/engine.py`, FastAPI schemas/application/routes, `scripts/prepare_data.py`, and `scripts/fetch_pgx_data.py`. Existing model, feature, SHAP, and Gemini files now return safe availability/validation states; they do not fabricate predictions or claims. Existing empty test files for API, data, and model behavior now contain focused tests.

The shared runtime flow is `manifest -> streaming ingestion/source adapters -> ClinPGx knowledge + drug/guideline lookup -> exact retrieval -> recommendation status -> Streamlit or FastAPI`. The Streamlit app reuses the shared engine. When the user uploads an evidence bundle, the UI does not mix in the local relationship snapshot.

The completed local preparation run processed 42 canonical manifest files into 592,816 source-shaped records, retained and reported 3,120 extra exact duplicate instances, checked 87,832 selected foreign-key references, and found zero unresolved references. All 21 canonical workbook files were read; an `openpyxl` warning noted one workbook lacks a default cell style, but ingestion completed. The manifest's CYP3A4 gap remains documented. The tracked `data/processed/.gitkeep` is the only new path added to preserve the pre-existing processed-output directory in Git; generated JSONL/report outputs are ignored.

Remaining empty files are intentional package markers, numbered research notebook placeholders, `models/.gitkeep`, and the unused empty `pyproject.toml`. They are not required for the current Streamlit/API evidence workflow. Gemini generation remains disabled until output claims can be checked against source records; no valid labelled patient dataset or trained model is available.
