"""Core evaluation engine for TrustExtract Cloud AI — Phase 3.1.

Evaluates predicted structured extraction JSON dictionaries directly against
expected ground truth dictionaries, completely decoupled from the HTTP
``ExtractionResponse`` envelope (so lists such as CV ``skills`` and
``languages`` as well as nested dictionaries are evaluated accurately).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from app.pipelines.validation import V1_CATEGORIES, check_pseudonym_integrity
from evaluation.metrics import (
    AggregateMetrics,
    DocumentEvaluationResult,
    FieldComparison,
    compare_field,
    comparison_keys,
    compute_aggregate_metrics,
    extract_placeholder_token_set,
    flatten_for_comparison,
    safe_div,
    values_equal,
)
from evaluation.normalization import NormalizationConfig, normalize_value

# Approved V1 categories count invariant (22 categories)
APPROVED_V1_CATEGORY_COUNT = len(V1_CATEGORIES)


@dataclass(frozen=True)
class EvaluationConfig:
    """Configuration for document and dataset evaluation."""

    normalization: NormalizationConfig = field(default_factory=NormalizationConfig)
    exclude_fields: frozenset[str] = frozenset({"document_type"})


@dataclass
class EvaluationReport:
    """Full scientific evaluation report across documents and slices."""

    mode: str
    run_metadata: dict[str, Any]
    aggregate_metrics: AggregateMetrics
    per_language_metrics: dict[str, AggregateMetrics]
    per_document_type_metrics: dict[str, AggregateMetrics]
    per_dataset_version_metrics: dict[str, AggregateMetrics]
    documents: list[DocumentEvaluationResult]
    per_difficulty_metrics: dict[str, AggregateMetrics] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the complete evaluation report to JSON-compatible dicts."""
        return {
            "mode": self.mode,
            "run_metadata": self.run_metadata,
            "aggregate_metrics": asdict(self.aggregate_metrics),
            "per_language_metrics": {
                k: asdict(v) for k, v in sorted(self.per_language_metrics.items())
            },
            "per_document_type_metrics": {
                k: asdict(v) for k, v in sorted(self.per_document_type_metrics.items())
            },
            "per_dataset_version_metrics": {
                k: asdict(v) for k, v in sorted(self.per_dataset_version_metrics.items())
            },
            "per_difficulty_metrics": {
                k: asdict(v) for k, v in sorted(self.per_difficulty_metrics.items())
            },
            "documents": [
                dict(asdict(doc), retries=doc.retries, execution_status=doc.execution_status)
                for doc in self.documents
            ],
        }


_TRAILING_PAREN_RE = re.compile(r"\s*\([^)]*\)\s*$")


def _contains_item_matches(
    req_item: Any,
    pred_item: Any,
    config: NormalizationConfig,
) -> bool:
    """Match normalized list items, supporting nested dicts/lists and parenthetical details."""
    if values_equal(req_item, pred_item, config):
        return True
    if isinstance(req_item, str) and isinstance(pred_item, str) and "(" not in req_item:
        stripped = _TRAILING_PAREN_RE.sub("", pred_item).strip()
        if stripped and stripped == req_item:
            return True
    return False


def _evaluate_contains_field(
    target_field: str,
    required_items: list[Any],
    predicted_list: Any,
    config: NormalizationConfig,
) -> FieldComparison:
    """Evaluate subset-containment expectations such as ``skills_contains``."""
    norm_required = normalize_value(required_items, config)
    norm_pred = normalize_value(predicted_list, config)

    if not isinstance(norm_pred, list):
        return FieldComparison(
            field_path=target_field,
            expected=required_items,
            predicted=predicted_list,
            normalized_expected=norm_required,
            normalized_predicted=norm_pred,
            status="fn" if norm_pred is None else "fp_fn",
            fp=0 if norm_pred is None else 1,
            fn=1,
            missing=1 if norm_pred is None else 0,
            incorrect=0 if norm_pred is None else 1,
        )

    if all(
        any(_contains_item_matches(item, pred_item, config) for pred_item in norm_pred)
        for item in norm_required
    ):
        return FieldComparison(
            field_path=target_field,
            expected=required_items,
            predicted=predicted_list,
            normalized_expected=norm_required,
            normalized_predicted=norm_pred,
            status="tp",
            tp=1,
        )

    return FieldComparison(
        field_path=target_field,
        expected=required_items,
        predicted=predicted_list,
        normalized_expected=norm_required,
        normalized_predicted=norm_pred,
        status="fp_fn",
        fp=1,
        fn=1,
        incorrect=1,
    )


def evaluate_document(
    *,
    document_id: str,
    document_type: str,
    language: str,
    expected: dict[str, Any],
    predicted: dict[str, Any] | None,
    source_text: str,
    config: EvaluationConfig | None = None,
    dataset_name: str = "custom",
    dataset_version: str = "v1",
    dataset_role: str = "evaluation",
    mode: str = "mock",
    repetition: int = 1,
    api_available: bool = True,
    json_valid: bool = True,
    schema_valid: bool = True,
    latency_ms: float = 0.0,
    attempts: int = 1,
    error_category: str = "none",
    dataset_sha256: str = "",
    prompt_sha256: str = "",
    model_id: str = "",
) -> DocumentEvaluationResult:
    """Evaluate a single predicted extraction dict against expected ground truth.

    Reuses :func:`app.pipelines.validation.check_pseudonym_integrity` across
    all 22 approved V1 categories and legacy tokens.
    """
    cfg = config or EvaluationConfig()

    if not api_available or not schema_valid or predicted is None:
        return DocumentEvaluationResult(
            document_id=document_id,
            document_type=document_type,
            language=language,
            dataset_name=dataset_name,
            dataset_version=dataset_version,
            dataset_role=dataset_role,
            mode=mode,
            repetition=repetition,
            api_available=api_available,
            json_valid=json_valid,
            schema_valid=schema_valid,
            pseudonym_valid=False if api_available and not schema_valid else True,
            exact_match=False,
            latency_ms=latency_ms,
            attempts=attempts,
            error_category=error_category,
            dataset_sha256=dataset_sha256,
            prompt_sha256=prompt_sha256,
            model_id=model_id,
        )

    # Separate subset-containment expectations (e.g. skills_contains -> skills)
    contains_rules: dict[str, list[Any]] = {}
    filtered_expected: dict[str, Any] = {}
    for k, v in expected.items():
        if k in cfg.exclude_fields:
            continue
        if k.endswith("_contains") and isinstance(v, list):
            base_key = k[: -len("_contains")]
            contains_rules[base_key] = v
        else:
            filtered_expected[k] = v

    filtered_predicted = {
        k: v for k, v in predicted.items() if k not in cfg.exclude_fields
    }

    flat_exp = flatten_for_comparison(filtered_expected)
    flat_pred = flatten_for_comparison(filtered_predicted)

    # If expected specifies *_contains for a key, evaluate that key via containment
    # rather than exact list equality when the full expected list isn't specified.
    all_keys = comparison_keys(flat_exp, flat_pred, extra_keys=set(contains_rules))

    comparisons: list[FieldComparison] = []
    for key in all_keys:
        if key in contains_rules and key not in flat_exp:
            comp = _evaluate_contains_field(
                key,
                contains_rules[key],
                flat_pred.get(key),
                cfg.normalization,
            )
        else:
            comp = compare_field(
                key,
                flat_exp.get(key),
                flat_pred.get(key),
                cfg.normalization,
            )
        comparisons.append(comp)

    tp = sum(c.tp for c in comparisons)
    fp = sum(c.fp for c in comparisons)
    fn = sum(c.fn for c in comparisons)
    correct_null = sum(c.correct_null for c in comparisons)
    missing = sum(c.missing for c in comparisons)
    incorrect = sum(c.incorrect for c in comparisons)
    evaluated_count = len(comparisons)
    exp_non_null_count = tp + missing + incorrect

    exact_match = (fp == 0 and fn == 0)

    # Reuse existing pseudonym validation layer (22 V1 categories + legacy)
    validation = check_pseudonym_integrity(predicted, source_text)

    # Pseudonym recall: expected tokens preserved verbatim in predicted
    expected_tokens = extract_placeholder_token_set(filtered_expected)
    predicted_tokens = extract_placeholder_token_set(filtered_predicted)
    matched_tokens = expected_tokens & predicted_tokens

    return DocumentEvaluationResult(
        document_id=document_id,
        document_type=document_type,
        language=language,
        dataset_name=dataset_name,
        dataset_version=dataset_version,
        dataset_role=dataset_role,
        mode=mode,
        repetition=repetition,
        api_available=True,
        json_valid=True,
        schema_valid=True,
        pseudonym_valid=validation.is_valid,
        pseudonym_violations=list(validation.violations),
        pseudonym_warnings=list(validation.warnings),
        exact_match=exact_match,
        field_comparisons=comparisons,
        tp=tp,
        fp=fp,
        fn=fn,
        correct_null_count=correct_null,
        evaluated_fields_count=evaluated_count,
        expected_non_null_count=exp_non_null_count,
        missing_count=missing,
        incorrect_count=incorrect,
        hallucination_count=len(validation.violations),
        expected_pseudonym_count=len(expected_tokens),
        matched_pseudonym_count=len(matched_tokens),
        precision=safe_div(tp, tp + fp),
        recall=safe_div(tp, tp + fn),
        f1=safe_div(2 * tp, 2 * tp + fp + fn),
        field_accuracy=safe_div(tp + correct_null, evaluated_count),
        pseudonym_recall=safe_div(len(matched_tokens), len(expected_tokens)),
        latency_ms=latency_ms,
        attempts=attempts,
        error_category=error_category,
        dataset_sha256=dataset_sha256,
        prompt_sha256=prompt_sha256,
        model_id=model_id,
    )


def _group_metrics(
    results: list[DocumentEvaluationResult],
    key_fn,
) -> dict[str, AggregateMetrics]:
    buckets: dict[str, list[DocumentEvaluationResult]] = {}
    for res in results:
        buckets.setdefault(key_fn(res), []).append(res)
    return {k: compute_aggregate_metrics(v) for k, v in sorted(buckets.items())}


def evaluate_dataset(
    results: list[DocumentEvaluationResult],
    *,
    mode: str = "mock",
    run_metadata: dict[str, Any] | None = None,
) -> EvaluationReport:
    """Aggregate document results into an :class:`EvaluationReport`."""
    meta = dict(run_metadata or {})
    meta.setdefault("mode", mode)

    return EvaluationReport(
        mode=mode,
        run_metadata=meta,
        aggregate_metrics=compute_aggregate_metrics(results),
        per_language_metrics=_group_metrics(results, lambda r: r.language),
        per_document_type_metrics=_group_metrics(results, lambda r: r.document_type),
        per_dataset_version_metrics=_group_metrics(
            results, lambda r: f"{r.dataset_name} ({r.dataset_version})"
        ),
        documents=results,
        per_difficulty_metrics=_group_metrics(
            [row for row in results if row.difficulty is not None], lambda row: row.difficulty
        ),
    )


if __name__ == "__main__":
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from scripts.run_benchmark import main

    raise SystemExit(main())
