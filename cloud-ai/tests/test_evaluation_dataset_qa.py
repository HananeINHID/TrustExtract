"""Tests for Mission 3 frozen evaluation dataset QA & ground-truth validation."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app.schemas.request import V1ExtractionRequest
from datasets.evaluation.validate_dataset import (
    _scan_pii_heuristics,
    run_dataset_qa,
)
from evaluation.runner import (
    BenchmarkConfig,
    BenchmarkRunner,
    load_benchmark_dataset,
)

_CLOUD_AI_ROOT = Path(__file__).resolve().parents[1]


def _copy_dataset_tree(tmp_path: Path) -> Path:
    """Create an isolated copy of datasets/ inside tmp_path for negative tests."""
    dest_datasets = tmp_path / "datasets"
    shutil.copytree(_CLOUD_AI_ROOT / "datasets", dest_datasets)
    return tmp_path


class TestFrozenEvaluationDatasetQA:
    def test_frozen_dataset_and_ground_truth_pass_full_qa(self) -> None:
        report = run_dataset_qa()
        assert report.valid is True, f"QA errors: {report.errors}"
        assert report.document_count == 60
        assert report.annotated_count == 60
        assert report.languages == {"en": 30, "fr": 30}
        assert report.document_types == {
            "cv": 20,
            "employment_contract": 20,
            "invoice": 20,
        }
        assert report.difficulty == {"difficult": 12, "easy": 24, "medium": 24}
        assert report.max_internal_seq_similarity < 0.85
        assert report.max_internal_jaccard_similarity < 0.70
        assert report.max_dev_fixture_similarity < 0.75

    def test_runner_loads_all_60_ground_truths_and_runs_dry_and_mock(self) -> None:
        docs = load_benchmark_dataset("evaluation_v1_bilingual")
        assert len(docs) == 60
        for doc in docs:
            assert doc.expected
            req = V1ExtractionRequest(
                schema_version="1.0",
                document_id=doc.document_id,
                document_type=doc.document_type,
                language=doc.language,
                anonymized_text=doc.input_text,
            )
            assert set(req.model_dump().keys()) == {
                "schema_version",
                "document_id",
                "document_type",
                "language",
                "anonymized_text",
            }

        dry_report = BenchmarkRunner(
            BenchmarkConfig(mode="dry_run", datasets=("evaluation_v1_bilingual",))
        ).run()
        assert dry_report.aggregate_metrics.document_count == 60
        assert all(
            c["expected_schema_valid"] and c["expected_pseudonym_valid"]
            for c in dry_report.run_metadata["dry_run_checks"]
        )

        mock_report = BenchmarkRunner(
            BenchmarkConfig(mode="mock", datasets=("evaluation_v1_bilingual",))
        ).run()
        assert mock_report.aggregate_metrics.document_count == 60
        assert mock_report.aggregate_metrics.micro_f1 == pytest.approx(1.0)
        assert mock_report.aggregate_metrics.pseudonym_integrity_rate == pytest.approx(1.0)
        assert mock_report.aggregate_metrics.pseudonym_recall == pytest.approx(1.0)

    def test_qa_detects_invented_placeholder_and_hash_tampering(self, tmp_path: Path) -> None:
        root = _copy_dataset_tree(tmp_path)
        gt_path = root / "datasets" / "ground_truth" / "evaluation_v1_bilingual.json"
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        gt["EVAL_FR_CONTRACT_001"]["expected"]["department"] = "[COMPANY_99]"
        gt_path.write_text(json.dumps(gt, indent=2, ensure_ascii=False), encoding="utf-8")

        report = run_dataset_qa(cloud_ai_root=root)
        assert report.valid is False
        assert any("ground_truth_sha256 mismatch" in e for e in report.errors)
        assert any("invented placeholders" in e for e in report.errors)

    def test_qa_detects_unapproved_category_and_partial_brackets(self, tmp_path: Path) -> None:
        root = _copy_dataset_tree(tmp_path)
        src_path = root / "datasets" / "evaluation" / "cvs_en.json"
        items = json.loads(src_path.read_text(encoding="utf-8"))
        items[0]["anonymized_text"] += " Ref: [UNKNOWN_CAT_1] [CITY_1"
        src_path.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")

        report = run_dataset_qa(cloud_ai_root=root)
        assert report.valid is False
        assert any("unapproved category 'UNKNOWN_CAT'" in e for e in report.errors)
        assert any("malformed partial bracket" in e for e in report.errors)

    def test_qa_detects_duplicate_documents_and_real_pii_leaks(self, tmp_path: Path) -> None:
        root = _copy_dataset_tree(tmp_path)
        src_path = root / "datasets" / "evaluation" / "invoices_en.json"
        items = json.loads(src_path.read_text(encoding="utf-8"))
        items[1]["anonymized_text"] = items[0]["anonymized_text"]
        src_path.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")

        report = run_dataset_qa(cloud_ai_root=root)
        assert report.valid is False
        assert any("Exact duplicate text" in e for e in report.errors)

        assert _scan_pii_heuristics("Contact jane.doe@example.com for 2500 EUR")
        assert not _scan_pii_heuristics("Contact [EMAIL_1] for [AMOUNT_1] EUR and port 8080")

    def test_qa_detects_nested_hybrid_fixture_reuse(self, tmp_path: Path) -> None:
        root = _copy_dataset_tree(tmp_path)
        datasets = root / "datasets"
        fixtures = json.loads(
            (datasets / "synthetic" / "hybrid_integration_fixtures.json").read_bytes()
        )
        request = fixtures["fr_employment_contract_v1"]["cloud_boundary"]["v1_request"]
        source = datasets / "evaluation" / "employment_contracts_fr.json"
        docs = json.loads(source.read_bytes())
        docs[0]["anonymized_text"] = request["anonymized_text"]
        source.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")

        report = run_dataset_qa(cloud_ai_root=root)

        assert any(
            "Exact text match with dev fixture" in error and request["document_id"] in error
            for error in report.errors
        )

    def test_qa_rejects_invalid_types_indices_and_freeze_metadata(self, tmp_path: Path) -> None:
        root = _copy_dataset_tree(tmp_path)
        datasets = root / "datasets"
        freeze = datasets / "ground_truth" / "freeze_manifest.json"
        manifest = json.loads(freeze.read_bytes())
        manifest["languages"]["en"] = 29
        freeze.write_text(json.dumps(manifest), encoding="utf-8")
        source = datasets / "evaluation" / "cvs_en.json"
        docs = json.loads(source.read_bytes())
        docs[0]["anonymized_text"] += " [CITY_0]"
        source.write_text(json.dumps(docs), encoding="utf-8")
        ground_truth = datasets / "ground_truth" / "evaluation_v1_bilingual.json"
        annotations = json.loads(ground_truth.read_bytes())
        annotations["EVAL_FR_CONTRACT_001"]["expected"]["weekly_hours"] = "35"
        ground_truth.write_text(json.dumps(annotations), encoding="utf-8")

        report = run_dataset_qa(cloud_ai_root=root)

        assert not report.valid
        assert any("freeze_manifest.languages mismatch" in error for error in report.errors)
        assert any("invalid placeholder index in source" in error for error in report.errors)
        assert any("Pydantic validation failed" in error for error in report.errors)
