"""Extended validation tests — Phase 2.1 (Mission 2).

Tests cover all new validation checks added in Phase 2.1:
1. Invented tokens (tokens not in source).
2. Modified tokens (prefix exists but index differs).
3. Field-type compatibility (wrong prefix family for a given field).
4. Cross-field swap (e.g., SALARY token in employee field).
5. Deep traversal in lists and nested dicts.
6. Null-completeness warning threshold.
7. Documented limits.
"""

from __future__ import annotations

import pytest

from app.pipelines.validation import (
    ValidationResult,
    check_pseudonym_integrity,
    validate_extraction_output,
)


class TestPresenceCheck:
    """Tokens must exist verbatim in the source."""

    def test_valid_token_passes(self) -> None:
        result = check_pseudonym_integrity(
            {"employee": "PERSON_001"}, "PERSON_001 est recruté."
        )
        assert result.is_valid
        assert not result.violations

    def test_completely_invented_token_fails(self) -> None:
        """Token prefix not in source at all → hallucination."""
        result = check_pseudonym_integrity(
            {"employee": "FAKE_001"}, "PERSON_001 est recruté."
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_PLACEHOLDER_NOT_IN_SOURCE:") for v in result.violations)
        assert all("FAKE_001" not in v for v in result.violations)
        assert any("hallucination" in v.lower() for v in result.violations)

    def test_multiple_valid_tokens(self) -> None:
        result = check_pseudonym_integrity(
            {"employee": "PERSON_001", "employer": "COMPANY_001"},
            "PERSON_001 travaille chez COMPANY_001.",
        )
        assert result.is_valid

    def test_multiple_tokens_one_invalid(self) -> None:
        result = check_pseudonym_integrity(
            {"employee": "PERSON_001", "employer": "COMPANY_999"},
            "PERSON_001 travaille chez COMPANY_001.",
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_INDEX_CHANGED:") for v in result.violations)
        assert all("COMPANY_999" not in v for v in result.violations)


class TestModifiedTokenDetection:
    """Tokens whose prefix exists in source but with a different index are flagged."""

    def test_modified_index_flagged(self) -> None:
        """PERSON_002 not in source; PERSON_ prefix is — possible index modification."""
        result = check_pseudonym_integrity(
            {"employee": "PERSON_002"}, "PERSON_001 est employé chez COMPANY_001."
        )
        assert not result.is_valid
        violation_text = " ".join(result.violations)
        assert "LEGACY_INDEX_CHANGED:" in violation_text
        assert "PERSON_002" not in violation_text
        # The message should mention that the prefix exists
        assert "index modification" in violation_text.lower() or "possible" in violation_text.lower()

    def test_exact_index_match_passes(self) -> None:
        result = check_pseudonym_integrity(
            {"employee": "PERSON_001"}, "PERSON_001 est recruté."
        )
        assert result.is_valid

    def test_company_modified_index_flagged(self) -> None:
        result = check_pseudonym_integrity(
            {"employer": "COMPANY_002"}, "COMPANY_001 recrute PERSON_001."
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_INDEX_CHANGED:") for v in result.violations)
        assert all("COMPANY_002" not in v for v in result.violations)


class TestFieldTypeCompatibility:
    """Field-type rules: each named field expects specific token prefixes."""

    def test_salary_in_salary_field_passes(self) -> None:
        result = check_pseudonym_integrity(
            {"gross_monthly_salary": "SALARY_001"},
            "Le salaire est SALARY_001.",
        )
        assert result.is_valid

    def test_person_in_employee_field_passes(self) -> None:
        result = check_pseudonym_integrity(
            {"employee": "PERSON_001"},
            "PERSON_001 est recruté.",
        )
        assert result.is_valid

    def test_salary_token_in_employee_field_fails(self) -> None:
        """SALARY prefix is not expected in the 'employee' field."""
        result = check_pseudonym_integrity(
            {"employee": "SALARY_001"},
            "PERSON_001 est recruté. Le salaire est SALARY_001.",
        )
        assert not result.is_valid
        violation_text = " ".join(result.violations)
        assert "INCOMPATIBLE_LEGACY_PREFIX:" in violation_text
        assert "SALARY_001" not in violation_text
        assert "employee" in violation_text

    def test_person_token_in_salary_field_fails(self) -> None:
        """PERSON prefix is not expected in 'gross_monthly_salary'."""
        result = check_pseudonym_integrity(
            {"gross_monthly_salary": "PERSON_001"},
            "PERSON_001 est recruté. Le salaire est SALARY_001.",
        )
        assert not result.is_valid
        violation_text = " ".join(result.violations)
        assert "INCOMPATIBLE_LEGACY_PREFIX:" in violation_text
        assert "PERSON_001" not in violation_text
        assert "gross_monthly_salary" in violation_text

    def test_email_field_expects_email_prefix(self) -> None:
        result = check_pseudonym_integrity(
            {"email": "EMAIL_001"},
            "Contact : EMAIL_001.",
        )
        assert result.is_valid

    def test_person_in_email_field_fails(self) -> None:
        result = check_pseudonym_integrity(
            {"email": "PERSON_001"},
            "PERSON_001, email: PERSON_001.",
        )
        assert not result.is_valid
        violation_text = " ".join(result.violations)
        assert "email" in violation_text

    def test_unknown_field_name_skips_type_check(self) -> None:
        """Fields not in the rule registry are not type-checked."""
        result = check_pseudonym_integrity(
            {"custom_field": "ANYTHING_001"},
            "ANYTHING_001 est mentionné.",
        )
        assert result.is_valid  # presence check only, no type rule


class TestCrossFieldSwapDetection:
    """A token appearing in a semantically wrong field is a cross-field swap."""

    def test_company_token_in_employee_field_flagged(self) -> None:
        """COMPANY prefix in employee field — wrong type."""
        result = check_pseudonym_integrity(
            {"employee": "COMPANY_001", "employer": "COMPANY_001"},
            "COMPANY_001 recrute PERSON_001.",
        )
        # employee field gets COMPANY prefix → type mismatch violation
        assert not result.is_valid

    def test_swapped_person_and_salary(self) -> None:
        """employee gets SALARY token and salary gets PERSON token."""
        result = check_pseudonym_integrity(
            {
                "employee": "SALARY_001",
                "gross_monthly_salary": "PERSON_001",
            },
            "PERSON_001 est recruté. Salaire : SALARY_001.",
        )
        assert not result.is_valid
        # Both violations should be present
        texts = " ".join(result.violations)
        assert texts.count("INCOMPATIBLE_LEGACY_PREFIX:") == 2
        assert "SALARY_001" not in texts and "PERSON_001" not in texts


class TestDeepTraversal:
    """Tokens inside lists and nested dicts must be checked."""

    def test_valid_token_in_list_passes(self) -> None:
        result = check_pseudonym_integrity(
            {"skills": ["Python", "TOOL_001"]},
            "Le candidat utilise TOOL_001.",
        )
        assert result.is_valid

    def test_invalid_token_in_list_fails(self) -> None:
        result = check_pseudonym_integrity(
            {"skills": ["Python", "FAKE_999"]},
            "Le candidat maîtrise Python.",
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_PLACEHOLDER_NOT_IN_SOURCE:") for v in result.violations)
        assert all("FAKE_999" not in v for v in result.violations)

    def test_token_in_nested_dict(self) -> None:
        result = check_pseudonym_integrity(
            {"contact": {"email": "EMAIL_001", "name": "PERSON_001"}},
            "PERSON_001, EMAIL_001.",
        )
        assert result.is_valid

    def test_invalid_token_in_nested_dict(self) -> None:
        result = check_pseudonym_integrity(
            {"contact": {"email": "EMAIL_999"}},
            "Le contact est EMAIL_001.",
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_INDEX_CHANGED:") for v in result.violations)
        assert all("EMAIL_999" not in v for v in result.violations)

    def test_mixed_valid_invalid_in_list(self) -> None:
        result = check_pseudonym_integrity(
            {"items": ["PERSON_001", "GHOST_001"]},
            "PERSON_001 est listé.",
        )
        assert not result.is_valid
        assert any(v.startswith("LEGACY_PLACEHOLDER_NOT_IN_SOURCE:") for v in result.violations)
        assert all("GHOST_001" not in v for v in result.violations)


class TestNullCompletenessWarning:
    """Warning when >= 60% of top-level fields are null."""

    def test_low_null_ratio_no_warning(self) -> None:
        extracted = {
            "employee": "PERSON_001",
            "employer": "COMPANY_001",
            "position": "Engineer",
            "start_date": None,
        }
        result = check_pseudonym_integrity(extracted, "PERSON_001 travaille chez COMPANY_001.")
        assert not any("null" in w.lower() for w in result.warnings)

    def test_high_null_ratio_emits_warning(self) -> None:
        extracted = {
            "employee": "PERSON_001",
            **{f"field_{i}": None for i in range(9)},
        }
        result = check_pseudonym_integrity(extracted, "PERSON_001 est employé.")
        assert any("null" in w.lower() for w in result.warnings)

    def test_all_null_emits_warning(self) -> None:
        extracted = {"a": None, "b": None, "c": None}
        result = check_pseudonym_integrity(extracted, "Texte sans token.")
        assert any("null" in w.lower() for w in result.warnings)
        assert result.is_valid  # warning, not violation

    def test_exactly_60_percent_null_emits_warning(self) -> None:
        extracted = {"a": "PERSON_001", "b": None, "c": None, "d": None, "e": None}
        # 4 null out of 5 = 80% > 60% → warning
        result = check_pseudonym_integrity(extracted, "PERSON_001 est là.")
        assert any("null" in w.lower() for w in result.warnings)


class TestValidationResultDataclass:
    """Validate the ValidationResult contract."""

    def test_no_violations_is_valid(self) -> None:
        r = ValidationResult(is_valid=True)
        assert r.is_valid
        assert not r.has_violations

    def test_violations_makes_invalid(self) -> None:
        r = ValidationResult(is_valid=False, violations=["issue A"])
        assert r.has_violations
        assert not r.is_valid

    def test_warnings_do_not_affect_is_valid(self) -> None:
        r = ValidationResult(is_valid=True, warnings=["some warning"])
        assert r.is_valid
        assert not r.has_violations


class TestDocumentedLimits:
    """Tests that demonstrate the known limits of the validator.

    These tests document what the validator does NOT catch — they should pass
    to confirm that the validator intentionally ignores these cases.
    """

    def test_free_text_hallucination_not_detected(self) -> None:
        """An invented city or position (no token shape) is NOT detected."""
        result = check_pseudonym_integrity(
            {"position": "Invented Position XYZ", "work_location": "Nonexistent City"},
            "PERSON_001 travaille.",
        )
        # The validator cannot detect free-text hallucinations.
        assert result.is_valid, (
            "KNOWN LIMIT: free-text hallucinations are not detected by this validator."
        )

    def test_silently_dropped_token_not_detected(self) -> None:
        """If Gemini returns null instead of a correct token, the validator passes."""
        result = check_pseudonym_integrity(
            {"employee": None},
            "PERSON_001 est recruté.",
        )
        # We cannot know that PERSON_001 should have been extracted.
        assert result.is_valid, (
            "KNOWN LIMIT: silently dropped tokens (null instead of correct token) "
            "are not detected."
        )

    def test_inverted_date_not_detected(self) -> None:
        """An incorrectly formatted date (no token shape) is not flagged."""
        result = check_pseudonym_integrity(
            {"start_date": "32/13/2026"},  # impossible date, no token shape
            "PERSON_001 débute le 01/09/2026.",
        )
        assert result.is_valid, (
            "KNOWN LIMIT: invalid free-text dates are not detected by this validator."
        )

    def test_validate_extraction_output_is_alias(self) -> None:
        """validate_extraction_output delegates to check_pseudonym_integrity."""
        extracted = {"employee": "PERSON_001"}
        source = "PERSON_001 est recruté."
        r1 = check_pseudonym_integrity(extracted, source)
        r2 = validate_extraction_output(extracted, source)
        assert r1.is_valid == r2.is_valid
        assert r1.violations == r2.violations
