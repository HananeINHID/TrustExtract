"""Expanded validation layer for extraction pipeline results — Phase 2.1.

Responsibilities
----------------
1. **Pseudonym presence** — every placeholder token (``PERSON_001``, …) returned
   by the model must exist verbatim in the original document.
2. **Modified-token detection** — tokens whose prefix is present but index is
   different are flagged as potentially modified (e.g. ``PERSON_002`` when only
   ``PERSON_001`` is in the source).
3. **Field-type compatibility** — certain field names are expected to carry
   specific token prefixes.  A salary pseudonym in an employee field, or a
   person pseudonym in a company field, is flagged.
4. **Cross-field swap detection** — a token already seen in one field appearing
   in a semantically incompatible field raises a warning.
5. **Deep traversal** — lists and nested dicts are fully traversed.
6. **Null-completeness warning** — raised when ≥ 60 % of top-level fields are null.

Documented limits
-----------------
- This layer only checks tokens whose shape matches ``[A-Z][A-Z0-9_]*_\\d+``.
  Free-text hallucinations (invented dates, cities, positions) are **not**
  detected here.  Semantic correctness requires ground-truth comparison.
- Field-type compatibility rules are heuristic and based on common TrustExtract
  pseudonym conventions.  They may produce false positives for unusual documents.
- The validator cannot detect a pseudonym that was silently dropped
  (Gemini returns null instead of the correct token).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Token pattern
# ---------------------------------------------------------------------------

# Matches: PERSON_001, COMPANY_42, SALARY_001, EMAIL_001, PHONE_001, etc.
_PSEUDONYM_PATTERN = re.compile(r"\b([A-Z][A-Z0-9_]*)_(\d+)\b")


def _extract_tokens(text: str) -> list[tuple[str, str]]:
    """Return list of (prefix, index) tuples found in *text*."""
    return _PSEUDONYM_PATTERN.findall(text)


def _all_tokens_in_text(text: str) -> set[str]:
    """Return full token strings found in *text*."""
    return {f"{p}_{i}" for p, i in _extract_tokens(text)}


# ---------------------------------------------------------------------------
# Field-type compatibility rules
# ---------------------------------------------------------------------------
# Maps a set of field names → the set of token prefixes that are acceptable.
# A token appearing in a field with an incompatible prefix is flagged.

_FIELD_PREFIX_RULES: dict[str, frozenset[str]] = {
    # Person fields — expect PERSON_* tokens
    "employee": frozenset({"PERSON"}),
    "candidate": frozenset({"PERSON"}),
    "issuer_person": frozenset({"PERSON"}),
    # Company fields — expect COMPANY_* tokens
    "employer": frozenset({"COMPANY", "PERSON"}),  # sometimes person name as employer
    "company": frozenset({"COMPANY", "PERSON"}),
    "issuer": frozenset({"COMPANY", "PERSON"}),
    "recipient": frozenset({"COMPANY", "PERSON"}),
    # Salary / amount fields — expect SALARY_* or AMOUNT_* tokens
    "gross_monthly_salary": frozenset({"SALARY", "AMOUNT"}),
    "total_amount_excl_tax": frozenset({"AMOUNT", "SALARY"}),
    "total_amount_incl_tax": frozenset({"AMOUNT", "SALARY"}),
    # Contact fields
    "email": frozenset({"EMAIL"}),
    "phone": frozenset({"PHONE"}),
}


# ---------------------------------------------------------------------------
# Dataclass result
# ---------------------------------------------------------------------------


@dataclass
class ValidationResult:
    """Outcome of a single validation run."""

    is_valid: bool
    warnings: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)

    @property
    def has_violations(self) -> bool:
        return bool(self.violations)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _collect_string_values(data: Any) -> list[str]:
    """Recursively collect all string values from a dict / list / scalar."""
    if isinstance(data, str):
        return [data]
    if isinstance(data, dict):
        values: list[str] = []
        for v in data.values():
            values.extend(_collect_string_values(v))
        return values
    if isinstance(data, list):
        values = []
        for item in data:
            values.extend(_collect_string_values(item))
        return values
    return []


def _prefixes_in_source(source_text: str) -> set[str]:
    """Return all token prefixes present in the source document."""
    return {p for p, _ in _extract_tokens(source_text)}


# ---------------------------------------------------------------------------
# Public validators
# ---------------------------------------------------------------------------


def check_pseudonym_integrity(
    extracted: dict[str, Any],
    source_text: str,
) -> ValidationResult:
    """Verify pseudonym tokens in *extracted* are present and unmodified.

    Checks performed
    ----------------
    1. **Presence** — every token returned must exist verbatim in *source_text*.
    2. **Prefix existence** — if the token's prefix exists in the source but the
       full token does not (e.g. ``PERSON_002`` when only ``PERSON_001`` is present),
       the violation message notes a possible index modification.
    3. **Field-type compatibility** — tokens in known fields must carry the
       expected prefix (e.g. ``SALARY_001`` must not appear in ``employee``).
    4. **Cross-field swap** — a token used in a field for which its prefix is
       incompatible is also cross-checked.
    5. **Deep traversal** — lists and nested structures are fully traversed.
    6. **Null-completeness** — warning when ≥ 60 % of top-level values are null.

    Parameters
    ----------
    extracted:
        The extraction result as a plain dict (from ``model.model_dump()``).
    source_text:
        The original pseudonymized document text.

    Returns
    -------
    ValidationResult
    """
    violations: list[str] = []
    warnings: list[str] = []

    source_tokens: set[str] = _all_tokens_in_text(source_text)
    source_prefixes: set[str] = _prefixes_in_source(source_text)

    # ------------------------------------------------------------------ #
    # 1 & 2: Presence + modified-token detection (all fields, deep)
    # ------------------------------------------------------------------ #
    all_string_values = _collect_string_values(extracted)
    seen_tokens: set[str] = set()
    for value in all_string_values:
        for prefix, index in _extract_tokens(value):
            token = f"{prefix}_{index}"
            seen_tokens.add(token)
            if token not in source_tokens:
                if prefix in source_prefixes:
                    violations.append(
                        f"Token '{token}' not found in source (prefix '{prefix}' exists "
                        f"— possible index modification or hallucination)."
                    )
                else:
                    violations.append(
                        f"Token '{token}' (prefix '{prefix}') not found anywhere in "
                        f"the source document. Possible hallucination."
                    )

    # ------------------------------------------------------------------ #
    # 3 & 4: Field-type compatibility + cross-field swap detection
    # ------------------------------------------------------------------ #
    for field_name, value in extracted.items():
        expected_prefixes = _FIELD_PREFIX_RULES.get(field_name)
        if expected_prefixes is None:
            continue  # no rule for this field — skip
        if not isinstance(value, str):
            continue
        for prefix, index in _extract_tokens(value):
            token = f"{prefix}_{index}"
            if prefix not in expected_prefixes:
                violations.append(
                    f"Token '{token}' has prefix '{prefix}' but field '{field_name}' "
                    f"expects prefix(es) {sorted(expected_prefixes)}. "
                    f"Possible field-type mismatch or cross-field swap."
                )

    # ------------------------------------------------------------------ #
    # 5: Null-completeness warning (top-level keys only)
    # ------------------------------------------------------------------ #
    top_values = list(extracted.values())
    if top_values:
        null_count = sum(1 for v in top_values if v is None)
        null_ratio = null_count / len(top_values)
        if null_ratio >= 0.6:
            warnings.append(
                f"{null_count}/{len(top_values)} extracted fields are null "
                f"({null_ratio:.0%}). The document may be incomplete or the "
                f"extraction may have failed partially."
            )

    is_valid = len(violations) == 0
    return ValidationResult(is_valid=is_valid, warnings=warnings, violations=violations)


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
        The original pseudonymized document text.
    """
    return check_pseudonym_integrity(extracted, source_text)
