import pytest

from src.explainability.shap_explainer import explain_prediction
from src.gemini.client import explain_evidence
from src.models.predict import predict
from src.models.registry import ModelUnavailableError, get_model_status, load_registered_model
from src.models.train import TrainingUnavailableError, train_model


def test_prediction_and_shap_safely_report_missing_model():
    assert get_model_status()["available"] is False
    assert predict({"gene": "CYP2C9"})["prediction"] is None
    assert explain_prediction()["available"] is False
    with pytest.raises(ModelUnavailableError):
        load_registered_model()


def test_training_refuses_reference_catalogue_as_patient_outcomes():
    with pytest.raises(TrainingUnavailableError, match="not patient-level"):
        train_model([])


def test_gemini_missing_key_is_graceful(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    response = explain_evidence({"evidence": []})
    assert response["available"] is False
    assert "not configured" in response["reason"]


def test_gemini_remains_disabled_even_if_key_is_present():
    response = explain_evidence({"evidence": [{"clinpgx_id": "TEST"}]}, api_key="test-key")
    assert response["available"] is False
    assert "verified" in response["reason"]
