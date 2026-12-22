"""Streamlit interface for evidence-only GenoScript-PGx review."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
# `streamlit run app/streamlit_app.py` puts app/ (not the project root) on sys.path,
# so the project root must be added before importing the `src` package.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.explainability.shap_explainer import explain_evidence_contributions, explain_prediction
from src.gemini.client import explain_evidence, explanation_status
from src.models.registry import get_model_status, load_registered_model
from src.pgx.knowledge import load_local_evidence
from src.recommendation.engine import interpret_request

CUSTOM_OPTION = "Other / enter manually"
PAGE_SIZE = 25
DIPLOTYPE_GENES = ("CYP2C9", "CYP2C19", "CYP2D6")
MODEL_LABELS = {"ridge": "Ridge regression", "random_forest": "Random Forest", "xgboost": "XGBoost"}
# Statuses that may be shown with the positive (green) banner treatment.
POSITIVE_STATUSES = {"supported", "phenotype_translated", "mapped", "available"}
STATUS_LABELS = {
    "supported": "Reference evidence found",
    "indeterminate": "Evidence is indeterminate",
    "unsupported": "No matching record in this dataset",
    "not_assessed": "Not assessed",
    "phenotype_translated": "Phenotype from source table",
    "mapped": "Mapped in source table",
    "not_in_table": "Not listed in source table",
    "invalid_format": "Not a star-allele diplotype",
    "unsupported_gene": "No diplotype table for this gene",
    "table_unavailable": "Source table unavailable",
    "available": "Available",
    "unavailable": "Unavailable",
}
# Short forms used inside metric tiles, where the full sentence would wrap badly.
METRIC_STATUS_LABELS = {
    "supported": "Evidence found",
    "unsupported": "No match here",
    "not_assessed": "Not assessed",
    "phenotype_translated": "Phenotype mapped",
    "indeterminate": "Indeterminate",
}


# --------------------------------------------------------------------------
# Data loading. Streamlit re-runs this script on every interaction, so the
# manifest snapshots are parsed once and reused instead of on each rerun.
# --------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading local ClinPGx evidence...")
def _cached_local_evidence() -> list[dict[str, Any]]:
    """Return the manifest-declared evidence corpus, parsed once per session.

    ``cache_resource`` keeps one shared read-only list rather than copying
    ~34,000 records on every rerun. Nothing in the app mutates these records.
    """
    return load_local_evidence(ROOT)


def load_records(uploaded_file: Any) -> list[dict[str, Any]]:
    """Load local evidence or a normalized JSON bundle."""
    if uploaded_file is None:
        return _cached_local_evidence()
    payload = json.loads(uploaded_file.getvalue().decode("utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("annotations", [])
    if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
        raise ValueError("Evidence JSON must be a list of normalized annotation objects, or an object with an 'annotations' list.")
    return payload


def _record_genes(record: dict[str, Any]) -> set[str]:
    genes: set[str] = set()
    gene = record.get("gene")
    if isinstance(gene, dict) and gene.get("symbol"):
        genes.add(str(gene["symbol"]).strip().upper())
    for key in ("related_genes", "prescribing_genes"):
        for item in record.get(key, []) if isinstance(record.get(key), list) else []:
            if isinstance(item, dict) and item.get("symbol"):
                genes.add(str(item["symbol"]).strip().upper())
    location = record.get("location")
    if isinstance(location, dict):
        for item in location.get("genes", []):
            if isinstance(item, dict) and item.get("symbol"):
                genes.add(str(item["symbol"]).strip().upper())
    raw_gene = record.get("gene_symbol") or record.get("gene_symbols_raw")
    if isinstance(raw_gene, str):
        genes.update(part.strip().upper() for part in raw_gene.split(",") if part.strip())
    return genes


def _record_drugs(record: dict[str, Any]) -> set[str]:
    drugs: set[str] = set()
    chemical = record.get("chemical")
    if isinstance(chemical, dict) and chemical.get("name"):
        drugs.add(str(chemical["name"]).strip())
    for key in ("related_chemicals", "chemicals"):
        for item in record.get(key, []) if isinstance(record.get(key), list) else []:
            if isinstance(item, dict) and item.get("name"):
                drugs.add(str(item["name"]).strip())
    for key in ("drug_name", "drug_names_raw"):
        raw_drug = record.get(key)
        if isinstance(raw_drug, str):
            drugs.update(part.strip() for part in raw_drug.split(",") if part.strip())
    return {drug for drug in drugs if drug}


@st.cache_data(show_spinner=False)
def _corpus_facets(signature: str, _records: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize the loaded corpus in one pass, cached per evidence bundle.

    ``signature`` is the cache key; ``_records`` is excluded from hashing
    because the list itself is large and already identified by the signature.
    """
    genes: set[str] = set()
    drugs: set[str] = set()
    gene_counts: dict[str, int] = {}
    for record in _records:
        record_genes = _record_genes(record)
        genes |= record_genes
        drugs |= _record_drugs(record)
        for symbol in record_genes:
            gene_counts[symbol] = gene_counts.get(symbol, 0) + 1
    top_genes = dict(sorted(gene_counts.items(), key=lambda item: -item[1])[:10])
    return {
        "genes": sorted(genes),
        "drugs": sorted(drugs, key=str.casefold),
        "top_genes": top_genes,
        "record_count": len(_records),
    }


# --------------------------------------------------------------------------
# Small shared rendering helpers.
# --------------------------------------------------------------------------
def _status_label(value: str) -> str:
    return STATUS_LABELS.get(value, value.replace("_", " ").capitalize())


def _display_value(value: Any) -> str:
    if value is None or value == "":
        return "Not supplied"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _variant_label(raw: dict[str, Any]) -> str:
    for key in ("Variant", "Variant/Haplotype", "Variant/Haplotype Name", "Allele", "Alleles", "Haplotype"):
        if raw.get(key):
            return str(raw[key])
    return "Not specified in this record"


def _source_link(record: dict[str, Any]) -> str:
    url = record.get("source_url")
    return str(url) if isinstance(url, str) and url.startswith(("https://", "http://")) else ""


def _source_table(rows: list[dict[str, Any]], *, link_column: str = "Source link") -> None:
    """Render one source table. The link-column config lives here, not at every call site."""
    if not rows:
        return
    config = {link_column: st.column_config.LinkColumn("Source", display_text="Open")} if link_column in rows[0] else {}
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config=config)


EMPTY_CELL_VALUES = {"", "Not supplied", "Not specified in this record"}


def _without_empty_columns(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Drop columns that hold no value for any visible row, so tables stay narrow."""
    if not rows:
        return rows
    keep = [column for column in rows[0] if any(row.get(column) not in EMPTY_CELL_VALUES for row in rows)]
    return [{column: row[column] for column in keep} for row in rows]


def _status_banner(status: str) -> None:
    tone = " gs-positive" if status in POSITIVE_STATUSES else ""
    st.markdown(f'<div class="gs-status{tone}" role="status">{_status_label(status)}</div>', unsafe_allow_html=True)


def _metrics(items: list[tuple[str, Any]]) -> None:
    """Render a single row of metric tiles."""
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value)


def _record_inspector(records: list[dict[str, Any]], *, title: str, key: str) -> None:
    """One expander holding the raw source fields, instead of one expander per row."""
    if not records:
        return
    with st.expander(title):
        options = list(range(len(records)))
        chosen = st.selectbox(
            "Record", options, key=key,
            format_func=lambda index: _display_value(
                records[index].get("clinpgx_id") or f"source row {records[index].get('source_row_number')}"
            ),
        )
        record = records[chosen]
        url = _source_link(record)
        if url:
            st.markdown(f"[Open ClinPGx source record]({url})")
        st.json(record.get("raw") or {}, expanded=False)


# --------------------------------------------------------------------------
# Pages.
# --------------------------------------------------------------------------
def _render_overview(facets: dict[str, Any]) -> None:
    st.subheader("Overview")
    st.write(
        "GenoScript-PGx matches a gene and drug to ClinPGx source records, and translates a "
        "star-allele diplotype using the CPIC source tables. Every result keeps its source identifier and row."
    )
    _metrics([
        ("Evidence records", f"{facets['record_count']:,}"),
        ("Genes", f"{len(facets['genes']):,}"),
        ("Drugs", f"{len(facets['drugs']):,}"),
        ("Diplotype tables", str(len(DIPLOTYPE_GENES))),
    ])
    st.divider()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("**Genes with the most loaded evidence records**")
        top_genes = facets["top_genes"]
        if top_genes:
            st.bar_chart(
                pd.DataFrame({"Records": list(top_genes.values())}, index=list(top_genes.keys())),
                horizontal=True, color="#176B70", height=300,
            )
            st.caption("Record counts in this session's snapshot. A record may reference more than one gene.")
        else:
            st.caption("No records are loaded.")
    with right:
        st.markdown("**How an analysis runs**")
        st.markdown(
            "1. Choose a gene and a drug.\n"
            "2. Optionally add a star-allele diplotype.\n"
            "3. Matching ClinPGx records are retrieved.\n"
            "4. The diplotype is looked up in the CPIC table.\n"
            "5. Source rows and uncertainty are shown."
        )
        st.markdown("**Not provided**")
        st.markdown(
            "- Dose or prescribing recommendations.\n"
            "- Patient outcome prediction.\n"
            "- Diplotype translation outside "
            + ", ".join(DIPLOTYPE_GENES) + "."
        )
    with st.expander("Data sources and coverage"):
        st.write(
            "Reference evidence comes from local ClinPGx / PharmGKB manifest snapshots, verified by SHA-256 "
            "before use. Genotype-to-phenotype lookup uses the ClinPGx/CPIC Diplotype_Phenotype_Table workbooks "
            f"for {', '.join(DIPLOTYPE_GENES)}; no table was supplied for CYP3A4, so its diplotypes are not translated."
        )
        if facets["genes"]:
            st.caption("Example gene symbols in the loaded records: " + ", ".join(facets["genes"][:14]))
        st.caption("Reference evidence only. Clinician review is required.")


def _render_diplotype(translation: dict[str, Any] | None) -> None:
    """Show the deterministic source-table lookup exactly as the source states it."""
    if not translation:
        return
    status = translation.get("status") or "unknown"
    if status == "mapped":
        source = translation.get("source") or {}
        st.markdown(f"**Source phenotype:** {translation['phenotype']}")
        st.caption(
            f"Activity score as written in the source: {_display_value(translation.get('activity_score'))} · "
            f"matched {translation.get('matched_diplotype')} · "
            f"{Path(str(source.get('source_file'))).name}, row {source.get('source_row_number')}"
        )
    else:
        st.markdown(f"**Genotype-to-phenotype lookup:** {_status_label(status)}")
        st.caption(translation.get("message", ""))
    with st.expander("Diplotype lookup details"):
        rows = [
            ("Lookup status", _status_label(status)),
            ("Diplotype entered", _display_value(translation.get("input"))),
            ("Matched source diplotype", _display_value(translation.get("matched_diplotype"))),
            ("Source phenotype", _display_value(translation.get("phenotype"))),
            ("Source activity score", _display_value(translation.get("activity_score"))),
            ("Source EHR priority notation", _display_value(translation.get("ehr_priority"))),
        ]
        source = translation.get("source") or {}
        if source:
            rows.append(("Source", f"{source.get('source_file')} · sheet {source.get('sheet')} · row {source.get('source_row_number')}"))
        st.table({"Field": [label for label, _ in rows], "Value": [value for _, value in rows]})
        st.caption("Lookup only: values are copied from the source table. No activity score is calculated and no dose is recommended.")


def _render_result(result: dict[str, Any]) -> None:
    st.subheader("Analysis summary")
    _status_banner(result["evidence_status"])
    patient_status = result["patient_interpretation_status"]
    _metrics([
        ("Gene", result["gene"]),
        ("Drug", result["drug"]),
        ("Source records", f"{len(result['evidence']):,}"),
        ("Guideline records", str(len(result["guidelines"]))),
        ("Patient interpretation", METRIC_STATUS_LABELS.get(patient_status, _status_label(patient_status))),
    ])
    st.divider()
    translation = result.get("diplotype_translation")
    _render_diplotype(translation)
    if translation and translation.get("status") == "mapped":
        # The engine sentence repeats the phenotype shown above, so only its
        # safety clause is surfaced here; the full wording stays in the expander.
        st.caption("Source-table lookup only: no dose or drug-selection recommendation is made. Review the drug-specific guideline evidence with a clinician.")
    else:
        st.write(result["interpretation"])
    if result["uncertainties"]:
        st.markdown("**Uncertainty and limitations**")
        st.markdown("\n".join(f"- {note}" for note in result["uncertainties"]))
    with st.expander("Query and reference details"):
        drug_record = result.get("drug_record") or {}
        rows = [
            ("Genotype / star allele supplied", _display_value(result["genotype_provided"])),
            ("Phenotype supplied", _display_value(result["phenotype_provided"])),
            ("Retrieval method", _display_value(result["retrieval_method"])),
            ("Records examined", _display_value(result["retrieved_record_count"])),
            ("Guideline index status", _status_label(result["guideline_status"])),
            ("Interpretation", result["interpretation"]),
            ("Drug reference", f"{drug_record.get('name', 'Not matched')} · ClinPGx ID {drug_record.get('clinpgx_id') or 'not supplied'}"),
        ]
        st.table({"Field": [label for label, _ in rows], "Value": [value for _, value in rows]})
    st.caption(result["disclaimer"])


def _render_evidence(result: dict[str, Any]) -> None:
    evidence = result["evidence"]
    st.subheader("Variant and gene-drug annotations")
    if not evidence:
        st.info("There are no matching source records to display for this query.")
        return
    annotation_types = sorted({str(record.get("annotation_type") or "ClinPGx annotation") for record in evidence})
    filter_column, search_column = st.columns([1, 1], gap="medium")
    selected_type = filter_column.selectbox("Annotation type", ["All types", *annotation_types])
    query = search_column.text_input("Filter matching annotations", placeholder="Search ID, variant, association, or source")
    visible: list[tuple[dict[str, Any], dict[str, str]]] = []
    for record in evidence:
        raw = record.get("raw") if isinstance(record.get("raw"), dict) else {}
        row = {
            "Type": str(record.get("annotation_type") or "ClinPGx annotation"),
            "Annotation ID": _display_value(record.get("clinpgx_id")),
            "Variant / allele": _variant_label(raw),
            "Reported association": _display_value(record.get("association_raw")),
            "Source row": _display_value(record.get("source_row_number")),
            "Source link": _source_link(record),
        }
        type_matches = selected_type == "All types" or row["Type"] == selected_type
        if type_matches and (not query.strip() or query.strip().casefold() in " ".join(row.values()).casefold()):
            visible.append((record, row))
    if not visible:
        st.info("No annotation records match that filter.")
        return
    page_count = (len(visible) + PAGE_SIZE - 1) // PAGE_SIZE
    page = 1
    if page_count > 1:
        page = st.selectbox("Results page", list(range(1, page_count + 1)), format_func=lambda value: f"Page {value} of {page_count}")
    page_entries = visible[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    _source_table(_without_empty_columns([row for _, row in page_entries]))
    st.caption(f"Showing {len(page_entries)} of {len(visible)} matching records ({len(evidence):,} retrieved in total).")
    _record_inspector([record for record, _ in page_entries], title="Inspect original source fields", key="evidence_inspector")


def _render_guidelines(result: dict[str, Any]) -> None:
    st.subheader("Guideline and drug-label records")
    guidelines = result["guidelines"]
    if not guidelines:
        st.caption("No matching guideline or drug-label index records were returned for this pair.")
        return
    st.caption("Source index records. Their presence does not mean a patient-specific recommendation was assessed.")
    _source_table([{
        "Record type": _display_value(record.get("annotation_type")),
        "Name / guideline": _display_value(record.get("name")),
        "Evidence level": _display_value(record.get("evidence_level")),
        "ClinPGx ID": _display_value(record.get("clinpgx_id")),
        "Source row": _display_value(record.get("source_row_number")),
        "Source link": _source_link(record),
    } for record in guidelines])
    _record_inspector(guidelines, title="Inspect original guideline fields", key="guideline_inspector")


def _render_analysis(records: list[dict[str, Any]], facets: dict[str, Any], uploaded: Any) -> None:
    st.subheader("Pharmacogenomic analysis")
    if not records:
        st.warning("No evidence records are loaded. Restore the manifest-declared source data or upload a normalized evidence bundle.")
        return
    gene_options = ["Select a gene", *facets["genes"], CUSTOM_OPTION]
    drug_options = ["Select a drug", *facets["drugs"], CUSTOM_OPTION]
    existing_gene = st.session_state.get("analysis_gene")
    default_gene = existing_gene if existing_gene in gene_options else "Select a gene"
    existing_drug = st.session_state.get("analysis_drug")
    default_drug = existing_drug if existing_drug in drug_options else "Select a drug"
    with st.form("query"):
        gene_column, drug_column = st.columns(2, gap="large")
        with gene_column:
            st.markdown("**Gene and genotype**")
            gene_choice = st.selectbox("Gene", gene_options, index=gene_options.index(default_gene), help="Choices come from genes represented in the loaded evidence bundle.")
            custom_gene = st.text_input("Or enter a gene symbol", placeholder="For a gene not listed above")
            genotype = st.text_input(
                "Genotype / star allele (optional)",
                placeholder="e.g. *1/*3",
                help="Star-allele diplotype. Translated for " + ", ".join(DIPLOTYPE_GENES) + " only.",
            )
        with drug_column:
            st.markdown("**Drug and known phenotype**")
            drug_choice = st.selectbox("Drug", drug_options, index=drug_options.index(default_drug), help="Choices are based on drugs represented in the loaded evidence bundle.")
            custom_drug = st.text_input("Or enter a drug name", placeholder="For a drug not listed above")
            phenotype = st.text_input("Phenotype (optional)", placeholder="Enter a known phenotype, if available", help="Retained as user input and compared against the source table.")
        submitted = st.form_submit_button("Review evidence", type="primary", width="stretch")
    if submitted:
        st.session_state.pop("last_result", None)
        selected_gene = custom_gene.strip() if custom_gene.strip() else ("" if gene_choice in {"Select a gene", CUSTOM_OPTION} else gene_choice)
        drug = custom_drug.strip() if custom_drug.strip() else ("" if drug_choice in {"Select a drug", CUSTOM_OPTION} else drug_choice)
        if not selected_gene:
            st.error("Select a gene or enter a gene symbol.")
        elif not drug:
            st.error("Select a drug or enter a drug name.")
        else:
            result = interpret_request(
                selected_gene, drug, records=records, genotype=genotype, phenotype=phenotype,
                include_local_relationships=uploaded is None,
            )
            # Attach trust after the shared call so Streamlit remains compatible
            # with cached imports while preserving the upload verification gate.
            result["evidence_trusted"] = uploaded is None
            st.session_state["last_result"] = result
            st.session_state["analysis_gene"] = selected_gene
            st.session_state["analysis_drug"] = drug
    result = st.session_state.get("last_result")
    if result:
        st.divider()
        _render_result(result)
        st.divider()
        _render_evidence(result)
        st.divider()
        _render_guidelines(result)
        st.caption("Optional verified evidence notes and deterministic record contributions are available in the navigation.")


def _render_sources() -> None:
    st.subheader("Evidence sources")
    result = st.session_state.get("last_result")
    if not result:
        st.info("Run an analysis to inspect its source records here.")
        return
    st.write(f"Source records retrieved for **{result['gene']} · {result['drug']}**.")
    _metrics([
        ("Annotation records", f"{len(result['evidence']):,}"),
        ("Guideline records", str(len(result["guidelines"]))),
        ("Evidence status", METRIC_STATUS_LABELS.get(result["evidence_status"], _status_label(result["evidence_status"]))),
    ])
    st.divider()
    _render_evidence(result)
    st.divider()
    _render_guidelines(result)


def _render_ai_explanation() -> None:
    st.subheader("AI explanation")
    result = st.session_state.get("last_result")
    if not result:
        st.info("Run an analysis before requesting an explanation.")
        return
    st.write(
        "Gemini may select exact fields from the retrieved records. Every displayed sentence is assembled locally "
        "from a verified source value; free-form generated clinical claims are not displayed."
    )
    st.caption("Optional feature. The rest of the application works without a Gemini API key.")
    if st.button("Generate verified explanation", type="primary"):
        # The button itself is the generation control; analysis/status checks do not call Gemini.
        result["ai_explanation"] = explain_evidence(result)
        st.session_state["last_result"] = result
    explanation = result.get("ai_explanation") or explanation_status()
    st.divider()
    if not explanation.get("available"):
        st.info(explanation["reason"])
        st.markdown("**Application-generated summary (no AI involved)**")
        _render_result(result)
        return
    st.markdown("**Gemini-selected source facts**")
    st.markdown(explanation["text"])
    for claim in explanation["claims"]:
        citation = f"ClinPGx ID `{claim['clinpgx_id']}`"
        if claim.get("source_url"):
            citation = f"[{citation}]({claim['source_url']})"
        st.write(f"{claim['text']} {citation}")
    st.caption("Each statement above was checked against its cited local record before display.")


def _render_explainability() -> None:
    st.subheader("Explainability")
    result = st.session_state.get("last_result")
    shap_result = explain_prediction()
    if shap_result.get("status") == "unavailable" and get_model_status().get("available"):
        st.info("A research cell-line model is registered. Use Research Model Analysis for its separate SHAP explanation.")
    elif not shap_result.get("available"):
        st.info(f"SHAP is unavailable: {shap_result['reason']}")
    st.caption("ClinPGx evidence contributions below are deterministic record traceability, not SHAP values or a clinical score.")
    if not result:
        st.info("Run an analysis to inspect which source records contributed to its evidence status.")
        return
    details = explain_evidence_contributions(result)
    _metrics([
        ("Reference evidence", METRIC_STATUS_LABELS.get(details["evidence_status"], _status_label(details["evidence_status"]))),
        ("Patient interpretation", METRIC_STATUS_LABELS.get(details["patient_interpretation_status"], _status_label(details["patient_interpretation_status"]))),
        ("Contributing groups", str(len(details["annotation_groups"]))),
        ("Guideline records", str(len(details["guidelines"]))),
    ])
    st.write(details["explanation"])
    st.divider()
    st.markdown("**Retrieved annotation contributions**")
    if not details["annotation_groups"]:
        st.caption("No source annotation rows contributed to this result.")
    for group in details["annotation_groups"]:
        with st.expander(f"{group['annotation_type']} · {group['record_count']} record(s)"):
            _source_table([{
                "ClinPGx ID": _display_value(record["clinpgx_id"]),
                "Association": _display_value(record["association_raw"]),
                "Dataset": _display_value(record["source_dataset"]),
                "Source row": _display_value(record["source_row_number"]),
                "Source link": _source_link(record),
            } for record in group["records"]])
    st.markdown("**Guideline contributions**")
    if details["guidelines"]:
        _source_table([{
            "Record type": _display_value(row["annotation_type"]),
            "ClinPGx ID": _display_value(row["clinpgx_id"]),
            "Evidence level": _display_value(row["evidence_level"]),
            "Source link": _source_link(row),
        } for row in details["guidelines"]])
    else:
        st.caption("No guideline or drug-label index records were retrieved.")
    with st.expander("Patient information used"):
        st.write(f"Genotype provided: {'Yes' if details['genotype_provided'] else 'No'} · Phenotype provided: {'Yes' if details['phenotype_provided'] else 'No'}")
        st.write(f"Missing patient fields: {', '.join(details['missing_patient_fields']) if details['missing_patient_fields'] else 'None'}")
        st.write(details["patient_reason"])


def _render_ml_model_analysis() -> None:
    st.subheader("Research model analysis")
    st.warning("This is a preclinical cancer cell-line experiment. It does not predict patient response, interpret a patient's genotype, or recommend treatment or dose.")
    status = get_model_status()
    if not status.get("available"):
        st.info(status["reason"])
        st.caption("The deterministic ClinPGx evidence workflow remains independent and available under Pharmacogenomic Analysis.")
        return
    try:
        bundle = load_registered_model()
    except Exception as exc:
        st.error(f"The research model could not be loaded: {type(exc).__name__}. The ClinPGx evidence workflow is unaffected.")
        return
    metadata = bundle["metadata"]
    dataset = metadata["dataset"]
    evaluation = metadata["evaluation"]
    st.write(f"**Task:** estimate GDSC2 in-vitro {metadata['target']} for {dataset['drug']} from matched baseline Sanger RNA-seq in cancer cell lines.")
    _metrics([
        ("Cell models", f"{dataset['observations']:,}"),
        ("Gene features", f"{dataset['input_features']:,}"),
        ("Training lines", f"{metadata['train_observations']:,}"),
        ("Held-out lines", f"{metadata['test_observations']:,}"),
        ("CV folds", str(metadata["cv_folds"])),
    ])
    st.caption("Preprocessing and feature selection were fitted inside training folds of the grouped cross-validation. Entire Sanger model IDs were held out together.")
    st.divider()
    st.markdown("**Held-out performance**")
    labels = [MODEL_LABELS.get(name, name).replace(" regression", "") for name in evaluation]
    error_column, fit_column = st.columns(2, gap="large")
    with error_column:
        st.bar_chart(
            pd.DataFrame({
                "MAE": [report["test"]["mae"] for report in evaluation.values()],
                "RMSE": [report["test"]["rmse"] for report in evaluation.values()],
            }, index=labels),
            color=["#17364D", "#176B70"], height=260, stack=False,
        )
        st.caption("Prediction error in natural-log IC50 units. Lower is better.")
    with fit_column:
        st.bar_chart(
            pd.DataFrame({"R2": [report["test"]["r2"] for report in evaluation.values()]}, index=labels),
            color="#176B70", height=260,
        )
        st.caption("Proportion of held-out variance explained. Higher is better; R2 may be negative.")
    selected_model = st.selectbox("Selected model", list(evaluation), format_func=lambda value: MODEL_LABELS.get(value, value))
    selected_report = evaluation[selected_model]
    _metrics([
        ("Holdout MAE", f"{selected_report['test']['mae']:.3f}"),
        ("Holdout RMSE", f"{selected_report['test']['rmse']:.3f}"),
        ("Holdout R2", f"{selected_report['test']['r2']:.3f}"),
        ("CV R2 (mean)", f"{selected_report['cv']['r2']['mean']:.3f}"),
    ])
    with st.expander("Full cross-validation and holdout table"):
        st.dataframe(pd.DataFrame([{
            "Model": MODEL_LABELS.get(name, name),
            "CV MAE": f"{report['cv']['mae']['mean']:.3f} +/- {report['cv']['mae']['std']:.3f}",
            "CV RMSE": f"{report['cv']['rmse']['mean']:.3f} +/- {report['cv']['rmse']['std']:.3f}",
            "CV R2": f"{report['cv']['r2']['mean']:.3f} +/- {report['cv']['r2']['std']:.3f}",
            "Holdout MAE": f"{report['test']['mae']:.3f}",
            "Holdout RMSE": f"{report['test']['rmse']:.3f}",
            "Holdout R2": f"{report['test']['r2']:.3f}",
        } for name, report in evaluation.items()]), hide_index=True, width="stretch")
        st.caption("Values describe this held-out cell-line assay split only, not clinical performance.")
    shap_metadata = metadata.get("shap", {})
    plot_path = ROOT / "data" / "processed" / str(shap_metadata.get("plot") or "")
    st.divider()
    if selected_model == "random_forest" and plot_path.is_file():
        st.markdown("**Random Forest TreeSHAP**")
        st.caption("Global mean absolute SHAP contributions for held-out cell lines. These describe model behavior, not causal effects or ClinPGx evidence.")
        st.image(str(plot_path), width="stretch")
        summary = shap_metadata.get("summary", [])
        if summary:
            with st.expander("Mean absolute SHAP by gene feature"):
                st.dataframe(
                    pd.DataFrame(summary).rename(columns={"feature": "Gene feature", "mean_abs_shap": "Mean absolute SHAP"}),
                    hide_index=True, width="stretch",
                )
        explanations = shap_metadata.get("holdout_explanations", [])
        if explanations:
            with st.expander("Individual held-out cell-line explanation"):
                chosen = st.selectbox("Held-out cell model", [item["sample_id"] for item in explanations])
                detail = next(item for item in explanations if item["sample_id"] == chosen)
                _metrics([
                    ("Observed LN_IC50", f"{detail['actual_ln_ic50']:.3f}"),
                    ("Model estimate", f"{detail['predicted_ln_ic50']:.3f}"),
                ])
                st.dataframe(
                    pd.DataFrame(detail["contributions"]).rename(columns={
                        "feature": "Gene feature", "shap_value": "SHAP contribution", "feature_value": "Transformed expression",
                    }), hide_index=True, width="stretch",
                )
    elif selected_model != "random_forest":
        st.info("TreeSHAP is registered for the Random Forest model. Select Random Forest for its SHAP summary and held-out cell-line explanation.")
    for name, reason in metadata.get("skipped_models", {}).items():
        st.caption(f"{MODEL_LABELS.get(name, name)} was not trained in this run: {reason}")
    with st.expander("Data provenance and limitations"):
        st.write(
            "GDSC2 fitted dose-response and Cell Model Passports Sanger RNA-seq FPKM are joined by Sanger model ID. "
            "One row represents a cancer cell line measured against Cisplatin; repeated response curves per model are "
            "median-aggregated. GDSC permits research and educational use under the Sanger data-use policy; this app "
            "does not redistribute its files."
        )
        st.markdown("\n".join(f"- {limitation}" for limitation in metadata.get("limitations", [])))


def _render_about() -> None:
    st.subheader("About the project")
    st.write(
        "GenoScript-PGx is an academic pharmacogenomics decision-support demonstration. It retrieves explicit "
        "gene-drug evidence from ClinPGx reference data and preserves identifiers and source fields for review."
    )
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**What it does**")
        st.markdown(
            "- Exact gene and drug matching over local ClinPGx snapshots.\n"
            f"- Diplotype-to-phenotype lookup from the CPIC source tables for {', '.join(DIPLOTYPE_GENES)}.\n"
            "- Guideline and drug-label index retrieval.\n"
            "- Optional Gemini notes restricted to verified source values.\n"
            "- A separate research-only cell-line regression model with SHAP."
        )
    with right:
        st.markdown("**What it does not do**")
        st.markdown(
            "- Calculate activity scores or recommend doses.\n"
            "- Predict an individual patient's drug response.\n"
            "- Translate diplotypes for genes without a source table, including CYP3A4.\n"
            "- Translate rsID-level genotypes.\n"
            "- Treat ClinPGx annotations as patient outcome labels."
        )
    with st.expander("Architecture and data sources"):
        st.write(
            "Streamlit and FastAPI both call the same interpretation service in `src/recommendation/engine.py`, so "
            "the two interfaces cannot disagree. Evidence loading verifies each source file by SHA-256 against the "
            "dataset manifest. The research model uses GDSC2 dose-response joined to Sanger RNA-seq, with grouped "
            "splits by cell-line ID."
        )
    st.caption("Educational project only. Evidence must be reviewed by a qualified clinician before clinical use.")


st.set_page_config(page_title="GenoScript-PGx", layout="wide")
st.markdown("""
<style>
    :root {
        color-scheme: light;
        --gs-pale-green: #E7F2EC;
        --gs-teal: #176B70;
        --gs-deep-blue: #17364D;
        --gs-pale-cyan: #EAF0F4;
        --gs-icy-blue: #F4F7FA;
        --gs-body: #263746;
        --gs-muted: #526779;
        --gs-border: #DCE5EA;
        --gs-success: #287A5B;
        --gs-warning: #A66A12;
        --gs-error: #B54747;
    }
    html, body, [data-testid="stAppViewContainer"], .stApp {
        background-color: var(--gs-icy-blue) !important;
        color: var(--gs-body) !important;
        font-family: Inter, "Segoe UI", Arial, sans-serif;
    }
    .block-container { max-width: 1180px; padding-top: 1.7rem; padding-bottom: 2.5rem; }
    .stApp p, .stApp li, .stApp label, .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stWidgetLabel"] { color: var(--gs-body) !important; font-size: 15px; }
    .stApp h1, .stApp h2, .stApp h3 { color: var(--gs-deep-blue) !important; letter-spacing: -0.015em; }
    .stApp h1 { font-size: 30px; padding-bottom: 0.1rem; }
    .stApp h2 { font-size: 22px; }
    .stApp h3 { font-size: 18px; }
    .stApp [data-testid="stCaptionContainer"], .stApp small { color: var(--gs-muted) !important; font-size: 13px; }
    [data-testid="stSidebar"] { background-color: var(--gs-pale-cyan) !important; border-right: 1px solid var(--gs-border); }
    [data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] { color: var(--gs-body) !important; }
    [data-testid="stForm"] { border: 1px solid var(--gs-border); border-radius: 6px; padding: 1.1rem 1.3rem; background-color: #FFFFFF; }
    .stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div {
        background-color: #FFFFFF !important; color: var(--gs-body) !important; border-color: var(--gs-border) !important;
    }
    .stApp input::placeholder, .stApp textarea::placeholder { color: var(--gs-muted) !important; opacity: 1; }
    .stApp [data-baseweb="select"] *, .stApp [role="option"] { color: var(--gs-body) !important; }
    /* Streamlit names form submit buttons differently from ordinary buttons,
       so both testid prefixes and the older kind="primary" attribute are covered. */
    .stApp [data-testid^="stBaseButton-primary"], .stApp [data-testid="stFormSubmitButton"] button, .stApp button[kind="primary"], .stApp button[kind="primaryFormSubmit"] {
        background-color: var(--gs-teal) !important; border-color: var(--gs-teal) !important; color: #FFFFFF !important;
    }
    .stApp [data-testid^="stBaseButton-primary"] *, .stApp [data-testid="stFormSubmitButton"] button *, .stApp button[kind="primary"] *, .stApp button[kind="primaryFormSubmit"] * {
        color: #FFFFFF !important; font-size: 16px; font-weight: 600;
    }
    .stApp [data-testid^="stBaseButton-primary"]:hover, .stApp [data-testid="stFormSubmitButton"] button:hover, .stApp button[kind="primary"]:hover, .stApp button[kind="primaryFormSubmit"]:hover {
        background-color: var(--gs-deep-blue) !important; border-color: var(--gs-deep-blue) !important;
    }
    .stApp button:disabled { background-color: var(--gs-pale-cyan) !important; color: var(--gs-muted) !important; opacity: 1; }
    .stApp [data-testid="stRadio"] label:has(input:checked) { color: var(--gs-deep-blue) !important; font-weight: 700; }
    .stApp [data-testid="stRadio"] label:has(input:checked) > div:first-child { border-color: var(--gs-deep-blue) !important; }
    .stApp [data-testid="stAlert"] { background-color: var(--gs-pale-cyan); color: var(--gs-body) !important; border: 1px solid var(--gs-border); border-radius: 4px; }
    .stApp [data-testid="stDataFrame"] { border: 1px solid var(--gs-border); }
    .stApp [data-testid="stExpander"] { background-color: #FFFFFF; border: 1px solid var(--gs-border); border-radius: 5px; }
    .stApp [data-testid="stExpander"] summary { color: var(--gs-body) !important; }
    .stApp a { color: var(--gs-deep-blue); }
    /* Metric tiles: flat surfaces with a hairline border, not raised cards. */
    .stApp [data-testid="stMetric"] {
        background-color: #FFFFFF; border: 1px solid var(--gs-border); border-radius: 5px;
        padding: 0.7rem 0.9rem;
    }
    .stApp [data-testid="stMetricLabel"] * { color: var(--gs-muted) !important; font-size: 13px !important; }
    .stApp [data-testid="stMetricValue"] { color: var(--gs-deep-blue) !important; font-size: 21px !important; font-weight: 600; }
    .gs-status { background-color: var(--gs-pale-cyan); color: var(--gs-body); border-left: 4px solid var(--gs-deep-blue); padding: 0.65rem 0.85rem; margin: 0.25rem 0 0.9rem; }
    .gs-positive { background-color: var(--gs-pale-green); border-left-color: var(--gs-success); }
</style>
""", unsafe_allow_html=True)

st.title("GenoScript-PGx")
st.caption("Pharmacogenomics Decision Support System")

with st.sidebar:
    st.markdown("### Navigation")
    page = st.radio("Project sections", [
        "Overview", "Pharmacogenomic Analysis", "Evidence Sources",
        "AI Explanation", "Explainability", "Research Model Analysis", "About the Project",
    ], label_visibility="collapsed")
    st.divider()
    uploaded = st.file_uploader("Optional evidence bundle", type=["json"], help="Upload a normalized JSON list or an object with an 'annotations' list.")

evidence_signature = "local-manifest" if uploaded is None else hashlib.sha256(uploaded.getvalue()).hexdigest()
if st.session_state.get("evidence_signature") != evidence_signature:
    st.session_state.pop("last_result", None)
    st.session_state["evidence_signature"] = evidence_signature

try:
    records = load_records(uploaded)
except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
    st.error(f"Could not load evidence: {exc}")
    records = []
facets = _corpus_facets(evidence_signature, records)

if page == "Overview":
    _render_overview(facets)
elif page == "Pharmacogenomic Analysis":
    _render_analysis(records, facets, uploaded)
elif page == "Evidence Sources":
    _render_sources()
elif page == "AI Explanation":
    _render_ai_explanation()
elif page == "Explainability":
    _render_explainability()
elif page == "Research Model Analysis":
    _render_ml_model_analysis()
else:
    _render_about()
