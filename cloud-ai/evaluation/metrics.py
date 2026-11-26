"""Scientific evaluation metrics for TrustExtract Cloud AI — Phase 3.1.

Field Comparison Policy
-----------------------
For every evaluated scalar or list leaf ``(expected, predicted)`` after
normalization:

- ``expected is None`` and ``predicted is None``:
  **Correct null / correct absence** (``TN_null``). **Not counted as TP.**
- ``expected is not None`` and ``predicted is not None`` and equal:
  **True Positive** (``TP = 1``).
- ``expected is not None`` and ``predicted is not None`` and unequal:
  **Both False Positive and False Negative** (``FP = 1, FN = 1``), and
  counted as an incorrect non-null prediction.
- ``expected is not None`` and ``predicted is None``:
  **False Negative** (``FN = 1``) and counted as a missing field.
- ``expected is None`` and ``predicted is not None``:
  **False Positive** (``FP = 1``) and counted as a spurious prediction.

List Comparison Policy
----------------------
Configurable via :attr:`NormalizationConfig.list_policy`:

- ``"unordered"`` (default): multiset comparison after recursive element
  normalization (e.g. ``["Python", "SQL"]`` matches ``["SQL", "Python"]``).
- ``"ordered"``: index-by-index positional comparison after normalization.

Nested Object Comparison
------------------------
Dictionaries are recursively flattened into dotted paths
(e.g. ``"address.city"``) so each leaf is scored independently.

Zero-Denominator Handling
-------------------------
All ratios with a zero denominator return ``0.0`` deterministically rather than
raising ``ZeroDivisionError``.

Quality vs. Availability Separation
-----------------------------------
Service failures (e.g. HTTP 503 UNAVAILABLE, 429 quota, timeout, auth) reduce
``api_availability_rate`` and are logged in document-level reports, while
precision, recall, F1, field accuracy, and exact match are computed over
**available** API calls so transient outages do not distort extraction quality.
"""

from __future__ import annotations

import json
import math
import statistics
from dataclasses import dataclass, field
from typing import Any, Literal

from app.pipelines.validation import _all_tokens_in_text
from evaluation.normalization import NormalizationConfig, normalize_value

ComparisonStatus = Literal["tp", "fp", "fn", "fp_fn", "correct_null"]


def safe_div(numerator: float, denominator: float) -> float:
    """Return ``numerator / denominator`` or ``0.0`` when *denominator* is 0."""
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolation percentile (0..100). Returns 0.0 on empty input."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = int(math.floor(rank))
    hi = int(math.ceil(rank))
    if lo == hi:
        return float(ordered[lo])
    weight = rank - lo
    return float(ordered[lo] + weight * (ordered[hi] - ordered[lo]))


def _canonical_sort_key(item: Any) -> str:
    """Deterministic sort key for unordered list comparison."""
    return json.dumps(item, sort_keys=True, ensure_ascii=False, default=str)


def values_equal(
    expected: Any,
    predicted: Any,
    config: NormalizationConfig | None = None,
) -> bool:
    """Compare two values after applying *config* normalization and list policy."""
    cfg = config or NormalizationConfig()
    norm_exp = normalize_value(expected, cfg)
    norm_pred = normalize_value(predicted, cfg)

    if isinstance(norm_exp, bool) != isinstance(norm_pred, bool):
        return False

    if isinstance(norm_exp, list) and isinstance(norm_pred, list):
        if len(norm_exp) != len(norm_pred):
            return False
        if cfg.list_policy == "ordered":
            return all(
                values_equal(a, b, cfg) for a, b in zip(norm_exp, norm_pred, strict=True)
            )
        sorted_exp = sorted(norm_exp, key=_canonical_sort_key)
        sorted_pred = sorted(norm_pred, key=_canonical_sort_key)
        return all(
            values_equal(a, b, cfg) for a, b in zip(sorted_exp, sorted_pred, strict=True)
        )

    if isinstance(norm_exp, dict) and isinstance(norm_pred, dict):
        if set(norm_exp.keys()) != set(norm_pred.keys()):
            return False
        return all(values_equal(norm_exp[k], norm_pred[k], cfg) for k in norm_exp)

    return norm_exp == norm_pred


def extract_placeholder_token_set(obj: Any) -> set[str]:
    """Recursively collect all V1 (``[CAT_N]``) and legacy (``CAT_N``) tokens."""
    tokens: set[str] = set()
    if isinstance(obj, str):
        tokens.update(_all_tokens_in_text(obj))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            tokens.update(extract_placeholder_token_set(item))
    elif isinstance(obj, dict):
        for v in obj.values():
            tokens.update(extract_placeholder_token_set(v))
    return tokens


@dataclass(frozen=True)
class FieldComparison:
    """Outcome of comparing one expected/predicted leaf field."""

    field_path: str
    expected: Any
    predicted: Any
    normalized_expected: Any
    normalized_predicted: Any
    status: ComparisonStatus
    tp: int = 0
    fp: int = 0
    fn: int = 0
    correct_null: int = 0
    missing: int = 0
    incorrect: int = 0


def compare_field(
    field_path: str,
    expected: Any,
    predicted: Any,
    config: NormalizationConfig | None = None,
) -> FieldComparison:
    """Apply scientific TP/FP/FN/correct-null rules to a single field."""
    cfg = config or NormalizationConfig()
    norm_exp = normalize_value(expected, cfg)
    norm_pred = normalize_value(predicted, cfg)

    if norm_exp is None and norm_pred is None:
        return FieldComparison(
            field_path=field_path,
            expected=expected,
            predicted=predicted,
            normalized_expected=norm_exp,
            normalized_predicted=norm_pred,
            status="correct_null",
            correct_null=1,
        )

    if norm_exp is not None and norm_pred is None:
        return FieldComparison(
            field_path=field_path,
            expected=expected,
            predicted=predicted,
            normalized_expected=norm_exp,
            normalized_predicted=norm_pred,
            status="fn",
            fn=1,
            missing=1,
        )

    if norm_exp is None and norm_pred is not None:
        return FieldComparison(
            field_path=field_path,
            expected=expected,
            predicted=predicted,
            normalized_expected=norm_exp,
            normalized_predicted=norm_pred,
            status="fp",
            fp=1,
        )

    # Both non-null
    if values_equal(expected, predicted, cfg):
        return FieldComparison(
            field_path=field_path,
            expected=expected,
            predicted=predicted,
            normalized_expected=norm_exp,
            normalized_predicted=norm_pred,
            status="tp",
            tp=1,
        )

    # Wrong non-null prediction against non-null expected -> FP and FN
    return FieldComparison(
        field_path=field_path,
        expected=expected,
        predicted=predicted,
        normalized_expected=norm_exp,
        normalized_predicted=norm_pred,
        status="fp_fn",
        fp=1,
        fn=1,
        incorrect=1,
    )


def flatten_for_comparison(
    obj: dict[str, Any] | None,
    prefix: str = "",
) -> dict[str, Any]:
    """Flatten nested dictionaries into dotted leaf paths. Lists remain leaf values."""
    if not obj:
        return {}
    flat: dict[str, Any] = {}
    for key, val in obj.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(val, dict) and val:
            flat.update(flatten_for_comparison(val, prefix=path))
        elif isinstance(val, dict) and not val:
            flat[path] = None
        else:
            flat[path] = val
    return flat


def _ancestor_prefixes(dotted_key: str) -> list[str]:
    """Return all ancestor dotted prefixes for *dotted_key* (e.g. 'a.b.c' -> ['a', 'a.b'])."""
    parts = dotted_key.split(".")
    return [".".join(parts[:i]) for i in range(1, len(parts))]


def comparison_keys(
    flat_exp: dict[str, Any],
    flat_pred: dict[str, Any],
    extra_keys: set[str] | None = None,
) -> list[str]:
    """Return sorted leaf keys to compare, avoiding spurious null matches on dict prefixes.

    When one side has a non-empty nested dict at ``k`` (flattened into ``k.*``) and
    the other side has ``None`` at ``k``, comparing ``k`` directly would compare
    ``None`` against ``None`` and create a false ``correct_null``.
    """
    exp_prefixes = {p for k in flat_exp for p in _ancestor_prefixes(k)}
    pred_prefixes = {p for k in flat_pred for p in _ancestor_prefixes(k)}
    candidates = set(flat_exp) | set(flat_pred) | (extra_keys or set())

    selected: list[str] = []
    for key in sorted(candidates):
        if key in exp_prefixes and key not in flat_exp and flat_pred.get(key) is None:
            continue
        if key in pred_prefixes and key not in flat_pred and flat_exp.get(key) is None:
            continue
        selected.append(key)
    return selected


@dataclass
class DocumentEvaluationResult:
    """Full evaluation result for one document run (or failed attempt)."""

    document_id: str
    document_type: str
    language: str
    dataset_name: str = "custom"
    dataset_version: str = "v1"
    dataset_role: str = "evaluation"
    mode: str = "mock"
    repetition: int = 1
    api_available: bool = True
    json_valid: bool = True
    schema_valid: bool = True
    pseudonym_valid: bool = True
    pseudonym_violations: list[str] = field(default_factory=list)
    pseudonym_warnings: list[str] = field(default_factory=list)
    exact_match: bool = False
    field_comparisons: list[FieldComparison] = field(default_factory=list)
    tp: int = 0
    fp: int = 0
    fn: int = 0
    correct_null_count: int = 0
    evaluated_fields_count: int = 0
    expected_non_null_count: int = 0
    missing_count: int = 0
    incorrect_count: int = 0
    hallucination_count: int = 0
    expected_pseudonym_count: int = 0
    matched_pseudonym_count: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    field_accuracy: float = 0.0
    pseudonym_recall: float = 0.0
    latency_ms: float = 0.0
    attempts: int = 1
    error_category: str = "none"
    dataset_sha256: str = ""
    prompt_sha256: str = ""
    model_id: str = ""
    difficulty: str | None = None
    rate_limit_wait_ms: float = 0.0
    raw_model_text: str | None = field(default=None, repr=False)
    parsed_json: Any = field(default=None, repr=False)
    validated_extracted_fields: dict[str, Any] | None = field(default=None, repr=False)
    validation_error: str | None = None

    @property
    def retries(self) -> int:
        return max(0, self.attempts - 1)

    @property
    def execution_status(self) -> str:
        if self.mode == "dry_run":
            return "not_executed"
        return "succeeded" if self.api_available and self.schema_valid else "failed"


@dataclass(frozen=True)
class AggregateMetrics:
    """Scientific aggregate metrics across a collection of document evaluations."""

    document_count: int
    available_document_count: int
    failed_api_count: int
    field_precision: float
    field_recall: float
    micro_f1: float
    macro_f1: float
    field_accuracy: float
    document_exact_match: float
    json_validity_rate: float
    schema_validity_rate: float
    pseudonym_integrity_rate: float
    pseudonym_recall: float
    missing_field_rate: float
    incorrect_prediction_rate: float
    confirmed_hallucination_count: int
    api_availability_rate: float
    mean_latency_ms: float
    median_latency_ms: float
    p95_latency_ms: float
    mean_attempt_count: float
    total_tp: int
    total_fp: int
    total_fn: int
    total_correct_null: int
    total_missing: int
    total_incorrect: int


def compute_aggregate_metrics(results: list[DocumentEvaluationResult]) -> AggregateMetrics:
    """Compute all scientific aggregate metrics over *results*.

    Handles empty datasets and zero denominators gracefully (returning ``0.0``).
    """
    n_total = len(results)
    if n_total == 0:
        return AggregateMetrics(
            document_count=0,
            available_document_count=0,
            failed_api_count=0,
            field_precision=0.0,
            field_recall=0.0,
            micro_f1=0.0,
            macro_f1=0.0,
            field_accuracy=0.0,
            document_exact_match=0.0,
            json_validity_rate=0.0,
            schema_validity_rate=0.0,
            pseudonym_integrity_rate=0.0,
            pseudonym_recall=0.0,
            missing_field_rate=0.0,
            incorrect_prediction_rate=0.0,
            confirmed_hallucination_count=0,
            api_availability_rate=0.0,
            mean_latency_ms=0.0,
            median_latency_ms=0.0,
            p95_latency_ms=0.0,
            mean_attempt_count=0.0,
            total_tp=0,
            total_fp=0,
            total_fn=0,
            total_correct_null=0,
            total_missing=0,
            total_incorrect=0,
        )

    available = [r for r in results if r.api_available]
    n_avail = len(available)
    n_failed_api = n_total - n_avail

    # Quality metrics computed over available responses that produced parsed fields
    quality_docs = [r for r in available if r.schema_valid]
    n_quality = len(quality_docs)

    total_tp = sum(r.tp for r in quality_docs)
    total_fp = sum(r.fp for r in quality_docs)
    total_fn = sum(r.fn for r in quality_docs)
    total_correct_null = sum(r.correct_null_count for r in quality_docs)
    total_evaluated = sum(r.evaluated_fields_count for r in quality_docs)
    total_exp_non_null = sum(r.expected_non_null_count for r in quality_docs)
    total_missing = sum(r.missing_count for r in quality_docs)
    total_incorrect = sum(r.incorrect_count for r in quality_docs)
    total_hallucinations = sum(r.hallucination_count for r in quality_docs)
    total_exp_tokens = sum(r.expected_pseudonym_count for r in quality_docs)
    total_matched_tokens = sum(r.matched_pseudonym_count for r in quality_docs)

    precision = safe_div(total_tp, total_tp + total_fp)
    recall = safe_div(total_tp, total_tp + total_fn)
    micro_f1 = safe_div(2 * total_tp, 2 * total_tp + total_fp + total_fn)

    # Macro F1 across distinct field paths that have non-null support (TP+FP+FN > 0)
    per_field_counts: dict[str, list[int]] = {}
    for doc in quality_docs:
        for fc in doc.field_comparisons:
            bucket = per_field_counts.setdefault(fc.field_path, [0, 0, 0])
            bucket[0] += fc.tp
            bucket[1] += fc.fp
            bucket[2] += fc.fn
    field_f1s = [
        safe_div(2 * counts[0], 2 * counts[0] + counts[1] + counts[2])
        for counts in per_field_counts.values()
        if (counts[0] + counts[1] + counts[2]) > 0
    ]
    macro_f1 = safe_div(sum(field_f1s), len(field_f1s))

    field_accuracy = safe_div(total_tp + total_correct_null, total_evaluated)
    exact_match = safe_div(sum(1 for r in quality_docs if r.exact_match), n_avail)

    json_validity_rate = safe_div(sum(1 for r in available if r.json_valid), n_avail)
    schema_validity_rate = safe_div(n_quality, n_avail)
    pseudonym_integrity_rate = safe_div(
        sum(1 for r in quality_docs if r.pseudonym_valid), n_quality
    )
    pseudonym_recall = safe_div(total_matched_tokens, total_exp_tokens)
    missing_field_rate = safe_div(total_missing, total_exp_non_null)
    incorrect_prediction_rate = safe_div(total_incorrect, total_exp_non_null)

    api_availability_rate = safe_div(n_avail, n_total)
    latencies = [float(r.latency_ms) for r in results]
    attempts_list = [float(r.attempts) for r in results]

    return AggregateMetrics(
        document_count=n_total,
        available_document_count=n_avail,
        failed_api_count=n_failed_api,
        field_precision=precision,
        field_recall=recall,
        micro_f1=micro_f1,
        macro_f1=macro_f1,
        field_accuracy=field_accuracy,
        document_exact_match=exact_match,
        json_validity_rate=json_validity_rate,
        schema_validity_rate=schema_validity_rate,
        pseudonym_integrity_rate=pseudonym_integrity_rate,
        pseudonym_recall=pseudonym_recall,
        missing_field_rate=missing_field_rate,
        incorrect_prediction_rate=incorrect_prediction_rate,
        confirmed_hallucination_count=total_hallucinations,
        api_availability_rate=api_availability_rate,
        mean_latency_ms=statistics.mean(latencies),
        median_latency_ms=statistics.median(latencies),
        p95_latency_ms=percentile(latencies, 95.0),
        mean_attempt_count=statistics.mean(attempts_list),
        total_tp=total_tp,
        total_fp=total_fp,
        total_fn=total_fn,
        total_correct_null=total_correct_null,
        total_missing=total_missing,
        total_incorrect=total_incorrect,
    )


def field_accuracy(predicted: dict[str, Any], gold: dict[str, Any]) -> float:
    """Compute scalar/list field accuracy between *predicted* and *gold* dicts."""
    flat_gold = flatten_for_comparison(gold)
    flat_pred = flatten_for_comparison(predicted)
    all_keys = comparison_keys(flat_gold, flat_pred)
    if not all_keys:
        return 0.0
    matches = 0
    for key in all_keys:
        comp = compare_field(key, flat_gold.get(key), flat_pred.get(key))
        matches += comp.tp + comp.correct_null
    return safe_div(matches, len(all_keys))
