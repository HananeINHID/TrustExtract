"""Configurable benchmark runner for TrustExtract Cloud AI — Phase 3.1.

Supports three execution modes:
- ``dry_run``: zero API calls; validates datasets, prompts, hashes, schemas,
  and pseudonym integrity of expected ground truth without fabricating scores.
- ``mock``: runs deterministic mocked inference (configurable predictor) to
  test the full evaluation and export pipeline offline.
- ``live``: explicit opt-in live Gemini inference; requires ``allow_live=True``.

Dataset separation
------------------
- ``employment_contracts.json``: labeled ``historical_v0`` / ``historical_benchmark``.
- ``smoke_bilingual.json``: labeled ``v1`` / ``dev_smoke_fixture`` (development only,
  not held-out evaluation data).
- ``hybrid_integration_fixtures.json`` is intentionally excluded from scientific
  benchmarks and never sent to Gemini.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from app.config import Settings, get_settings
from app.pipelines.extraction import _DOCUMENT_TYPE_REGISTRY, run_extraction
from app.pipelines.validation import check_pseudonym_integrity
from app.schemas.request import SUPPORTED_DOCUMENT_TYPES_V1, SUPPORTED_LANGUAGES_V1
from app.services.gemini_rate_limit import GeminiRateLimiter
from app.services.gemini_service import GeminiService, get_prompt
from app.utils.exceptions import (
    GeminiAuthenticationError,
    GeminiDailyQuotaExceededError,
    GeminiEmptyResponseError,
    GeminiInvalidJSONError,
    GeminiNotConfiguredError,
    GeminiQuotaExceededError,
    GeminiSchemaValidationError,
    GeminiServiceUnavailableError,
    GeminiTimeoutError,
)
from evaluation.evaluate import (
    EvaluationConfig,
    EvaluationReport,
    evaluate_dataset,
    evaluate_document,
)
from evaluation.metrics import DocumentEvaluationResult
from evaluation.normalization import NormalizationConfig

ExecutionMode = Literal["dry_run", "mock", "live"]

_CLOUD_AI_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_DATASETS_DIR = _CLOUD_AI_ROOT / "datasets" / "synthetic"
_EVALUATION_DATASETS_DIR = _CLOUD_AI_ROOT / "datasets" / "evaluation"
_GROUND_TRUTH_DIR = _CLOUD_AI_ROOT / "datasets" / "ground_truth"
_PROMPTS_DIR = _CLOUD_AI_ROOT / "app" / "prompts"

AVAILABLE_DATASETS: tuple[str, ...] = (
    "employment_contracts",
    "smoke_bilingual",
    "evaluation_v1_bilingual",
)


@dataclass(frozen=True)
class BenchmarkDocument:
    """Normalized benchmark item loaded from an approved dataset file."""

    dataset_name: str
    dataset_version: str
    dataset_role: str
    document_id: str
    document_type: str
    language: str
    input_text: str
    expected: dict[str, Any]
    dataset_sha256: str
    difficulty: str | None = None
    frozen_dataset_version: str | None = None
    frozen_dataset_sha256: str | None = None
    ground_truth_version: str | None = None
    ground_truth_sha256: str | None = None


@dataclass(frozen=True)
class MockPrediction:
    """Return payload for custom mock predictors in ``mode='mock'``."""

    predicted: dict[str, Any] | None = None
    raw_json: str | None = None
    latency_ms: float = 15.0
    attempts: int = 1
    error: Exception | None = None


MockPredictor = Callable[[BenchmarkDocument, int], MockPrediction]


@dataclass(frozen=True)
class BenchmarkConfig:
    """Configuration controlling benchmark selection and execution."""

    mode: ExecutionMode = "dry_run"
    datasets: tuple[str, ...] = ("employment_contracts", "smoke_bilingual")
    document_types: tuple[str, ...] | None = None
    languages: tuple[str, ...] | None = None
    document_ids: tuple[str, ...] | None = None
    sample_limit: int | None = None
    repetitions: int = 1
    model_id: str | None = None
    allow_live: bool = False
    datasets_dir: Path = _DEFAULT_DATASETS_DIR
    normalization: NormalizationConfig = field(default_factory=NormalizationConfig)

    def __post_init__(self) -> None:
        if self.repetitions < 1:
            raise ValueError("repetitions must be >= 1")
        if self.sample_limit is not None and self.sample_limit < 0:
            raise ValueError("sample_limit must be >= 0")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_benchmark_dataset(
    dataset_name: str,
    datasets_dir: Path = _DEFAULT_DATASETS_DIR,
) -> list[BenchmarkDocument]:
    """Load one approved dataset while preserving version and role provenance."""
    if dataset_name == "employment_contracts":
        path = datasets_dir / "employment_contracts.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        file_hash = _sha256_file(path)
        docs: list[BenchmarkDocument] = []
        for key in sorted(raw):
            item = raw[key]
            docs.append(
                BenchmarkDocument(
                    dataset_name="employment_contracts",
                    dataset_version="historical_v0",
                    dataset_role="historical_benchmark",
                    document_id=str(item["id"]),
                    document_type=str(item["document_type"]),
                    language="fr",
                    input_text=str(item["text"]),
                    expected=dict(item["expected"]),
                    dataset_sha256=file_hash,
                )
            )
        return docs

    if dataset_name == "smoke_bilingual":
        path = datasets_dir / "smoke_bilingual.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        file_hash = _sha256_file(path)
        docs = []
        for key in sorted(raw):
            item = raw[key]
            req = item["request"]
            docs.append(
                BenchmarkDocument(
                    dataset_name="smoke_bilingual",
                    dataset_version="v1",
                    dataset_role="dev_smoke_fixture",
                    document_id=str(req["document_id"]),
                    document_type=str(req["document_type"]),
                    language=str(req["language"]),
                    input_text=str(req["anonymized_text"]),
                    expected=dict(item["expected"]),
                    dataset_sha256=file_hash,
                )
            )
        return docs

    if dataset_name == "evaluation_v1_bilingual":
        # 60-document frozen held-out bilingual benchmark (Missions 2 & 3).
        eval_dir = _EVALUATION_DATASETS_DIR
        gt_dir = _GROUND_TRUTH_DIR
        manifest_path = eval_dir / "manifest.json"
        freeze_path = gt_dir / "freeze_manifest.json"
        gt_path = gt_dir / "evaluation_v1_bilingual.json"

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        freeze_manifest = json.loads(freeze_path.read_text(encoding="utf-8"))
        gt_bytes = gt_path.read_bytes()
        gt_hash = hashlib.sha256(gt_bytes).hexdigest()
        expected_gt_hash = freeze_manifest["ground_truth_sha256"]
        if gt_hash != expected_gt_hash:
            raise ValueError(
                f"Ground-truth SHA-256 mismatch for '{gt_path.name}': "
                f"freeze_manifest={expected_gt_hash!r}, actual={gt_hash!r}."
            )
        ground_truth = json.loads(gt_bytes)

        file_order = [
            "employment_contracts_fr.json",
            "employment_contracts_en.json",
            "invoices_fr.json",
            "invoices_en.json",
            "cvs_fr.json",
            "cvs_en.json",
        ]
        docs = []
        raw_items_in_order: list[dict[str, Any]] = []
        for fname in file_order:
            fpath = eval_dir / fname
            file_bytes = fpath.read_bytes()
            file_hash = hashlib.sha256(file_bytes).hexdigest()
            expected_hash = manifest["files"][fname]["sha256"]
            frozen_file_hash = freeze_manifest["dataset_files"][fname]["sha256"]
            if file_hash != expected_hash or file_hash != frozen_file_hash:
                raise ValueError(
                    f"SHA-256 mismatch for '{fname}': "
                    f"manifest={expected_hash!r}, freeze={frozen_file_hash!r}, actual={file_hash!r}."
                )
            items = json.loads(file_bytes)
            raw_items_in_order.extend(items)
            for item in items:
                sample_id = str(item["sample_id"])
                if sample_id not in ground_truth:
                    raise ValueError(
                        f"Missing ground-truth annotation for sample_id '{sample_id}'."
                    )
                gt_entry = ground_truth[sample_id]
                if (
                    gt_entry["document_type"] != item["document_type"]
                    or gt_entry["language"] != item["language"]
                    or gt_entry["difficulty"] != item["difficulty"]
                    or item["dataset_version"] != freeze_manifest["dataset_version"]
                    or manifest["dataset_version"] != freeze_manifest["dataset_version"]
                ):
                    raise ValueError(
                        f"Ground-truth metadata mismatch for sample_id '{sample_id}'."
                    )
                # Map sample_id -> document_id.
                # Keep difficulty and version as local metadata — never sent to Gemini.
                docs.append(
                    BenchmarkDocument(
                        dataset_name="evaluation_v1_bilingual",
                        dataset_version="v1",
                        dataset_role="held_out_benchmark",
                        document_id=sample_id,
                        document_type=str(item["document_type"]),
                        language=str(item["language"]),
                        input_text=str(item["anonymized_text"]),
                        expected=dict(gt_entry["expected"]),
                        dataset_sha256=file_hash,
                        difficulty=item["difficulty"],
                        frozen_dataset_version=freeze_manifest["dataset_version"],
                        frozen_dataset_sha256=freeze_manifest["dataset_sha256"],
                        ground_truth_version=freeze_manifest["ground_truth_version"],
                        ground_truth_sha256=gt_hash,
                    )
                )

        canonical_hash = _sha256_text(
            json.dumps(raw_items_in_order, sort_keys=True, ensure_ascii=False)
        )
        if canonical_hash != freeze_manifest["dataset_sha256"]:
            raise ValueError(
                f"Aggregate dataset SHA-256 mismatch: "
                f"freeze_manifest={freeze_manifest['dataset_sha256']!r}, actual={canonical_hash!r}."
            )
        return docs

    raise ValueError(
        f"Unknown benchmark dataset '{dataset_name}'. "
        f"Supported: {', '.join(AVAILABLE_DATASETS)}."
    )


def validate_datasets(
    dataset_names: tuple[str, ...] = AVAILABLE_DATASETS,
    datasets_dir: Path = _DEFAULT_DATASETS_DIR,
) -> dict[str, dict[str, Any]]:
    """Validate structure, types, languages, and expected pseudonyms of datasets."""
    summary: dict[str, dict[str, Any]] = {}
    for name in dataset_names:
        docs = load_benchmark_dataset(name, datasets_dir=datasets_dir)
        errors: list[str] = []
        for doc in docs:
            if doc.document_type not in SUPPORTED_DOCUMENT_TYPES_V1:
                errors.append(f"{doc.document_id}: unsupported type '{doc.document_type}'")
            if doc.language not in SUPPORTED_LANGUAGES_V1:
                errors.append(f"{doc.document_id}: unsupported language '{doc.language}'")
            if not doc.input_text.strip():
                errors.append(f"{doc.document_id}: empty input text")
            val_res = check_pseudonym_integrity(doc.expected, doc.input_text)
            if val_res.has_violations:
                errors.append(
                    f"{doc.document_id}: expected pseudonym violations: {val_res.violations}"
                )
        summary[name] = {
            "count": len(docs),
            "valid": len(errors) == 0,
            "errors": errors,
            "dataset_sha256": docs[0].dataset_sha256 if docs else "",
            "dataset_version": docs[0].dataset_version if docs else "",
            "dataset_role": docs[0].dataset_role if docs else "",
        }
    return summary


def _default_mock_predictor(doc: BenchmarkDocument, _repetition: int) -> MockPrediction:
    """Default deterministic mock returning a clean schema-shaped copy of expected."""
    if not doc.expected:
        # No ground truth yet (e.g. evaluation_v1_bilingual before Mission 3).
        # Return an error so the runner records it cleanly rather than crashing.
        return MockPrediction(
            predicted=None,
            error=GeminiSchemaValidationError(
                "No ground truth available for mock prediction; "
                "run Mission 3 to generate expected values."
            ),
        )
    schema_cls, _ = _DOCUMENT_TYPE_REGISTRY[doc.document_type]
    # Adapt smoke_bilingual *_contains keys into list fields when validating schema
    adapted: dict[str, Any] = {}
    for k, v in doc.expected.items():
        if k.endswith("_contains"):
            adapted[k[: -len("_contains")]] = list(v)
        else:
            adapted[k] = v
    model: BaseModel = schema_cls.model_validate(adapted)
    return MockPrediction(
        predicted=model.model_dump(),
        latency_ms=12.0,
        attempts=1,
    )


def _classify_error(exc: Exception) -> tuple[str, bool, bool, bool]:
    """Map an exception to ``(error_category, api_available, json_valid, schema_valid)``."""
    if isinstance(exc, GeminiServiceUnavailableError):
        return ("availability_error", False, False, False)
    if isinstance(exc, GeminiDailyQuotaExceededError):
        return ("daily_quota_exhausted", False, False, False)
    if isinstance(exc, GeminiQuotaExceededError):
        return ("quota_error", False, False, False)
    if isinstance(exc, GeminiAuthenticationError):
        return ("auth_error", False, False, False)
    if isinstance(exc, GeminiNotConfiguredError):
        return ("not_configured_error", False, False, False)
    if isinstance(exc, GeminiTimeoutError):
        return ("timeout_error", False, False, False)
    if isinstance(exc, GeminiEmptyResponseError):
        return ("empty_response", True, False, False)
    if isinstance(exc, GeminiInvalidJSONError):
        return ("invalid_json", True, False, False)
    if isinstance(exc, GeminiSchemaValidationError):
        return ("schema_validation_error", True, True, False)
    return ("unexpected_error", False, False, False)


def _redact_prediction(value: Any, api_key: str) -> Any:
    """Remove credential-like strings from model output before scoring or export."""
    if isinstance(value, str):
        if api_key:
            value = value.replace(api_key, "[REDACTED]")
        return re.sub(r"AIza[0-9A-Za-z_-]{35}", "[REDACTED]", value)
    if isinstance(value, dict):
        return {_redact_prediction(k, api_key): _redact_prediction(v, api_key) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_prediction(item, api_key) for item in value]
    return value


class BenchmarkRunner:
    """Deterministic benchmark runner with dry-run, mock, and opt-in live modes."""

    def __init__(
        self,
        config: BenchmarkConfig | None = None,
        *,
        settings: Settings | None = None,
        gemini_service: GeminiService | None = None,
        mock_predictor: MockPredictor | None = None,
    ) -> None:
        self.config = config or BenchmarkConfig()
        self._settings = settings
        self._gemini_service = gemini_service
        self._mock_predictor = mock_predictor or _default_mock_predictor

    def select_documents(self) -> list[BenchmarkDocument]:
        """Load, filter, and deterministically order benchmark documents."""
        docs: list[BenchmarkDocument] = []
        for ds_name in self.config.datasets:
            docs.extend(
                load_benchmark_dataset(ds_name, datasets_dir=self.config.datasets_dir)
            )

        if self.config.document_types:
            allowed_types = set(self.config.document_types)
            docs = [d for d in docs if d.document_type in allowed_types]

        if self.config.languages:
            allowed_langs = set(self.config.languages)
            docs = [d for d in docs if d.language in allowed_langs]

        if self.config.document_ids:
            allowed_ids = set(self.config.document_ids)
            docs = [d for d in docs if d.document_id in allowed_ids]

        # Deterministic sort independent of JSON key order or OS directory traversal
        docs.sort(key=lambda d: (d.dataset_version, d.dataset_name, d.document_id))

        if self.config.sample_limit is not None:
            docs = docs[: self.config.sample_limit]

        return docs

    def _get_live_service(self) -> tuple[GeminiService, str]:
        if not self.config.allow_live:
            raise RuntimeError(
                "Live Gemini inference requires explicit opt-in (allow_live=True)."
            )
        if self._gemini_service is not None:
            svc_settings = getattr(self._gemini_service, "settings", None) or getattr(
                self._gemini_service, "_settings", None
            )
            svc_model = getattr(svc_settings, "gemini_model", "") if svc_settings else ""
            fallback_model = self._settings.gemini_model if self._settings else ""
            if self.config.model_id and svc_model and self.config.model_id != svc_model:
                raise ValueError("Benchmark model override differs from injected service model.")
            model_id = svc_model or self.config.model_id or fallback_model
            return self._gemini_service, model_id

        base_settings = self._settings or get_settings()
        if self.config.model_id and self.config.model_id != base_settings.gemini_model:
            effective = base_settings.model_copy(update={"gemini_model": self.config.model_id})
        else:
            effective = base_settings
        svc = GeminiService(
            effective, rate_limiter=GeminiRateLimiter(effective.gemini_benchmark_requests_per_minute)
        )
        svc.require_configured()
        return svc, effective.gemini_model

    def run(self) -> EvaluationReport:
        """Execute the configured benchmark and return a complete report."""
        started_at = datetime.now(timezone.utc).isoformat()
        git = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=_CLOUD_AI_ROOT,
            capture_output=True, text=True, check=False,
        )
        docs = self.select_documents()
        eval_cfg = EvaluationConfig(normalization=self.config.normalization)

        prompt_hashes: dict[str, str] = {}
        for doc_type, (_schema_cls, prompt_file) in _DOCUMENT_TYPE_REGISTRY.items():
            prompt_hashes[doc_type] = _sha256_text(get_prompt(prompt_file))

        live_svc: GeminiService | None = None
        if self.config.mode == "live":
            live_svc, active_model = self._get_live_service()
        elif self.config.mode == "mock":
            active_model = self.config.model_id or "mock-deterministic"
        else:
            active_model = self.config.model_id or "dry-run-none"

        live_settings = live_svc._settings if live_svc is not None else None
        api_key = live_settings.gemini_api_key.strip() if live_settings is not None else ""
        results: list[DocumentEvaluationResult] = []
        dry_run_checks: list[dict[str, Any]] = []

        stop_reason = None
        for rep in range(1, self.config.repetitions + 1):
            if stop_reason:
                break
            for doc in docs:
                prompt_hash = prompt_hashes[doc.document_type]
                if self.config.mode == "dry_run":
                    val_res = check_pseudonym_integrity(doc.expected, doc.input_text)
                    schema_cls, _ = _DOCUMENT_TYPE_REGISTRY[doc.document_type]
                    adapted = {
                        (k[: -len("_contains")] if k.endswith("_contains") else k): v
                        for k, v in doc.expected.items()
                    }
                    # Skip expected-schema validation when ground truth is absent
                    # (empty expected dict means Mission 3 has not run yet).
                    if not adapted:
                        schema_ok = True  # No ground truth to validate — not an error.
                    else:
                        schema_ok = True
                        try:
                            schema_cls.model_validate(adapted)
                        except Exception:
                            schema_ok = False

                    dry_run_checks.append(
                        {
                            "dataset_name": doc.dataset_name,
                            "dataset_version": doc.dataset_version,
                            "document_id": doc.document_id,
                            "document_type": doc.document_type,
                            "language": doc.language,
                            "expected_schema_valid": schema_ok,
                            "expected_pseudonym_valid": val_res.is_valid,
                            "prompt_sha256": prompt_hash,
                            "dataset_sha256": doc.dataset_sha256,
                        }
                    )
                    results.append(
                        evaluate_document(
                            document_id=doc.document_id,
                            document_type=doc.document_type,
                            language=doc.language,
                            expected=doc.expected,
                            predicted=None,
                            source_text=doc.input_text,
                            config=eval_cfg,
                            dataset_name=doc.dataset_name,
                            dataset_version=doc.dataset_version,
                            dataset_role=doc.dataset_role,
                            mode="dry_run",
                            repetition=rep,
                            api_available=False,
                            json_valid=False,
                            schema_valid=False,
                            latency_ms=0.0,
                            attempts=0,
                            error_category=(
                                "dry_run_not_executed"
                                if (schema_ok and val_res.is_valid)
                                else "dry_run_validation_error"
                            ),
                            dataset_sha256=doc.dataset_sha256,
                            prompt_sha256=prompt_hash,
                            model_id=active_model,
                        )
                    )
                    continue

                if self.config.mode == "mock":
                    mock_out = self._mock_predictor(doc, rep)
                    if mock_out.error is not None:
                        err_cat, avail, json_ok, schema_ok = _classify_error(mock_out.error)
                        results.append(
                            evaluate_document(
                                document_id=doc.document_id,
                                document_type=doc.document_type,
                                language=doc.language,
                                expected=doc.expected,
                                predicted=None,
                                source_text=doc.input_text,
                                config=eval_cfg,
                                dataset_name=doc.dataset_name,
                                dataset_version=doc.dataset_version,
                                dataset_role=doc.dataset_role,
                                mode="mock",
                                repetition=rep,
                                api_available=avail,
                                json_valid=json_ok,
                                schema_valid=schema_ok,
                                latency_ms=mock_out.latency_ms,
                                attempts=mock_out.attempts,
                                error_category=err_cat,
                                dataset_sha256=doc.dataset_sha256,
                                prompt_sha256=prompt_hash,
                                model_id=active_model,
                            )
                        )
                        continue

                    schema_cls, _ = _DOCUMENT_TYPE_REGISTRY[doc.document_type]
                    predicted_dict = mock_out.predicted
                    json_ok = True
                    schema_ok = True
                    err_cat = "none"
                    if mock_out.raw_json is not None and predicted_dict is None:
                        try:
                            parsed = json.loads(mock_out.raw_json)
                            validated = schema_cls.model_validate(parsed)
                            predicted_dict = validated.model_dump()
                        except json.JSONDecodeError:
                            json_ok = False
                            schema_ok = False
                            err_cat = "invalid_json"
                        except Exception:
                            schema_ok = False
                            err_cat = "schema_validation_error"
                    elif predicted_dict is not None:
                        try:
                            validated = schema_cls.model_validate(predicted_dict)
                            predicted_dict = validated.model_dump()
                        except Exception:
                            schema_ok = False
                            predicted_dict = None
                            err_cat = "schema_validation_error"

                    results.append(
                        evaluate_document(
                            document_id=doc.document_id,
                            document_type=doc.document_type,
                            language=doc.language,
                            expected=doc.expected,
                            predicted=predicted_dict,
                            source_text=doc.input_text,
                            config=eval_cfg,
                            dataset_name=doc.dataset_name,
                            dataset_version=doc.dataset_version,
                            dataset_role=doc.dataset_role,
                            mode="mock",
                            repetition=rep,
                            api_available=True,
                            json_valid=json_ok,
                            schema_valid=schema_ok,
                            latency_ms=mock_out.latency_ms,
                            attempts=mock_out.attempts,
                            error_category=err_cat,
                            dataset_sha256=doc.dataset_sha256,
                            prompt_sha256=prompt_hash,
                            model_id=active_model,
                        )
                    )
                    continue

                # mode == "live"
                assert live_svc is not None
                t0 = time.monotonic()
                try:
                    # Only doc.input_text (already pseudonymized) is sent to Gemini
                    pipeline_res = run_extraction(
                        document_id=doc.document_id,
                        document_type=doc.document_type,
                        pseudonymized_text=doc.input_text,
                        gemini_service=live_svc,
                    )
                    fields = _redact_prediction(pipeline_res.to_dict(), api_key)
                    results.append(
                        evaluate_document(
                            document_id=doc.document_id,
                            document_type=doc.document_type,
                            language=doc.language,
                            expected=doc.expected,
                            predicted=fields,
                            source_text=doc.input_text,
                            config=eval_cfg,
                            dataset_name=doc.dataset_name,
                            dataset_version=doc.dataset_version,
                            dataset_role=doc.dataset_role,
                            mode="live",
                            repetition=rep,
                            api_available=True,
                            json_valid=True,
                            schema_valid=True,
                            latency_ms=pipeline_res.inference_time_ms,
                            attempts=pipeline_res.attempts,
                            error_category="none",
                            dataset_sha256=doc.dataset_sha256,
                            prompt_sha256=prompt_hash,
                            model_id=active_model,
                        )
                    )
                    results[-1].rate_limit_wait_ms = pipeline_res.rate_limit_wait_ms
                    raw_text = pipeline_res.raw_json
                    parsed = pipeline_res.parsed_json
                    if doc.frozen_dataset_sha256 is not None:
                        results[-1].validated_extracted_fields = fields
                except Exception as exc:
                    elapsed_ms = getattr(exc, "inference_time_ms", None)
                    if elapsed_ms is None:
                        elapsed_ms = (time.monotonic() - t0) * 1000.0
                    err_cat, avail, json_ok, schema_ok = _classify_error(exc)
                    results.append(
                        evaluate_document(
                            document_id=doc.document_id,
                            document_type=doc.document_type,
                            language=doc.language,
                            expected=doc.expected,
                            predicted=None,
                            source_text=doc.input_text,
                            config=eval_cfg,
                            dataset_name=doc.dataset_name,
                            dataset_version=doc.dataset_version,
                            dataset_role=doc.dataset_role,
                            mode="live",
                            repetition=rep,
                            api_available=avail,
                            json_valid=json_ok,
                            schema_valid=schema_ok,
                            latency_ms=elapsed_ms,
                            attempts=getattr(exc, "inference_attempts", 0),
                            error_category=err_cat,
                            dataset_sha256=doc.dataset_sha256,
                            prompt_sha256=prompt_hash,
                            model_id=active_model,
                        )
                    )

                    results[-1].rate_limit_wait_ms = getattr(exc, "rate_limit_wait_ms", 0.0)
                    if isinstance(exc, GeminiQuotaExceededError):
                        stop_reason = err_cat
                    raw_text = getattr(exc, "raw_model_text", None)
                    parsed = getattr(exc, "parsed_json", None)
                    if doc.frozen_dataset_sha256 is not None and err_cat in {
                        "invalid_json", "schema_validation_error", "empty_response",
                    }:
                        results[-1].validation_error = _redact_prediction(exc.message, api_key)

                # Only the verified synthetic corpus is eligible for raw exports.
                if doc.frozen_dataset_sha256 is not None:
                    safe_parsed = _redact_prediction(parsed, api_key)
                    results[-1].parsed_json = safe_parsed
                    if safe_parsed == parsed:
                        results[-1].raw_model_text = _redact_prediction(raw_text, api_key)

                if stop_reason:
                    break

        by_document = {(doc.dataset_name, doc.document_id): doc for doc in docs}
        for result in results:
            result.difficulty = by_document[result.dataset_name, result.document_id].difficulty

        dataset_artifacts = {
            doc.dataset_name: {
                "dataset_version": doc.frozen_dataset_version or doc.dataset_version,
                "dataset_sha256": doc.frozen_dataset_sha256 or doc.dataset_sha256,
                "ground_truth_version": doc.ground_truth_version,
                "ground_truth_sha256": doc.ground_truth_sha256,
            }
            for doc in docs
        }
        metadata: dict[str, Any] = {
            "mode": self.config.mode,
            "started_at_utc": started_at,
            "git_commit": git.stdout.strip() if git.returncode == 0 else None,
            "dataset_artifacts": dataset_artifacts,
            "benchmark_configuration": {
                "allow_live": self.config.allow_live,
                "normalization": asdict(self.config.normalization),
                "mock_predictor": (
                    "ground_truth_copy_sanity_check"
                    if self._mock_predictor is _default_mock_predictor else "custom"
                ) if self.config.mode == "mock" else None,
                "retry_policy": asdict(live_svc._retry_config) if live_svc is not None else None,
                "request_timeout_ms": live_settings.gemini_request_timeout_ms if live_settings else None,
                "minimum_request_start_interval_seconds": (
                    live_svc._rate_limiter.interval_seconds
                    if live_svc is not None and live_svc._rate_limiter is not None else None
                ),
            },
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "datasets": list(self.config.datasets),
            "selected_document_count": len(docs),
            "stop_reason": stop_reason,
            "unstarted_rows": len(docs) * self.config.repetitions - len(results),
            "total_rate_limit_wait_ms": sum(row.rate_limit_wait_ms for row in results),
            "repetitions": self.config.repetitions,
            "model_id": active_model,
            "prompt_sha256_by_type": prompt_hashes,
            "filters": {
                "document_types": list(self.config.document_types)
                if self.config.document_types
                else None,
                "languages": list(self.config.languages) if self.config.languages else None,
                "document_ids": list(self.config.document_ids)
                if self.config.document_ids
                else None,
                "sample_limit": self.config.sample_limit,
            },
        }
        if dry_run_checks:
            metadata["dry_run_checks"] = dry_run_checks

        return evaluate_dataset(results, mode=self.config.mode, run_metadata=metadata)
