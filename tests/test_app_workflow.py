import json
from pathlib import Path

import requests
from streamlit.testing.v1 import AppTest


def _analysis_page():
    script = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(script, default_timeout=60).run()
    app.radio[0].set_value("Pharmacogenomic Analysis").run()
    return app


def test_streamlit_theme_uses_the_requested_medical_palette_and_light_mode():
    config = Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml"
    text = config.read_text(encoding="utf-8")
    for setting in (
        'base = "light"',
        'primaryColor = "#176B70"',
        'backgroundColor = "#F4F7FA"',
        'secondaryBackgroundColor = "#EAF0F4"',
        'textColor = "#263746"',
    ):
        assert setting in text


def test_streamlit_review_evidence_avoids_unexpected_evidence_trusted_typeerror():
    app = _analysis_page()
    assert not app.exception
    app.selectbox[0].set_value("CYP2C9")
    app.selectbox[1].set_value("warfarin")
    app.button[0].click().run()

    assert not app.exception
    assert any("Reference evidence found" in item.value for item in app.markdown)
    assert any(item.value == "Not assessed" for item in app.metric)
    assert any("Variant and gene" in item.value for item in app.subheader)
    assert len(app.dataframe) >= 1
    assert len(app.expander) >= 1
    assert len(app.json) >= 1
    assert any("https://www.clinpgx.org/" in item.value for item in app.markdown)
    assert any("Optional verified evidence notes" in item.value for item in app.caption)

    app.radio[0].set_value("Evidence Sources").run()
    assert not app.exception
    assert any("Source records retrieved" in item.value for item in app.markdown)
    assert len(app.dataframe) >= 1


def test_ai_explanation_button_does_not_raise_unexpected_generate_typeerror_without_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = _analysis_page()
    app.selectbox[0].set_value("CYP2C9")
    app.selectbox[1].set_value("warfarin")
    app.button[0].click().run()

    app.radio[0].set_value("AI Explanation").run()
    assert not app.exception
    assert any("Gemini may select exact fields" in item.value for item in app.markdown)
    assert any(button.label == "Generate verified explanation" for button in app.button)
    assert any("Gemini is not configured. Add GEMINI_API_KEY" in item.value for item in app.info)
    calls = []
    monkeypatch.setattr("src.gemini.client.requests.post", lambda *args, **kwargs: calls.append(args))
    app.button[0].click().run()
    assert not app.exception
    assert any("Gemini is not configured. Add GEMINI_API_KEY" in item.value for item in app.info)
    assert calls == []
    assert any(item.value == "Analysis summary" for item in app.subheader)

    app.radio[0].set_value("Explainability").run()
    assert not app.exception
    assert any("SHAP is unavailable" in item.value or "Research Model Analysis" in item.value for item in app.info)
    assert any("not SHAP" in item.value for item in app.caption)
    assert len(app.dataframe) >= 1


def test_research_model_analysis_section_loads_without_affecting_evidence_flow():
    script = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
    app = AppTest.from_file(script, default_timeout=60).run()
    app.radio[0].set_value("Research Model Analysis").run()
    assert not app.exception
    assert any(item.value == "Research model analysis" for item in app.subheader)
    assert any("preclinical cancer cell-line experiment" in item.value for item in app.warning)
    if app.selectbox:
        app.selectbox[0].set_value("random_forest").run()
        assert not app.exception
        assert any("Random Forest TreeSHAP" in item.value for item in app.markdown)
    assert (
        any("ClinPGx evidence workflow" in item.value for item in app.caption)
        or any("grouped cross-validation" in item.value for item in app.caption)
    )


def test_generate_button_calls_gemini_client_and_displays_verified_result(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps({"items": calls[-1]})}]}}]}

    def fake_post(url, **kwargs):
        calls.append(url)
        prompt = kwargs["json"]["contents"][0]["parts"][0]["text"]
        supplied = json.loads(prompt.splitlines()[-1])["source_records"]
        fact = supplied[0]
        field = next(key for key in ("record_type", "record_title", "evidence_level", "reported_association") if key in fact)
        calls[-1] = [{"source_id": fact["source_id"], "field": field, "exact_text": fact[field]}]
        return Response()

    monkeypatch.setattr("src.gemini.client.requests.post", fake_post)
    app = _analysis_page()
    app.selectbox[0].set_value("CYP2C9")
    app.selectbox[1].set_value("warfarin")
    app.button[0].click().run()
    assert not app.exception
    assert calls == []  # Analysis itself must not send a Gemini request.

    app.radio[0].set_value("AI Explanation").run()
    app.button[0].click().run()
    assert not app.exception
    assert len(calls) == 1
    assert any("Gemini selected these source facts" in item.value for item in app.markdown)
    assert any("ClinPGx ID" in item.value for item in app.markdown)


def test_gemini_request_failure_shows_deterministic_analysis_fallback(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def fail_request(*args, **kwargs):
        raise requests.Timeout("private timeout details")

    monkeypatch.setattr("src.gemini.client.requests.post", fail_request)
    app = _analysis_page()
    app.selectbox[0].set_value("CYP2C9")
    app.selectbox[1].set_value("warfarin")
    app.button[0].click().run()
    app.radio[0].set_value("AI Explanation").run()
    app.button[0].click().run()

    assert not app.exception
    assert any("request timed out" in item.value for item in app.info)
    assert any(item.value == "Analysis summary" for item in app.subheader)
    assert not any("private timeout details" in item.value for item in app.markdown)


def test_streamlit_workflow_handles_patient_inputs_and_unmatched_pair():
    app = _analysis_page()
    app.selectbox[0].set_value("CYP2C9")
    app.selectbox[1].set_value("warfarin")
    text_inputs = {item.label: item for item in app.text_input}
    text_inputs["Genotype / star allele (optional)"].set_value("*1/*2")
    text_inputs["Phenotype (optional)"].set_value("Intermediate metabolizer")
    app.button[0].click().run()
    assert not app.exception
    assert any(item.value == "Phenotype mapped" for item in app.metric)
    assert any("Source phenotype:" in item.value for item in app.markdown)
    table_text = " ".join(str(table.value) for table in app.table)
    assert "CYP2C9 Intermediate Metabolizer" in table_text
    assert "*1/*2" in table_text

    text_inputs = {item.label: item for item in app.text_input}
    text_inputs["Or enter a gene symbol"].set_value("CYP999")
    text_inputs["Or enter a drug name"].set_value("not-a-clinpgx-drug")
    app.button[0].click().run()
    assert not app.exception
    assert any("No matching record in this dataset" in item.value for item in app.markdown)


def test_evidence_table_drops_columns_with_no_values():
    """Narrow tables: a column that is empty for every visible row is not shown."""
    from app.streamlit_app import _without_empty_columns

    rows = [
        {"Annotation ID": "PA1", "Variant / allele": "Not specified in this record", "Source row": "16"},
        {"Annotation ID": "PA2", "Variant / allele": "Not specified in this record", "Source row": "21"},
    ]
    assert _without_empty_columns(rows) == [
        {"Annotation ID": "PA1", "Source row": "16"},
        {"Annotation ID": "PA2", "Source row": "21"},
    ]
    kept = _without_empty_columns([{"Annotation ID": "PA1", "Variant / allele": "rs4244285"}])
    assert "Variant / allele" in kept[0]
