# Methodology

## Source integrity and ingestion

The pipeline validates the JSON manifest, resolves each source path within the repository root, verifies declared SHA-256 checksums, and streams tabular records. CSV/TSV values stay strings and source data-row numbers are retained. Excel sheets are inspected without flattening transposed matrices. Raw files are read-only inputs.

The preparation step selects only manifest entries marked `canonical_ingestion`. It writes source-specific JSONL records and an audit report. Exact duplicate records remain in output and are counted. Foreign keys are checked for selected relationships; the current report recorded 592,816 records, 3,120 extra exact duplicate instances, and zero unresolved references for 87,832 checked references in the prepared local snapshot. These counts describe this local snapshot, not a permanent ClinPGx total.

## Evidence retrieval and interpretation boundary

Queries use exact normalized gene symbols and drug/chemical names, with explicit splitting only for known list separators in source display fields. Matches are ordered with the CPIC pair index and summary records first. Returned records retain the ClinPGx identifier, source file, source row, citation fields, and raw fields. If only an ambiguous/non-positive relationship row exists, the result is indeterminate. No match means no matching row was found in the loaded local bundle; it is not proof of global evidence absence.

The shared recommendation function separates **reference evidence status** from **patient interpretation status**. Reference evidence may be found while patient interpretation remains not assessed (no genotype/phenotype) or indeterminate (patient genetic data supplied). There is no star-allele parsing, gene-specific diplotype translation, activity-score calculation, or dose recommendation in the current MVP. A clinician must review the evidence.

## API, UI, and optional AI

FastAPI and Streamlit call the same interpretation service, which uses local knowledge, drug metadata, guideline index rows, and exact-match retrieval. Gemini generation is disabled until generated claims can be verified against source records; the app reports the unavailable state without changing structured status.

## Genotype-to-phenotype lookup

For CYP2C9, CYP2C19 and CYP2D6 the `Diplotypes` worksheet of each ClinPGx/CPIC `Diplotype_Phenotype_Table` workbook is indexed by its exact diplotype string. User input is only trimmed, stripped of a leading gene symbol and has `>=` written as the source's `≥`. If no exact match exists, the reversed allele order is tried once because the source lists each unordered pair in one orientation. The activity score, phenotype and EHR priority strings are returned verbatim with the source file and worksheet row. No activity score is computed, CYP2D6 tandem/hybrid (`+`) and copy-number (`x2`, `x≥3`) alleles are never split, and source `Indeterminate` rows stay indeterminate. CYP3A4 has no table and is not translated. The phenotype is a lookup result, not a drug-specific recommendation.

## ML and evaluation

No supervised model is trained on ClinPGx annotations, because they are not participant-level response labels. A separate research-only task predicts GDSC2 in-vitro cisplatin `LN_IC50` from Sanger RNA-seq FPKM in cancer cell lines (302 matched cell models after median aggregation of repeated curves). An 80/20 `GroupShuffleSplit` by Sanger model ID creates the holdout; five-fold `GroupKFold` cross-validation runs on the training part only. log1p, median imputation, `f_regression` selection of 30 genes and scaling (Ridge) are fitted inside each fold. Ridge (alpha 10), Random Forest (250 trees, depth 6) and optional XGBoost (300 trees, depth 3, learning rate 0.05) use fixed settings with no tuning on the holdout. Metrics are MAE, RMSE and R² because the target is continuous; it is not converted into classes. TreeSHAP explains the Random Forest on held-out cell lines and describes model behaviour, not causation.
