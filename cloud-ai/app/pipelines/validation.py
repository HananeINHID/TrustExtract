"""Validation layer for extraction pipeline results.

Responsibilities
----------------
1. **Pseudonym integrity** — every string value returned by the model that looks
   like a placeholder token (``PERSON_001``, ``COMPANY_001``, …) must exist
   verbatim in the original document text.  If Gemini modifies or invents a
   token, it is flagged as a violation.
2. **No-hallucination guard** — string values that do *not* look like pseudonym
   tokens are allowed through (they are free-text fields such as position title
   or city).  Only placeholder-shaped values are checked for presence.
3. **Null-completeness** — a warning is emitted when more than half of the
   extracted fields are null (may indicate a document parsing failure, not a
   hard error).

The module is intentionally **independent of Gemini** and can be tested with
plain dicts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Regex matching pseudonym placeholder tokens like PERSON_001, COMPANY_42, etc.
_PSEUDONYM_PATTERN = re.compile(r"\b[A-Z][A-Z0-9_]*_\d+\b")


@dataclass
class ValidationResult:
    """Outcome of a single validation run."""

    is_valid: bool
    warnings: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)

    @property
    def has_violations(self) -> bool:
        return bool(self.violations)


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


def check_pseudonym_integrity(
    extracted: dict[str, Any],
    source_text: str,
) -> ValidationResult:
    """Verify that all placeholder tokens in *extracted* exist in *source_text*.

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

    string_values = _collect_string_values(extracted)

    for value in string_values:
        # Find all pseudonym tokens within this string value.
        tokens = _PSEUDONYM_PATTERN.findall(value)
        for token in tokens:
            if token not in source_text:
                violations.append(
                    f"Pseudonym token '{token}' returned by the model does not "
                    f"appear in the source document. Possible hallucination."
                )

    # Null-completeness warning.
    all_values = list(extracted.values())
    if all_values:
        null_count = sum(1 for v in all_values if v is None)
        null_ratio = null_count / len(all_values)
        if null_ratio >= 0.6:
            warnings.append(
                f"{null_count}/{len(all_values)} extracted fields are null "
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

    Currently runs :func:`check_pseudonym_integrity`.  Additional validators
    (date format, salary range plausibility, …) can be added here.

    Parameters
    ----------
    extracted:
        Dict from ``ExtractionPipelineResult.to_dict()``.
    source_text:
        The original pseudonymized document text.
    """
    return check_pseudonym_integrity(extracted, source_text)
