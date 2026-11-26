"""Pseudonym validation layer — Phase 3.2 (V1 bracket format).

Responsibilities
----------------
1. **Presence** — every placeholder returned must exist verbatim in source text.
2. **Modified-token detection** — same category, different index → flagged.
3. **Field-type compatibility** — placeholders must carry expected categories.
4. **Cross-field swap detection** — incompatible category in a field → flagged.
5. **Deep traversal** — lists and nested dicts are fully traversed.
6. **Null-completeness warning** — raised when ≥ 60 % of top-level fields are null.
7. **Bracket integrity** — partial brackets (``GIVENNAME_1]``) detected.
8. **Unknown category detection** — categories not in the approved 22 are flagged.

Supported placeholder conventions
----------------------------------
V1 (approved, public interface):  ``[GIVENNAME_1]``, ``[COMPANY_1]``, …
Legacy (internal benchmarks only): ``PERSON_001``, ``COMPANY_001``, …

Both formats are detected.  New documents must use the V1 format.

Documented limits
-----------------
- Only tokens whose shape matches the bracket or legacy pattern are checked.
  Free-text hallucinations (invented dates, cities, positions) are **not**
  detected here.  Semantic correctness requires ground-truth comparison.
- Field-type compatibility rules are heuristic.  They may produce false
  positives for unusual documents or field names not in the rule table.
- The validator cannot detect a pseudonym silently dropped
  (Gemini returns null instead of the correct token).
- Schema validation alone does not prove the absence of all sensitive data.
  The NER system and manual review can still miss entities.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Approved V1 categories  (22 total)
# ---------------------------------------------------------------------------

V1_CATEGORIES: frozenset[str] = frozenset(
    {
        # NER — 19
        "AGE",
        "BUILDINGNUM",
        "CITY",
        "CREDITCARDNUMBER",
        "DATE",
        "DRIVERLICENSENUM",
        "EMAIL",
        "GENDER",
        "GIVENNAME",
        "IDCARDNUM",
        "PASSPORTNUM",
        "SEX",
        "SOCIALNUM",
        "STREET",
        "SURNAME",
        "TAXNUM",
        "TELEPHONENUM",
        "TITLE",
        "ZIPCODE",
        # Rule-based complementary — 3
        "COMPANY",
        "SALARY",
        "AMOUNT",
    }
)

# Legacy prefixes accepted for internal benchmarks (not part of the V1 public interface)
_LEGACY_PREFIXES: frozenset[str] = frozenset(
    {
        "PERSON",
        "ORG",
        "LOC",
        "LOCATION",
        "DATE",
        "EMAIL",
        "PHONE",
        "ADDRESS",
        "ID",
        "IBAN",
        "COMPANY",
        "SALARY",
        "AMOUNT",
    }
)

# ---------------------------------------------------------------------------
# Token patterns
# ---------------------------------------------------------------------------

# V1 format: [GIVENNAME_1], [COMPANY_42], [AMOUNT_1]
_V1_PATTERN = re.compile(r"\[([A-Z][A-Z0-9]*)_(\d+)\]")

# Legacy format: PERSON_001, COMPANY_001  (word-boundary anchored)
_LEGACY_PATTERN = re.compile(r"\b([A-Z][A-Z0-9_]*)_(\d+)\b")

# Partial bracket detection — catches ``GIVENNAME_1]`` or ``[GIVENNAME_1``
_PARTIAL_BRACKET_PATTERN = re.compile(
    r"(?<!\[)([A-Z][A-Z0-9]*)_(\d+)\]"   # missing opening bracket
    r"|"
    r"\[([A-Z][A-Z0-9]*)_(\d+)(?!\])"    # missing closing bracket
)


def _extract_v1_tokens(text: str) -> list[tuple[str, str]]:
    """Return (category, index) tuples for V1 bracket placeholders in *text*."""
    return _V1_PATTERN.findall(text)


def _extract_legacy_tokens(text: str) -> list[tuple[str, str]]:
    """Return (prefix, index) tuples for legacy UPPER_NNN placeholders in *text*."""
    # Exclude matches that are already captured as V1 (inside brackets)
    cleaned = _V1_PATTERN.sub("", text)
    return _LEGACY_PATTERN.findall(cleaned)


def _extract_tokens(text: str) -> list[tuple[str, str]]:
    """Return all (category/prefix, index) tuples found in *text* (both formats)."""
    return _extract_v1_tokens(text) + _extract_legacy_tokens(text)


def _all_tokens_in_text(text: str) -> set[str]:
    """Return full placeholder strings from *text* (V1 format: '[CAT_N]')."""
    v1 = {f"[{c}_{i}]" for c, i in _extract_v1_tokens(text)}
    legacy = {f"{p}_{i}" for p, i in _extract_legacy_tokens(text)}
    return v1 | legacy


def _prefixes_in_source(text: str) -> set[str]:
    """Return all category/prefix names present in *text* (from either format)."""
    return {cat for cat, _ in _extract_tokens(text)}


def _has_partial_brackets(text: str) -> bool:
    """Return True if *text* contains a malformed partial-bracket placeholder."""
    # First, remove all valid V1 tokens so they don't trigger false positives
    cleaned = _V1_PATTERN.sub("__PLACEHOLDER__", text)
    return bool(_PARTIAL_BRACKET_PATTERN.search(cleaned))


# ---------------------------------------------------------------------------
# Field-type compatibility rules  (V1 categories + legacy aliases)
# ---------------------------------------------------------------------------
# Maps field name → set of acceptable category names.  A placeholder in a
# field whose category is not in the set is flagged as a potential swap.

_FIELD_PREFIX_RULES: dict[str, frozenset[str]] = {
    # Person name fields — expect GIVENNAME, SURNAME, or TITLE; legacy PERSON
    "employee": frozenset({"GIVENNAME", "SURNAME", "TITLE", "PERSON"}),
    "candidate": frozenset({"GIVENNAME", "SURNAME", "TITLE", "PERSON"}),
    "issuer_person": frozenset({"GIVENNAME", "SURNAME", "TITLE", "PERSON"}),
    # Company / organisation fields
    "employer": frozenset({"COMPANY", "GIVENNAME", "SURNAME", "PERSON", "ORG"}),
    "company": frozenset({"COMPANY", "GIVENNAME", "SURNAME", "PERSON", "ORG"}),
    "issuer": frozenset({"COMPANY", "GIVENNAME", "SURNAME", "PERSON", "ORG"}),
    "recipient": frozenset({"COMPANY", "GIVENNAME", "SURNAME", "PERSON", "ORG"}),
    # Salary / amount fields
    "gross_monthly_salary": frozenset({"SALARY", "AMOUNT"}),
    "total_amount_excl_tax": frozenset({"AMOUNT", "SALARY"}),
    "total_amount_incl_tax": frozenset({"AMOUNT", "SALARY"}),
    "tax_amount": frozenset({"AMOUNT", "SALARY"}),
    # Contact fields
    "email": frozenset({"EMAIL"}),
    "phone": frozenset({"TELEPHONENUM", "PHONE"}),
    # Date fields — expect DATE placeholder or a normalized date string (no cat check)
    "start_date": frozenset({"DATE"}),
    "end_date": frozenset({"DATE"}),
    "issue_date": frozenset({"DATE"}),
    "due_date": frozenset({"DATE"}),
    "graduation_year": frozenset({"DATE"}),
    # Location
    "work_location": frozenset({"CITY", "STREET", "ZIPCODE", "LOC", "LOCATION"}),
    "location": frozenset({"CITY", "STREET", "ZIPCODE", "LOC", "LOCATION"}),
}

# ---------------------------------------------------------------------------
# Dataclass result
# ---------------------------------------------------------------------------


@dataclass
class ValidationResult:
    is_valid: bool
    warnings: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)

    @property
    def has_violations(self) -> bool:
        return len(self.violations) > 0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _collect_string_values(obj: Any) -> list[str]:
    """Recursively collect all string leaf values from *obj*."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        result: list[str] = []
        for v in obj.values():
            result.extend(_collect_string_values(v))
        return result
    if isinstance(obj, (list, tuple)):
        result = []
        for item in obj:
            result.extend(_collect_string_values(item))
        return result
    return []


# ---------------------------------------------------------------------------
# Public validators
# ---------------------------------------------------------------------------


def check_pseudonym_integrity(
    extracted: dict[str, Any],
    source_text: str,
) -> ValidationResult:
    """Verify placeholder tokens in *extracted* are present and unmodified.

    Checks performed
    ----------------
    1. **Presence** — every token returned must exist verbatim in *source_text*.
    2. **Prefix existence** — if the category is in source but the full token is
       not (e.g. ``[GIVENNAME_2]`` when only ``[GIVENNAME_1]`` is present), the
       violation message notes a possible index modification.
    3. **Unknown V1 category** — a token using a category not in the approved 22
       is flagged (possible hallucination of a new category name).
    4. **Partial bracket** — a string resembling a placeholder but missing a
       bracket is flagged.
    5. **Field-type compatibility** — tokens in known fields must carry an
       expected category.
    6. **Cross-field swap** — a token in an incompatible field is flagged.
    7. **Deep traversal** — lists and nested structures are fully traversed.
    8. **Null-completeness** — warning when ≥ 60 % of top-level values are null.

    Parameters
    ----------
    extracted:
        The extraction result as a plain dict (from ``model.model_dump()``).
    source_text:
        The pseudonymized document text.

    Returns
    -------
    ValidationResult
    """
    violations: list[str] = []
    warnings: list[str] = []

    source_tokens: set[str] = _all_tokens_in_text(source_text)
    source_prefixes: set[str] = _prefixes_in_source(source_text)

    # ------------------------------------------------------------------ #
    # 1–4: Presence, modified-token, unknown category, partial bracket
    # ------------------------------------------------------------------ #
    all_string_values = _collect_string_values(extracted)

    for value in all_string_values:
        # 4. Partial bracket check
        if _has_partial_brackets(value):
            violations.append(
                f"Value '{value[:80]}' contains a malformed placeholder "
                "(missing opening or closing bracket)."
            )

        # 1–3. Token presence and category validity
        for cat, idx in _extract_v1_tokens(value):
            token = f"[{cat}_{idx}]"

            # 3. Unknown category
            if cat not in V1_CATEGORIES:
                violations.append(
                    f"Token '{token}' uses unknown category '{cat}' "
                    f"(not in the 22 approved V1 categories). Possible hallucination."
                )

            # 1–2. Presence / index modification
            if token not in source_tokens:
                if cat in source_prefixes:
                    violations.append(
                        f"Token '{token}' not found in source "
                        f"(category '{cat}' exists — possible index modification or hallucination)."
                    )
                else:
                    violations.append(
                        f"Token '{token}' (category '{cat}') not found anywhere in "
                        "the source document. Possible hallucination."
                    )

        # Legacy token checks (same logic, less strict on category)
        for prefix, idx in _extract_legacy_tokens(value):
            token = f"{prefix}_{idx}"
            if token not in source_tokens:
                if prefix in source_prefixes:
                    violations.append(
                        f"Legacy token '{token}' not found in source "
                        f"(prefix '{prefix}' exists — possible index modification)."
                    )
                else:
                    violations.append(
                        f"Legacy token '{token}' (prefix '{prefix}') not found in "
                        "the source document. Possible hallucination."
                    )

    # ------------------------------------------------------------------ #
    # 5–6: Field-type compatibility + cross-field swap detection
    # ------------------------------------------------------------------ #
    for field_name, value in extracted.items():
        expected_categories = _FIELD_PREFIX_RULES.get(field_name)
        if expected_categories is None:
            continue
        if not isinstance(value, str):
            continue

        for cat, idx in _extract_v1_tokens(value):
            if cat not in expected_categories:
                violations.append(
                    f"V1 token '[{cat}_{idx}]' has category '{cat}' but field "
                    f"'{field_name}' expects {sorted(expected_categories)}. "
                    "Possible field-type mismatch or cross-field swap."
                )

        for prefix, idx in _extract_legacy_tokens(value):
            if prefix not in expected_categories:
                violations.append(
                    f"Legacy token '{prefix}_{idx}' has prefix '{prefix}' but field "
                    f"'{field_name}' expects {sorted(expected_categories)}. "
                    "Possible field-type mismatch or cross-field swap."
                )

    # ------------------------------------------------------------------ #
    # 7: Null-completeness warning (top-level keys only)
    # ------------------------------------------------------------------ #
    top_values = list(extracted.values())
    if top_values:
        null_count = sum(1 for v in top_values if v is None)
        null_ratio = null_count / len(top_values)
        if null_ratio >= 0.6:
            warnings.append(
                f"{null_count}/{len(top_values)} extracted fields are null "
                f"({null_ratio:.0%}). The document may be incomplete or the "
                "extraction may have failed partially."
            )

    return ValidationResult(
        is_valid=len(violations) == 0,
        warnings=warnings,
        violations=violations,
    )


def validate_extraction_output(
    extracted: dict[str, Any],
    source_text: str,
) -> ValidationResult:
    """Top-level validation entry point for the extraction pipeline.

    Runs :func:`check_pseudonym_integrity`.  Additional validators can be
    added here as the system evolves.

    Parameters
    ----------
    extracted:
        Dict from ``ExtractionPipelineResult.to_dict()``.
    source_text:
        The pseudonymized document text.
    """
    return check_pseudonym_integrity(extracted, source_text)
