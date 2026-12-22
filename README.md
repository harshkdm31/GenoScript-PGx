# GenoScript-PGx

GenoScript-PGx is a pharmacogenomics evidence review prototype built around the existing ClinPGx data pipeline. It matches a user-supplied gene and drug to explicit ClinPGx source records and displays identifiers, source rows, literature identifiers, and uncertainty. It is an educational decision-support demonstration; clinician review is required.

## Workflow and architecture

- **Manifest:** `data/manifests/dataset_manifest.json` records source paths, SHA-256 hashes, canonical-ingestion choices, dataset metadata, and the documented CYP3A4 workbook gap.
- **Ingestion:** `src/data/manifest.py`, `src/data/pipeline.py`, `src/data/tabular.py`, and `src/data/workbooks.py` verify and read source files. TSV/CSV can be streamed with source row numbers while preserving parsed raw values. Workbook inspection retains worksheet names and matrices.
- **Knowledge matching:** `src/pgx/knowledge.py` loads canonical ClinPGx variant drug, variant phenotype, summary, CPIC pair-index, and drug-label TSV records. Query results require an explicit gene and drug match and retain original row fields and source references.
- **Genotype-to-phenotype lookup:** `src/pgx/diplotypes.py` looks up a star-allele diplotype (for example `*2/*2`) in the ClinPGx/CPIC `Diplotype_Phenotype_Table` workbook for CYP2C9, CYP2C19 or CYP2D6 and returns the source phenotype, activity score and EHR priority exactly as written, with the source file and row number. It is an exact-match lookup: no activity score is calculated, CYP2D6 copy-number and hybrid alleles are matched as whole strings, `Indeterminate` source rows stay indeterminate, and unlisted diplotypes or other genes (including CYP3A4) are not translated.
- **Interface:** `app/streamlit_app.py` collects gene, drug, genotype, and optional phenotype, then presents evidence, uncertainty, verified Gemini notes, and deterministic evidence contributions. A normalized JSON annotation bundle can also be uploaded; Gemini is disabled for unverified uploaded bundles.

The ClinPGx reference datasets cover annotations and guideline/label evidence, not patient-level response labels. A separate research-only cell-line model uses matched public GDSC2 and Sanger RNA-seq data; it is not used by the patient-facing ClinPGx interpretation. The existing Explainability section traces the exact records returned by retrieval and clearly labels those contributions as non-SHAP.

## Setup

Use Python 3.10 or newer. From the repository root:

```powershell
python -m pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

The checked-in requirements list includes the existing dependencies. Workbook support and its test need `openpyxl`; Streamlit is needed to launch the UI; FastAPI/Uvicorn are needed for the API. The app works without a Gemini key. If configured, a user can explicitly request a verified evidence explanation. Gemini only selects exact field values from identified local ClinPGx records; the app checks each identifier and value against its local record and constructs the displayed sentences itself. A mismatch, request error, or missing key suppresses the explanation. The model is not given genotype or phenotype values. Existing live ClinPGx API utilities remain available in `src/pgx/clinpgx_client.py`, but the MVP's evidence search uses local manifest-declared snapshots and works without ClinPGx API access.

The machine-learning comparison and TreeSHAP dependency are in `requirements.txt`. If the ignored GDSC source files are not already present, run `python -m src.models.train --download` to place them in `data/external/`, then run `python -m src.models.train` to train, evaluate, and register the local bundle under ignored `data/processed/`.

## Demonstration

1. Start Streamlit with the command above.
2. Enter `CYP2C9` and `warfarin`, then submit. The local snapshots contain explicit records including ClinPGx summary annotations and the CPIC pair index; open the source links to review the underlying records.
3. Enter `CYP999` and `not-a-clinpgx-drug` to see an unmatched result. This means no matching record in the loaded bundle, not proof that evidence is absent everywhere.
4. Enter a star-allele diplotype to see the source-table phenotype lookup, for example CYP2C9 `*1/*3` → Intermediate Metabolizer, CYP2C19 `*2/*2` (with clopidogrel) → Poor Metabolizer, CYP2D6 `*1/*4` (with codeine) → Intermediate Metabolizer. Each result shows the source workbook, sheet and row. A supplied phenotype that disagrees with the table is flagged, not overwritten. No dose calculation or prescribing output is performed.
5. Use **Evidence Sources** to filter annotation types, **AI Explanation** to optionally request verified source facts, **Explainability** to inspect records contributing to evidence status, and **Research Model Analysis** to review the separate in-vitro cell-line model when its data has been installed and trained.

## Tests

```powershell
python -m pytest .\tests -q --import-mode=importlib -p no:cacheprovider
```

The live ClinPGx API smoke-test modules are skipped unless `RUN_CLINPGX_INTEGRATION=1` is set. Network access is not required for the local knowledge and ingestion tests. `openpyxl` is required for the workbook adapter test.

FastAPI runs with `uvicorn api.main:app --reload`. It exposes `/health`, `/api/v1/drugs/search`, `/api/v1/drugs/{identifier}`, `/api/v1/pharmacogenomics/evidence`, `/api/v1/pharmacogenomics/interpret`, and `/api/v1/prediction/status`.

To write reproducible source-shaped processed files, run `python scripts/prepare_data.py`. Outputs go to the existing `data/processed/` directory and are ignored by Git. Existing outputs are protected; use `--force` only to replace generated outputs. To fetch an API snapshot, use `python scripts/fetch_pgx_data.py <endpoint> --output data/processed/api_snapshot.json --param key=value`; this command refuses existing outputs unless `--force` is supplied and never writes into `data/raw/`.

## Data and limitations

The input snapshots are ClinPGx/PharmGKB exports listed in the local manifest. Confirm current ClinPGx attribution, license, and redistribution terms before sharing data. Raw reference data are ignored by Git and should not be committed. The code currently surfaces source rows without applying allele-function mappings. A missing match is not a clinical negative. Drug lookup uses exact names and aliases available in local ClinPGx chemical/drug records; unmatched names remain unmatched rather than being guessed.

The manifest documents that CYP3A4-specific pharmacogene mappings were not supplied; CYP3A5 data must not be used as a substitute. CYP3A4 reference evidence is still retrieved from the ClinPGx annotation tables (for example CYP3A4 + simvastatin returns 20 local records, including the CPIC pair index), but CYP3A4 diplotypes are not translated. Of the workbooks, only the CYP2C9, CYP2C19 and CYP2D6 `Diplotypes` sheets are used for lookup; the other sheets remain preserved source matrices. No suitable patient-level labelled dataset is established, so the app makes no patient-response prediction. The optional research model below is preclinical and cell-line-specific.

## Research-only machine-learning demonstration

**Problem statement:** estimate measured in-vitro Cisplatin `LN_IC50` from basal gene expression in cancer cell lines. This is a preclinical drug-sensitivity task, not a patient PGx treatment-response or dose task. One row is one Sanger cell model screened against Cisplatin; the target is the GDSC2 fitted natural-log IC50.

**Data provenance and usage:** GDSC2 fitted dose-response release 8.5 (`GDSC2_fitted_dose_response_27Oct23.xlsx`) and Cell Model Passports Sanger RNA-seq FPKM (`rnaseq_fpkm_20191101.zip`). The official files are downloaded from the [GDSC release bucket](https://cog.sanger.ac.uk/cancerrxgene/GDSC_release8.5/GDSC2_fitted_dose_response_27Oct23.xlsx) and [Cell Model Passports](https://cog.sanger.ac.uk/cmp/download/rnaseq_20191101.zip). The [Sanger data-use policy](https://depmap.sanger.ac.uk/documentation/data-usage-policy/) permits internal research and educational use and excludes resale/commercial services; do not redistribute the data. The files stay in the ignored `data/external/` directory. They are joined by exact Sanger model ID and only `Sanger RNASeq` assay columns are used. The audit found 760 Cisplatin response records and 302 matched cell models with Sanger expression, represented by 37,279 gene features. Repeated response curves for a matched model are summarized by median `LN_IC50`; raw source files are unchanged.

**Preprocessing and split:** non-finite expression values become missing; negative FPKM values are treated as missing; expression is log1p transformed; median imputation, univariate `f_regression` feature ranking, and scaling for Ridge are all fitted within each training fold. Up to 30 features are selected inside each fold. An 80/20 `GroupShuffleSplit` holds out complete Sanger model IDs. Five-fold `GroupKFold` cross-validation is performed only on the training partition. Hyperparameters are fixed conservatively (Ridge alpha 10; Random Forest 250 trees, max depth 6, min leaf size 4, seed 42). There is no patient or study leakage across this split because the task has only one row per cell line after aggregation.

**Actual results from the recorded run of 23 December 2026 (61 held-out cell lines).** All three rows come from one run of `python -m src.models.train`; the registry written by that run is `data/processed/gdsc-cisplatin-v1-registry.json`.

| Model | CV MAE (mean +/- SD) | CV RMSE (mean +/- SD) | CV R2 (mean +/- SD) | Holdout MAE | Holdout RMSE | Holdout R2 |
|---|---:|---:|---:|---:|---:|---:|
| Ridge regression | 1.167 +/- 0.066 | 1.408 +/- 0.106 | 0.299 +/- 0.086 | 1.224 | 1.479 | 0.396 |
| Random Forest regression | 1.113 +/- 0.065 | 1.362 +/- 0.088 | 0.344 +/- 0.062 | 1.205 | 1.492 | 0.385 |
| XGBoost regression | 1.145 +/- 0.044 | 1.389 +/- 0.038 | 0.317 +/- 0.057 | 1.245 | 1.526 | 0.357 |

The Random Forest had lower mean cross-validation errors, while Ridge had slightly better held-out RMSE and R2; XGBoost (fixed settings: 300 trees, depth 3, learning rate 0.05, 0.8 row/column subsampling) did not outperform either on this split. No model is declared the overall winner. XGBoost is optional: if it is not installed it is skipped and recorded as skipped in the registry. Metrics are exploratory single-release cell-line results, not clinical performance.

Retraining reproduces the Ridge figures to six decimal places. The Random Forest figures move in the fourth decimal (for example holdout MAE 1.204414 against 1.204665) across scikit-learn versions, even with the seed fixed, so the rounded values above can shift by 0.001. After running `python -m src.models.train` on your own machine, take the table above from your own registry file rather than assuming these exact values.

**Explainability:** TreeSHAP is computed from the fitted Random Forest on held-out rows. The app shows a global SHAP summary plot and top signed contributions for a selected held-out model. These are model feature contributions, not causal claims and not ClinPGx evidence contributions. The saved model bundle and registry include the model version, training settings, source provenance, metrics, and artifact SHA-256. Predictions validate the exact registered expression feature set and are labeled as in-vitro LN_IC50 estimates.

**Limitations:** the matched cohort is small (302 cell lines), one drug and one GDSC release; expression and response data come from separate source files and were matched by a shared model ID. No cross-study or patient-cohort external validation was performed. GDSC measurements use experimental cancer cell lines and cannot be generalized to patient outcomes, treatment choice, genotype interpretation, or dosing. SHAP is not causal. This is suitable only as an academic research demonstration, not clinical use.

## Environment variables

- `CLINPGX_BASE_URL`: existing ClinPGx API client base URL (optional).
- `GEMINI_API_KEY`: optional key for the user-triggered verified evidence explanation; store only in the root `.env` or the process environment, never in source control.
- `GEMINI_MODEL`: optional Gemini API model ID; defaults to `gemini-3.8-flash` (listed as a stable Flash model in the Gemini API model list). A model name shown in the Gemini app is not necessarily an API model ID: run `python -m src.gemini.client --list-models` to see the IDs your key can call. An invalid key is reported as an authentication error (the API returns HTTP 400 `API_KEY_INVALID`).
- `DRUGBANK_API_KEY`: reserved by existing project configuration; not used by the local evidence workflow.
- Research model files: official GDSC/Cell Model Passports data in ignored `data/external/`; local model artifacts are in ignored `data/processed/`.
- `RUN_CLINPGX_INTEGRATION=1`: opt-in for live ClinPGx API smoke tests.

Never place credentials in source files or commit `.env` files.
