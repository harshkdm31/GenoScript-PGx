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

from src.pgx.knowledge import load_local_evidence
from src.recommendation.engine import interpret_request
from src.gemini.client import explain_evidence, explanation_status
from src.explainability.shap_explainer import explain_evidence_contributions, explain_prediction
from src.models.registry import get_model_status, load_registered_model

CUSTOM_OPTION = "Other / enter manually"
PAGE_SIZE = 20


def load_records(uploaded_file: Any) -> list[dict[str, Any]]:
    """Load local evidence or a normalized JSON bundle."""
    if uploaded_file is None:
        return load_local_evidence(ROOT)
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


def _status_label(value: str) -> str:
    return {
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
    }.get(value, value.replace("_", " ").capitalize())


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


def _render_evidence(result: dict[str, Any]) -> None:
    evidence = result["evidence"]
    if not evidence:
        st.info("There are no matching source records to display for this query.")
        return
    st.subheader("Variant and gene–drug annotations")
    st.caption("Grouped by source annotation type. These records summarize reference evidence, not a patient-specific recommendation.")
    annotation_types = sorted({str(record.get("annotation_type") or "ClinPGx annotation") for record in evidence})
    selected_type = st.selectbox("Annotation type", ["All types", *annotation_types])
    query = st.text_input("Filter matching annotations", placeholder="Search ID, variant, association, or source")
    visible = []
    for record in evidence:
        raw = record.get("raw") if isinstance(record.get("raw"), dict) else {}
        row = {
            "Annotation ID": _display_value(record.get("clinpgx_id")),
            "Variant / allele": _variant_label(raw),
            "Drug": result["drug"],
            "Reported association": _display_value(record.get("association_raw")),
            "Source dataset": _display_value(record.get("source_dataset")),
            "Source row": _display_value(record.get("source_row_number")),
            "Source link": _source_link(record),
        }
        haystack = " ".join(row.values()).casefold()
        row_type = str(record.get("annotation_type") or "ClinPGx annotation")
        type_matches = selected_type == "All types" or row_type == selected_type
        if type_matches and (not query.strip() or query.strip().casefold() in haystack):
            visible.append((record, row))
    if query.strip():
        st.caption(f"{len(visible)} of {len(evidence)} matching records match this filter.")
    if not visible:
        st.info("No annotation records match that filter.")
        return
    page_count = (len(visible) + PAGE_SIZE - 1) // PAGE_SIZE
    page = st.selectbox("Results page", list(range(1, page_count + 1)), format_func=lambda value: f"{value} of {page_count}")
    page_records = visible[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    grouped: dict[str, list[tuple[dict[str, Any], dict[str, str]]]] = {}
    for record, row in page_records:
        grouped.setdefault(str(record.get("annotation_type") or "ClinPGx annotation"), []).append((record, row))
    for annotation_type, entries in grouped.items():
        st.markdown(f"**{annotation_type}** · {len(entries)} shown")
        st.dataframe(
            pd.DataFrame([row for _, row in entries]),
            hide_index=True,
            width="stretch",
            column_config={"Source link": st.column_config.LinkColumn("Source", display_text="Open source")},
        )
        for index, (record, _) in enumerate(entries, start=(page - 1) * PAGE_SIZE + 1):
            identifier = record.get("clinpgx_id") or f"source row {record.get('source_row_number') or index}"
            with st.expander(f"Original source fields · {_display_value(identifier)}"):
                url = _source_link(record)
                if url:
                    st.markdown(f"[Open ClinPGx source record]({url})")
                st.json(record.get("raw") or {}, expanded=False)
    st.caption(f"Showing {len(page_records)} of {len(visible)} filtered records; all matching records remain available in the result.")


def _render_guidelines(result: dict[str, Any]) -> None:
    st.subheader("Guideline and drug-label records")
    guidelines = result["guidelines"]
    if not guidelines:
        st.caption("No matching guideline or drug-label index records were returned for this pair.")
        return
    st.caption("These are source index records. Their presence does not mean that a patient-specific recommendation was assessed.")
    rows = [{
        "Record type": _display_value(record.get("annotation_type")),
        "Name / guideline": _display_value(record.get("name")),
        "Evidence level": _display_value(record.get("evidence_level")),
        "ClinPGx ID": _display_value(record.get("clinpgx_id")),
        "Source dataset": _display_value(record.get("source_dataset")),
        "Source row": _display_value(record.get("source_row_number")),
        "Source link": _source_link(record),
    } for record in guidelines]
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        width="stretch",
        column_config={"Source link": st.column_config.LinkColumn("Source", display_text="Open source")},
    )
    for record in guidelines:
        with st.expander(f"Original guideline fields · {_display_value(record.get('clinpgx_id') or record.get('source_row_number'))}"):
            url = _source_link(record)
            if url:
                st.markdown(f"[Open ClinPGx source record]({url})")
            st.json(record.get("raw") or {}, expanded=False)


def _render_diplotype(translation: dict[str, Any] | None) -> None:
    """Show the deterministic source-table lookup exactly as the source states it."""
    if not translation:
        return
    st.markdown("**Genotype-to-phenotype lookup (ClinPGx/CPIC diplotype table)**")
    status = translation.get("status") or "unknown"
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
    if status != "mapped":
        st.caption(translation.get("message", ""))
    st.caption("Lookup only: values are copied from the source table. No activity score is calculated and no dose is recommended.")


def _render_result(result: dict[str, Any]) -> None:
    st.subheader("Analysis summary")
    if result["evidence_status"] == "supported":
        st.markdown(f'<div class="gs-status gs-positive" role="status">{_status_label(result["evidence_status"])}</div>', unsafe_allow_html=True)
    elif result["evidence_status"] == "indeterminate":
        st.markdown(f'<div class="gs-status" role="status">{_status_label(result["evidence_status"])}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="gs-status" role="status">{_status_label(result["evidence_status"])}</div>', unsafe_allow_html=True)
    first, second, third, fourth = st.columns(4)
    for column, label, value in (
        (first, "Gene", result["gene"]),
        (second, "Drug", result["drug"]),
        (third, "Reference records", len(result["evidence"])),
        (fourth, "Patient interpretation", _status_label(result["patient_interpretation_status"])),
    ):
        column.markdown(f"**{label}**")
        column.write(value)
    annotation_types = sorted({str(record.get("annotation_type") or "ClinPGx annotation") for record in result["evidence"]})
    st.markdown("**Evidence summary**")
    st.write(f"Annotation types: {', '.join(annotation_types) if annotation_types else 'None returned'}")
    st.write(f"Guideline and label index: {len(result['guidelines'])} record(s) · {_status_label(result['guideline_status'])}")
    st.markdown("**Patient-specific information**")
    st.write(f"Genotype/star allele: {_display_value(result['genotype_provided'])} · Phenotype: {_display_value(result['phenotype_provided'])}")
    st.write(result["interpretation"])
    _render_diplotype(result.get("diplotype_translation"))
    st.markdown("**Uncertainty and limitations**")
    for note in result["uncertainties"]:
        st.write(f"- {note}")
    if result.get("drug_record"):
        drug_record = result["drug_record"]
        st.caption(f"Drug reference: {drug_record['name']} · ClinPGx ID {drug_record['clinpgx_id'] or 'not supplied'}")
    st.caption(result["disclaimer"])


def _render_overview(records: list[dict[str, Any]]) -> None:
    st.subheader("Overview")
    st.write("GenoScript-PGx retrieves gene–drug evidence from local ClinPGx reference data for review.")
    genes = sorted({gene for record in records for gene in _record_genes(record)})
    left, right = st.columns([2, 1])
    with left:
        st.markdown("**Current workflow**")
        st.write("Select a gene and drug, add genotype or phenotype information if available, and review matched source records.")
        st.markdown("**Reference source and coverage**")
        st.write("ClinPGx / PharmGKB local manifest snapshots")
        st.write(f"{len(genes):,} distinct gene symbols are present in the loaded records.")
        if genes:
            st.caption("Examples from loaded records: " + ", ".join(genes[:12]))
        st.write(f"{len(records):,} normalized records are available in this session.")
    with right:
        st.markdown("**Use**")
        st.write("Reference evidence only. Clinician review is required.")
        st.markdown("**Status**")
        st.write("Evidence retrieval active · diplotype-to-phenotype lookup available for CYP2C9, CYP2C19 and CYP2D6")


def _render_analysis(records: list[dict[str, Any]], uploaded: Any) -> None:
    st.subheader("Pharmacogenomic analysis")
    if not records:
        st.warning("No evidence records are loaded. Restore the manifest-declared source data or upload a normalized evidence bundle.")
        return
    gene_values = sorted({gene for record in records for gene in _record_genes(record)})
    gene_options = ["Select a gene", *gene_values, CUSTOM_OPTION]
    drug_values = sorted({drug for record in records for drug in _record_drugs(record)}, key=str.casefold)
    drug_options = ["Select a drug", *drug_values, CUSTOM_OPTION]
    existing_gene = st.session_state.get("analysis_gene")
    default_gene = existing_gene if existing_gene in gene_options else "Select a gene"
    with st.form("query"):
        gene_choice = st.selectbox("Gene", gene_options, index=gene_options.index(default_gene), help="Choices come from genes represented in the loaded evidence bundle.")
        custom_gene = st.text_input("Or enter a gene symbol", placeholder="For a gene not listed above")
        existing_drug = st.session_state.get("analysis_drug")
        default_drug = existing_drug if existing_drug in drug_options else "Select a drug"
        drug_choice = st.selectbox("Drug", drug_options, index=drug_options.index(default_drug), help="Choices are based on drugs represented in the loaded evidence bundle.")
        custom_drug = st.text_input("Or enter a drug name", placeholder="For a drug not listed above")
        genotype = st.text_input("Genotype / star allele (optional)", placeholder="Star-allele diplotype, e.g. *1/*3 (CYP2C9, CYP2C19, CYP2D6 only)")
        phenotype = st.text_input("Phenotype (optional)", placeholder="Enter a known phenotype, if available")
        submitted = st.form_submit_button("Review evidence", type="primary")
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
    _render_evidence(result)
    _render_guidelines(result)


def _render_ai_explanation() -> None:
    st.subheader("AI explanation")
    result = st.session_state.get("last_result")
    if not result:
        st.info("Run an analysis before requesting an explanation.")
        return
    st.write("Gemini may select exact fields from the retrieved records. Every displayed sentence is assembled locally from a verified source value; free-form generated clinical claims are not displayed.")
    if st.button("Generate verified explanation", type="primary"):
        # The button itself is the generation control; analysis/status checks do not call Gemini.
        result["ai_explanation"] = explain_evidence(result)
        st.session_state["last_result"] = result
    explanation = result.get("ai_explanation") or explanation_status()
    if not explanation.get("available"):
        st.info(explanation["reason"])
        st.caption("Deterministic evidence summary")
        _render_result(result)
        return
    st.markdown(explanation["text"])
    for claim in explanation["claims"]:
        citation = f"ClinPGx ID `{claim['clinpgx_id']}`"
        if claim.get("source_url"):
            citation = f"[{citation}]({claim['source_url']})"
        st.write(f"{claim['text']} {citation}")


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
    st.markdown("**Result basis**")
    st.write(f"Retrieval: {details['retrieval_method']}")
    st.write(f"Reference evidence: {_status_label(details['evidence_status'])}")
    st.write(f"Patient interpretation: {_status_label(details['patient_interpretation_status'])}")
    st.write(details["explanation"])
    st.markdown("**Retrieved annotation contributions**")
    if not details["annotation_groups"]:
        st.write("No source annotation rows contributed to this result.")
    for group in details["annotation_groups"]:
        st.markdown(f"**{group['annotation_type']}** - {group['record_count']} record(s)")
        rows = [{
            "ClinPGx ID": _display_value(record["clinpgx_id"]),
            "Association": _display_value(record["association_raw"]),
            "Dataset": _display_value(record["source_dataset"]),
            "Source row": _display_value(record["source_row_number"]),
            "Source link": record["source_url"] if isinstance(record.get("source_url"), str) and record["source_url"].startswith("https://") else "",
        } for record in group["records"]]
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={"Source link": st.column_config.LinkColumn("Source", display_text="Open source")})
    st.markdown("**Guideline contributions**")
    if details["guidelines"]:
        rows = [{
            "Record type": _display_value(row["annotation_type"]),
            "ClinPGx ID": _display_value(row["clinpgx_id"]),
            "Evidence level": _display_value(row["evidence_level"]),
            "Source": row["source_url"] if isinstance(row.get("source_url"), str) and row["source_url"].startswith("https://") else "",
        } for row in details["guidelines"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn("Source", display_text="Open source")})
    else:
        st.write("No guideline or drug-label index records were retrieved.")
    st.markdown("**Patient information used**")
    st.write(f"Genotype provided: {'Yes' if details['genotype_provided'] else 'No'} - Phenotype provided: {'Yes' if details['phenotype_provided'] else 'No'}")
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
    st.write(f"**Task:** estimate GDSC2 in-vitro {metadata['target']} for {dataset['drug']} from matched baseline Sanger RNA-seq in cancer cell lines.")
    st.caption(f"{dataset['observations']} unique cell models; {dataset['input_features']:,} original gene features; {metadata['train_observations']} training and {metadata['test_observations']} held-out cell lines; {metadata['cv_folds']}-fold grouped cross-validation.")
    st.caption("Preprocessing and feature selection were fitted inside training folds. Entire Sanger model IDs were held out together.")
    model_labels = {"ridge": "Ridge regression", "random_forest": "Random Forest", "xgboost": "XGBoost"}
    selected_model = st.selectbox("Selected model", list(metadata["evaluation"]), format_func=lambda value: model_labels.get(value, value))
    selected_report = metadata["evaluation"][selected_model]
    st.write(f"**Selected model holdout:** MAE {selected_report['test']['mae']:.3f}; RMSE {selected_report['test']['rmse']:.3f}; R2 {selected_report['test']['r2']:.3f}.")
    comparison = []
    for name, report in metadata["evaluation"].items():
        comparison.append({
            "Model": model_labels.get(name, name),
            "CV MAE (mean +/- SD)": f"{report['cv']['mae']['mean']:.3f} +/- {report['cv']['mae']['std']:.3f}",
            "CV RMSE (mean +/- SD)": f"{report['cv']['rmse']['mean']:.3f} +/- {report['cv']['rmse']['std']:.3f}",
            "CV R2 (mean +/- SD)": f"{report['cv']['r2']['mean']:.3f} +/- {report['cv']['r2']['std']:.3f}",
            "Holdout MAE": f"{report['test']['mae']:.3f}",
            "Holdout RMSE": f"{report['test']['rmse']:.3f}",
            "Holdout R2": f"{report['test']['r2']:.3f}",
        })
    st.dataframe(pd.DataFrame(comparison), use_container_width=True, hide_index=True)
    st.caption("Lower MAE/RMSE is better. R2 may be negative. Values describe this held-out cell-line assay split only.")
    shap_metadata = metadata.get("shap", {})
    plot_path = ROOT / "data" / "processed" / str(shap_metadata.get("plot") or "")
    if selected_model == "random_forest" and plot_path.is_file():
        st.markdown("#### Random Forest TreeSHAP")
        st.caption("Global mean absolute SHAP contributions for held-out cell lines. These describe model behavior, not causal effects or ClinPGx evidence.")
        st.image(str(plot_path), use_container_width=True)
        summary = shap_metadata.get("summary", [])
        if summary:
            st.dataframe(pd.DataFrame(summary).rename(columns={"feature": "Gene feature", "mean_abs_shap": "Mean absolute SHAP"}), use_container_width=True, hide_index=True)
        explanations = shap_metadata.get("holdout_explanations", [])
        if explanations:
            chosen = st.selectbox("Held-out cell model for individual explanation", [item["sample_id"] for item in explanations])
            detail = next(item for item in explanations if item["sample_id"] == chosen)
            st.write(f"**Observed assay LN_IC50:** {detail['actual_ln_ic50']:.3f} - **Random Forest estimate:** {detail['predicted_ln_ic50']:.3f}")
            table = pd.DataFrame(detail["contributions"]).rename(columns={"feature": "Gene feature", "shap_value": "SHAP contribution", "feature_value": "Transformed expression"})
            st.dataframe(table, use_container_width=True, hide_index=True)
    elif selected_model != "random_forest":
        st.info("TreeSHAP is registered for the Random Forest model. Select Random Forest for its SHAP summary and held-out cell-line explanation.")
    for name, reason in metadata.get("skipped_models", {}).items():
        st.caption(f"{model_labels.get(name, name)} was not trained in this run: {reason}")
    st.markdown("#### Data and limitations")
    st.write("GDSC2 fitted dose-response and Cell Model Passports Sanger RNA-seq FPKM are joined by Sanger model ID. One row represents a cancer cell line measured against Cisplatin; repeated response curves per model are median-aggregated. GDSC permits research and educational use under the Sanger data-use policy; this app does not redistribute its files.")
    for limitation in metadata.get("limitations", []):
        st.caption(f"- {limitation}")


def _render_about() -> None:
    st.subheader("About the project")
    st.write("GenoScript-PGx is an academic pharmacogenomics decision-support demonstration. It retrieves explicit gene–drug evidence from ClinPGx reference data and preserves identifiers and source fields for review.")
    st.markdown("**Current limitations**")
    st.write("The application does not translate genotype into phenotype, calculate activity scores or doses, or provide prescribing recommendations. No patient-level labelled outcome dataset is available for supervised prediction. Optional Gemini output is limited to exact source values that pass local identifier and value checks; free-form clinical claims are not displayed.")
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
    [data-testid="stForm"] { border: 1px solid var(--gs-border); border-radius: 6px; padding: 1rem 1.2rem; background-color: #FFFFFF; }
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
    .stApp [data-testid="stTabs"] button { color: var(--gs-body) !important; }
    .stApp [data-testid="stTabs"] button[aria-selected="true"] { color: var(--gs-deep-blue) !important; border-bottom-color: var(--gs-teal) !important; }
    .stApp a { color: var(--gs-deep-blue); }
    .gs-status { background-color: var(--gs-pale-cyan); color: var(--gs-body); border-left: 4px solid var(--gs-deep-blue); padding: 0.65rem 0.85rem; margin: 0.25rem 0 0.9rem; }
    .gs-positive { background-color: var(--gs-pale-green); border-left-color: var(--gs-success); }
</style>
""", unsafe_allow_html=True)

st.title("GenoScript-PGx")
st.caption("Pharmacogenomics Decision Support System")
st.write("ClinPGx evidence retrieval for research and academic review.")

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

if page == "Overview":
    _render_overview(records)
elif page == "Pharmacogenomic Analysis":
    _render_analysis(records, uploaded)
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
