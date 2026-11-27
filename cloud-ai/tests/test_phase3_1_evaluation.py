"""Unit tests for the Phase 3.1 scientific evaluation framework.

Covers:
1. Normalization (FR/EN text, accents, whitespace, typography, numbers, complete
   vs. incomplete dates, null handling, verbatim V1 & historical placeholders).
2. Scientific metrics with hand-calculated exact numbers (precision, recall,
   micro/macro F1, field accuracy, exact match, pseudonym integrity & recall,
   missing/incorrect rates, API availability separation, latency mean/median/P95).
3. Ordered vs. unordered list comparison & recursive nested dict comparison.
4. Evaluation engine independence from HTTP ExtractionResponse scalar limit.
5. Benchmark runner (dry-run zero API calls, mock predictions & error injection,
   filtering, deterministic order, repetitions, historical vs. V1 separation,
   opt-in live guard).
6. JSON and CSV exporters (including failed API requests).
7. Benchmark CLI commands (validate-datasets, dry-run, mock, live refusal).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from app.utils.exceptions import GeminiServiceUnavailableError
from evaluation import (
    APPROVED_V1_CATEGORY_COUNT,
    BenchmarkConfig,
    BenchmarkDocument,
    BenchmarkRunner,
    EvaluationConfig,
    MockPrediction,
    NormalizationConfig,
    compare_field,
    compute_aggregate_metrics,
    evaluate_document,
    export_csv_report,
    export_json_report,
    load_benchmark_dataset,
    normalize_string,
    normalize_value,
    validate_datasets,
)
from evaluation.metrics import values_equal
from scripts.run_benchmark import main as benchmark_cli_main


# ---------------------------------------------------------------------------
# Mission 2 — Normalization tests
# ---------------------------------------------------------------------------


class TestNormalization:
    def test_french_and_english_whitespace_and_case(self) -> None:
        assert normalize_string("  Développeur\u00a0  Back-End  ") == "développeur back-end"
        assert (
            normalize_string("  Cloud   Infrastructure\nEngineer ")
            == "cloud infrastructure engineer"
        )

    def test_unicode_nfc_and_optional_accent_stripping(self) -> None:
        decomposed = "Inge\u0301nierie"
        assert normalize_string(decomposed) == "ingénierie"
        cfg_strip = NormalizationConfig(strip_accents=True)
        assert normalize_string(decomposed, cfg_strip) == "ingenierie"
        assert normalize_string("Août", cfg_strip) == "aout"

    def test_case_sensitive_mode_preserves_case(self) -> None:
        cfg = NormalizationConfig(case_insensitive=False)
        assert normalize_string("CDI", cfg) == "CDI"
        assert normalize_string("cdi", cfg) == "cdi"

    def test_placeholders_preserved_verbatim_v1_and_historical(self) -> None:
        cfg = NormalizationConfig(case_insensitive=True, strip_accents=True)
        assert normalize_string("  [GIVENNAME_1]   [SURNAME_1] ", cfg) == "[GIVENNAME_1] [SURNAME_1]"
        assert normalize_string("  PERSON_001  ", cfg) == "PERSON_001"
        assert normalize_string("Salary: [SALARY_1] EUR", cfg) == "salary: [SALARY_1] eur"
        assert normalize_string("DATE_004", cfg) == "DATE_004"

    def test_numeric_normalization_and_bool_isolation(self) -> None:
        assert normalize_value(40) == normalize_value(40.0) == 40
        assert normalize_value(20.5) == 20.5
        assert normalize_value(True) is True
        assert normalize_value(False) is False
        assert type(normalize_value(True)) is bool
        assert type(normalize_value(1)) is int
        assert not values_equal(True, 1)
        assert not values_equal(False, 0)

    def test_complete_dates_normalized_to_iso(self) -> None:
        assert normalize_string("1er septembre 2026") == "2026-09-01"
        assert normalize_string("01/09/2026") == "2026-09-01"
        assert normalize_string("15 août 2026") == "2026-08-15"
        assert normalize_string("October 15, 2026") == "2026-10-15"
        assert normalize_string("1st September 2026") == "2026-09-01"
        assert normalize_string("[DATE_1]") == "[DATE_1]"

    def test_incomplete_dates_never_inferred(self) -> None:
        assert normalize_string("septembre 2026") == "septembre 2026"
        assert normalize_string("2026-09") == "2026-09"
        assert normalize_string("2026") == "2026"
        assert normalize_string("31/02/2026") == "31/02/2026"

    def test_null_handling_and_recursive_structures(self) -> None:
        assert normalize_value(None) is None
        assert normalize_value("") is None
        assert normalize_value("null") is None
        assert normalize_value(["  Python  ", "CI/CD"]) == ["python", "ci/cd"]
        assert normalize_value({"city": "  [CITY_1] ", "nested": {"hours": 35.0}}) == {
            "city": "[CITY_1]",
            "nested": {"hours": 35},
        }


# ---------------------------------------------------------------------------
# Mission 3 — Manually verified scientific metrics
# ---------------------------------------------------------------------------


class TestScientificMetrics:
    def test_field_comparison_tp_fp_fn_and_correct_null_rules(self) -> None:
        tp = compare_field("employee", "[GIVENNAME_1]", "[GIVENNAME_1]")
        assert (tp.status, tp.tp, tp.fp, tp.fn, tp.correct_null) == ("tp", 1, 0, 0, 0)

        fp_fn = compare_field("work_location", "[CITY_1]", "Lyon")
        assert (fp_fn.status, fp_fn.tp, fp_fn.fp, fp_fn.fn, fp_fn.incorrect) == (
            "fp_fn",
            0,
            1,
            1,
            1,
        )

        fn = compare_field("start_date", "[DATE_1]", None)
        assert (fn.status, fn.tp, fn.fp, fn.fn, fn.missing) == ("fn", 0, 0, 1, 1)

        fp = compare_field("end_date", None, "2027-01-01")
        assert (fp.status, fp.tp, fp.fp, fp.fn) == ("fp", 0, 1, 0)

        tn = compare_field("department", None, None)
        assert (tn.status, tn.tp, tn.fp, tn.fn, tn.correct_null) == (
            "correct_null",
            0,
            0,
            0,
            1,
        )

    def test_manually_verified_aggregate_metrics_doc(self) -> None:
        expected = {
            "employee": "[GIVENNAME_1] [SURNAME_1]",  # matched -> TP=1
            "employer": "[COMPANY_1]",                # wrong -> FP=1, FN=1, incorrect=1
            "start_date": "[DATE_1]",                 # missing -> FN=1, missing=1
            "end_date": None,                         # correct null=1
        }
        predicted = {
            "employee": "[GIVENNAME_1] [SURNAME_1]",
            "employer": "Acme",
            "start_date": None,
            "end_date": None,
        }
        res = evaluate_document(
            document_id="doc_manual_1",
            document_type="employment_contract",
            language="fr",
            expected=expected,
            predicted=predicted,
            source_text="[GIVENNAME_1] [SURNAME_1] works at [COMPANY_1] starting [DATE_1].",
            latency_ms=100.0,
            attempts=2,
        )
        assert res.tp == 1
        assert res.fp == 1
        assert res.fn == 2
        assert res.correct_null_count == 1
        assert res.missing_count == 1
        assert res.incorrect_count == 1
        assert res.exact_match is False
        assert res.precision == pytest.approx(1 / 2)
        assert res.recall == pytest.approx(1 / 3)
        assert res.f1 == pytest.approx(2 / 5)
        assert res.field_accuracy == pytest.approx(2 / 4)
        assert res.expected_pseudonym_count == 4
        assert res.matched_pseudonym_count == 2
        assert res.pseudonym_recall == pytest.approx(0.5)
        assert res.pseudonym_valid is True
        assert res.hallucination_count == 0

    def test_distinguishes_incorrect_extraction_from_confirmed_hallucination(self) -> None:
        expected = {"employee": "[GIVENNAME_1]", "employer": "[COMPANY_1]"}
        predicted = {"employee": "[GIVENNAME_2]", "employer": "[COMPANY_1]"}
        res = evaluate_document(
            document_id="doc_hallucination",
            document_type="employment_contract",
            language="en",
            expected=expected,
            predicted=predicted,
            source_text="[GIVENNAME_1] works at [COMPANY_1].",
        )
        assert res.incorrect_count == 1
        assert res.pseudonym_valid is False
        assert res.hallucination_count >= 1

    def test_ordered_vs_unordered_list_policies(self) -> None:
        expected = {"skills": ["Python", "Docker", "SQL"]}
        predicted = {"skills": ["sql", "Python", "docker"]}

        res_unordered = evaluate_document(
            document_id="cv_unord",
            document_type="cv",
            language="en",
            expected=expected,
            predicted=predicted,
            source_text="Skills: Python, Docker, SQL",
            config=EvaluationConfig(normalization=NormalizationConfig(list_policy="unordered")),
        )
        assert res_unordered.exact_match is True
        assert res_unordered.tp == 1

        res_ordered = evaluate_document(
            document_id="cv_ord",
            document_type="cv",
            language="en",
            expected=expected,
            predicted=predicted,
            source_text="Skills: Python, Docker, SQL",
            config=EvaluationConfig(normalization=NormalizationConfig(list_policy="ordered")),
        )
        assert res_ordered.exact_match is False
        assert (res_ordered.fp, res_ordered.fn) == (1, 1)

    def test_recursive_nested_object_comparison(self) -> None:
        expected = {
            "candidate": "[GIVENNAME_1]",
            "address": {"city": "[CITY_1]", "zipcode": "[ZIPCODE_1]"},
        }
        predicted = {
            "candidate": "[GIVENNAME_1]",
            "address": {"city": "[CITY_1]", "zipcode": None},
        }
        res = evaluate_document(
            document_id="nested_1",
            document_type="cv",
            language="fr",
            expected=expected,
            predicted=predicted,
            source_text="[GIVENNAME_1] lives in [CITY_1] [ZIPCODE_1].",
        )
        paths = {fc.field_path: fc.status for fc in res.field_comparisons}
        assert paths == {
            "address.city": "tp",
            "address.zipcode": "fn",
            "candidate": "tp",
        }
        assert (res.tp, res.fn, res.missing_count) == (2, 1, 1)

    def test_macro_f1_latency_percentiles_and_availability_separation(self) -> None:
        doc_ok_1 = evaluate_document(
            document_id="d1",
            document_type="cv",
            language="en",
            expected={"candidate": "[GIVENNAME_1]", "skills": ["Python", "SQL"]},
            predicted={"candidate": "[GIVENNAME_1]", "skills": ["Python", "SQL"]},
            source_text="[GIVENNAME_1] knows Python, SQL",
            latency_ms=100.0,
            attempts=1,
        )
        doc_ok_2 = evaluate_document(
            document_id="d2",
            document_type="cv",
            language="fr",
            expected={"candidate": "[GIVENNAME_1]", "skills": ["Java"]},
            predicted={"candidate": "[GIVENNAME_1]", "skills": None},
            source_text="[GIVENNAME_1] knows Java",
            latency_ms=200.0,
            attempts=1,
        )
        doc_fail_503 = evaluate_document(
            document_id="d3",
            document_type="cv",
            language="fr",
            expected={"candidate": "[GIVENNAME_1]"},
            predicted=None,
            source_text="[GIVENNAME_1]",
            api_available=False,
            json_valid=False,
            schema_valid=False,
            latency_ms=300.0,
            attempts=4,
            error_category="availability_error",
        )

        agg = compute_aggregate_metrics([doc_ok_1, doc_ok_2, doc_fail_503])
        assert agg.document_count == 3
        assert agg.available_document_count == 2
        assert agg.failed_api_count == 1
        assert agg.api_availability_rate == pytest.approx(2 / 3)
        assert agg.macro_f1 == pytest.approx(5 / 6)
        assert agg.micro_f1 == pytest.approx(2 * 3 / (2 * 3 + 0 + 1))
        assert agg.mean_latency_ms == pytest.approx(200.0)
        assert agg.median_latency_ms == pytest.approx(200.0)
        assert agg.p95_latency_ms == pytest.approx(290.0)
        assert agg.mean_attempt_count == pytest.approx((1 + 1 + 4) / 3)

    def test_empty_dataset_handles_zero_denominators(self) -> None:
        agg = compute_aggregate_metrics([])
        assert agg.document_count == 0
        assert agg.field_precision == 0.0
        assert agg.micro_f1 == 0.0
        assert agg.macro_f1 == 0.0
        assert agg.p95_latency_ms == 0.0
        assert agg.api_availability_rate == 0.0


# ---------------------------------------------------------------------------
# Mission 4 — Evaluation engine independence & 22 categories
# ---------------------------------------------------------------------------


class TestEvaluationEngine:
    def test_evaluates_cv_lists_independently_of_http_response_schema(self) -> None:
        assert APPROVED_V1_CATEGORY_COUNT == 22
        res = evaluate_document(
            document_id="CV_LIST_TEST",
            document_type="cv",
            language="en",
            expected={
                "candidate": "[GIVENNAME_1] [SURNAME_1]",
                "skills": ["Python", "Docker"],
                "languages": ["English"],
                "graduation_year": "[DATE_1]",
            },
            predicted={
                "candidate": "[GIVENNAME_1] [SURNAME_1]",
                "skills": ["Docker", "Python"],
                "languages": ["English"],
                "graduation_year": "[DATE_1]",
            },
            source_text="[GIVENNAME_1] [SURNAME_1] Python Docker English [DATE_1]",
        )
        assert res.exact_match is True
        assert res.pseudonym_valid is True


# ---------------------------------------------------------------------------
# Missions 5, 6, 7 — Benchmark runner, exporters & CLI
# ---------------------------------------------------------------------------


class TestBenchmarkRunnerAndExporters:
    def test_validate_existing_datasets(self) -> None:
        summary = validate_datasets()
        assert set(summary) == {"employment_contracts", "smoke_bilingual", "evaluation_v1_bilingual"}
        assert summary["employment_contracts"]["count"] == 5
        assert summary["employment_contracts"]["valid"] is True
        assert summary["employment_contracts"]["dataset_version"] == "historical_v0"
        assert summary["smoke_bilingual"]["count"] == 6
        assert summary["smoke_bilingual"]["valid"] is True
        assert summary["smoke_bilingual"]["dataset_version"] == "v1"
        assert summary["evaluation_v1_bilingual"]["count"] == 60
        assert summary["evaluation_v1_bilingual"]["valid"] is True
        assert summary["evaluation_v1_bilingual"]["dataset_version"] == "v1"
        assert summary["evaluation_v1_bilingual"]["dataset_role"] == "held_out_benchmark"

    def test_hybrid_integration_fixtures_kept_separate_from_benchmark(self) -> None:
        with pytest.raises(ValueError, match="Unknown benchmark dataset"):
            load_benchmark_dataset("hybrid_integration_fixtures")

    def test_dry_run_makes_no_api_calls_and_does_not_fabricate_metrics(self) -> None:
        runner = BenchmarkRunner(BenchmarkConfig(mode="dry_run"))
        report = runner.run()
        assert report.mode == "dry_run"
        assert report.aggregate_metrics.document_count == 11
        assert report.aggregate_metrics.available_document_count == 0
        assert report.aggregate_metrics.field_precision == 0.0
        assert len(report.run_metadata["dry_run_checks"]) == 11
        assert all(
            c["expected_schema_valid"] and c["expected_pseudonym_valid"]
            for c in report.run_metadata["dry_run_checks"]
        )
        assert set(report.per_dataset_version_metrics.keys()) == {
            "employment_contracts (historical_v0)",
            "smoke_bilingual (v1)",
        }

    def test_mock_runner_filtering_repetitions_and_deterministic_order(self) -> None:
        cfg = BenchmarkConfig(
            mode="mock",
            datasets=("smoke_bilingual",),
            languages=("en",),
            document_types=("cv", "invoice"),
            repetitions=2,
        )
        runner = BenchmarkRunner(cfg)
        report = runner.run()
        assert report.mode == "mock"
        assert report.aggregate_metrics.document_count == 4
        assert report.aggregate_metrics.micro_f1 == pytest.approx(1.0)
        doc_ids_rep1 = [d.document_id for d in report.documents[:2]]
        assert doc_ids_rep1 == sorted(doc_ids_rep1)

    def test_imperfect_mock_detects_missing_field_and_invented_placeholder(self) -> None:
        def imperfect_mock(doc: BenchmarkDocument, _rep: int) -> MockPrediction:
            predicted = dict(doc.expected)
            predicted.pop("issuer")
            predicted["total_amount_incl_tax"] = "[AMOUNT_999]"
            return MockPrediction(predicted=predicted)

        report = BenchmarkRunner(
            BenchmarkConfig(
                mode="mock",
                datasets=("evaluation_v1_bilingual",),
                document_ids=("EVAL_EN_INVOICE_001",),
            ),
            mock_predictor=imperfect_mock,
        ).run()

        result, = report.documents
        assert result.schema_valid
        assert result.missing_count == 1
        assert result.incorrect_count == 1
        assert (result.fp, result.fn) == (1, 2)
        assert not result.pseudonym_valid
        assert result.pseudonym_recall < 1
        assert not result.exact_match
        assert 0 < report.aggregate_metrics.micro_f1 < 1

    def test_mock_runner_records_failed_api_calls_and_exports_json_csv(
        self, tmp_path: Path
    ) -> None:
        def flaky_mock(doc: BenchmarkDocument, _rep: int) -> MockPrediction:
            if doc.document_id == "contract_001":
                return MockPrediction(
                    error=GeminiServiceUnavailableError(attempts=4),
                    latency_ms=450.0,
                    attempts=4,
                )
            if doc.document_id == "contract_002":
                return MockPrediction(raw_json="{bad", latency_ms=120.0, attempts=1)
            return MockPrediction(predicted=doc.expected, latency_ms=50.0, attempts=1)

        cfg = BenchmarkConfig(
            mode="mock",
            datasets=("employment_contracts",),
            sample_limit=3,
        )
        report = BenchmarkRunner(cfg, mock_predictor=flaky_mock).run()
        assert report.aggregate_metrics.document_count == 3
        assert report.aggregate_metrics.failed_api_count == 1
        assert report.aggregate_metrics.api_availability_rate == pytest.approx(2 / 3)
        assert report.aggregate_metrics.json_validity_rate == pytest.approx(1 / 2)

        json_path = export_json_report(report, tmp_path / "report.json")
        csv_path = export_csv_report(report, tmp_path / "report.csv")

        loaded_json = json.loads(json_path.read_text(encoding="utf-8"))
        assert loaded_json["mode"] == "mock"
        assert len(loaded_json["documents"]) == 3
        assert "fr" in loaded_json["per_language_metrics"]
        assert "employment_contract" in loaded_json["per_document_type_metrics"]

        with csv_path.open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 3
        by_id = {r["document_id"]: r for r in rows}
        assert by_id["contract_001"]["error_category"] == "availability_error"
        assert by_id["contract_002"]["error_category"] == "invalid_json"
        assert by_id["contract_003"]["error_category"] == "none"

    def test_live_mode_requires_explicit_opt_in(self) -> None:
        runner = BenchmarkRunner(BenchmarkConfig(mode="live", allow_live=False))
        with pytest.raises(RuntimeError, match="explicit opt-in"):
            runner.run()

    def test_cli_validate_dry_run_mock_and_live_refusal(self, tmp_path: Path) -> None:
        assert benchmark_cli_main(["validate-datasets"]) == 0
        out_json = tmp_path / "cli_dry.json"
        out_csv = tmp_path / "cli_dry.csv"
        assert (
            benchmark_cli_main(
                [
                    "dry-run",
                    "--dataset",
                    "smoke_bilingual",
                    "--language",
                    "fr",
                    "--export-json",
                    str(out_json),
                    "--export-csv",
                    str(out_csv),
                ]
            )
            == 0
        )
        assert out_json.exists() and out_csv.exists()
        assert benchmark_cli_main(["mock", "--limit", "2"]) == 0
        assert benchmark_cli_main(["live"]) == 2


# ---------------------------------------------------------------------------
# V1 compatibility & nested JSON regression tests (Audit Mission 1)
# ---------------------------------------------------------------------------


class TestV1AndNestedJsonCompatibility:
    def test_all_22_v1_categories_and_masked_dates_amounts_preserved(self) -> None:
        from app.pipelines.validation import V1_CATEGORIES

        assert len(V1_CATEGORIES) == 22
        tokens = [f"[{cat}_1]" for cat in sorted(V1_CATEGORIES)]
        source_text = " ".join(tokens)

        expected = {
            "employee": "[GIVENNAME_1] [SURNAME_1]",
            "employer": "[COMPANY_1]",
            "start_date": "[DATE_1]",
            "gross_monthly_salary": "[SALARY_1]",
            "total_amount_excl_tax": "[AMOUNT_1]",
            "graduation_year": "[DATE_1]",
            "all_tokens": tokens,
        }
        predicted = {
            "employee": "  [GIVENNAME_1]   [SURNAME_1] ",
            "employer": "[COMPANY_1]",
            "start_date": "[DATE_1]",
            "gross_monthly_salary": "[SALARY_1]",
            "total_amount_excl_tax": "[AMOUNT_1]",
            "graduation_year": "[DATE_1]",
            "all_tokens": list(reversed(tokens)),
        }
        res = evaluate_document(
            document_id="v1_all_22",
            document_type="cv",
            language="fr",
            expected=expected,
            predicted=predicted,
            source_text=source_text,
        )
        assert res.exact_match is True
        assert res.pseudonym_valid is True
        assert res.pseudonym_recall == pytest.approx(1.0)

    def test_contains_rules_support_nested_dicts_lists_and_language_qualifiers(self) -> None:
        res = evaluate_document(
            document_id="cv_contains_nested",
            document_type="cv",
            language="fr",
            expected={
                "candidate": "[GIVENNAME_1] [SURNAME_1]",
                "skills_contains": ["Python", "SQL"],
                "languages_contains": ["Français", "Anglais"],
                "experiences_contains": [{"company": "[COMPANY_1]", "tags": ["Cloud", "API"]}],
            },
            predicted={
                "candidate": "[GIVENNAME_1] [SURNAME_1]",
                "skills": ["Python", "SQL", "Docker"],
                "languages": ["Français (natif)", "Anglais (C1)"],
                "experiences": [
                    {"tags": ["api", "cloud"], "company": "[COMPANY_1]"},
                    {"tags": ["ML"], "company": "[COMPANY_2]"},
                ],
            },
            source_text="[GIVENNAME_1] [SURNAME_1] [COMPANY_1] [COMPANY_2]",
        )
        assert res.exact_match is True
        assert res.tp == 4

        # Ensure partial word prefix like "Java" does NOT falsely match "JavaScript"
        mismatch = evaluate_document(
            document_id="cv_contains_mismatch",
            document_type="cv",
            language="en",
            expected={"skills_contains": ["Java"]},
            predicted={"skills": ["JavaScript"]},
            source_text="JavaScript",
        )
        assert mismatch.exact_match is False
        assert (mismatch.fp, mismatch.fn) == (1, 1)

    def test_nested_dict_vs_null_does_not_inflate_correct_null(self) -> None:
        from evaluation.metrics import field_accuracy

        res_missing_obj = evaluate_document(
            document_id="nested_null_1",
            document_type="cv",
            language="en",
            expected={"candidate": "[GIVENNAME_1]", "address": {"city": "[CITY_1]", "zipcode": "[ZIPCODE_1]"}},
            predicted={"candidate": "[GIVENNAME_1]", "address": None},
            source_text="[GIVENNAME_1] [CITY_1] [ZIPCODE_1]",
        )
        assert res_missing_obj.correct_null_count == 0
        assert (res_missing_obj.tp, res_missing_obj.fn) == (1, 2)
        assert res_missing_obj.field_accuracy == pytest.approx(1 / 3)

        res_spurious_obj = evaluate_document(
            document_id="nested_null_2",
            document_type="cv",
            language="en",
            expected={"candidate": "[GIVENNAME_1]", "address": None},
            predicted={"candidate": "[GIVENNAME_1]", "address": {"city": "[CITY_1]"}},
            source_text="[GIVENNAME_1] [CITY_1]",
        )
        assert res_spurious_obj.correct_null_count == 0
        assert (res_spurious_obj.tp, res_spurious_obj.fp) == (1, 1)
        assert field_accuracy(
            {"candidate": "[GIVENNAME_1]", "address": None},
            {"candidate": "[GIVENNAME_1]", "address": {"city": "[CITY_1]"}},
        ) == pytest.approx(0.5)

    def test_live_runner_uses_injected_gemini_service_internal_settings_offline(self) -> None:
        from unittest.mock import MagicMock

        from app.config import Settings
        from app.schemas.documents import EmploymentContractExtraction
        from app.services.gemini_service import GeminiExtractionResult, GeminiService

        settings = Settings(gemini_api_key="FAKE_KEY", gemini_model="gemini-3.5-flash-lite")
        svc = GeminiService(settings)
        mock_extract = MagicMock(
            return_value=GeminiExtractionResult(
                data=EmploymentContractExtraction(
                    employee="[GIVENNAME_1] [SURNAME_1]",
                    employer="[COMPANY_1]",
                    position="Développeur Backend",
                    start_date="[DATE_1]",
                    gross_monthly_salary="[SALARY_1]",
                    currency="EUR",
                    contract_type="CDI",
                    work_location="[CITY_1]",
                    trial_period_weeks=13,
                    weekly_hours=35.0,
                ),
                inference_time_ms=10.0,
                raw_json="{}",
                attempts=1,
            )
        )
        svc.extract = mock_extract  # type: ignore[method-assign]

        cfg = BenchmarkConfig(
            mode="live",
            datasets=("smoke_bilingual",),
            document_ids=("SMOKE_FR_CONTRACT_001",),
            allow_live=True,
        )
        report = BenchmarkRunner(cfg, gemini_service=svc).run()
        assert report.run_metadata["model_id"] == "gemini-3.5-flash-lite"
        assert report.aggregate_metrics.document_count == 1
        assert report.aggregate_metrics.micro_f1 == pytest.approx(1.0)
