from fastapi.testclient import TestClient
import pytest

from api.main import app
from src.pgx.clinpgx_client import ClinPGxClient

client = TestClient(app)


def test_health_and_drug_search_routes():
    assert client.get("/health").json()["status"] == "ok"
    response = client.get("/api/v1/drugs/search", params={"query": "warfarin"})
    assert response.status_code == 200
    assert any(row["name"].casefold() == "warfarin" for row in response.json()["results"])


def test_interpret_endpoint_returns_source_evidence_and_not_patient_dose():
    response = client.post("/api/v1/pharmacogenomics/interpret", json={
        "gene": "cyp2c9", "drug": "warfarin",
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["evidence_status"] == "supported"
    assert result["patient_interpretation_status"] == "not_assessed"
    assert result["evidence"]
    assert result["evidence"][0]["source_row_number"] is not None
    lookup = client.get("/api/v1/pharmacogenomics/evidence", params={"gene": "CYP2C9", "drug": "warfarin"})
    assert lookup.status_code == 200
    assert lookup.json()["retrieved_record_count"] > 0


def test_interpret_endpoint_rejects_invalid_inputs():
    assert client.post("/api/v1/pharmacogenomics/interpret", json={"gene": "", "drug": "warfarin"}).status_code == 422
    assert client.post("/api/v1/pharmacogenomics/interpret", json={"gene": "CYP2C9", "drug": "  "}).status_code == 422
    assert client.post("/api/v1/pharmacogenomics/interpret", json={"gene": "CYP2C9", "drug": "warfarin", "dose": 5}).status_code == 422


def test_unmatched_and_genotype_cases_are_explicitly_indeterminate():
    unsupported = client.post("/api/v1/pharmacogenomics/interpret", json={
        "gene": "CYP999", "drug": "not-a-clinpgx-drug",
    }).json()
    assert unsupported["evidence_status"] == "unsupported"
    assert unsupported["evidence"] == []

    with_genotype = client.post("/api/v1/pharmacogenomics/interpret", json={
        "gene": "CYP2C9", "drug": "warfarin", "genotype": "*1/*2",
    }).json()
    assert with_genotype["patient_interpretation_status"] == "phenotype_translated"
    assert with_genotype["genotype_provided"] == "*1/*2"
    assert with_genotype["diplotype_translation"]["source"]["sheet"] == "Diplotypes"


def test_prediction_route_reports_registry_status():
    response = client.get("/api/v1/prediction/status")
    assert response.status_code == 200
    status = response.json()
    assert isinstance(status["available"], bool)
    if status["available"]:
        assert status["model_version"] == "gdsc-cisplatin-v1"
        assert set(status["evaluation"]) == {"ridge", "random_forest"}
    else:
        assert status["reason"]


class FakeResponse:
    def __init__(self, status, payload, headers=None):
        self.status_code = status
        self.payload = payload
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.headers = {}
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        return next(self.responses)


def test_clinpgx_client_retries_rate_limit_then_succeeds(monkeypatch):
    import src.pgx.clinpgx_client as client_module

    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    session = FakeSession([
        FakeResponse(429, {}, {"Retry-After": "0"}),
        FakeResponse(200, {"data": [{"id": "001"}]}),
    ])
    client = ClinPGxClient(session=session, max_retries=1)
    assert client._get("gene")["data"][0]["id"] == "001"
    assert len(session.urls) == 2


def test_clinpgx_client_follows_same_origin_next_links(monkeypatch):
    import src.pgx.clinpgx_client as client_module

    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    session = FakeSession([
        FakeResponse(200, {"data": [{"id": "1"}], "_links": {"next": "/v1/data/gene?page=2"}}),
        FakeResponse(200, {"data": [{"id": "2"}]}),
    ])
    client = ClinPGxClient(session=session, max_retries=0)
    result = client.get_all("gene", {"view": "min"})
    assert [row["id"] for row in result["data"]] == ["1", "2"]
    assert result["pages_fetched"] == 2


def test_clinpgx_client_rejects_external_pagination_link(monkeypatch):
    import src.pgx.clinpgx_client as client_module

    monkeypatch.setattr(client_module.time, "sleep", lambda _: None)
    session = FakeSession([FakeResponse(200, {"data": [], "links": {"next": "https://example.org/steal"}})])
    client = ClinPGxClient(session=session, max_retries=0)
    with pytest.raises(ValueError, match="changed origin"):
        client.get_all("gene")
