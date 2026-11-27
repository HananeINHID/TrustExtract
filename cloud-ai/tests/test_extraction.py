from pathlib import Path

import jsonschema
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.request import ExtractionRequest
from app.schemas.response import ExtractionResponse

client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000))
ROOT = Path(__file__).resolve().parents[2]


def _schema(name: str) -> dict:
    import json

    return json.loads((ROOT / "shared" / "schemas" / name).read_text(encoding="utf-8"))


def test_example_request_matches_schema() -> None:
    import json

    payload = json.loads((ROOT / "shared" / "examples" / "extraction_request.json").read_text(encoding="utf-8"))
    jsonschema.validate(payload, _schema("pseudonymized_document.schema.json"))
    ExtractionRequest.model_validate(payload)


def test_example_response_matches_schema() -> None:
    import json

    payload = json.loads((ROOT / "shared" / "examples" / "extraction_response.json").read_text(encoding="utf-8"))
    jsonschema.validate(payload, _schema("extraction_result.schema.json"))
    ExtractionResponse.model_validate(payload)


def test_extract_rejects_unapproved_review() -> None:
    response = client.post(
        "/api/v1/extract/legacy",
        json={
            "document_id": "doc_001",
            "document_type": "employment_contract",
            "language": "fr",
            "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
            "privacy_review": {"status": "pending", "detected_entities_count": 2},
            "requested_fields": ["employee"],
        },
    )
    assert response.status_code == 403


def test_extract_without_gemini_returns_explicit_error(unconfigured_client) -> None:
    response = unconfigured_client.post(
        "/api/v1/extract/legacy",
        json={
            "document_id": "doc_001",
            "document_type": "employment_contract",
            "language": "fr",
            "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
            "privacy_review": {"status": "approved", "detected_entities_count": 2},
            "requested_fields": ["employee"],
        },
    )
    assert response.status_code == 503
    assert "Gemini is not configured" in response.json()["detail"]
