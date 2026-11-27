"""Tests for Phase 3.3.1: V1 compatibility, graduation_year, response contract,
hybrid integration fixtures, and security hardening.

No live Gemini calls are executed here.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.pipelines.extraction import run_extraction
from app.pipelines.validation import check_pseudonym_integrity, validate_extraction_output
from app.schemas.documents import CVExtraction, EmploymentContractExtraction
from app.schemas.request import V1ExtractionRequest
from app.schemas.response import ExtractionResponse
from app.services.gemini_service import GeminiExtractionResult, GeminiService, get_prompt

_FIXTURES_PATH = (
    Path(__file__).resolve().parents[1]
    / "datasets"
    / "synthetic"
    / "hybrid_integration_fixtures.json"
)


@pytest.fixture(scope="module")
def hybrid_fixtures() -> dict[str, Any]:
    return json.loads(_FIXTURES_PATH.read_text(encoding="utf-8"))


def _fake_settings(**overrides: Any) -> Settings:
    defaults = {
        "gemini_api_key": "SUPER_SECRET_KEY_331",
        "gemini_model": "gemini-test-model",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _mock_svc(extracted_model: Any) -> MagicMock:
    svc = MagicMock(spec=GeminiService)
    svc.extract.return_value = GeminiExtractionResult(
        data=extracted_model,
        inference_time_ms=25.0,
        raw_json=extracted_model.model_dump_json(),
        attempts=1,
    )
    return svc


def _reconstruct_json_values_only(obj: Any, mapping: dict[str, str]) -> Any:
    """Test-only helper simulating recursive JSON-value-only local reconstruction.

    Keys and non-string metadata remain unchanged.
    """
    if isinstance(obj, str):
        result = obj
        for token, original in mapping.items():
            result = result.replace(token, original)
        return result
    if isinstance(obj, list):
        return [_reconstruct_json_values_only(item, mapping) for item in obj]
    if isinstance(obj, dict):
        return {k: _reconstruct_json_values_only(v, mapping) for k, v in obj.items()}
    return obj


# ---------------------------------------------------------------------------
# Mission 2 — CV graduation_year compatibility
# ---------------------------------------------------------------------------


class TestCVGraduationYearCompatibility:
    def test_visible_integer_graduation_year(self) -> None:
        cv = CVExtraction(candidate="[GIVENNAME_1]", graduation_year=2021)
        assert cv.graduation_year == 2021
        assert isinstance(cv.graduation_year, int)

    def test_visible_numeric_string_coerced_to_int(self) -> None:
        cv = CVExtraction(candidate="[GIVENNAME_1]", graduation_year="2021")
        assert cv.graduation_year == 2021
        assert isinstance(cv.graduation_year, int)

    def test_masked_date_placeholder_accepted(self) -> None:
        cv = CVExtraction(candidate="[GIVENNAME_1]", graduation_year="[DATE_1]")
        assert cv.graduation_year == "[DATE_1]"

        source = "[GIVENNAME_1] graduated in [DATE_1]."
        res = validate_extraction_output(cv.model_dump(), source)
        assert res.is_valid, f"Unexpected violations: {res.violations}"

    def test_missing_graduation_year_is_null(self) -> None:
        cv = CVExtraction(candidate="[GIVENNAME_1]", graduation_year=None)
        assert cv.graduation_year is None

    @pytest.mark.parametrize(
        "bad_value",
        [
            "[GIVENNAME_1]",
            "[SALARY_1]",
            "[AMOUNT_1]",
            "[AGE_1]",
            "[COMPANY_1]",
            "[UNKNOWN_1]",
            "DATE_1",
            "[DATE_1",
            "DATE_1]",
            "[DATE_0]",
            "May 2021",
            "12345",
            123,
            9999,
            True,
            2021.5,
        ],
    )
    def test_invalid_graduation_year_rejected_by_schema(self, bad_value: Any) -> None:
        with pytest.raises(ValidationError):
            CVExtraction(candidate="[GIVENNAME_1]", graduation_year=bad_value)

    def test_validation_layer_rejects_incompatible_category_in_graduation_year(self) -> None:
        source = "[GIVENNAME_1] earned [SALARY_1] in [DATE_1]."
        res = check_pseudonym_integrity(
            {"candidate": "[GIVENNAME_1]", "graduation_year": "[SALARY_1]"},
            source,
        )
        assert res.has_violations
        assert any("graduation_year" in v and "DATE" in v for v in res.violations)

    def test_cv_prompt_contains_graduation_year_and_4digit_rules(self) -> None:
        from app.services.gemini_service import _PROMPT_CACHE

        _PROMPT_CACHE.clear()
        prompt = get_prompt("cv_extraction.txt").lower()
        assert "[date_n]" in prompt
        assert "graduation_year" in prompt
        assert "four-digit" in prompt or "4-digit" in prompt


# ---------------------------------------------------------------------------
# Mission 3 — Response contract verification
# ---------------------------------------------------------------------------


class TestResponseContractVerification:
    def test_v1_contract_response_envelope_exact_fields(
        self, hybrid_fixtures: dict[str, Any]
    ) -> None:
        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.main import app

        fx = hybrid_fixtures["fr_employment_contract_v1"]
        expected_model = EmploymentContractExtraction.model_validate(
            fx["cloud_boundary"]["expected_cloud_extraction"]
        )
        mock_svc = _mock_svc(expected_model)

        app.dependency_overrides[get_settings] = lambda: _fake_settings()
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
            resp = client.post("/api/v1/extract", json=fx["cloud_boundary"]["v1_request"])
        finally:
            app.dependency_overrides.pop(get_settings, None)
            app.dependency_overrides.pop(get_gemini_service, None)

        assert resp.status_code == 200
        body = resp.json()
        assert set(body.keys()) == {
            "document_id",
            "status",
            "document_type",
            "extracted_fields",
            "warnings",
            "inference_source",
        }
        ExtractionResponse.model_validate(body)
        assert body["document_id"] == "HYBRID_DEV_FR_CONTRACT_001"
        assert body["status"] == "success"
        assert body["extracted_fields"]["employee"] == "[GIVENNAME_1] [SURNAME_1]"
        assert body["extracted_fields"]["start_date"] == "[DATE_1]"

    def test_cv_response_with_lists_and_nested_json_serializes_via_v1_endpoint(
        self, hybrid_fixtures: dict[str, Any]
    ) -> None:
        """Regression test verifying ExtractionResponse supports recursive JSON values
        (skills/languages lists, nested dicts, placeholders in nested lists, nulls)
        and passes HTTP POST /api/v1/extract as well as shared JSON Schema validation.
        """
        import jsonschema

        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.main import app

        fx = hybrid_fixtures["en_cv_masked_graduation_year_v1"]
        expected_cv = CVExtraction.model_validate(
            fx["cloud_boundary"]["expected_cloud_extraction"]
        )
        mock_svc = _mock_svc(expected_cv)

        app.dependency_overrides[get_settings] = lambda: _fake_settings()
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
            resp = client.post("/api/v1/extract", json=fx["cloud_boundary"]["v1_request"])
        finally:
            app.dependency_overrides.pop(get_settings, None)
            app.dependency_overrides.pop(get_gemini_service, None)

        assert resp.status_code == 200
        body = resp.json()
        assert body["document_id"] == "HYBRID_DEV_EN_CV_001"
        assert body["status"] == "success"
        assert body["document_type"] == "cv"
        assert body["warnings"] == []
        assert body["inference_source"] == "academic_gemini_api"
        assert body["extracted_fields"]["skills"] == ["Python", "FastAPI", "PostgreSQL"]
        assert body["extracted_fields"]["languages"] == ["English (native)", "French (B1)"]
        assert body["extracted_fields"]["graduation_year"] == "[DATE_1]"

        ExtractionResponse.model_validate(body)

        shared_schema_path = (
            Path(__file__).resolve().parents[2]
            / "shared"
            / "schemas"
            / "extraction_result.schema.json"
        )
        shared_schema = json.loads(shared_schema_path.read_text(encoding="utf-8"))
        jsonschema.validate(body, shared_schema)

    def test_extraction_response_supports_nested_objects_placeholders_nulls_and_scalars(
        self,
    ) -> None:
        import jsonschema

        shared_schema_path = (
            Path(__file__).resolve().parents[2]
            / "shared"
            / "schemas"
            / "extraction_result.schema.json"
        )
        shared_schema = json.loads(shared_schema_path.read_text(encoding="utf-8"))

        # Recursive nested dicts, lists with placeholders, nulls, ints, floats, bools
        nested_payload = {
            "document_id": "DOC_NESTED_001",
            "status": "partial",
            "document_type": "cv",
            "extracted_fields": {
                "candidate": "[GIVENNAME_1] [SURNAME_1]",
                "skills": ["Python", "[DATE_2]"],
                "languages": ["French", "English"],
                "metadata_nested": {
                    "city": "[CITY_1]",
                    "years": [2020, 2021.5],
                    "verified": True,
                    "notes": None,
                },
                "optional_field": None,
            },
            "warnings": ["Example warning"],
            "inference_source": "academic_gemini_api",
        }
        model = ExtractionResponse.model_validate(nested_payload)
        assert model.document_id == "DOC_NESTED_001"
        assert model.status == "partial"
        assert model.warnings == ["Example warning"]
        assert model.inference_source == "academic_gemini_api"
        assert model.extracted_fields["metadata_nested"]["city"] == "[CITY_1]"  # type: ignore[index]
        jsonschema.validate(model.model_dump(), shared_schema)

        # Historical scalar-only compatibility
        scalar_payload = {
            "document_id": "doc_001",
            "status": "success",
            "document_type": "employment_contract",
            "extracted_fields": {
                "employee": "PERSON_001",
                "remote_work": True,
                "weekly_hours": 40.0,
                "trial_period_weeks": 8,
                "end_date": None,
            },
            "warnings": [],
            "inference_source": "academic_gemini_api",
        }
        ExtractionResponse.model_validate(scalar_payload)
        jsonschema.validate(scalar_payload, shared_schema)

    def test_extraction_response_rejects_arbitrary_non_json_objects(self) -> None:
        class CustomObj:
            pass

        with pytest.raises(ValidationError):
            ExtractionResponse(
                document_id="DOC_BAD",
                status="success",
                document_type="cv",
                extracted_fields={"bad_set": {1, 2, 3}},  # type: ignore[dict-item]
                warnings=[],
            )

        with pytest.raises(ValidationError):
            ExtractionResponse(
                document_id="DOC_BAD_2",
                status="success",
                document_type="cv",
                extracted_fields={"custom": CustomObj()},  # type: ignore[dict-item]
                warnings=[],
            )


# ---------------------------------------------------------------------------
# Mission 4 — End-to-end hybrid integration fixtures
# ---------------------------------------------------------------------------


class TestHybridIntegrationFixtures:
    @pytest.mark.parametrize(
        "fixture_key",
        ["fr_employment_contract_v1", "en_cv_masked_graduation_year_v1"],
    )
    def test_cloud_request_contains_only_five_authorized_fields_and_no_secrets(
        self, hybrid_fixtures: dict[str, Any], fixture_key: str
    ) -> None:
        fx = hybrid_fixtures[fixture_key]
        local_only = fx["local_only"]
        v1_req_dict = fx["cloud_boundary"]["v1_request"]

        assert set(v1_req_dict.keys()) == {
            "schema_version",
            "document_id",
            "document_type",
            "language",
            "anonymized_text",
        }
        req = V1ExtractionRequest.model_validate(v1_req_dict)
        assert req.anonymized_text == local_only["expected_pseudonymized_text"]

        # Original confidential values must never appear in the V1 cloud request
        serialized_req = json.dumps(v1_req_dict, ensure_ascii=False)
        for token, original_val in local_only["local_mapping"].items():
            assert token in req.anonymized_text
            assert original_val not in serialized_req

    def test_fr_contract_end_to_end_pipeline_and_reconstruction(
        self, hybrid_fixtures: dict[str, Any]
    ) -> None:
        fx = hybrid_fixtures["fr_employment_contract_v1"]
        req = V1ExtractionRequest.model_validate(fx["cloud_boundary"]["v1_request"])
        model = EmploymentContractExtraction.model_validate(
            fx["cloud_boundary"]["expected_cloud_extraction"]
        )
        svc = _mock_svc(model)

        pipeline_res = run_extraction(
            document_id=req.document_id,
            document_type=req.document_type,
            pseudonymized_text=req.anonymized_text,
            gemini_service=svc,
        )
        validation = validate_extraction_output(pipeline_res.to_dict(), req.anonymized_text)
        assert validation.is_valid, f"Violations: {validation.violations}"

        reconstructed = _reconstruct_json_values_only(
            pipeline_res.to_dict(), fx["local_only"]["local_mapping"]
        )
        assert reconstructed == fx["local_reconstruction"]["expected_reconstructed_values"]
        assert list(reconstructed.keys()) == list(pipeline_res.to_dict().keys())

    def test_en_cv_masked_year_pipeline_and_reconstruction(
        self, hybrid_fixtures: dict[str, Any]
    ) -> None:
        fx = hybrid_fixtures["en_cv_masked_graduation_year_v1"]
        req = V1ExtractionRequest.model_validate(fx["cloud_boundary"]["v1_request"])
        model = CVExtraction.model_validate(
            fx["cloud_boundary"]["expected_cloud_extraction"]
        )
        assert model.graduation_year == "[DATE_1]"

        svc = _mock_svc(model)
        pipeline_res = run_extraction(
            document_id=req.document_id,
            document_type=req.document_type,
            pseudonymized_text=req.anonymized_text,
            gemini_service=svc,
        )
        validation = validate_extraction_output(pipeline_res.to_dict(), req.anonymized_text)
        assert validation.is_valid, f"Violations: {validation.violations}"

        reconstructed = _reconstruct_json_values_only(
            pipeline_res.to_dict(), fx["local_only"]["local_mapping"]
        )
        assert reconstructed == fx["local_reconstruction"]["expected_reconstructed_values"]
        assert reconstructed["graduation_year"] == "2021"
        assert list(reconstructed.keys()) == list(pipeline_res.to_dict().keys())


# ---------------------------------------------------------------------------
# Mission 5 — Security verification (422 redaction + legacy production gating)
# ---------------------------------------------------------------------------


class TestSecurityVerificationPhase331:
    def test_422_response_and_logs_do_not_expose_input_values(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        from app.api.routes.extraction import get_settings
        from app.main import app

        secret_pii = "CONFIDENTIAL_PERSON_CAMILLE_LAURENT_999"
        secret_doc_id = "alice.martin@secret-corp.example"

        app.dependency_overrides[get_settings] = lambda: _fake_settings()
        try:
            with caplog.at_level(logging.DEBUG, logger="trustextract.cloud"):
                client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
                resp = client.post(
                    "/api/v1/extract",
                    json={
                        "schema_version": "1.0",
                        "document_id": secret_doc_id,
                        "document_type": "employment_contract",
                        "language": "fr",
                        "anonymized_text": "[GIVENNAME_1] works.",
                        "original_text": secret_pii,
                    },
                )
        finally:
            app.dependency_overrides.pop(get_settings, None)

        assert resp.status_code == 422
        body = resp.json()
        body_text = json.dumps(body)
        assert secret_pii not in body_text
        assert secret_doc_id not in body_text
        for err in body["detail"]:
            assert "input" not in err
        assert secret_pii not in caplog.text
        assert secret_doc_id not in caplog.text

    def test_legacy_endpoint_disabled_in_production(self) -> None:
        from app.api.routes.extraction import get_settings
        from app.main import app

        prod_settings = _fake_settings(app_env="production")
        assert prod_settings.legacy_endpoint_enabled is False

        app.dependency_overrides[get_settings] = lambda: prod_settings
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
            resp = client.post(
                "/api/v1/extract/legacy",
                json={
                    "document_id": "doc_prod",
                    "document_type": "employment_contract",
                    "language": "fr",
                    "pseudonymized_text": "PERSON_001 travaille chez COMPANY_001.",
                    "privacy_review": {"status": "approved", "detected_entities_count": 2},
                    "requested_fields": ["employee"],
                },
            )
        finally:
            app.dependency_overrides.pop(get_settings, None)

        assert resp.status_code == 404
        assert "disabled" in resp.json()["detail"].lower()

    def test_v1_endpoint_is_disabled_in_production(self) -> None:
        from app.api.routes.extraction import get_gemini_service, get_settings
        from app.main import app

        prod_settings = _fake_settings(app_env="production")
        mock_svc = _mock_svc(EmploymentContractExtraction(employee="[GIVENNAME_1]"))

        app.dependency_overrides[get_settings] = lambda: prod_settings
        app.dependency_overrides[get_gemini_service] = lambda: mock_svc
        try:
            client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 50000), raise_server_exceptions=False)
            resp = client.post(
                "/api/v1/extract",
                json={
                    "schema_version": "1.0",
                    "document_id": "DOC_PROD_001",
                    "document_type": "employment_contract",
                    "language": "fr",
                    "anonymized_text": "[GIVENNAME_1] travaille chez [COMPANY_1].",
                },
            )
        finally:
            app.dependency_overrides.pop(get_settings, None)
            app.dependency_overrides.pop(get_gemini_service, None)

        assert resp.status_code == 404
        mock_svc.extract.assert_not_called()
