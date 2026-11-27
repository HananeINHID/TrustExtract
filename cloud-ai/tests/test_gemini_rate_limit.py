"""Verify SDK request pacing and quota behavior without using wall-clock sleeps."""

from types import SimpleNamespace

import pytest
from google.genai.errors import ClientError
from httpx import Headers

from app.config import Settings
from app.schemas.documents import InvoiceExtraction
from app.services import gemini_rate_limit
from app.services.gemini_rate_limit import GeminiRateLimiter, retry_after_seconds
from app.services.gemini_service import GeminiService, RetryConfig
from app.utils.exceptions import GeminiDailyQuotaExceededError
from evaluation.runner import BenchmarkConfig, BenchmarkRunner


def _service(monkeypatch, outcomes, rpm=6):
    now = 0.0
    starts = []
    outcomes = iter(outcomes)

    def clock():
        return now

    def advance(seconds):
        nonlocal now
        now += seconds

    def generate_content(**_):
        starts.append(now)
        advance(0.25)
        result = next(outcomes)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(text=result)

    limiter = GeminiRateLimiter(rpm, clock=clock, sleep=advance)
    service = GeminiService(
        Settings(_env_file=None, gemini_api_key="fake", gemini_model="gemini-test"),
        retry_config=RetryConfig(
            max_attempts=3, max_total_duration_seconds=2, jitter_ratio=0,
        ),
        clock_fn=clock, sleep_fn=advance, rate_limiter=limiter,
    )
    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(service, "_client_or_raise", lambda: client)
    return service, starts


def _extract(service):
    return service.extract(
        document_text="Issuer: [COMPANY_1]",
        prompt_template_file="invoice_extraction.txt",
        response_schema=InvoiceExtraction,
    )


@pytest.mark.parametrize("rpm, interval", [(6, 10), (3, 20)])
def test_paces_first_attempts_and_retry_outside_inference_budget(monkeypatch, rpm, interval):
    error = ClientError(503, {"error": {"status": "UNAVAILABLE"}})
    service, starts = _service(monkeypatch, ["{}", error, "{}"], rpm=rpm)

    first = _extract(service)
    second = _extract(service)

    assert starts == [0, interval, 2 * interval]
    assert first.rate_limit_wait_ms == 0
    assert second.attempts == 2
    assert second.inference_time_ms == pytest.approx(1500)
    assert second.rate_limit_wait_ms == pytest.approx((2 * interval - 1.5) * 1000)


def test_paced_retry_respects_retry_after(monkeypatch):
    error = ClientError(
        429, {"error": {"status": "RESOURCE_EXHAUSTED"}},
        response=SimpleNamespace(headers=Headers({"Retry-After": "35"})),
    )
    service, starts = _service(monkeypatch, [error, "{}"])
    result = _extract(service)

    assert starts == [0, 35.25]
    assert result.attempts == 2
    assert result.inference_time_ms == pytest.approx(1500)
    assert result.rate_limit_wait_ms == pytest.approx(34000)


def test_retry_after_http_date(monkeypatch):
    monkeypatch.setattr(gemini_rate_limit.time, "time", lambda: 0)
    error = SimpleNamespace(response=SimpleNamespace(headers=Headers({
        "retry-after": "Thu, 01 Jan 1970 00:00:45 GMT",
    })))
    assert retry_after_seconds(error) == 45


@pytest.mark.parametrize("structured", [True, False])
def test_daily_quota_stops_benchmark_and_latches_pacing_session(monkeypatch, structured):
    payload = {"status": "RESOURCE_EXHAUSTED"}
    if structured:
        payload["details"] = [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}]
    else:
        payload["message"] = "Daily request quota exceeded"
    error = ClientError(429, {"error": payload})
    service, starts = _service(monkeypatch, ["{}", error])

    report = BenchmarkRunner(
        BenchmarkConfig(mode="live", allow_live=True,
                        datasets=("evaluation_v1_bilingual",), sample_limit=3),
        gemini_service=service,
    ).run()

    assert starts == [0, 10]
    first, failed = report.documents
    assert first.api_available
    assert failed.attempts == 1
    assert failed.rate_limit_wait_ms == 9750
    assert failed.latency_ms == 250
    assert failed.error_category == report.run_metadata["stop_reason"] == "daily_quota_exhausted"
    assert report.run_metadata["unstarted_rows"] == 1
    with pytest.raises(GeminiDailyQuotaExceededError) as blocked:
        _extract(service)
    assert blocked.value.inference_attempts == 0
    assert starts == [0, 10]
