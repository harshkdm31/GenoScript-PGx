# GenoScript-PGx — viva guide

A short guide to explaining the system, its code and its limits. Every number below comes from the local data snapshot and the recorded training run.

## 1. One-sentence summary

GenoScript-PGx takes a gene, a drug and optionally a star-allele diplotype. It retrieves matching ClinPGx evidence records from a hash-verified local snapshot, looks up the CPIC phenotype for the diplotype in the source table, and shows everything with source IDs, rows and uncertainty. A separate research-only model predicts in-vitro cisplatin sensitivity of cancer cell lines. It is decision support for review by a clinician, not a prescribing system.

## 2. Architecture (request flow)

```
Streamlit (app/streamlit_app.py)        FastAPI (api/main.py, api/routes/*)
                 \                      /
          src/recommendation/engine.py :: interpret_request()
             |            |               |                 |
   src/pgx/knowledge.py   src/pgx/        src/pgx/          src/drugs/
   load_local_evidence    diplotypes.py   guidelines.py     drug_data.py
   (+ src/rag/retriever)  translate_      CPIC pair index   ClinPGx drug /
   exact gene+drug match  diplotype()     + drug labels     chemical lookup
             |
   src/data/manifest.py -> SHA-256 check of every source file
   src/data/tabular.py  -> streams TSV rows, keeps row numbers and raw values
   src/data/workbooks.py-> reads Excel sheets as raw matrices

Optional, user-triggered:  src/gemini/client.py  (verified source-fact notes)
Separate research model:   src/features/engineering.py -> src/models/train.py
                           -> src/models/registry.py / predict.py
                           -> src/explainability/shap_explainer.py (TreeSHAP)
```

Both the UI and the API call the same `interpret_request()`, so the two interfaces can never give different answers.

## 3. Module by module

| Module | What it does | Why it matters |
|---|---|---|
| `src/data/manifest.py` | Loads `dataset_manifest.json` (48 entries), resolves paths safely inside the repo and verifies each file's SHA-256 | Results are reproducible, and a changed or missing file is refused instead of silently used |
| `src/data/tabular.py` | Streams TSV/CSV rows with their source row numbers; values stay strings | IDs like `PA126` and tokens like `n/a` are never coerced or lost |
| `src/data/validation.py` | Counts exact duplicates (without deleting them) and checks foreign keys | Data-quality problems are reported, not hidden |
| `src/data/workbooks.py` | Reads Excel sheets as raw cell matrices | No assumptions about workbook layout |
| `src/pgx/knowledge.py` | Builds the evidence corpus (variant-drug, variant-phenotype, functional and summary annotations, CPIC pair index, drug labels, relationships) | Each record keeps its ClinPGx ID, source file, row and raw fields |
| `src/rag/retriever.py` | Deterministic exact gene + drug matching over that corpus | "Retrieval" here is exact matching, not vector search, so it is fully auditable |
| `src/pgx/diplotypes.py` | Exact lookup of a diplotype in the CPIC `Diplotype_Phenotype_Table` for CYP2C9/2C19/2D6 | Turns `*2/*2` into "CYP2C19 Poor Metabolizer" using only the source table, with the row number |
| `src/pgx/guidelines.py` | Returns CPIC pair-index and drug-label rows for the pair | Gives guideline level and links, not reconstructed dosing text |
| `src/recommendation/engine.py` | Combines evidence status, guideline status and the diplotype lookup into one result | Keeps **reference evidence status** separate from **patient interpretation status** |
| `src/gemini/client.py` | Asks Gemini to choose up to 6 exact field values from the supplied records, then verifies every ID and value locally | Gemini cannot invent evidence: any mismatch suppresses the whole output |
| `src/features/engineering.py` | Joins GDSC2 cisplatin LN_IC50 with Sanger RNA-seq by exact Sanger model ID | Builds the real, measured ML dataset |
| `src/models/train.py` | Grouped split, grouped CV, Ridge / Random Forest / optional XGBoost, writes artifact and registry | Prevents cell-line leakage; metrics come from real runs |
| `src/explainability/shap_explainer.py` | TreeSHAP for the Random Forest on held-out cell lines; separately lists which evidence records drove the evidence status | SHAP explains the model, not biology |

## 4. Status labels you will see

- Evidence status: `supported` (matching ClinPGx records), `indeterminate` (only an ambiguous/non-positive relationship row), `unsupported` (no matching record **in this snapshot**, which is not proof that no evidence exists anywhere).
- Patient interpretation: `not_assessed` (no genotype entered), `phenotype_translated` (the source table maps the diplotype), `indeterminate` (source row says Indeterminate, diplotype not listed, input not a star-allele diplotype, or gene has no table).

## 5. Demonstration script (verified against the data)

| Input | Expected result |
|---|---|
| CYP2C9 + warfarin + `*1/*3` | 468 evidence records; diplotype table row 4 → CYP2C9 Intermediate Metabolizer, activity score 1.0 |
| CYP2C19 + clopidogrel + `*2/*2` | 430 records, 6 guideline/label rows; row 38 → CYP2C19 Poor Metabolizer (activity score `n/a` in source) |
| CYP2D6 + codeine + `*1/*4` | 69 records, 5 guideline/label rows; row 10 → CYP2D6 Intermediate Metabolizer, activity score 1.0 |
| CYP999 + not-a-clinpgx-drug | No matching record in this dataset; handled without error |
| Optional: CYP3A4 + tacrolimus + `*1/*22` | 131 evidence records, but the diplotype is not translated (no CYP3A4 table) |

Synthetic demonstration inputs only, not patient records.

## 6. ML: what to say

- **Task:** predict GDSC2 in-vitro cisplatin `LN_IC50` (natural-log IC50) from baseline gene expression in cancer cell lines. One row = one Sanger cell model.
- **Data:** 302 matched cell lines, 37,279 gene features; repeated curves are summarized by the median.
- **Leakage control:** 80/20 `GroupShuffleSplit` by Sanger model ID; 5-fold `GroupKFold` CV on training only; imputation, log1p, feature selection (30 genes) and scaling are fitted inside each fold through a scikit-learn `Pipeline`.
- **Why regression metrics:** the target is continuous, so MAE, RMSE and R² are used. Thresholding it into classes to report accuracy/F1/ROC-AUC would throw away information and invent a cut-off.
- **Results (61 held-out cell lines):** Ridge R² 0.396, Random Forest 0.385, XGBoost 0.357; CV R² 0.299 / 0.344 / 0.317. No model clearly wins. An R² of about 0.35–0.4 from expression alone is modest and realistic.
- **Why not patient prediction:** ClinPGx annotations are literature associations, not individual patients with measured outcomes. Training on them would produce fabricated labels.

## 7. Likely questions

- *Why not use Gemini to interpret the genotype?* Interpretation must be deterministic and traceable. Gemini only picks exact source values, and the code verifies them.
- *What does "activity score n/a" mean for CYP2C19?* The CPIC table does not use activity scores for CYP2C19; the system shows the source value rather than computing one.
- *Why can't CYP2D6 alleles be split?* CYP2D6 has gene duplications (`x2`, `x≥3`) and hybrid/tandem alleles (`*13+*2`). Splitting them naïvely would assign the wrong function, so the whole string must match the table.
- *What if the user's phenotype disagrees with the genotype?* The table value is shown and the conflict is listed under uncertainties for clinical review.
- *What is SHAP showing?* How much each selected gene's expression pushed this Random Forest's prediction up or down. It is not causal and not clinical evidence.
- *How do you know the data wasn't changed?* Every file is SHA-256 checked against the manifest before use.

## 8. Known limitations (say these before you are asked)

- No patient-level outcome model; the ML component is preclinical and cell-line-specific.
- Phenotype lookup only. No drug-specific dosing recommendation text is generated.
- CYP3A4 diplotypes are not translated; rsID-level genotypes are not translated.
- "Limited" or "Conflicting" evidence grading is not implemented; evidence is reported as supported, indeterminate or not found.
- Gemini was tested with mocked responses; a live request needs a valid personal API key.
- DrugBank and ABDM are not integrated; ClinPGx is the only knowledge source.
- Local snapshot of ClinPGx; counts reflect this snapshot, not live ClinPGx.
