# GenoScript-PGx — Step 31 Source-to-Schema Specification

**Status:** v1.0 implementation specification, based on the uploaded ClinPGx TSV exports and pharmacogene workbooks audited on 2026-10-12. First-pass manifest, TSV/CSV, workbook-inspection, path/hash, and generic relationship-validation adapters are implemented. Worksheet-role-specific biological normalization and full cross-file validation remain subsequent tasks.

## 1. Scope and non-goals

Build a source-faithful pharmacogenomic knowledge layer from ClinPGx exports. Keep raw files immutable and separate from normalized tables. Preserve source IDs, source labels, provenance and raw records. This specification does **not** define a patient-response training set: none of the audited files is an obvious row-level patient/sample dataset with measured drug exposure and patient outcome.

The workbook inventory contains CYP2C9, CYP2C19, and CYP2D6 workbooks. The user confirms that the pharmacogene listing includes **CYP3A5, not CYP3A4**. Do not treat CYP3A5 resources as CYP3A4 substitutes. CYP3A4 remains valid in the broad gene/annotation reference layer, but CYP3A4 allele-function/diplotype/phenotype mappings remain explicitly unavailable until an appropriate resource is independently verified.

## 2. Directory contract

```text
data/
  raw/
    clinpgx/          # original TSV snapshots; not committed by default
    pharmacogenes/    # original XLSX snapshots; not committed by default
  interim/            # parsed but source-shaped records, optional
  processed/          # normalized records, generated and reproducible
  manifests/
    dataset_manifest.json
    dataset_manifest.csv
src/
  ...                 # integrate adapters into the existing repository layout
```

Do not rename or overwrite raw snapshots. The manifest records both canonical and observed filenames where the uploaded name had a `[1]` suffix. Exact direct download URLs and original per-file download timestamps were not captured; do not fabricate them. Update provenance on the next controlled download.

## 3. Cross-cutting data rules

1. Treat all source identifiers as **strings**, including numeric-looking identifiers. Never parse them as integers.
2. Preserve raw source rows/objects alongside normalized fields. Every normalized record should carry `source_name`, `source_file`, `source_record_id` when available, `retrieved_at`/snapshot metadata, and a stable provenance pointer (row number or worksheet/cell coordinates).
3. Keep `null`/empty string, literal `n/a`, `--`, `unknown`, `indeterminate`, `false`, numeric `0`, `not associated`, and `ambiguous` distinct. No blanket truthiness conversion.
4. Do not deduplicate raw data. A normalized canonical view may collapse exact duplicate rows only when a named policy says so and duplicate counts/provenance remain observable.
5. Do not derive a gene, drug, genotype, phenotype, response, or recommendation from a free-text sentence unless a separate versioned extraction rule is approved and tested. Keep extracted assertions distinct from source-authored structured fields.
6. Keep evidence/guideline strength, allele function, phenotype, association status, and patient response as different concepts.
7. Never treat study-level case/control counts, odds ratios, frequencies, estimated diplotype frequencies, or aggregate statistics as individual patient records.
8. Keep licensing/provenance in the manifest. ClinPGx currently states CC BY-SA 4.0; verify terms per resource, especially PharmVar-derived content, before redistributing.

## 4. Canonical entity and relationship schemas

The names below are logical schemas, not a mandate to flatten the source into one table. Keep source-shaped tables and explicit bridges.

### 4.1 `gene`
- **Source:** `genes.tsv`; ClinPGx API gene records can supplement only through a separate, versioned acquisition adapter.
- **Primary key:** `clinpgx_id: string` (source accession ID).
- **Fields:** `symbol`, `name`, `object_class`, `build_version`, `chromosome`, `chromosome_start`, `chromosome_stop`, `strand`, `cytoband_start`, `cytoband_stop`, `alt_names_raw`, `external_ids_raw`, `raw_record`.
- **Rules:** retain genomic build and coordinates as supplied; no coordinate harmonization without a separate liftover stage. Preserve absent symbol/name fields.

### 4.2 `variant`
- **Source:** `variants.tsv` and, where needed, variant records from annotation sources.
- **Primary key:** source variant `id` as string.
- **Fields:** `name`, `symbol`, `object_class`, `type`, `location_raw`, `alternate_locations_raw`, `related_gene_refs_raw`, `clinical_significance`, `change_classification`, `raw_record`.
- **Rules:** missing gene references stay missing; do not infer gene links from variant names.

### 4.3 `chemical` and `drug`
- **Sources:** `chemicals.tsv` canonical broad chemical master; `drugs.tsv` a drug-focused view/subset.
- **Primary key:** ClinPGx chemical accession ID as string.
- **Fields:** `name`, `symbol`, `object_class`, `types_raw`, `alternate_names_raw`, `linkouts_raw`, `raw_record`.
- **Rules:** keep the two source tables distinct. Validate that every drug-view ID resolves to `chemical`; do not discard the extra chemical records.

### 4.4 `phenotype`
- **Source:** `phenotypes.tsv`.
- **Primary key:** source phenotype accession ID as string.
- **Fields:** source display name, object class/type if present, all source columns, raw record.
- **Rules:** display names are not keys; duplicate display names may be valid.

### 4.5 `entity_relationship`
- **Source:** `relationships.tsv`.
- **Logical fields:** `relationship_id` if source supplies it; `obj1_id`, `obj1_name`, `obj1_type`, `obj2_id`, `obj2_name`, `obj2_type`, `relationship_type`, `associated_raw`, `pk_raw`, `pd_raw`, `pmids_raw`, `raw_record`.
- **Rules:** preserve directed object order and relationship type. Do not collapse `ambiguous`, `not associated`, blanks, or source-specific strings. Blank PK/PD fields are missing, not negative evidence.

### 4.6 Variant annotation subtypes
- **Sources:** `var_drug_ann.tsv`, `var_pheno_ann.tsv`, `var_fa_ann.tsv`.
- **Primary key:** annotation ID within the source family; retain `annotation_family` to avoid accidental cross-family assumptions.
- **Common fields:** `annotation_id`, `variant_ref`, `gene_ref`, `chemical_ref`, `phenotype_ref`, `evidence_level_raw`, `sentence_raw`, `study_ref` where present, all family-specific fields, `raw_record`.
- **Rules:** only map columns that actually exist in a given source. Do not require every subtype to have every common field. Keep raw column map and schema version.

### 4.7 `study_parameter`
- **Source:** `study_parameters.tsv`.
- **Primary key:** no global row key assumed; use a documented composite key only after checking source semantics, otherwise assign an ingestion surrogate while retaining all source values.
- **Fields:** `annotation_ref`, case/control counts, frequency, p-value, effect/ratio values, confidence interval, population, method and remaining source columns.
- **Rules:** statistics are study-level aggregates. Preserve string forms and numeric parse separately; invalid/missing parse must not overwrite raw values. Do not use as a patient-level ML target.

### 4.8 `summary_annotation` and child tables
- **Sources:** `summary_annotations.tsv`, `summary_ann_alleles.tsv`, `summary_ann_evidence.tsv`, `summary_ann_history.tsv`.
- **Parent key:** summary annotation ID as string.
- **Child relationship:** each child retains its source child row and a `summary_annotation_ref` foreign key.
- **Rules:** preserve one-to-many structure; evidence IDs are not globally unique; history entries are events, not noise. Parent-child joins must have zero orphan parent references for the supplied snapshot. Blank allele function stays blank.
- **Compact view:** `clinpgx-summary-annotations.tsv` is a 314-record subset/view, validation only, not a second independent corpus.

### 4.9 `drug_label_annotation` and `gene_label_bridge`
- **Sources:** `drugLabels.tsv`, `drugLabels.byGene.tsv`.
- **Label key:** label ID as string.
- **Bridge:** explode semicolon-separated label IDs into one row per `(gene_ref, label_ref)` while retaining original cell and source row.
- **Rules:** validate all bridge label IDs resolve. Compact `all-data.tsv` and `all-data_drug-label-annotations.tsv` are equivalent after sorting list-like cells; choose one for compact-view validation, never ingest both as independent labels.

### 4.10 `gene_drug_pair_evaluation`
- **Sources:** `cpic-genes-drugs.tsv` and `pharmgkb-gene-drug-pairs-2026-10-12.tsv`.
- **Natural identity:** gene-drug pair plus source/evaluation context; do not force one row per pair across both files.
- **Fields:** gene symbol, drug display name, guideline/evaluation source, CPIC level, ClinPGx evidence level, FDA-label status, CPIC/DPWG assessed flags and recommendation strings, publication IDs, source row.
- **Rules:** retain both sources because they are complementary. Keep `Yes`, `No`, `--`, and blanks distinct. Resolve display names to IDs only with a deterministic exact/curated mapping and record mapping provenance.

### 4.11 `guideline` and `actionable_gene_index`
- **Preferred guideline source:** structured ClinPGx API guideline annotation objects using the already-tested source client/normalizer; snapshot exports are secondary validation inputs.
- **Secondary source:** `guidelineAnnotationTable-all-data.tsv`, a compact human-readable view with bundled fields. Do not treat its free text as normalized gene/drug edges without an explicit parser and tests.
- **Actionable index:** `all-data_actionable-pharmacogenes.tsv` is discovery metadata, not a standalone clinical recommendation.
- **Exclude from direct structured ingestion:** `all-data_general-guidelines.tsv` because nested `Drugs`/`Genes` cells contain literal `[object Object]` values in this snapshot.

## 5. Pharmacogene workbook schemas

**Sources:** all worksheets in the CYP2C9, CYP2C19 and CYP2D6 workbooks. Do not use a single generic row parser for every sheet.

Represent each workbook/sheet with a worksheet manifest containing `workbook_name`, `gene_symbol`, `sheet_name`, `sheet_role`, `shape`, `header_or_matrix_orientation`, `source_notes`, `raw_sheet_rows`, and provenance. Preserve notes, methods, references, and change logs separately from data records.

- **Gene resource mappings:** row-based mapping table; preserve source namespace, code type and code.
- **CDS:** preserve source allele names, reference/build context, sequences, and source-defined fields; no sequence normalization in this stage.
- **Allele definition table:** transposed/wide matrix. Convert to long form only with a documented, tested orientation rule; preserve raw matrix and exact allele labels.
- **Allele functionality reference:** wide one-column-per-allele layout plus definitions/methods/notes. Normalize allele cells into a long `allele_function` table with one record per source allele × defined attribute, preserving source text and blank distinctions.
- **Diplotype–phenotype table:** source-defined mapping records. Preserve source allele/diplotype string and phenotype label exactly; no universal split of star alleles, especially for CYP2D6 copy-number/structural nomenclature. Preserve `indeterminate` and unknown outcomes.
- **Frequency table:** wide population/citation metadata followed by allele columns; distinguish population section/group rows from actual observations. Preserve source-reported frequency, method, population, citation, and whether values are observed or estimated. Do not use estimated diplotype frequencies as patient samples.
- **Phenotypes:** source-defined phenotype reference; do not infer a phenotype from a numeric score unless a source-specific mapping row explicitly defines it.
- **Metadata sheets:** preserve notes, methods, citations, release/change logs, and raw Excel serial dates; parse normalized dates into an additional field rather than replacing raw cell values.

No CYP3A4 workbook was present in the audited files. User reports CYP3A5 appears in the listing. Do not load CYP3A5 sheets under a CYP3A4 key, and do not manufacture CYP3A4 allele/diplotype mappings.

## 6. Validation contracts for the first ingestion release

### File and parsing checks
- Manifest entry exists for every source file selected for ingestion.
- Raw file hash matches the manifest snapshot hash when supplied.
- TSV row width equals header width; parse with UTF-8 BOM tolerance and tab delimiter.
- IDs are strings and are not converted to integers.
- Workbook ingestion enumerates all worksheets and records raw cell values, including hidden/metadata sheets when present.

### Entity and relationship checks
- Gene, variant, chemical, and phenotype IDs are unique within their master source where the audit says they should be.
- Every ID in `drugs.tsv` resolves to `chemicals.tsv`.
- Every summary child `summary_annotation_ref` resolves to `summary_annotations.tsv`.
- Every study parameter annotation reference resolves to one of the three annotation subtype tables; allow the audited 1,265 annotation IDs with no study-parameter row.
- Every label ID in the exploded gene-label bridge resolves to `drugLabels.tsv`.
- No claim that a display name is unique unless tested and documented.

### Semantic-preservation checks
- Literal `n/a`, `--`, `unknown`, `indeterminate`, `false`, numeric zero and empty values remain distinguishable.
- `associated`, `not associated`, and `ambiguous` remain distinct.
- Exact duplicate rows remain visible in raw ingestion and duplicate audit output.
- `all-data_general-guidelines.tsv` is rejected/skipped by default with a clear diagnostic.
- CYP3A5 resources never satisfy a CYP3A4-specific mapping requirement.
- No normalized table is marked patient-level or supervised-ML-ready without explicit evidence of participant-level genotype, drug exposure, and measured outcome fields.

## 7. Adapter boundary and implementation status

Adapters should be pure parsing/normalization functions as much as practical. The first-pass adapters are now implemented:

1. `src.data.tabular`: reads manifest-listed TSV/CSV files as strings, preserves source tokens, and rejects malformed row widths by default.
2. `src.pgx.annotations` and `src.pgx.clinpgx_client`: existing API normalizers/client remain the source for API records; do not duplicate them in file ingestion.
3. `src.data.workbooks`: enumerates all workbook worksheets and preserves raw cell matrices. Worksheet-role-specific parsers are not yet implemented; unknown layouts remain raw rather than being guessed.
4. `src.data.manifest`, `src.data.validation`, and `src.data.pipeline`: provide manifest/hash checks, unique-ID checks, foreign-key checks, and exact-duplicate reporting primitives. Cross-file validation orchestration remains to be added.
5. `scripts/audit_dataset_manifest.py`: reports missing files and hash mismatches. Processed-output writing and atomic multi-source orchestration remain future work.

Integrate these boundaries into the repository's existing package structure after inspecting the actual repo. Do not create parallel duplicate normalizers for Step 30's already-implemented ClinPGx API objects.

## 8. Open issue: supervised ML dataset

The audited exports are a curated knowledge/evidence corpus, not an identified participant-level outcome dataset. Keep ML training blocked until a real, licensed dataset with participant/sample-level genotype features, drug exposure, and measured response/toxicity is located, or formally revise the ML objective. Guideline evidence levels, allele function, phenotype mappings, and study-level associations are not substitutes for patient outcome labels.
