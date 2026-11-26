"""CLI entry point for TrustExtract Cloud AI scientific benchmarking.

Usage examples (from ``cloud-ai/``):
  python scripts/run_benchmark.py validate-datasets
  python scripts/run_benchmark.py dry-run
  python scripts/run_benchmark.py mock --language fr --export-json ../benchmarks/results/mock_fr.json
  python scripts/run_benchmark.py live --confirm-live   # requires RUN_GEMINI_INTEGRATION=1
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

# Ensure cloud-ai/ is importable when invoked as ``python scripts/run_benchmark.py``
_CLOUD_AI_ROOT = Path(__file__).resolve().parents[1]
if str(_CLOUD_AI_ROOT) not in sys.path:
    sys.path.insert(0, str(_CLOUD_AI_ROOT))

from evaluation.export import export_csv_report, export_json_report  # noqa: E402
from evaluation.runner import (  # noqa: E402
    AVAILABLE_DATASETS,
    BenchmarkConfig,
    BenchmarkRunner,
    validate_datasets,
)


def _add_common_filter_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--dataset",
        action="append",
        choices=AVAILABLE_DATASETS,
        dest="datasets",
        help="Dataset(s) to include. Defaults to all approved datasets.",
    )
    parser.add_argument(
        "--doc-type",
        action="append",
        choices=("employment_contract", "invoice", "cv"),
        dest="document_types",
        help="Filter by document type.",
    )
    parser.add_argument(
        "--language",
        action="append",
        choices=("fr", "en"),
        dest="languages",
        help="Filter by language (fr or en).",
    )
    parser.add_argument(
        "--doc-id",
        action="append",
        dest="document_ids",
        help="Evaluate only specific document_id(s).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of documents after deterministic sorting.",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=1,
        help="Number of repetitions per document (default: 1).",
    )
    parser.add_argument(
        "--model",
        dest="model_id",
        default=None,
        help="Explicit model identifier override.",
    )
    parser.add_argument(
        "--export-json",
        default=None,
        help="Optional path to export JSON report.",
    )
    parser.add_argument(
        "--export-csv",
        default=None,
        help="Optional path to export document-level CSV report.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="TrustExtract Cloud AI Scientific Evaluation CLI (Phase 3.1)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-datasets", help="Validate available synthetic datasets.")
    p_val.add_argument(
        "--dataset",
        action="append",
        choices=AVAILABLE_DATASETS,
        dest="datasets",
        help="Dataset(s) to validate.",
    )

    p_dry = sub.add_parser("dry-run", help="Validate datasets and prompts with zero API calls.")
    _add_common_filter_args(p_dry)

    p_mock = sub.add_parser("mock", help="Run deterministic mocked evaluation offline.")
    _add_common_filter_args(p_mock)

    p_live = sub.add_parser(
        "live",
        help="Run live Gemini evaluation (requires --confirm-live and RUN_GEMINI_INTEGRATION=1).",
    )
    _add_common_filter_args(p_live)
    p_live.add_argument(
        "--confirm-live",
        action="store_true",
        help="Explicit opt-in confirming live Gemini API usage.",
    )

    return parser


def _print_summary(report) -> None:
    agg = report.aggregate_metrics
    print(f"=== TrustExtract Evaluation Summary (mode={report.mode}) ===")
    print(f"Model: {report.run_metadata.get('model_id')}")
    print(f"Rate-limit wait (ms):    {report.run_metadata['total_rate_limit_wait_ms']:.2f}")
    if report.run_metadata["stop_reason"]:
        print(
            f"Stopped: {report.run_metadata['stop_reason']} | "
            f"{report.run_metadata['unstarted_rows']} unstarted rows"
        )
    print(
        f"Documents: {agg.document_count} total | "
        f"{agg.available_document_count} available | "
        f"{agg.failed_api_count} unavailable/not-executed"
    )
    print(f"API Availability Rate:   {agg.api_availability_rate:.4f}")
    print(f"JSON Validity Rate:      {agg.json_validity_rate:.4f}")
    print(f"Schema Validity Rate:    {agg.schema_validity_rate:.4f}")
    print(f"Pseudonym Integrity:     {agg.pseudonym_integrity_rate:.4f}")
    print(f"Pseudonym Recall:        {agg.pseudonym_recall:.4f}")
    print(f"Field Precision:         {agg.field_precision:.4f}")
    print(f"Field Recall:            {agg.field_recall:.4f}")
    print(f"Micro F1:                {agg.micro_f1:.4f}")
    print(f"Macro F1:                {agg.macro_f1:.4f}")
    print(f"Field Accuracy:          {agg.field_accuracy:.4f}")
    print(f"Document Exact Match:    {agg.document_exact_match:.4f}")
    print(f"Missing Field Rate:      {agg.missing_field_rate:.4f}")
    print(f"Incorrect Pred Rate:     {agg.incorrect_prediction_rate:.4f}")
    print(
        f"Latency (ms):            mean={agg.mean_latency_ms:.2f} "
        f"median={agg.median_latency_ms:.2f} p95={agg.p95_latency_ms:.2f}"
    )
    print(f"Mean Attempts:           {agg.mean_attempt_count:.2f}")
    if report.per_dataset_version_metrics:
        print("Slices by dataset version:")
        for label, m in report.per_dataset_version_metrics.items():
            print(f"  - {label}: docs={m.document_count} micro_f1={m.micro_f1:.4f}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "validate-datasets":
        datasets = tuple(args.datasets) if args.datasets else AVAILABLE_DATASETS
        summary = validate_datasets(datasets)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if all(v["valid"] for v in summary.values()) else 1

    mode_map = {"dry-run": "dry_run", "mock": "mock", "live": "live"}
    mode = mode_map[args.command]

    allow_live = False
    if mode == "live":
        if not getattr(args, "confirm_live", False) or os.environ.get("RUN_GEMINI_INTEGRATION") != "1":
            print(
                "Refusing live Gemini execution: both --confirm-live and "
                "RUN_GEMINI_INTEGRATION=1 are required.",
                file=sys.stderr,
            )
            return 2
        allow_live = True

    cfg = BenchmarkConfig(
        mode=mode,  # type: ignore[arg-type]
        datasets=tuple(args.datasets) if args.datasets else AVAILABLE_DATASETS,
        document_types=tuple(args.document_types) if args.document_types else None,
        languages=tuple(args.languages) if args.languages else None,
        document_ids=tuple(args.document_ids) if args.document_ids else None,
        sample_limit=args.limit,
        repetitions=args.repetitions,
        model_id=args.model_id,
        allow_live=allow_live,
    )
    runner = BenchmarkRunner(cfg)
    report = runner.run()
    _print_summary(report)

    if args.export_json:
        out_json = export_json_report(report, args.export_json)
        print(f"Exported JSON report -> {out_json}")
    if args.export_csv:
        out_csv = export_csv_report(report, args.export_csv)
        print(f"Exported CSV report -> {out_csv}")

    return 1 if report.run_metadata["stop_reason"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
