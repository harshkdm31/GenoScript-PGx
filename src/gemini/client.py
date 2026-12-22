"""Optional Gemini selection of exact, locally verifiable evidence facts."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable
from urllib.parse import quote

import requests

from src.genoscript.config import GEMINI_MODEL, get_api_key

MAX_SOURCE_RECORDS = 16
MAX_EXPLANATION_ITEMS = 6
MAX_OUTPUT_TOKENS = 1024
logger = logging.getLogger(__name__)
FIELD_LABELS = {
    "record_type": ("annotation_type", "This ClinPGx record is classified as"),
    "record_title": ("name", "The ClinPGx record title is"),
    "evidence_level": ("evidence_level", "The source lists this evidence level"),
    "reported_association": ("association_raw", "The source reports this association"),
}


def explanation_status(*, api_key: str | None = None) -> dict[str, Any]:
    """Report configuration without making a network request."""
    key = api_key if api_key is not None else get_api_key("GEMINI_API_KEY")
    if not key:
        return {
            "available": False,
            "status": "unavailable",
            "reason": "Gemini is not configured. Add GEMINI_API_KEY to the project-root .env file or process environment, then restart Streamlit.",
            "claims": [],
        }
    return {
        "available": False,
        "status": "not_requested",
        "reason": "Gemini is configured. Select Generate verified explanation to make an optional request.",
        "claims": [],
    }


def _source_facts(result: dict[str, Any]) -> tuple[list[dict[str, str]], dict[str, dict[str, Any]]]:
    facts: list[dict[str, str]] = []
    records_by_id: dict[str, dict[str, Any]] = {}
    candidates = [*result.get("evidence", []), *result.get("guidelines", [])]
    for record in candidates:
        if not isinstance(record, dict):
            continue
        source_id = record.get("clinpgx_id") or record.get("accession_id")
        if not isinstance(source_id, str) or not source_id.strip():
            continue
        source_id = source_id.strip()
        fact = {"source_id": source_id}
        for field, (record_key, _) in FIELD_LABELS.items():
            value = record.get(record_key)
            if value is not None and str(value).strip():
                fact[field] = str(value).strip()
        if len(fact) > 1:
            facts.append(fact)
            records_by_id.setdefault(source_id, record)
        if len(facts) >= MAX_SOURCE_RECORDS:
            break
    return facts, records_by_id


def _verified_items(
    payload: Any,
    facts: list[dict[str, str]],
    records_by_id: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]] | None, str | None]:
    if not isinstance(payload, dict):
        return None, "schema_mismatch"
    if set(payload) != {"items"} or "items" not in payload:
        return None, "missing_required_fields"
    items = payload["items"]
    if not isinstance(items, list) or len(items) > MAX_EXPLANATION_ITEMS:
        return None, "schema_mismatch"
    if not items:
        return [], None
    source_map: dict[str, list[dict[str, str]]] = {}
    for fact in facts:
        source_map.setdefault(fact["source_id"], []).append(fact)
    verified = []
    seen: set[tuple[str, str, str]] = set()
    for item in items:
        if not isinstance(item, dict):
            return None, "schema_mismatch"
        if set(item) != {"source_id", "field", "exact_text"}:
            return None, "missing_required_fields"
        source_id, field, exact_text = item["source_id"], item["field"], item["exact_text"]
        if not all(isinstance(value, str) for value in (source_id, field, exact_text)):
            return None, "schema_mismatch"
        if field not in FIELD_LABELS:
            return None, "schema_mismatch"
        if source_id not in source_map:
            return None, "unsupported_source_id"
        if not any(fact.get(field) == exact_text for fact in source_map[source_id]):
            return None, "source_value_mismatch"
        unique_key = (source_id, field, exact_text)
        if unique_key in seen:
            return None, "schema_mismatch"
        seen.add(unique_key)
        record = records_by_id[source_id]
        label = FIELD_LABELS[field][1]
        verified.append({
            "clinpgx_id": source_id,
            "field": field,
            "quote": exact_text,
            "text": f"{label}: “{exact_text}”.",
            "source_url": record.get("source_url"),
        })
    return verified, None


def _failure(status: str, reason: str, *, model: str, http_status: int | None = None) -> dict[str, Any]:
    logger.warning(
        "Gemini explanation unavailable: stage=%s model=%s http_status=%s",
        status, model, http_status,
    )
    return {"available": False, "status": status, "reason": reason, "claims": []}


def _http_failure(response: Any, *, model: str, api_key: str | None = None) -> dict[str, Any]:
    status_code = int(getattr(response, "status_code", 0) or 0)
    try:
        body = response.json()
    except (ValueError, AttributeError):
        body = {}
    error = body.get("error", {}) if isinstance(body, dict) else {}
    provider_message = str(error.get("message", "")) if isinstance(error, dict) else ""
    safe_message = " ".join(provider_message.split())[:500]
    if api_key:
        safe_message = safe_message.replace(api_key, "[redacted]")
    safe_message = re.sub(r"AIza[0-9A-Za-z_-]{20,}", "[redacted]", safe_message)
    provider_status = str(error.get("status", "")) if isinstance(error, dict) else ""
    logger.warning(
        "Gemini provider error: model=%s http_status=%s provider_status=%s message=%s",
        model, status_code, provider_status[:80], safe_message,
    )
    message = provider_message.casefold()
    details = error.get("details", []) if isinstance(error, dict) else []
    reasons = {str(item.get("reason", "")) for item in details if isinstance(item, dict)}
    # The Gemini API reports an invalid key as HTTP 400 INVALID_ARGUMENT with
    # reason API_KEY_INVALID, so it must be checked before the generic 400 case.
    if status_code in {401, 403} or "API_KEY_INVALID" in reasons or "api key not valid" in message:
        return _failure("authentication_error", "Gemini authentication failed. Check that GEMINI_API_KEY is valid and has Gemini API access.", model=model, http_status=status_code)
    if status_code == 404 or (status_code == 400 and "model" in message and any(term in message for term in ("not found", "unsupported", "invalid"))):
        return _failure("invalid_model", "The configured Gemini model was not found or does not support this request. Check GEMINI_MODEL.", model=model, http_status=status_code)
    if status_code == 429:
        return _failure("rate_limited", "Gemini rate limit or quota was reached. Wait, check project quota, then try again.", model=model, http_status=status_code)
    if status_code == 400:
        return _failure("invalid_request", "Gemini rejected the request configuration. Check the configured model and structured-output support.", model=model, http_status=status_code)
    if status_code >= 500:
        return _failure("api_unavailable", "The Gemini service returned a server error. Try again later.", model=model, http_status=status_code)
    return _failure("api_error", f"Gemini returned HTTP {status_code or 'unknown'}; the deterministic evidence result is unchanged.", model=model, http_status=status_code)


def _json_text(text: str) -> tuple[str | None, str | None]:
    candidate = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", candidate, flags=re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1).strip()
    elif candidate.startswith("```"):
        return None, "invalid_json"
    try:
        json.loads(candidate)
    except json.JSONDecodeError:
        return None, "invalid_json"
    return candidate, None


def explain_evidence(
    result: dict[str, Any],
    *,
    api_key: str | None = None,
    request_fn: Callable[..., Any] | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Generate an explanation for an explicit caller request and verify each fact.

    Gemini may select which exact source values to explain. It cannot author the
    displayed claims: those are assembled locally from allow-listed fields and
    templates after exact ID/value verification. Callers must only invoke this
    function after an explicit user action; use :func:`explanation_status` for
    no-network availability checks.
    """
    key = api_key if api_key is not None else get_api_key("GEMINI_API_KEY")
    if not key:
        return explanation_status(api_key="")
    if result.get("evidence_trusted") is False:
        return {"available": False, "status": "unavailable", "reason": "Gemini explanations are disabled for user-uploaded evidence bundles because their source records are not independently verified.", "claims": []}
    facts, records_by_id = _source_facts(result)
    if not facts:
        return {"available": False, "status": "unavailable", "reason": "No cited ClinPGx records with identifiers are available to explain.", "claims": []}

    selected_model = (model or GEMINI_MODEL).strip()
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(selected_model, safe='.-')}:generateContent"
    prompt = (
        "Select up to six useful source facts for a brief pharmacogenomics evidence explanation. "
        "Return only JSON with exactly this shape: {\"items\":[{\"source_id\":\"...\",\"field\":\"record_type|record_title|evidence_level|reported_association\",\"exact_text\":\"...\"}]}. "
        "Each source_id and exact_text must be copied exactly from one supplied record. Do not paraphrase, "
        "infer clinical meaning, describe a patient outcome, translate a genotype, recommend a dose, or add any other text. "
        "If nothing can be selected, return {\"items\":[]}.\n"
        + json.dumps({
            "gene": result.get("gene"),
            "drug": result.get("drug"),
            "reference_evidence_status": result.get("evidence_status"),
            "patient_interpretation_status": result.get("patient_interpretation_status"),
            "source_records": facts,
        }, ensure_ascii=False)
    )
    request_body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            # Gemini's REST API supports JSON Schema through responseJsonSchema.
            # Keep this schema to fields that the local verifier consumes.
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
            "responseMimeType": "application/json",
            "responseJsonSchema": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "maxItems": MAX_EXPLANATION_ITEMS,
                        "items": {
                            "type": "object",
                            "properties": {
                                "source_id": {"type": "string"},
                                "field": {"type": "string", "enum": list(FIELD_LABELS)},
                                "exact_text": {"type": "string"},
                            },
                            "required": ["source_id", "field", "exact_text"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["items"],
                "additionalProperties": False,
            },
        },
    }
    try:
        response = (request_fn or requests.post)(
            endpoint,
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json=request_body,
            timeout=25,
        )
    except requests.Timeout as exc:
        logger.warning("Gemini transport failure: stage=timeout model=%s error_type=%s", selected_model, type(exc).__name__)
        return {"available": False, "status": "network_error", "reason": "The Gemini request timed out. Check network access and try again; the deterministic evidence result is unchanged.", "claims": []}
    except requests.ConnectionError as exc:
        detail = str(exc).casefold()
        blocked = any(token in detail for token in ("10013", "access permissions", "forbidden"))
        status = "network_blocked" if blocked else "network_error"
        reason = (
            "Outbound access to generativelanguage.googleapis.com is blocked by the current environment or network. Enable that connection, then retry."
            if blocked else
            "Could not connect to the Gemini API. Check network access and try again."
        )
        logger.warning("Gemini transport failure: stage=%s model=%s error_type=%s", status, selected_model, type(exc).__name__)
        return {"available": False, "status": status, "reason": reason, "claims": []}
    except requests.RequestException as exc:
        logger.warning("Gemini transport failure: stage=request model=%s error_type=%s", selected_model, type(exc).__name__)
        return {"available": False, "status": "network_error", "reason": "The Gemini request failed before a response was received. Check network access and try again.", "claims": []}

    status_code = int(getattr(response, "status_code", 200) or 200)
    if status_code >= 400:
        return _http_failure(response, model=selected_model, api_key=key)
    try:
        response_data = response.json()
    except (ValueError, AttributeError):
        return _failure("invalid_api_response", "Gemini returned a non-JSON API response; the deterministic evidence result is unchanged.", model=selected_model, http_status=status_code)
    if not isinstance(response_data, dict):
        return _failure("invalid_api_response", "Gemini returned an API response with an unexpected structure.", model=selected_model, http_status=status_code)
    if response_data.get("error"):
        return _http_failure(response, model=selected_model, api_key=key)

    candidates = response_data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        feedback = response_data.get("promptFeedback")
        block_reason = feedback.get("blockReason") if isinstance(feedback, dict) else None
        if block_reason:
            return _failure("response_blocked", "Gemini blocked this explanation request. The deterministic evidence result is unchanged.", model=selected_model, http_status=status_code)
        return _failure("empty_response", "Gemini returned no response candidate. The deterministic evidence result is unchanged.", model=selected_model, http_status=status_code)
    candidate = candidates[0]
    if not isinstance(candidate, dict):
        return _failure("invalid_api_response", "Gemini returned a malformed response candidate.", model=selected_model, http_status=status_code)
    finish_reason = str(candidate.get("finishReason") or "")
    if finish_reason == "MAX_TOKENS":
        return _failure("incomplete_response", "Gemini stopped at its output-token limit before completing the structured response. Retry with fewer records.", model=selected_model, http_status=status_code)
    content = candidate.get("content")
    parts = content.get("parts") if isinstance(content, dict) else None
    # Gemini thinking models may return thought parts before the final answer.
    # Those are not part of the structured response and corrupt JSON if joined.
    generated = "".join(
        part.get("text", "") for part in parts
        if isinstance(part, dict)
        and part.get("thought") is not True
        and isinstance(part.get("text"), str)
    ) if isinstance(parts, list) else ""
    if not generated.strip():
        reason = "Gemini returned no text for the explanation. The deterministic evidence result is unchanged."
        if finish_reason:
            reason = f"Gemini returned no explanation text (finish reason: {finish_reason}). The deterministic evidence result is unchanged."
        return _failure("empty_response", reason, model=selected_model, http_status=status_code)

    json_text, parse_error = _json_text(generated)
    if parse_error:
        logger.warning("Gemini response rejected: stage=invalid_json model=%s text_length=%s", selected_model, len(generated))
        return {"available": False, "status": "invalid_json", "reason": "Gemini returned text that was not valid JSON, even after checking for a JSON Markdown fence. The generated explanation was suppressed.", "claims": []}
    try:
        payload = json.loads(json_text)
    except (TypeError, json.JSONDecodeError):
        return _failure("invalid_json", "Gemini returned invalid JSON; the generated explanation was suppressed.", model=selected_model, http_status=status_code)

    claims, verification_error = _verified_items(payload, facts, records_by_id)
    if verification_error == "missing_required_fields":
        return _failure("missing_required_fields", "Gemini JSON was missing required fields or contained unexpected fields. The generated explanation was suppressed.", model=selected_model, http_status=status_code)
    if verification_error == "schema_mismatch":
        return _failure("schema_mismatch", "Gemini JSON did not match the required explanation schema. The generated explanation was suppressed.", model=selected_model, http_status=status_code)
    if verification_error == "unsupported_source_id":
        return _failure("verification_failed", "Gemini cited a source identifier that was not supplied to the request. The generated explanation was suppressed.", model=selected_model, http_status=status_code)
    if verification_error == "source_value_mismatch":
        return _failure("verification_failed", "Gemini returned a value that did not exactly match its cited source record. The generated explanation was suppressed.", model=selected_model, http_status=status_code)
    if not claims:
        return _failure("empty_response", "Gemini selected no verifiable source facts. The deterministic evidence result is unchanged.", model=selected_model, http_status=status_code)
    return {
        "available": True,
        "status": "verified",
        "reason": None,
        "claims": claims,
        "text": "Gemini selected these source facts. Each displayed statement uses a value checked against its cited local ClinPGx record. This does not interpret genotype or recommend treatment.",
    }


def list_generate_models(*, api_key: str | None = None, request_fn: Callable[..., Any] | None = None) -> dict[str, Any]:
    """List model IDs that this API key can call with generateContent.

    Model names shown in the Gemini app are not necessarily API model IDs, so
    this is the reliable way to choose a value for ``GEMINI_MODEL``.
    """
    key = (api_key or get_api_key("GEMINI_API_KEY") or "").strip()
    if not key:
        return {"available": False, "reason": "GEMINI_API_KEY is not set in the root .env file or environment.", "models": []}
    models: list[str] = []
    page_token = None
    try:
        while True:
            params = {"pageSize": 100, **({"pageToken": page_token} if page_token else {})}
            response = (request_fn or requests.get)(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": key}, params=params, timeout=20,
            )
            if int(getattr(response, "status_code", 0) or 0) != 200:
                failure = _http_failure(response, model="(list models)", api_key=key)
                return {"available": False, "reason": failure["reason"], "models": []}
            body = response.json()
            for item in body.get("models", []):
                if "generateContent" in item.get("supportedGenerationMethods", []):
                    models.append(str(item.get("name", "")).removeprefix("models/"))
            page_token = body.get("nextPageToken")
            if not page_token:
                break
    except requests.RequestException as exc:
        return {"available": False, "reason": f"Could not reach the Gemini API ({type(exc).__name__}).", "models": []}
    return {"available": True, "reason": None, "models": sorted(set(models)), "configured_model": GEMINI_MODEL}


if __name__ == "__main__":  # pragma: no cover - manual setup helper
    import sys

    if "--list-models" not in sys.argv:
        print("Usage: python -m src.gemini.client --list-models")
        raise SystemExit(2)
    listing = list_generate_models()
    if not listing["available"]:
        print("Unavailable:", listing["reason"])
        raise SystemExit(1)
    print("Configured GEMINI_MODEL:", listing["configured_model"])
    print("In list:", "yes" if listing["configured_model"] in listing["models"] else "NO - set GEMINI_MODEL in .env to one below")
    print(*listing["models"], sep="\n")

