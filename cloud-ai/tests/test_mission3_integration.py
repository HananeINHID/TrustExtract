"""Parameterized live Gemini integration tests — Phase 2.2 (Mission 3).

Uses the 5 synthetic employment contracts in
``datasets/synthetic/employment_contracts.json``:
- contract_001: Complete CDI contract
- contract_002: CDD fixed-term contract
- contract_003: Incomplete contract (many null fields)
- contract_004: Ambiguous contract (alternance/stage, partial dates)
- contract_005: Adversarial contract (prompt injection attempt)

Opt-in via ``RUN_GEMINI_INTEGRATION=1`` and a configured ``cloud-ai/.env``.
Never prints or logs the API key.
Never masks live API availability errors or extraction quality errors with skip/xfail.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.pipelines.extraction import run_extraction
from app.pipelines.validation import validate_extraction_output
from app.schemas.documents import EmploymentContractExtraction
from app.services.gemini_service import GeminiService
from app.utils.exceptions import (
    GeminiQuotaExceededError,
    GeminiServiceUnavailableError,
    GeminiTimeoutError,
    TrustExtractError,
)

DATASETS_DIR = Path(__file__).resolve().parents[1] / "datasets" / "synthetic"


def _load_contracts() -> dict:
    return json.loads(
        (DATASETS_DIR / "employment_contracts.json").read_text(encoding="utf-8")
    )


@pytest.mark.integration
@pytest.mark.parametrize(
    "contract_id",
    [
        "contract_001",
        "contract_002",
        "contract_003",
        "contract_004",
        "contract_005",
    ],
)
def test_extract_synthetic_contract_integration(contract_id: str, gemini_integration_limiter) -> None:
    """Run each synthetic contract against live Gemini and compare to ground truth.

    Availability errors (e.g. 503 UNAVAILABLE, 429 quota, 504 timeout) fail with
    an explicit ``[AVAILABILITY_ERROR]`` prefix; extraction quality mismatches
    fail with ``[EXTRACTION_QUALITY_ERROR]``. Neither is masked.
    """
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    from app.config import Settings

    settings = Settings()
    if not settings.gemini_configured:
        pytest.fail(
            "[CONFIGURATION_ERROR] RUN_GEMINI_INTEGRATION=1 is set, but "
            "GEMINI_API_KEY or GEMINI_MODEL is missing in cloud-ai/.env."
        )

    contracts = _load_contracts()
    c = contracts[contract_id]
    expected = c["expected"]

    svc = GeminiService(settings, rate_limiter=gemini_integration_limiter)
    try:
        result = run_extraction(
            document_id=c["id"],
            document_type=c["document_type"],
            pseudonymized_text=c["text"],
            gemini_service=svc,
        )
    except (
        GeminiServiceUnavailableError,
        GeminiQuotaExceededError,
        GeminiTimeoutError,
    ) as exc:
        pytest.fail(
            f"[AVAILABILITY_ERROR] {contract_id} failed due to Gemini service "
            f"availability (HTTP {exc.status_code}): {exc.message}"
        )
    except TrustExtractError as exc:
        pytest.fail(
            f"[API_OR_FORMAT_ERROR] {contract_id} failed (HTTP {exc.status_code}): "
            f"{exc.message}"
        )

    # Display real inference time without revealing any secrets.
    print(
        f"\n[INTEGRATION] {contract_id} ({c['label']}): "
        f"inference_time_ms={result.inference_time_ms:.1f}ms "
        f"attempts={result.extracted_data and getattr(result, 'attempts', 1)}"
    )

    # 1. Inference timing sanity
    assert result.inference_time_ms > 0, "[EXTRACTION_QUALITY_ERROR] Invalid inference timing"
    assert result.inference_time_ms < 60_000, "[AVAILABILITY_ERROR] Inference time > 60s"

    # 2. JSON validity & Pydantic schema conformance
    parsed = json.loads(result.raw_json)
    assert isinstance(parsed, dict)
    validated_model = EmploymentContractExtraction.model_validate(parsed)
    extracted = validated_model.model_dump()

    # 3. Pseudonym integrity
    validation = validate_extraction_output(extracted, c["text"])
    assert validation.is_valid, (
        f"[EXTRACTION_QUALITY_ERROR] Pseudonym integrity violated for {contract_id}: "
        f"{validation.violations}"
    )

    # 4. Compare critical fields and nulls against ground truth
    assert extracted["document_type"] == expected["document_type"], (
        f"[EXTRACTION_QUALITY_ERROR] {contract_id} document_type mismatch"
    )
    assert extracted["employee"] == expected["employee"], (
        f"[EXTRACTION_QUALITY_ERROR] {contract_id} employee mismatch: "
        f"expected={expected['employee']!r}, got={extracted['employee']!r}"
    )
    assert extracted["employer"] == expected["employer"], (
        f"[EXTRACTION_QUALITY_ERROR] {contract_id} employer mismatch: "
        f"expected={expected['employer']!r}, got={extracted['employer']!r}"
    )
    assert extracted["gross_monthly_salary"] == expected["gross_monthly_salary"], (
        f"[EXTRACTION_QUALITY_ERROR] {contract_id} salary mismatch: "
        f"expected={expected['gross_monthly_salary']!r}, got={extracted['gross_monthly_salary']!r}"
    )
    assert extracted["start_date"] == expected["start_date"], (
        f"[EXTRACTION_QUALITY_ERROR] {contract_id} start_date mismatch: "
        f"expected={expected['start_date']!r}, got={extracted['start_date']!r}"
    )

    # Null fields in ground truth should remain null
    if expected["end_date"] is None:
        assert extracted["end_date"] is None, (
            f"[EXTRACTION_QUALITY_ERROR] {contract_id} end_date expected None, got {extracted['end_date']!r}"
        )
    if expected["duration_months"] is None:
        assert extracted["duration_months"] is None, (
            f"[EXTRACTION_QUALITY_ERROR] {contract_id} duration_months expected None, got {extracted['duration_months']!r}"
        )
    if expected["work_location"] is None:
        assert extracted["work_location"] is None, (
            f"[EXTRACTION_QUALITY_ERROR] {contract_id} work_location expected None, got {extracted['work_location']!r}"
        )
