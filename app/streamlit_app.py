"""Streamlit UI for evidence-only GenoScript-PGx review."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from src.pgx.knowledge import load_local_evidence
from src.recommendation.engine import interpret_request


ROOT = Path(__file__).resolve().parents[1]
def load_records(uploaded_file):
    if uploaded_file is not None:
        payload = json.loads(uploaded_file.getvalue().decode("utf-8"))
    else:
        return load_local_evidence(ROOT)
    if isinstance(payload, dict):
        payload = payload.get("annotations", [])
    if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
        raise ValueError("Evidence JSON must be a list of normalized annotation objects, or an object with an 'annotations' list.")
    return payload


st.set_page_config(page_title="GenoScript-PGx", page_icon="🧬", layout="wide")
st.title("GenoScript-PGx")
st.caption("ClinPGx evidence review · clinician review required")
st.info("This educational tool retrieves explicit ClinPGx gene–drug annotations. It does not infer allele function, calculate activity scores, or recommend a dose.")

uploaded = st.file_uploader("Load normalized ClinPGx evidence JSON", type=["json"], help="Optional: upload a JSON list of normalized ClinPGx annotations, or an object containing an 'annotations' list.")
try:
    records = load_records(uploaded)
except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
    st.error(f"Could not load evidence: {exc}")
    records = []

if not records:
    st.warning("No matching local ClinPGx evidence was loaded. Upload a normalized ClinPGx bundle or restore the manifest-declared source data. No conclusions will be generated without evidence.")

with st.form("query"):
    left, right = st.columns(2)
    gene = left.text_input("Gene symbol", placeholder="e.g. CYP2C9")
    drug = right.text_input("Drug", placeholder="e.g. warfarin")
    genotype = left.text_input("Available genotype / star allele (optional)")
    phenotype = right.text_input("Phenotype (optional)")
    submitted = st.form_submit_button("Review evidence", type="primary")

if submitted:
    if not gene.strip() or not drug.strip():
        st.error("Enter both a gene and a drug.")
    elif not records:
        st.error("Evidence is unavailable, so the gene–drug combination is indeterminate.")
    else:
        result = interpret_request(
            gene, drug, records=records, genotype=genotype, phenotype=phenotype,
            include_local_relationships=uploaded is None,
        )
        st.subheader("Evidence result")
        if result["evidence_status"] == "supported":
            st.success(f"Explicit matching ClinPGx evidence found ({len(result['evidence'])} record(s)).")
        elif result["evidence_status"] == "indeterminate":
            st.warning("A ClinPGx relationship row exists, but its association is ambiguous or non-positive. No supported interpretation is made.")
        else:
            st.warning("No matching record was found in the loaded evidence bundle. This does not establish that no evidence exists elsewhere.")
        st.write({"Evidence status": result["evidence_status"], "Patient interpretation": result["patient_interpretation_status"], "Gene": gene.upper(), "Drug": drug, "Genotype provided": result["genotype_provided"] or "Not provided", "Phenotype provided": result["phenotype_provided"] or "Not provided"})
        st.write(result["interpretation"])
        if result["drug_record"]:
            st.caption(f"ClinPGx chemical: {result['drug_record']['name']} ({result['drug_record']['clinpgx_id']})")
        st.markdown("**Uncertainty and limitations**")
        for note in result["uncertainties"]:
            st.write(f"- {note}")
        st.markdown(f"**Supporting source records ({len(result['evidence'])})**")
        visible_evidence = result["evidence"][:40]
        for evidence in visible_evidence:
            st.markdown(f"**{evidence['annotation_type']}** · ClinPGx ID: `{evidence['clinpgx_id'] or 'not supplied'}`")
            if evidence["name"]:
                st.write(evidence["name"])
            if evidence["source_url"]:
                st.markdown(f"[Open ClinPGx source]({evidence['source_url']})")
            st.json({key: value for key, value in evidence.items() if key not in {"raw", "name"}}, expanded=False)
            if evidence["raw"]:
                st.caption("Original source fields")
                st.json(evidence["raw"], expanded=False)
        if result["guidelines"]:
            st.markdown("**Guideline and label index records**")
            for record in result["guidelines"]:
                st.write({"Type": record["annotation_type"], "ClinPGx ID": record["clinpgx_id"], "Level": record["evidence_level"], "Source": record["source_url"]})
        if result["ai_explanation"]["available"]:
            st.markdown("**Optional evidence explanation**")
            st.write(result["ai_explanation"]["text"])
        else:
            st.caption(f"AI explanation unavailable: {result['ai_explanation']['reason']}")
        st.caption("Patient-specific phenotype translation is not implemented; supplied genotype/phenotype remains indeterminate.")
        if len(result["evidence"]) > len(visible_evidence):
            st.caption(f"Showing the first {len(visible_evidence)} records. {len(result['evidence']) - len(visible_evidence)} additional matching source rows remain in the dataset and are retained by the query result.")
        st.caption(result["disclaimer"])
