"""TrustExtract Cloud AI scientific evaluation framework (Phase 3.1)."""

from evaluation.evaluate import (
    APPROVED_V1_CATEGORY_COUNT,
    EvaluationConfig,
    EvaluationReport,
    evaluate_dataset,
    evaluate_document,
)
from evaluation.export import export_csv_report, export_json_report
from evaluation.metrics import (
    AggregateMetrics,
    DocumentEvaluationResult,
    FieldComparison,
    compare_field,
    compute_aggregate_metrics,
    field_accuracy,
)
from evaluation.normalization import NormalizationConfig, normalize_string, normalize_value
from evaluation.runner import (
    AVAILABLE_DATASETS,
    BenchmarkConfig,
    BenchmarkDocument,
    BenchmarkRunner,
    MockPrediction,
    load_benchmark_dataset,
    validate_datasets,
)

__all__ = [
    "APPROVED_V1_CATEGORY_COUNT",
    "AVAILABLE_DATASETS",
    "AggregateMetrics",
    "BenchmarkConfig",
    "BenchmarkDocument",
    "BenchmarkRunner",
    "DocumentEvaluationResult",
    "EvaluationConfig",
    "EvaluationReport",
    "FieldComparison",
    "MockPrediction",
    "NormalizationConfig",
    "compare_field",
    "compute_aggregate_metrics",
    "evaluate_dataset",
    "evaluate_document",
    "export_csv_report",
    "export_json_report",
    "field_accuracy",
    "load_benchmark_dataset",
    "normalize_string",
    "normalize_value",
    "validate_datasets",
]
