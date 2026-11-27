"""Exercise live-path instrumentation against a fake SDK client only."""

import csv
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.config import Settings
from app.services.gemini_service import GeminiService, RetryConfig
from evaluation.export import export_csv_report, export_json_report
from evaluation.runner import BenchmarkConfig, BenchmarkRunner

_DATASET = "evaluation_v1_bilingual"
_DOC = "EVAL_EN_INVOICE_001"
_SECRET = "test-key-never-export"
_VALID = ' { "issuer": "[COMPANY_1]" } '


@pytest.mark.parametrize(
    "retries, raw, category, parsed",
    [
        (0, _VALID, "none", {"issuer": "[COMPANY_1]"}),
        (1, _VALID, "none", {"issuer": "[COMPANY_1]"}),
        (2, None, "availability_error", None),
        (1, "{broken", "invalid_json", None),
        (1, '{"issuer": []}', "schema_validation_error", {"issuer": []}),
        (0, '{"issuer": "test-key-never-export"}', "none", {"issuer": "[REDACTED]"}),
    ],
)
def test_real_retry_loop_and_report_exports(monkeypatch, tmp_path, retries, raw, category, parsed):
    clock = [0.0]

    def generate(**kwargs):
        assert "dataset_version" not in kwargs["contents"]
        assert _SECRET not in kwargs["contents"]
        clock[0] += 0.125
        if raw is None or generate_content.call_count <= retries:
            error = RuntimeError("Mock SDK failure with private header " + _SECRET)
            error.code = 503
            raise error
        return SimpleNamespace(text=raw)

    generate_content = Mock(side_effect=generate)
    service = GeminiService(
        Settings(_env_file=None, gemini_api_key=_SECRET, gemini_model="gemini-test-model"),
        retry_config=RetryConfig(max_attempts=3, initial_delay_seconds=0.25, jitter_ratio=0),
        sleep_fn=lambda delay: clock.__setitem__(0, clock[0] + delay),
        clock_fn=lambda: clock[0],
    )
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(service, "_client_or_raise", lambda: client)
    report = BenchmarkRunner(
        BenchmarkConfig(mode="live", allow_live=True, datasets=(_DATASET,), document_ids=(_DOC,)),
        gemini_service=service,
    ).run()

    row, = report.documents
    assert row.attempts == generate_content.call_count == retries + 1
    assert row.retries == retries
    assert row.latency_ms == 125 * (retries + 1) + sum(250 * 2**i for i in range(retries))
    assert row.error_category == category
    assert row.execution_status == ("succeeded" if category == "none" else "failed")
    assert row.raw_model_text == (None if raw and _SECRET in raw else raw)
    assert row.parsed_json == parsed
    assert (row.validated_extracted_fields is not None) == (category == "none")
    assert (row.validation_error is not None) == (category in {"invalid_json", "schema_validation_error"})
    assert row.json_valid == (raw is not None and category != "invalid_json")
    assert row.schema_valid == (category == "none")

    json_path = export_json_report(report, tmp_path / "report.json")
    csv_path = export_csv_report(report, tmp_path / "report.csv")
    json_text = json_path.read_text(encoding="utf-8")
    csv_text = csv_path.read_text(encoding="utf-8")
    for exported in (json_text, csv_text):
        assert _SECRET not in exported
        assert "private header" not in exported
    payload = json.loads(json_text)
    exported_row, = payload["documents"]
    assert exported_row["raw_model_text"] == row.raw_model_text
    assert exported_row["parsed_json"] == parsed
    with csv_path.open(encoding="utf-8", newline="") as stream:
        csv_row, = csv.DictReader(stream)
    assert csv_row["raw_model_text"] == (row.raw_model_text or "")
    assert int(csv_row["retries"]) == retries
    assert csv_row["execution_status"] == row.execution_status
    metadata = payload["run_metadata"]
    assert json.loads(csv_row["run_metadata"]) == metadata
    artifacts = metadata["dataset_artifacts"][_DATASET]
    assert artifacts == {
        "dataset_version": "1.0",
        "dataset_sha256": "edbcacafc3e88607377acd1870beeaf795e4dd0c861eca4f14c322bec11b3c38",
        "ground_truth_version": "1.0.1",
        "ground_truth_sha256": "f274accf2f1c4e6be38d216f62e242aa947c3278424e4e4d4bbe2c66b717fbfc",
    }
    assert metadata["model_id"] == "gemini-test-model"
    assert metadata["started_at_utc"]
    assert len(metadata["git_commit"]) == 40
    assert len(metadata["prompt_sha256_by_type"]["invoice"]) == 64
    assert metadata["benchmark_configuration"]["retry_policy"]["max_attempts"] == 3


def test_difficulty_slices_use_existing_aggregation():
    report = BenchmarkRunner(BenchmarkConfig(mode="mock", datasets=(_DATASET,))).run()
    assert report.run_metadata["benchmark_configuration"]["mock_predictor"] == "ground_truth_copy_sanity_check"
    assert {level: metrics.document_count for level, metrics in report.per_difficulty_metrics.items()} == {
        "easy": 24, "medium": 24, "difficult": 12,
    }
    for metrics in report.per_difficulty_metrics.values():
        assert metrics.micro_f1 == metrics.schema_validity_rate == metrics.api_availability_rate == 1
        assert metrics.mean_latency_ms == 12
    assert all(row.raw_model_text is None for row in report.documents)


def test_raw_payload_is_excluded_outside_frozen_corpus(monkeypatch):
    service = GeminiService(
        Settings(_env_file=None, gemini_api_key=_SECRET, gemini_model="gemini-test-model"),
    )
    fake = Mock(return_value=SimpleNamespace(text='{"employer": "[COMPANY_1]"}'))
    client = SimpleNamespace(models=SimpleNamespace(generate_content=fake))
    monkeypatch.setattr(service, "_client_or_raise", lambda: client)

    report = BenchmarkRunner(
        BenchmarkConfig(mode="live", allow_live=True, datasets=("smoke_bilingual",),
                        document_ids=("SMOKE_FR_CONTRACT_001",)),
        gemini_service=service,
    ).run()

    row, = report.documents
    assert fake.call_count == row.attempts == 1
    assert row.schema_valid
    assert row.raw_model_text is row.parsed_json is row.validated_extracted_fields is None
