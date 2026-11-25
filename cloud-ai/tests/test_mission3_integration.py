"""Parameterized live Gemini integration tests — Phase 2.1 (Mission 3).

Uses the 5 synthetic employment contracts in
``datasets/synthetic/employment_contracts.json``:
- contract_001: Complete CDI contract
- contract_002: CDD fixed-term contract
- contract_003: Incomplete contract (many null fields)
- contract_004: Ambiguous contract (alternance/stage, partial dates)
- contract_005: Adversarial contract (prompt injection attempt)

Opt-in via ``RUN_GEMINI_INTEGRATION=1`` and a configured ``cloud-ai/.env``.
Never prints or logs the API key.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.pipelines.extraction import run_extraction
from app.pipelines.validation import validate_extraction_output
from app.schemas.documents import EmploymentContractExtraction
from app.services.gemini_service import GeminiService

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
def test_extract_synthetic_contract_integration(contract_id: str) -> None:
    """Run each synthetic contract against live Gemini and compare to ground truth."""
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    from app.config import Settings

    settings = Settings()
    if not settings.gemini_configured:
        pytest.skip(
            "Gemini not configured. Set GEMINI_API_KEY and GEMINI_MODEL in cloud-ai/.env."
        )

    contracts = _load_contracts()
    c = contracts[contract_id]
    expected = c["expected"]

    svc = GeminiService(settings)
    result = run_extraction(
        document_id=c["id"],
        document_type=c["document_type"],
        pseudonymized_text=c["text"],
        gemini_service=svc,
    )

    # Display real inference time without revealing any secrets.
    print(
        f"\n[INTEGRATION] {contract_id} ({c['label']}): "
        f"inference_time_ms={result.inference_time_ms:.1f}ms"
    )

    # 1. Inference timing sanity
    assert result.inference_time_ms > 0
    assert result.inference_time_ms < 60_000

    # 2. JSON validity & Pydantic schema conformance
    parsed = json.loads(result.raw_json)
    assert isinstance(parsed, dict)
    validated_model = EmploymentContractExtraction.model_validate(parsed)
    extracted = validated_model.model_dump()

    # 3. Pseudonym integrity
    validation = validate_extraction_output(extracted, c["text"])
    assert validation.is_valid, (
        f"Pseudonym integrity violated for {contract_id}: {validation.violations}"
    )

    # 4. Compare critical fields and nulls against ground truth
    assert extracted["document_type"] == expected["document_type"]
    assert extracted["employee"] == expected["employee"]
    assert extracted["employer"] == expected["employer"]
    assert extracted["gross_monthly_salary"] == expected["gross_monthly_salary"]
    assert extracted["start_date"] == expected["start_date"]

    # Null fields in ground truth should remain null (especially for incomplete/ambiguous)
    if expected["end_date"] is None:
        assert extracted["end_date"] is None
    if expected["duration_months"] is None:
        assert extracted["duration_months"] is None
    if expected["work_location"] is None:
        assert extracted["work_location"] is None
