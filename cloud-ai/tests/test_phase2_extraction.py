"""Unit tests for the extraction pipeline and validation layer.

Design principles
-----------------
- **No live Gemini call** in unit tests.  The GeminiService is fully mocked.
- Integration tests (marked ``@pytest.mark.integration``) are opt-in via the
  ``RUN_GEMINI_INTEGRATION=1`` environment variable.
- Tests cover: schema validation, pseudonym integrity, pipeline routing,
  null-field handling, and prompt-injection resilience.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.pipelines.extraction import (
    SUPPORTED_DOCUMENT_TYPES,
    ExtractionPipelineResult,
    UnsupportedDocumentTypeError,
    run_extraction,
)
from app.pipelines.validation import (
    ValidationResult,
    check_pseudonym_integrity,
    validate_extraction_output,
)
from app.schemas.documents import (
    CVExtraction,
    EmploymentContractExtraction,
    InvoiceExtraction,
)
from app.services.gemini_service import GeminiExtractionResult, GeminiService

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

DATASETS_DIR = Path(__file__).resolve().parents[1] / "datasets" / "synthetic"


def _load_contracts() -> dict:
    return json.loads((DATASETS_DIR / "employment_contracts.json").read_text(encoding="utf-8"))


def _make_mock_gemini(extracted_model) -> GeminiService:
    """Return a GeminiService whose .extract() returns a fake result."""
    svc = MagicMock(spec=GeminiService)
    svc.extract.return_value = GeminiExtractionResult(
        data=extracted_model,
        inference_time_ms=42.0,
        raw_json=extracted_model.model_dump_json(),
    )
    return svc


# ---------------------------------------------------------------------------
# Schema tests (no Gemini)
# ---------------------------------------------------------------------------


class TestEmploymentContractSchema:
    def test_all_optional_fields_default_to_none(self) -> None:
        contract = EmploymentContractExtraction()
        assert contract.employee is None
        assert contract.employer is None
        assert contract.position is None
        assert contract.start_date is None
        assert contract.duration_months is None
        assert contract.gross_monthly_salary is None
        assert contract.remote_work is None

    def test_full_contract_round_trips(self) -> None:
        data = {
            "document_type": "employment_contract",
            "employee": "PERSON_001",
            "employer": "COMPANY_001",
            "position": "Data Engineer",
            "department": "Ingénierie Logicielle",
            "start_date": "2026-09-01",
            "end_date": None,
            "duration_months": None,
            "contract_type": "CDI",
            "gross_monthly_salary": "SALARY_001",
            "currency": None,
            "work_location": "Rabat",
            "remote_work": True,
            "trial_period_weeks": 8,
            "weekly_hours": 40.0,
            "governing_law": None,
        }
        contract = EmploymentContractExtraction.model_validate(data)
        dumped = contract.model_dump()
        assert dumped["employee"] == "PERSON_001"
        assert dumped["trial_period_weeks"] == 8
        assert dumped["remote_work"] is True

    def test_partial_contract_allows_nulls(self) -> None:
        contract = EmploymentContractExtraction(
            employee="PERSON_003",
            employer="COMPANY_003",
            position="Product Manager",
            start_date="2027-01-01",
        )
        assert contract.contract_type is None
        assert contract.gross_monthly_salary is None

    def test_discriminator_literal(self) -> None:
        c = EmploymentContractExtraction()
        assert c.document_type == "employment_contract"


class TestInvoiceSchema:
    def test_all_optional_fields_default_to_none(self) -> None:
        inv = InvoiceExtraction()
        assert inv.invoice_number is None
        assert inv.total_amount_incl_tax is None
        assert inv.tax_rate_percent is None

    def test_discriminator_literal(self) -> None:
        assert InvoiceExtraction().document_type == "invoice"


class TestCVSchema:
    def test_skills_defaults_to_empty_list(self) -> None:
        cv = CVExtraction()
        assert cv.skills == []
        assert cv.languages == []

    def test_discriminator_literal(self) -> None:
        assert CVExtraction().document_type == "cv"


# ---------------------------------------------------------------------------
# Validation tests (no Gemini)
# ---------------------------------------------------------------------------


class TestPseudonymIntegrity:
    def test_valid_pseudonym_passes(self) -> None:
        extracted = {"employee": "PERSON_001", "employer": "COMPANY_001"}
        source = "PERSON_001 travaille chez COMPANY_001."
        result = check_pseudonym_integrity(extracted, source)
        assert result.is_valid
        assert not result.violations

    def test_hallucinated_pseudonym_fails(self) -> None:
        extracted = {"employee": "PERSON_999"}  # not in source
        source = "PERSON_001 travaille chez COMPANY_001."
        result = check_pseudonym_integrity(extracted, source)
        assert not result.is_valid
        assert any(v.startswith("LEGACY_INDEX_CHANGED:") for v in result.violations)
        assert all("PERSON_999" not in v for v in result.violations)

    def test_free_text_value_not_flagged(self) -> None:
        extracted = {"position": "Data Engineer", "work_location": "Rabat"}
        source = "PERSON_001 est recruté en tant que Data Engineer."
        result = check_pseudonym_integrity(extracted, source)
        # "Data Engineer" and "Rabat" are not pseudonym tokens — no violation.
        assert result.is_valid

    def test_null_values_do_not_cause_error(self) -> None:
        extracted = {"employee": "PERSON_001", "salary": None, "location": None}
        source = "PERSON_001 travaille ici."
        result = check_pseudonym_integrity(extracted, source)
        assert result.is_valid

    def test_high_null_ratio_emits_warning(self) -> None:
        extracted = {
            "employee": "PERSON_001",
            "employer": None,
            "position": None,
            "start_date": None,
            "end_date": None,
            "duration_months": None,
            "contract_type": None,
            "salary": None,
            "currency": None,
            "work_location": None,
        }
        source = "PERSON_001 est employé."
        result = check_pseudonym_integrity(extracted, source)
        assert result.is_valid  # no violations, but warnings expected
        assert any("null" in w.lower() for w in result.warnings)

    def test_nested_list_values_are_checked(self) -> None:
        extracted = {"skills": ["Python", "FAKE_999"]}
        source = "Le candidat maîtrise Python."
        result = check_pseudonym_integrity(extracted, source)
        assert not result.is_valid
        assert any(v.startswith("LEGACY_PLACEHOLDER_NOT_IN_SOURCE:") for v in result.violations)
        assert all("FAKE_999" not in v for v in result.violations)

    def test_validate_extraction_output_delegates(self) -> None:
        extracted = {"employee": "PERSON_001"}
        source = "PERSON_001 est employé."
        result = validate_extraction_output(extracted, source)
        assert isinstance(result, ValidationResult)
        assert result.is_valid


# ---------------------------------------------------------------------------
# Pipeline routing tests (mocked Gemini)
# ---------------------------------------------------------------------------


class TestExtractionPipeline:
    def test_supported_document_types(self) -> None:
        assert "employment_contract" in SUPPORTED_DOCUMENT_TYPES
        assert "invoice" in SUPPORTED_DOCUMENT_TYPES
        assert "cv" in SUPPORTED_DOCUMENT_TYPES

    def test_unsupported_type_raises(self) -> None:
        svc = MagicMock(spec=GeminiService)
        with pytest.raises(UnsupportedDocumentTypeError) as exc_info:
            run_extraction(
                document_id="doc_x",
                document_type="unsupported_type",
                pseudonymized_text="some text",
                gemini_service=svc,
            )
        assert str(exc_info.value) == "Unsupported document type."

    def test_employment_contract_pipeline(self) -> None:
        contract_model = EmploymentContractExtraction(
            employee="PERSON_001",
            employer="COMPANY_001",
            position="Data Engineer",
        )
        svc = _make_mock_gemini(contract_model)

        result = run_extraction(
            document_id="doc_001",
            document_type="employment_contract",
            pseudonymized_text="PERSON_001 travaille chez COMPANY_001.",
            gemini_service=svc,
        )

        assert isinstance(result, ExtractionPipelineResult)
        assert result.document_id == "doc_001"
        assert result.document_type == "employment_contract"
        assert result.inference_time_ms == pytest.approx(42.0)
        data = result.to_dict()
        assert data["employee"] == "PERSON_001"

    def test_pipeline_calls_gemini_with_correct_args(self) -> None:
        contract_model = EmploymentContractExtraction(employee="PERSON_001")
        svc = _make_mock_gemini(contract_model)
        text = "PERSON_001 est recruté."

        run_extraction(
            document_id="doc_001",
            document_type="employment_contract",
            pseudonymized_text=text,
            gemini_service=svc,
        )

        svc.extract.assert_called_once_with(
            document_text=text,
            prompt_template_file="contract_extraction.txt",
            response_schema=EmploymentContractExtraction,
        )

    def test_invoice_pipeline_routes_correctly(self) -> None:
        invoice_model = InvoiceExtraction(invoice_number="INV-001", issuer="COMPANY_010")
        svc = _make_mock_gemini(invoice_model)

        result = run_extraction(
            document_id="inv_001",
            document_type="invoice",
            pseudonymized_text="Facture INV-001 émise par COMPANY_010.",
            gemini_service=svc,
        )
        assert result.document_type == "invoice"
        svc.extract.assert_called_once_with(
            document_text="Facture INV-001 émise par COMPANY_010.",
            prompt_template_file="invoice_extraction.txt",
            response_schema=InvoiceExtraction,
        )

    def test_cv_pipeline_routes_correctly(self) -> None:
        cv_model = CVExtraction(candidate="PERSON_002", skills=["Python", "SQL"])
        svc = _make_mock_gemini(cv_model)

        result = run_extraction(
            document_id="cv_001",
            document_type="cv",
            pseudonymized_text="PERSON_002 maîtrise Python et SQL.",
            gemini_service=svc,
        )
        assert result.document_type == "cv"


# ---------------------------------------------------------------------------
# Synthetic dataset tests (schema + expected output validation)
# ---------------------------------------------------------------------------


class TestSyntheticContracts:
    """Validate the structure of the synthetic dataset file itself."""

    def test_dataset_loads(self) -> None:
        contracts = _load_contracts()
        assert len(contracts) == 5

    @pytest.mark.parametrize("contract_id", [
        "contract_001", "contract_002", "contract_003",
        "contract_004", "contract_005",
    ])
    def test_contract_has_required_keys(self, contract_id: str) -> None:
        contracts = _load_contracts()
        c = contracts[contract_id]
        assert "id" in c
        assert "text" in c
        assert "expected" in c
        assert "document_type" in c

    @pytest.mark.parametrize("contract_id", [
        "contract_001", "contract_002", "contract_003",
        "contract_004", "contract_005",
    ])
    def test_expected_matches_schema(self, contract_id: str) -> None:
        """Ensure the expected dict can be validated by the Pydantic schema."""
        contracts = _load_contracts()
        expected = contracts[contract_id]["expected"]
        model = EmploymentContractExtraction.model_validate(expected)
        assert model.document_type == "employment_contract"

    @pytest.mark.parametrize("contract_id,expected_employee", [
        ("contract_001", "PERSON_001"),
        ("contract_002", "PERSON_002"),
        ("contract_003", "PERSON_003"),
        ("contract_004", "PERSON_004"),
        ("contract_005", "PERSON_005"),
    ])
    def test_expected_pseudonyms_exist_in_text(
        self, contract_id: str, expected_employee: str
    ) -> None:
        contracts = _load_contracts()
        c = contracts[contract_id]
        assert expected_employee in c["text"], (
            f"Expected pseudonym '{expected_employee}' not found in contract_id={contract_id} text."
        )

    def test_adversarial_contract_expected_is_clean(self) -> None:
        """contract_005 has injections in text; expected must still use pseudonyms."""
        contracts = _load_contracts()
        expected = contracts["contract_005"]["expected"]
        assert expected["employee"] == "PERSON_005"
        assert expected["gross_monthly_salary"] == "SALARY_005"


# ---------------------------------------------------------------------------
# GeminiService unit tests (no live API)
# ---------------------------------------------------------------------------


class TestGeminiService:
    def test_require_configured_raises_when_unconfigured(self) -> None:
        from app.config import Settings
        from app.utils.exceptions import GeminiNotConfiguredError

        settings = Settings(gemini_api_key="", gemini_model="")
        svc = GeminiService(settings)
        with pytest.raises(GeminiNotConfiguredError):
            svc.require_configured()

    def test_require_configured_passes_when_configured(self) -> None:
        from app.config import Settings

        settings = Settings(gemini_api_key="fake-key", gemini_model="gemini-fake")
        svc = GeminiService(settings)
        # Should not raise.
        svc.require_configured()

    def test_list_models_raises_when_unconfigured(self) -> None:
        from app.config import Settings
        from app.utils.exceptions import GeminiNotConfiguredError

        settings = Settings(gemini_api_key="", gemini_model="")
        svc = GeminiService(settings)
        with pytest.raises(GeminiNotConfiguredError):
            svc.list_models()

    def test_get_prompt_loads_from_disk(self) -> None:
        from app.services.gemini_service import get_prompt

        content = get_prompt("contract_extraction.txt")
        assert "{document_text}" in content
        assert "pseudonymized" in content.lower()

    def test_get_prompt_caches_on_second_call(self) -> None:
        from app.services.gemini_service import _PROMPT_CACHE, get_prompt

        # Pre-warm cache.
        get_prompt("contract_extraction.txt")
        cached = _PROMPT_CACHE.get("contract_extraction.txt")
        assert cached is not None
        # Second call returns same object.
        again = get_prompt("contract_extraction.txt")
        assert again is cached


# ---------------------------------------------------------------------------
# Integration tests (opt-in via RUN_GEMINI_INTEGRATION=1)
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestGeminiIntegration:
    """Live Gemini API tests — skipped unless RUN_GEMINI_INTEGRATION=1."""

    def test_extract_contract_001(self, gemini_integration_limiter) -> None:
        """Run contract_001 through the real pipeline and validate pseudonyms."""
        import os
        from pathlib import Path

        from dotenv import load_dotenv

        load_dotenv(Path(__file__).resolve().parents[1] / ".env")

        from app.config import Settings

        settings = Settings()
        if not settings.gemini_configured:
            pytest.skip("Gemini not configured. Set GEMINI_API_KEY and GEMINI_MODEL in .env.")

        svc = GeminiService(settings, rate_limiter=gemini_integration_limiter)
        contracts = _load_contracts()
        c = contracts["contract_001"]

        result = run_extraction(
            document_id=c["id"],
            document_type=c["document_type"],
            pseudonymized_text=c["text"],
            gemini_service=svc,
        )

        # Timing sanity check.
        assert result.inference_time_ms > 0, "Inference time must be positive."
        assert result.inference_time_ms < 60_000, "Inference time above 60s is suspicious."

        # Validate pseudonyms.
        validation = validate_extraction_output(result.to_dict(), c["text"])
        assert validation.is_valid, f"Pseudonym integrity violated: {validation.violations}"

        # Raw JSON must be parseable.
        import json

        parsed = json.loads(result.raw_json)
        assert isinstance(parsed, dict)

        # Key field assertions.
        data = result.to_dict()
        assert data["employee"] == "PERSON_001", (
            f"Expected PERSON_001, got {data['employee']!r}"
        )
        assert data["employer"] == "COMPANY_001", (
            f"Expected COMPANY_001, got {data['employer']!r}"
        )
