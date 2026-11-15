# GenoScript-PGx

GenoScript-PGx is a pharmacogenomics evidence review prototype built around the existing ClinPGx data pipeline. It matches a user-supplied gene and drug to explicit ClinPGx source records and displays identifiers, source rows, literature identifiers, and uncertainty. It is an educational decision-support demonstration; clinician review is required.

## Workflow and architecture

- **Manifest:** `data/manifests/dataset_manifest.json` records source paths, SHA-256 hashes, canonical-ingestion choices, dataset metadata, and the documented CYP3A4 workbook gap.
- **Ingestion:** `src/data/manifest.py`, `src/data/pipeline.py`, `src/data/tabular.py`, and `src/data/workbooks.py` verify and read source files. TSV/CSV can be streamed with source row numbers while preserving parsed raw values. Workbook inspection retains worksheet names and matrices.
- **Knowledge matching:** `src/pgx/knowledge.py` loads canonical ClinPGx variant drug, variant phenotype, summary, CPIC pair-index, and drug-label TSV records. Query results require an explicit gene and drug match and retain original row fields and source references.
- **Interface:** `app/streamlit_app.py` collects gene, drug, genotype, and optional phenotype, then presents evidence and uncertainty. A normalized JSON annotation bundle can also be uploaded.

The reference datasets cover annotations and guideline/label evidence, not patient-level response labels. GenoScript-PGx does not train or claim a patient-response ML model and does not calculate SHAP values.

## Setup

Use Python 3.10 or newer. From the repository root:

```powershell
python -m pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

The checked-in requirements list includes the existing dependencies. Workbook support and its test need `openpyxl`; Streamlit is needed to launch the UI; FastAPI/Uvicorn are needed for the API. The app does not require a Gemini API key. Gemini generation is disabled until generated clinical claims can be checked against source records; the UI reports this state even if a key is present. Existing live ClinPGx API utilities remain available in `src/pgx/clinpgx_client.py`, but the MVP's evidence search uses the local manifest-declared snapshots and works without API access.

## Demonstration

1. Start Streamlit with the command above.
2. Enter `CYP2C9` and `warfarin`, then submit. The local snapshots contain explicit records including ClinPGx summary annotations and the CPIC pair index; open the source links to review the underlying records.
3. Enter `CYP999` and `not-a-clinpgx-drug` to see an unmatched result. This means no matching record in the loaded bundle, not proof that evidence is absent everywhere.
4. Genotype and phenotype fields are retained as user input only. No star-allele parsing, activity scoring, dose calculation, or prescribing output is performed.

## Tests

```powershell
python -m pytest .\tests -q --import-mode=importlib -p no:cacheprovider
```

The live ClinPGx API smoke-test modules are skipped unless `RUN_CLINPGX_INTEGRATION=1` is set. Network access is not required for the local knowledge and ingestion tests. `openpyxl` is required for the workbook adapter test.

FastAPI runs with `uvicorn api.main:app --reload`. It exposes `/health`, `/api/v1/drugs/search`, `/api/v1/drugs/{identifier}`, `/api/v1/pharmacogenomics/evidence`, `/api/v1/pharmacogenomics/interpret`, and `/api/v1/prediction/status`.

To write reproducible source-shaped processed files, run `python scripts/prepare_data.py`. Outputs go to the existing `data/processed/` directory and are ignored by Git. Existing outputs are protected; use `--force` only to replace generated outputs. To fetch an API snapshot, use `python scripts/fetch_pgx_data.py <endpoint> --output data/processed/api_snapshot.json --param key=value`; this command refuses existing outputs unless `--force` is supplied and never writes into `data/raw/`.

## Data and limitations

The input snapshots are ClinPGx/PharmGKB exports listed in the local manifest. Confirm current ClinPGx attribution, license, and redistribution terms before sharing data. Raw reference data are ignored by Git and should not be committed. The code currently surfaces source rows without applying allele-function mappings. A missing match is not a clinical negative. Drug lookup uses exact names and aliases available in local ClinPGx chemical/drug records; unmatched names remain unmatched rather than being guessed.

The manifest documents that CYP3A4-specific pharmacogene mappings were not supplied; CYP3A5 data must not be used as a substitute. CYP2C9, CYP2C19, and CYP2D6 workbook sheets are preserved as source matrices rather than interpreted automatically. No suitable patient-level labelled dataset is established, so supervised outcome prediction and SHAP remain future work.

## Environment variables

- `CLINPGX_BASE_URL`: existing ClinPGx API client base URL (optional).
- `GEMINI_API_KEY`: reserved for optional future explanation functionality; not used by the current MVP.
- `DRUGBANK_API_KEY`: reserved by existing project configuration; not used by the local evidence workflow.
- `RUN_CLINPGX_INTEGRATION=1`: opt-in for live ClinPGx API smoke tests.

Never place credentials in source files or commit `.env` files.
