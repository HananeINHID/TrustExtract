"""JSON and CSV exporters for TrustExtract scientific evaluation reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from evaluation.evaluate import EvaluationReport

_CSV_COLUMNS: tuple[str, ...] = (
    "mode",
    "dataset_name",
    "dataset_version",
    "dataset_role",
    "document_id",
    "document_type",
    "language",
    "repetition",
    "api_available",
    "json_valid",
    "schema_valid",
    "pseudonym_valid",
    "exact_match",
    "precision",
    "recall",
    "f1",
    "field_accuracy",
    "pseudonym_recall",
    "tp",
    "fp",
    "fn",
    "correct_null_count",
    "missing_count",
    "incorrect_count",
    "hallucination_count",
    "latency_ms",
    "rate_limit_wait_ms",
    "attempts",
    "retries",
    "execution_status",
    "difficulty",
    "raw_model_text",
    "parsed_json",
    "validated_extracted_fields",
    "validation_error",
    "run_metadata",
    "error_category",
    "model_id",
    "dataset_sha256",
    "prompt_sha256",
)


def export_json_report(report: EvaluationReport, output_path: Path | str) -> Path:
    """Write complete evaluation report (metadata, slices, document rows) to JSON."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = report.to_dict()
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return path


def export_csv_report(report: EvaluationReport, output_path: Path | str) -> Path:
    """Write document-level evaluation rows (including failed calls) to CSV."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    provenance = json.dumps(
        {key: value for key, value in report.run_metadata.items() if key != "dry_run_checks"},
        ensure_ascii=False, default=str,
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=_CSV_COLUMNS)
        writer.writeheader()
        for doc in report.documents:
            writer.writerow(
                {
                    "mode": doc.mode,
                    "dataset_name": doc.dataset_name,
                    "dataset_version": doc.dataset_version,
                    "dataset_role": doc.dataset_role,
                    "document_id": doc.document_id,
                    "document_type": doc.document_type,
                    "language": doc.language,
                    "repetition": doc.repetition,
                    "api_available": doc.api_available,
                    "json_valid": doc.json_valid,
                    "schema_valid": doc.schema_valid,
                    "pseudonym_valid": doc.pseudonym_valid,
                    "exact_match": doc.exact_match,
                    "precision": f"{doc.precision:.6f}",
                    "recall": f"{doc.recall:.6f}",
                    "f1": f"{doc.f1:.6f}",
                    "field_accuracy": f"{doc.field_accuracy:.6f}",
                    "pseudonym_recall": f"{doc.pseudonym_recall:.6f}",
                    "tp": doc.tp,
                    "fp": doc.fp,
                    "fn": doc.fn,
                    "correct_null_count": doc.correct_null_count,
                    "missing_count": doc.missing_count,
                    "incorrect_count": doc.incorrect_count,
                    "hallucination_count": doc.hallucination_count,
                    "latency_ms": f"{doc.latency_ms:.3f}",
                    "rate_limit_wait_ms": f"{doc.rate_limit_wait_ms:.3f}",
                    "attempts": doc.attempts,
                    "retries": doc.retries,
                    "execution_status": doc.execution_status,
                    "difficulty": doc.difficulty,
                    "raw_model_text": doc.raw_model_text,
                    "parsed_json": json.dumps(doc.parsed_json, ensure_ascii=False) if doc.json_valid and (doc.raw_model_text is not None or doc.parsed_json is not None) else "",
                    "validated_extracted_fields": json.dumps(doc.validated_extracted_fields, ensure_ascii=False) if doc.validated_extracted_fields is not None else "",
                    "validation_error": doc.validation_error,
                    "run_metadata": provenance,
                    "error_category": doc.error_category,
                    "model_id": doc.model_id,
                    "dataset_sha256": doc.dataset_sha256,
                    "prompt_sha256": doc.prompt_sha256,
                }
            )
    return path
