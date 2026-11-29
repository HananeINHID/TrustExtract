from __future__ import annotations

import pymupdf
import pytest
from fastapi.testclient import TestClient

from trustextract_local import api
from trustextract_local.config import DEFAULT_ALLOWED_ORIGINS, configured_origins
from trustextract_local.privacy.pii_detector import _resolve_overlaps, ner_model as detector_model

HOSTED_ORIGIN = "https://trustextract.web.app"
SECOND_HOSTED_ORIGIN = "https://trustextract.firebaseapp.com"
TOKEN = "test-local-pairing-token-which-is-long-enough"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("LOCAL_API_TOKEN", TOKEN)
    return TestClient(api.app, base_url="http://127.0.0.1")


def _pdf(text: str | None = "Synthetic document") -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((72, 72), text)
    result = document.tobytes()
    document.close()
    return result


@pytest.mark.parametrize("synthetic_text", [
    "CONTRAT DE TRAVAIL\nContact: candidate@example.test",
    "EMPLOYMENT AGREEMENT\nContact: candidate@example.test",
    "FACTURE\nClient démo\nContact: candidate@example.test",
    "INVOICE\nDemo client\nContact: candidate@example.test",
    "CURRICULUM VITAE\nCandidate démo\nContact: candidate@example.test",
    "RESUME\nDemo candidate\nContact: candidate@example.test",
])
def test_french_and_english_contract_invoice_and_cv_pdf_contract(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    synthetic_text: str,
) -> None:
    email = "candidate@example.test"

    def synthetic_detector(extracted_text: str) -> list[dict[str, str | int]]:
        start = extracted_text.index(email)
        return [{"label": "EMAIL", "start": start, "end": start + len(email), "text": email}]

    monkeypatch.setattr(api, "detect_sensitive_spans", synthetic_detector)
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("synthetic.pdf", _pdf(synthetic_text), "application/pdf")},
    )
    assert response.status_code == 200, response.text
    assert response.headers["access-control-allow-origin"] == HOSTED_ORIGIN
    body = response.json()
    assert synthetic_text.splitlines()[0] in body["originalText"]
    assert body["mappingTable"] == {"[EMAIL_1]": email}
    assert "[EMAIL_1]" in body["pseudonymizedText"]


@pytest.mark.parametrize("origin", DEFAULT_ALLOWED_ORIGINS)
def test_allowed_origin_preflight_allows_only_required_pairing_header(client: TestClient, origin: str) -> None:
    response = client.options(
        "/api/v1/anonymize",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-trustextract-local-token",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "x-trustextract-local-token" in response.headers["access-control-allow-headers"]
    assert "access-control-allow-credentials" not in response.headers
    assert "*" not in response.headers.get("access-control-allow-methods", "")


def test_default_origin_allowlist_contains_production_and_development_origins() -> None:
    assert configured_origins() == DEFAULT_ALLOWED_ORIGINS
    assert HOSTED_ORIGIN in DEFAULT_ALLOWED_ORIGINS
    assert "https://trustextract.firebaseapp.com" in DEFAULT_ALLOWED_ORIGINS
    assert "http://localhost:5173" in DEFAULT_ALLOWED_ORIGINS
    assert "http://127.0.0.1:5173" in DEFAULT_ALLOWED_ORIGINS


def test_origin_override_rejects_wildcards(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCAL_API_ALLOWED_ORIGINS", "https://example.org,*")
    with pytest.raises(ValueError, match=r"explicit HTTP\(S\) origins"):
        configured_origins()


def test_api_and_detector_share_single_model_instance() -> None:
    assert api.ner_model is detector_model


def test_unauthorized_origin_is_rejected_before_upload_processing(client: TestClient) -> None:
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": "https://attacker.example", "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("synthetic.pdf", _pdf(), "application/pdf")},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "This origin is not authorized."
    assert "access-control-allow-origin" not in response.headers


def test_unauthorized_origin_cannot_preflight_upload(client: TestClient) -> None:
    response = client.options(
        "/api/v1/anonymize",
        headers={"Origin": "https://attacker.example", "Access-Control-Request-Method": "POST"},
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("token", [None, "synthetic-invalid-token"], ids=["missing", "invalid"])
@pytest.mark.parametrize("origin", [HOSTED_ORIGIN, SECOND_HOSTED_ORIGIN])
def test_upload_requires_pairing_token(client: TestClient, token: str | None, origin: str) -> None:
    headers = {"Origin": origin}
    if token is not None:
        headers["X-TrustExtract-Local-Token"] = token
    response = client.post(
        "/api/v1/anonymize",
        headers=headers,
        files={"file": ("synthetic.pdf", _pdf(), "application/pdf")},
    )
    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == origin
    assert response.json()["detail"] == "Pair this browser with the Local AI Companion first."


@pytest.mark.parametrize("configured_token", ["", "too-short"], ids=["unset", "too-short"])
def test_upload_reports_unconfigured_pairing(client: TestClient, monkeypatch: pytest.MonkeyPatch, configured_token: str) -> None:
    monkeypatch.setenv("LOCAL_API_TOKEN", configured_token)
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("synthetic.pdf", _pdf(), "application/pdf")},
    )
    assert response.status_code == 503
    assert response.headers["access-control-allow-origin"] == HOSTED_ORIGIN
    assert response.json()["detail"] == "Local pairing is not configured. Run the setup script."


def test_unknown_download_without_origin_is_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/download/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 403


def test_health_and_readiness_distinguish_running_service_from_loaded_model(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "ok"
    ready = client.get("/ready", headers={"Origin": SECOND_HOSTED_ORIGIN})
    assert ready.status_code == 503
    assert ready.json()["status"] == "not_ready"
    assert ready.headers["access-control-allow-origin"] == SECOND_HOSTED_ORIGIN


def test_oversized_pdf_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("large.pdf", b"x" * (20 * 1024 * 1024 + 1), "application/pdf")},
    )
    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == HOSTED_ORIGIN


@pytest.mark.parametrize(("content_length", "expected_status"), [
    ("invalid", 400), (str(api.MAX_REQUEST_BYTES + 1), 413),
])
def test_early_upload_size_rejection_has_cors(client: TestClient, content_length: str, expected_status: int) -> None:
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN, "Content-Length": content_length},
    )
    assert response.status_code == expected_status
    assert response.headers["access-control-allow-origin"] == HOSTED_ORIGIN


def test_non_pdf_and_malformed_pdf_are_rejected_without_internal_errors(client: TestClient) -> None:
    headers = {"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN}
    wrong_type = client.post(
        "/api/v1/anonymize", headers=headers,
        files={"file": ("document.txt", b"synthetic", "text/plain")},
    )
    assert wrong_type.status_code == 415
    assert wrong_type.headers["access-control-allow-origin"] == HOSTED_ORIGIN

    malformed = client.post(
        "/api/v1/anonymize", headers=headers,
        files={"file": ("broken.pdf", b"%PDF-1.7\nnot a pdf", "application/pdf")},
    )
    assert malformed.status_code == 422
    assert malformed.headers["access-control-allow-origin"] == HOSTED_ORIGIN
    assert malformed.json()["detail"] == "The uploaded PDF could not be parsed."


def test_hosted_pdf_processing_returns_v1_tokens_utf16_offsets_and_cleans_original(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    synthetic_text = "Literal [EMAIL_1]. Contact: ada@example.com."
    start = synthetic_text.index("ada@example.com")
    end = start + len("ada@example.com")
    monkeypatch.setattr(api, "detect_sensitive_spans", lambda _: [{
        "label": "EMAIL", "start": start, "end": end, "text": "ada@example.com"
    }])
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("synthetic.pdf", _pdf(synthetic_text), "application/pdf")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mappingTable"] == {"[EMAIL_2]": "ada@example.com"}
    assert "[EMAIL_1]" in body["pseudonymizedText"]
    assert "[EMAIL_2]" in body["pseudonymizedText"]
    assert body["entities"][0]["startOffset"] == len(synthetic_text[:start].encode("utf-16-le")) // 2
    assert body["entities"][0]["endOffset"] == len(synthetic_text[:end].encode("utf-16-le")) // 2
    session = api.SESSIONS[body["sessionId"]]
    assert not (session["directory"] / "original.pdf").exists()
    assert session["pdf"].is_file()

    downloaded = client.get(
        body["downloadUrl"],
    )
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"] == "application/pdf"
    assert body["sessionId"] not in api.SESSIONS
    assert not session["directory"].exists()


def test_scanned_only_pdf_is_rejected_and_temporary_files_are_removed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "detect_sensitive_spans", lambda _: [])
    before = set(api.SESSIONS)
    response = client.post(
        "/api/v1/anonymize",
        headers={"Origin": HOSTED_ORIGIN, "X-TrustExtract-Local-Token": TOKEN},
        files={"file": ("blank.pdf", _pdf(None), "application/pdf")},
    )
    assert response.status_code == 422
    assert "Scanned-only PDFs are not supported" in response.json()["detail"]
    assert set(api.SESSIONS) == before


def test_host_header_is_restricted_to_loopback(client: TestClient) -> None:
    response = client.get("/health", headers={"Host": "attacker.example"})
    assert response.status_code == 400

    preflight = client.options(
        "/api/v1/anonymize",
        headers={"Host": "attacker.example", "Origin": HOSTED_ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 400
    assert "access-control-allow-origin" not in preflight.headers


def test_utf16_offset_counts_non_bmp_characters_as_two_code_units() -> None:
    assert api._utf16_offset("A😀B", 2) == 3


def test_overlapping_model_and_rule_spans_keep_one_non_overlapping_span() -> None:
    spans = _resolve_overlaps([
        {"label": "EMAIL", "start": 12, "end": 28, "text": "ada@example.test"},
        {"label": "EMAIL", "start": 12, "end": 19, "text": "ada@exa"},
        {"label": "GIVENNAME", "start": 0, "end": 3, "text": "Ada"},
    ])
    assert [(span["label"], span["start"], span["end"]) for span in spans] == [
        ("GIVENNAME", 0, 3), ("EMAIL", 12, 28)
    ]


def test_email_rule_span_wins_over_a_longer_model_overlap() -> None:
    spans = _resolve_overlaps([
        {"label": "TITLE", "start": 0, "end": 40, "text": "synthetic broad model span"},
        {"label": "EMAIL", "start": 12, "end": 28, "text": "ada@example.test"},
    ])
    assert [(span["label"], span["start"], span["end"]) for span in spans] == [
        ("EMAIL", 12, 28)
    ]
