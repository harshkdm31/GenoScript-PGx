# GenoScript-PGx — implementation report

Date: 23 December 2026. Branch: `pbl3-final-development`.

## 1. Repository state found at the start

Nothing was restored or reverted; the backup was left untouched.

| Item | Finding |
|---|---|
| HEAD on arrival | `recovery/original-pgx-dataset-pipeline` at `48cdb7d` |
| Development branch | `feature/pgx-dataset-pipeline` at `729b27f`, seven commits ahead of `48cdb7d` |
| `origin/main` | `fb8762c`, behind the development branch |
| Remote branches | Could not be listed: no GitHub credentials in this environment |
| Uncommitted changes on the recovery branch | 12 files, all CRLF-only (`git diff --ignore-cr-at-eol` was empty). Saved as `stash@{0}`, not discarded |
| `_pre_restore_backup_20261221/` | Exists. Held **Codex's uncommitted work**: 18 files differing from `729b27f`, including a 31 KB `app/streamlit_app.py`, 18 KB `src/gemini/client.py`, 14 KB `src/models/train.py`, plus `src/pgx/knowledge.py`, `tests/test_models.py`, `tests/test_app_workflow.py` and `.streamlit/config.toml`, which were not in the repository at all |
| `GenoScript-PGx-step31-implementation.zip` | Dated 13 October 2026, 84 entries, mostly 0-byte placeholder files. **Older and emptier** than both the backup and the development branch. Not used; left in place |
| Branch comparison | All six Codex milestone branches were already contained in `feature/pgx-dataset-pipeline`; none held unique work |

**Conclusion:** the backup was newer than the branch tip for those 18 files. Work continued from `729b27f` plus the backup's uncommitted files, on a new branch `pbl3-final-development`.

## 2. What was done

1. Created `pbl3-final-development` from `729b27f` and committed Codex's uncommitted work in 10 coherent commits.
2. Added a source-backed diplotype-to-phenotype lookup and connected it to the shared engine, the API and the UI.
3. Added XGBoost to the research model comparison and retrained on the real GDSC data.
4. Fixed Gemini key-error detection and added a model-listing helper.
5. Fixed a Streamlit import bug, applied the specified palette, updated docs and wrote a viva guide.
6. Redesigned the interface around metrics, charts and progressive disclosure, and removed repeated work from the hot paths.

## 3. Files changed

New: `src/pgx/diplotypes.py`, `tests/test_diplotypes.py`, `docs/viva-guide.md`, `docs/implementation-report.md`.

Changed again during the interface pass: `app/streamlit_app.py` (585 to 802 lines), `src/pgx/guidelines.py`, `src/recommendation/engine.py`, `src/pgx/clinpgx_client.py`, `src/models/train.py`, `tests/test_app_workflow.py`, `tests/test_knowledge.py`.

Changed: `app/streamlit_app.py`, `api/schemas.py`, `src/recommendation/engine.py`, `src/models/train.py`, `src/models/predict.py`, `src/gemini/client.py`, `.streamlit/config.toml`, `.env.example`, `requirements.txt`, `README.md`, `docs/requirements.md`, `docs/methodology.md`, `docs/roadmap.md`, `docs/data-sources.md`, and the tests `test_api.py`, `test_knowledge.py`, `test_models.py`, `test_app_workflow.py`.

Brought in from the backup: `src/features/engineering.py`, `src/models/registry.py`, `src/explainability/shap_explainer.py`, `src/pgx/knowledge.py` and the three test files above.

## 4. Completed features

- **Diplotype-to-phenotype lookup.** Exact lookup in the ClinPGx/CPIC `Diplotype_Phenotype_Table` for CYP2C9 (2,850 rows), CYP2C19 (666) and CYP2D6 (16,836). Returns the source phenotype, activity score and EHR priority verbatim with file, sheet and row. Reversed allele order is tried once and flagged. `Indeterminate` rows stay indeterminate, CYP2D6 `x2`/`x≥3`/`+` alleles are matched whole and never split, unlisted diplotypes and unsupported genes are not inferred, and a user-supplied phenotype that disagrees with the table is flagged rather than overwritten.
- **XGBoost comparison** on the GDSC cisplatin regression, with the same grouped split and fold-internal preprocessing. Optional: if `xgboost` is absent, it is skipped and recorded as skipped.
- **Gemini configuration.** HTTP 400 `API_KEY_INVALID` is now reported as an authentication error rather than a generic request error; `python -m src.gemini.client --list-models` lists the model IDs a key can actually call.
- **Streamlit fix.** The app previously failed with `ModuleNotFoundError: No module named 'src'` unless launched from the project root; the project root is now added to `sys.path`.
- **Theme** set to the specified palette (navy `#17364D`, teal `#176B70`, background `#F4F7FA`, secondary `#EAF0F4`, text `#263746`), with primary buttons covered for both current and older Streamlit button names.
- **Documentation**: README, requirements, methodology, roadmap, data sources, plus a new viva guide.
- **Interface redesign.** Each page now leads with a metric row and supporting visual, with technical detail behind expanders: metric tiles and a gene-coverage chart on Overview; inputs grouped into gene and drug columns; one evidence table with a single record inspector in place of up to twenty-five per-row expanders, and columns dropped when empty for every visible row; grouped error and R² charts in place of a seven-column model table. The About page previously claimed that genotype is never translated, which stopped being true when the diplotype lookup was added; it has been corrected.
- **Performance.** The 34,418-record corpus is parsed once per session instead of on every Streamlit rerun (0.7-1.6 s each), and gene, drug and gene-count facets are derived in one cached pass. `interpret_request` scanned the corpus twice for the same gene and drug; the guideline lookup now reuses the retrieval result, saving about 80 ms per analysis and selecting identical rows, which a test asserts.
- **Dead code removed**: two unused imports and an unused duplicate base-URL constant in `clinpgx_client.py`, one unused import in `train.py`, four deprecated `use_container_width` arguments, and four duplicated link-column table configurations replaced by one helper.

## 5. Not completed

- No live Gemini API call was made; the key must be replaced and tested locally. Gemini paths are covered by mocked tests only.
- CYP3A4 diplotype translation (no source table). CYP3A4 reference evidence is still retrieved.
- rsID/variant-level genotype translation; "Limited" and "Conflicting" evidence grades; vector retrieval; lab-report extraction; DrugBank and ABDM; online deployment.
- Nothing has been run inside the project's own `.venv`, which still lacks `scikit-learn`, `shap`, `xgboost`, `matplotlib` and `joblib`. All reported results come from a Linux workspace on Python 3.13 with scikit-learn 1.9.1.
- `app/streamlit_app.py` grew from 585 to 802 lines. Duplication fell, but the richer layout and its comments cost more lines than were saved; no compression was attempted at the expense of readability.
- One unit test imports `app/streamlit_app.py`, which executes the whole script and loads the corpus, so a test of a four-line helper takes about 1.7 s.

## 6. Model methodology and metrics

Task: GDSC2 in-vitro cisplatin `LN_IC50` from Sanger RNA-seq FPKM; 302 matched cell models, 37,279 gene features, 241 training and 61 held-out cell lines. 80/20 `GroupShuffleSplit` and 5-fold `GroupKFold` by Sanger model ID; log1p, median imputation, `f_regression` selection of 30 genes and scaling fitted inside each fold. Recorded run of 23 December 2026:

| Model | CV MAE | CV RMSE | CV R² | Holdout MAE | Holdout RMSE | Holdout R² |
|---|---:|---:|---:|---:|---:|---:|
| Ridge | 1.167 ± 0.066 | 1.408 ± 0.106 | 0.299 ± 0.086 | 1.224 | 1.479 | 0.396 |
| Random Forest | 1.113 ± 0.065 | 1.362 ± 0.088 | 0.344 ± 0.062 | 1.205 | 1.492 | 0.385 |
| XGBoost | 1.145 ± 0.044 | 1.389 ± 0.038 | 0.317 ± 0.057 | 1.245 | 1.526 | 0.357 |

Retraining reproduced the Ridge figures to six decimal places. The Random Forest figures differ from the pre-XGBoost run in the fourth decimal (holdout MAE 1.204414 against 1.204665, R² 0.385674 against 0.385322) despite a fixed seed, most likely because that run used a different scikit-learn version; an earlier draft of this report wrongly called them identical. XGBoost did not outperform either. No model is declared the winner. SHAP status: TreeSHAP computed for the Random Forest on held-out cell lines, with a summary plot and per-cell-line contributions; it is labelled as model behaviour, not causation or clinical evidence.

## 7. Verified demonstration cases

| Input | Result |
|---|---|
| CYP2C9 + warfarin + `*1/*3` | 468 records, 1 guideline row; row 4 → CYP2C9 Intermediate Metabolizer (activity score 1.0) |
| CYP2C19 + clopidogrel + `*2/*2` | 430 records, 6 guideline/label rows; row 38 → CYP2C19 Poor Metabolizer (activity score `n/a`) |
| CYP2D6 + codeine + `*1/*4` | 69 records, 5 guideline/label rows; row 10 → CYP2D6 Intermediate Metabolizer (activity score 1.0) |
| CYP3A4 + tacrolimus + `*1/*22` | 131 evidence records; diplotype not translated (no source table) |
| CYP999 + not-a-clinpgx-drug | No matching record in this dataset; no error |

34,418 normalized evidence records load from the local snapshot.

## 8. Tests

```
python -m pytest tests -q --import-mode=importlib -p no:cacheprovider
```

Result: **111 passed, 4 skipped**, in about 20 s (the 4 skips are the live ClinPGx API tests, which need `RUN_CLINPGX_INTEGRATION=1`). Baseline before this work was 36 tests. `git diff --check` is clean.

Tests were run on Python 3.13 in a Linux workspace holding an exact copy of the repository, with the large data files verified by SHA-256 against the originals. They have not yet been run inside the project's own `.venv`, which is missing `scikit-learn`, `shap`, `xgboost`, `matplotlib` and `joblib`.

## 9. Running the project

```powershell
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest .\tests -q --import-mode=importlib -p no:cacheprovider
python -m src.models.train          # retrain so XGBoost appears in the registry
streamlit run app/streamlit_app.py
uvicorn api.main:app --reload       # optional API
```

## 10. Commits and branches

32 commits on `pbl3-final-development` on top of `729b27f`; 40 commits ahead of `origin/main`. Conventional commit messages throughout; no empty or artificial commits. Branches prepared for stacked pull requests:

| Branch | Tip | Proposed PR |
|---|---|---|
| `pr1/research-model-and-gemini-restore` | `10f2e12` | PR 1 into `main` — ingestion, knowledge layer, research model, SHAP, Gemini, UI |
| `pr2/diplotype-interpretation` | `b43482e` | PR 2 into `pr1` — diplotype lookup, engine, API, UI |
| `pr3/xgboost-and-model-comparison` | `e48241a` | PR 3 into `pr2` — XGBoost and model comparison |
| `pr4/gemini-config-docs-and-ui` | `5a048d6` | PR 4 into `pr3` — Gemini config, docs, viva guide, theme |
| `pr5/ui-refinement-and-performance` | branch tip | PR 5 into `pr4` — interface redesign, caching, dead-code removal |

All branches above were pushed from the author's own terminal. No PR URLs are recorded here, because pull requests are opened through the GitHub web interface after pushing.

## 11. Safety and data handling

No credentials were committed: `.env.example` carries no key, `.env` is untracked, and no raw data, backup or temporary file entered the history. The backup folder and the stash were preserved. No `git reset --hard`, `git clean`, force-push or bulk deletion was run. One temporary folder created during this work (`data/raw/_transfer_chunks/`) was removed; it was never tracked.
