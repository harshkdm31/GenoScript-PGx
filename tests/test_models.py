import json
import csv
import io
import zipfile

import importlib.util

import numpy as np
import pandas as pd
import pytest
import requests

from src.explainability.shap_explainer import explain_evidence_contributions, explain_prediction
from src.gemini.client import explain_evidence, explanation_status
from src.models.predict import predict
from src.models.registry import ModelUnavailableError, get_model_status, load_registered_model
from src.models.train import TrainingUnavailableError, split_by_group, train_model, train_regression_data
from src.features.engineering import load_gdsc_cisplatin_dataset


def test_prediction_and_shap_safely_report_missing_model(tmp_path):
    assert get_model_status(tmp_path)["available"] is False
    assert predict({"gene": "CYP2C9"}, project_root=tmp_path)["prediction"] is None
    assert explain_prediction(project_root=tmp_path)["available"] is False
    with pytest.raises(ModelUnavailableError):
        load_registered_model(project_root=tmp_path)


def test_training_refuses_reference_catalogue_as_patient_outcomes():
    with pytest.raises(TrainingUnavailableError, match="not patient-level"):
        train_model([])


def test_gdsc_loader_joins_real_schema_and_keeps_cell_line_unit(tmp_path):
    from openpyxl import Workbook

    external = tmp_path / "data" / "external"
    external.mkdir(parents=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["DRUG_NAME", "SANGER_MODEL_ID", "CELL_LINE_NAME", "LN_IC50"])
    model_ids = [f"SIDM{i:05d}" for i in range(50)]
    for index, model_id in enumerate(model_ids):
        sheet.append(["Cisplatin", model_id, f"Cell-{index}", float(index) / 10])
    workbook.save(external / "gdsc2_dose_response.xlsx")

    rows = [
        ["model_id", "", *model_ids],
        ["model_name", "", *[f"Cell-{i}" for i in range(50)]],
        ["dataset_name", "", *(["Sanger RNASeq"] * 50)],
        ["gene_id", "symbol", *([""] * 50)],
    ]
    for gene_index in range(3):
        rows.append([f"SIDG{gene_index:05d}", f"GENE{gene_index}", *[str((gene_index + i) / 10) for i in range(50)]])
    buffer = io.StringIO()
    csv.writer(buffer).writerows(rows)
    with zipfile.ZipFile(external / "gdsc_rnaseq.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("rnaseq_fpkm_20191101.csv", buffer.getvalue())

    X, y, groups, metadata, info = load_gdsc_cisplatin_dataset(project_root=tmp_path)
    assert X.shape == (50, 3)
    assert len(y) == groups.nunique() == 50
    assert X.index.tolist() == y.index.tolist() == groups.index.tolist()
    assert info["observations"] == 50
    assert all(len(value) == 64 for value in info["source_file_sha256"].values())
    assert metadata.iloc[0]["cell_line"] == "Cell-0"


def test_group_split_prevents_cell_line_overlap():
    X = pd.DataFrame({"g": np.arange(40, dtype=float)}, index=[f"obs-{i}" for i in range(40)])
    y = pd.Series(np.arange(40, dtype=float), index=X.index)
    groups = pd.Series([f"cell-{i // 2}" for i in range(40)], index=X.index)
    train_idx, test_idx = split_by_group(X, y, groups)
    assert set(groups.iloc[train_idx]).isdisjoint(set(groups.iloc[test_idx]))
    assert len(train_idx) + len(test_idx) == len(X)


def test_training_persistence_metrics_prediction_and_shap_use_unit_fixture(tmp_path):
    # Synthetic values here are a software unit fixture only, never the project evaluation cohort.
    rng = np.random.default_rng(12)
    index = [f"observation-{i}" for i in range(60)]
    X = pd.DataFrame(rng.uniform(0, 5, size=(60, 12)), index=index, columns=[f"GENE{i}" for i in range(12)])
    y = pd.Series(0.8 * X["GENE0"] - 0.4 * X["GENE1"] + rng.normal(0, 0.3, 60), index=index)
    groups = pd.Series([f"cell-{i // 2}" for i in range(60)], index=index)
    trained = train_regression_data(X, y, groups, metadata={"dataset": "unit fixture"}, project_root=tmp_path, cv_splits=3)
    status = get_model_status(tmp_path)
    assert status["available"] is True
    expected = {"ridge", "random_forest"} | ({"xgboost"} if importlib.util.find_spec("xgboost") else set())
    assert set(trained["bundle"]["models"]) == expected
    assert set(trained["registry"]["evaluation"]) == expected
    assert ("xgboost" in trained["registry"]["skipped_models"]) is ("xgboost" not in expected)
    assert trained["registry"]["test_observations"] > 0
    assert all(set(item) == {"cv", "test"} for item in trained["registry"]["evaluation"].values())
    assert trained["bundle"]["metadata"]["shap"]["summary"]
    assert (tmp_path / "data" / "processed" / trained["registry"]["shap_plot"]).is_file()

    bundle = load_registered_model(project_root=tmp_path)
    sample = X.iloc[0].to_dict()
    predicted = predict(sample, project_root=tmp_path)
    assert predicted["available"] is True
    assert predicted["target"] == "LN_IC50"
    assert "not a patient outcome" in predicted["interpretation"].lower()
    explained = explain_prediction(sample, project_root=tmp_path)
    assert explained["available"] is True
    assert explained["values"]
    assert "not causal" in explained["method"]

    invalid = predict({"GENE0": 1.0}, project_root=tmp_path)
    assert invalid["status"] == "invalid_input"
    invalid_value = dict(sample, GENE0=-1)
    assert predict(invalid_value, project_root=tmp_path)["status"] == "invalid_input"
    assert len(bundle["feature_names"]) == X.shape[1]


def test_registry_rejects_corrupt_model_artifact(tmp_path):
    trained = train_regression_data(
        pd.DataFrame(np.arange(300, dtype=float).reshape(30, 10), index=[f"o{i}" for i in range(30)]),
        pd.Series(np.arange(30, dtype=float), index=[f"o{i}" for i in range(30)]),
        pd.Series([f"c{i}" for i in range(30)], index=[f"o{i}" for i in range(30)]),
        metadata={}, project_root=tmp_path, cv_splits=2, shap_enabled=False,
    )
    artifact = tmp_path / "data" / "processed" / trained["registry"]["artifact"]
    artifact.write_bytes(b"corrupted")
    assert get_model_status(tmp_path)["available"] is False


def test_gemini_missing_key_is_graceful(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls = []
    response = explain_evidence({"evidence": []}, api_key="", request_fn=lambda *args, **kwargs: calls.append(args))
    assert response["available"] is False
    assert "not configured" in response["reason"]
    assert calls == []


def test_gemini_status_checks_key_without_network(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []
    response = explanation_status()
    assert response["status"] == "not_requested"
    assert "Generate verified explanation" in response["reason"]
    assert calls == []


def _gemini_result():
    return {
        "gene": "CYP2C9", "drug": "warfarin", "evidence_status": "supported",
        "patient_interpretation_status": "not_assessed", "genotype_provided": "private genotype",
        "phenotype_provided": None,
        "evidence": [{
            "clinpgx_id": "PA-ANNOTATION-1", "annotation_type": "variant drug annotation",
            "name": "Warfarin variant record", "evidence_level": "1A", "association_raw": "associated",
            "source_url": "https://www.clinpgx.org/variantAnnotation/PA-ANNOTATION-1",
        }],
        "guidelines": [{
            "clinpgx_id": "PA-GUIDELINE-1", "annotation_type": "CPIC guideline pair index",
            "name": "CPIC warfarin guideline", "evidence_level": "A",
            "source_url": "https://www.clinpgx.org/guideline/PA-GUIDELINE-1",
        }],
    }


class _GeminiResponse:
    def __init__(self, items=None, *, text=None, finish_reason="STOP", status_code=200, body=None):
        self.status_code = status_code
        if body is not None:
            self.body = body
        elif text is not None:
            self.body = {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": finish_reason}]}
        elif items is None:
            self.body = {"candidates": [{"content": {"parts": []}, "finishReason": finish_reason}]}
        else:
            self.body = {"candidates": [{"content": {"parts": [{"text": json.dumps({"items": items})}]}, "finishReason": finish_reason}]}

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


def test_gemini_client_verifies_exact_source_facts():
    calls = []
    def fake_request(url, **kwargs):
        calls.append((url, kwargs))
        return _GeminiResponse([
            {"source_id": "PA-GUIDELINE-1", "field": "evidence_level", "exact_text": "A"},
            {"source_id": "PA-ANNOTATION-1", "field": "reported_association", "exact_text": "associated"},
        ])

    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=fake_request)
    assert response["available"] is True
    assert response["status"] == "verified"
    assert len(response["claims"]) == 2
    assert response["claims"][0]["clinpgx_id"] == "PA-GUIDELINE-1"
    assert "private genotype" not in calls[0][1]["json"]["contents"][0]["parts"][0]["text"]
    assert calls[0][1]["headers"]["x-goog-api-key"] == "test-key"
    generation_config = calls[0][1]["json"]["generationConfig"]
    assert generation_config["responseMimeType"] == "application/json"
    assert generation_config["responseJsonSchema"]["required"] == ["items"]
    assert generation_config["responseJsonSchema"]["type"] == "object"
    assert "responseSchema" not in generation_config
    assert "temperature" not in generation_config


def test_gemini_parses_json_wrapped_in_markdown_fence():
    fenced = '```json\n{"items":[{"source_id":"PA-GUIDELINE-1","field":"evidence_level","exact_text":"A"}]}\n```'
    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=lambda *args, **kwargs: _GeminiResponse(text=fenced))
    assert response["available"] is True
    assert response["claims"][0]["clinpgx_id"] == "PA-GUIDELINE-1"


def test_gemini_ignores_thought_parts_before_structured_response():
    body = {"candidates": [{"content": {"parts": [
        {"text": "I will compare the source fields now.", "thought": True},
        {"text": json.dumps({"items": [{"source_id": "PA-GUIDELINE-1", "field": "evidence_level", "exact_text": "A"}]})},
    ]}, "finishReason": "STOP"}]}
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse(body=body),
    )
    assert response["available"] is True
    assert response["status"] == "verified"


def test_gemini_handles_empty_response():
    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=lambda *args, **kwargs: _GeminiResponse())
    assert response["status"] == "empty_response"
    assert response["claims"] == []


def test_gemini_handles_truncated_response():
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse(text='{"items":', finish_reason="MAX_TOKENS"),
    )
    assert response["status"] == "incomplete_response"
    assert response["claims"] == []


def test_gemini_handles_malformed_json():
    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=lambda *args, **kwargs: _GeminiResponse(text="not json"))
    assert response["status"] == "invalid_json"
    assert response["claims"] == []


def test_gemini_handles_missing_required_fields():
    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=lambda *args, **kwargs: _GeminiResponse(text='{"unexpected":[]}'))
    assert response["status"] == "missing_required_fields"
    assert response["claims"] == []


def test_gemini_suppresses_unsupported_generated_source_claim():
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse([
            {"source_id": "PA-ANNOTATION-1", "field": "evidence_level", "exact_text": "This proves the patient needs less warfarin."},
        ]),
    )
    assert response["available"] is False
    assert response["status"] == "verification_failed"
    assert response["claims"] == []


def test_gemini_rejects_unsupported_source_identifier():
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse([
            {"source_id": "NOT-SUPPLIED", "field": "evidence_level", "exact_text": "A"},
        ]),
    )
    assert response["status"] == "verification_failed"
    assert "identifier" in response["reason"]
    assert response["claims"] == []


def test_gemini_rejects_mismatched_source_value():
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse([
            {"source_id": "PA-GUIDELINE-1", "field": "evidence_level", "exact_text": "B"},
        ]),
    )
    assert response["status"] == "verification_failed"
    assert "exactly match" in response["reason"]
    assert response["claims"] == []


@pytest.mark.parametrize(
    ("status_code", "expected_status", "reason_fragment"),
    [
        (401, "authentication_error", "authentication failed"),
        (404, "invalid_model", "model was not found"),
        (400, "invalid_request", "rejected the request configuration"),
        (429, "rate_limited", "quota"),
    ],
)
def test_gemini_http_errors_are_classified_without_echoing_response(status_code, expected_status, reason_fragment):
    response = explain_evidence(
        _gemini_result(), api_key="test-key",
        request_fn=lambda *args, **kwargs: _GeminiResponse(
            status_code=status_code,
            body={"error": {"message": "private response detail", "status": "ERROR"}},
        ),
    )
    assert response["status"] == expected_status
    assert reason_fragment in response["reason"]
    assert "private response detail" not in response["reason"]


def test_gemini_provider_error_log_redacts_api_key(caplog):
    secret = "AIza" + "x" * 32
    explain_evidence(
        _gemini_result(), api_key=secret,
        request_fn=lambda *args, **kwargs: _GeminiResponse(
            status_code=400,
            body={"error": {"message": f"Invalid schema; key {secret}", "status": "INVALID_ARGUMENT"}},
        ),
    )
    assert secret not in caplog.text
    assert "INVALID_ARGUMENT" in caplog.text
    assert "Invalid schema" in caplog.text


def test_gemini_is_disabled_for_uploaded_evidence_bundle():
    calls = []
    result = _gemini_result()
    result["evidence_trusted"] = False
    response = explain_evidence(
        result, api_key="test-key",
        request_fn=lambda *args, **kwargs: calls.append(args),
    )
    assert response["available"] is False
    assert response["status"] == "unavailable"
    assert "uploaded evidence" in response["reason"]
    assert calls == []


def test_gemini_network_failure_returns_safe_unavailable_state():
    def fail_request(*args, **kwargs):
        raise requests.Timeout("timed out")

    response = explain_evidence(_gemini_result(), api_key="test-key", request_fn=fail_request)
    assert response["status"] == "network_error"
    assert response["available"] is False
    assert response["claims"] == []


def test_evidence_contribution_explanation_lists_source_records_without_scores():
    explanation = explain_evidence_contributions({
        "evidence_status": "supported", "patient_interpretation_status": "indeterminate",
        "retrieval_method": "exact structured gene and chemical match",
        "evidence": [{"annotation_type": "summary annotation", "clinpgx_id": "PA-1", "source_dataset": "summary", "source_row_number": 4, "association_raw": "associated", "source_url": "https://www.clinpgx.org/summaryAnnotation/PA-1"}],
        "guidelines": [], "genotype_provided": "*1/*2", "phenotype_provided": None,
    })
    assert explanation["method"] == "Deterministic evidence contribution (not SHAP)"
    assert explanation["annotation_groups"][0]["records"][0]["clinpgx_id"] == "PA-1"
    assert "patient-specific predictions" in explanation["explanation"]


class _FakeHTTP:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return self._body


def test_gemini_invalid_key_400_is_reported_as_authentication_error():
    from src.gemini.client import _http_failure

    response = _FakeHTTP(400, {"error": {"status": "INVALID_ARGUMENT", "message": "API key not valid. Please pass a valid API key.",
                                         "details": [{"reason": "API_KEY_INVALID"}]}})
    assert _http_failure(response, model="gemini-3.8-flash")["status"] == "authentication_error"


def test_gemini_model_listing_keeps_only_generate_content_models():
    from src.gemini.client import list_generate_models

    body = {"models": [
        {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent", "countTokens"]},
        {"name": "models/text-embedding-005", "supportedGenerationMethods": ["embedContent"]},
    ]}
    listing = list_generate_models(api_key="test-key", request_fn=lambda *a, **k: _FakeHTTP(200, body))
    assert listing["available"] is True
    assert listing["models"] == ["gemini-3.8-flash"]


def test_gemini_model_listing_without_key_is_unavailable(monkeypatch):
    from src.gemini import client

    monkeypatch.setattr(client, "get_api_key", lambda name: None)
    assert client.list_generate_models()["available"] is False
