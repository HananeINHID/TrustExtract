"""Configurable value normalization for TrustExtract scientific evaluation.

Supports French and English free text, Unicode normalization, optional accent
folding, whitespace collapsing, numeric canonicalization, complete ISO-8601
date parsing (never inferring missing components), null handling, and recursive
list / nested-object normalization.

Crucial invariant
-----------------
Both V1 bracketed placeholders (``[GIVENNAME_1]``, ``[DATE_1]``, ...) and
historical placeholders (``PERSON_001``, ``COMPANY_001``, ...) are preserved
**verbatim**: they are never case-folded, accent-stripped, or modified.
"""

from __future__ import annotations

import datetime
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

# Matches V1 bracketed placeholders: [CATEGORY_INDEX]
_V1_PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z0-9]*_\d+\]")

# Matches historical unbracketed placeholders: PREFIX_001 (word boundaries)
_LEGACY_PLACEHOLDER_RE = re.compile(r"\b[A-Z][A-Z0-9_]*_\d+\b")

# Combined token finder (V1 bracketed matched first)
_ANY_PLACEHOLDER_RE = re.compile(
    r"(\[[A-Z][A-Z0-9]*_\d+\]|\b[A-Z][A-Z0-9_]*_\d+\b)"
)

# Complete date formats (day + month + year MUST all be present)
_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DMY_SEP_DATE_RE = re.compile(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$")
_FR_TEXT_DATE_RE = re.compile(
    r"^(\d{1,2})(?:er|ER)?\s+([a-zA-Z\u00C0-\u017F]+)\s+(\d{4})$"
)
_EN_DMY_DATE_RE = re.compile(
    r"^(\d{1,2})(?:st|nd|rd|th)?\s+([a-zA-Z]+),?\s+(\d{4})$",
    re.IGNORECASE,
)
_EN_MDY_DATE_RE = re.compile(
    r"^([a-zA-Z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$",
    re.IGNORECASE,
)

_MONTH_MAP: dict[str, int] = {
    # French (accented + unaccented)
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
    # English
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

_NULL_LITERALS: frozenset[str] = frozenset({"null", "none", "n/a", "na"})


@dataclass(frozen=True)
class NormalizationConfig:
    """Configuration controlling how predicted and expected values are normalized."""

    unicode_form: Literal["NFC", "NFKC"] = "NFC"
    strip_accents: bool = False
    collapse_whitespace: bool = True
    case_insensitive: bool = True
    normalize_typography: bool = True
    normalize_numbers: bool = True
    normalize_dates: bool = True
    normalize_null_strings: bool = True
    list_policy: Literal["unordered", "ordered"] = "unordered"


def contains_placeholder(text: str) -> bool:
    """Return True if *text* contains a V1 or historical placeholder token."""
    return bool(_ANY_PLACEHOLDER_RE.search(text))


def is_pure_placeholder(text: str) -> bool:
    """Return True if *text* (after stripping outer whitespace) is exactly one placeholder."""
    return bool(_ANY_PLACEHOLDER_RE.fullmatch(text.strip()))


def _strip_accents_text(text: str) -> str:
    """Remove combining diacritical marks from non-placeholder text."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _parse_complete_date(text: str) -> str | None:
    """Parse *text* into ``YYYY-MM-DD`` ONLY if day, month, and year are all present.

    Never infers missing components (e.g. month-only 'septembre 2026' returns None).
    """
    candidate = text.strip()
    if not candidate or contains_placeholder(candidate):
        return None

    year = month = day = None

    if m := _ISO_DATE_RE.fullmatch(candidate):
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := _DMY_SEP_DATE_RE.fullmatch(candidate):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := _FR_TEXT_DATE_RE.fullmatch(candidate):
        day = int(m.group(1))
        month_name = m.group(2).lower()
        month = _MONTH_MAP.get(month_name) or _MONTH_MAP.get(_strip_accents_text(month_name))
        year = int(m.group(3))
    elif m := _EN_DMY_DATE_RE.fullmatch(candidate):
        day = int(m.group(1))
        month = _MONTH_MAP.get(m.group(2).lower())
        year = int(m.group(3))
    elif m := _EN_MDY_DATE_RE.fullmatch(candidate):
        month = _MONTH_MAP.get(m.group(1).lower())
        day = int(m.group(2))
        year = int(m.group(3))

    if year is None or month is None or day is None:
        return None

    try:
        parsed = datetime.date(year, month, day)
    except ValueError:
        return None
    return parsed.isoformat()


def _normalize_text_segment(segment: str, config: NormalizationConfig) -> str:
    """Normalize a non-placeholder text segment according to *config*."""
    out = unicodedata.normalize(config.unicode_form, segment)
    if config.normalize_typography:
        out = (
            out.replace("\u2019", "'")
            .replace("\u2018", "'")
            .replace("\u201c", '"')
            .replace("\u201d", '"')
            .replace("\u2013", "-")
            .replace("\u2014", "-")
        )
    if config.strip_accents:
        out = _strip_accents_text(out)
    if config.case_insensitive:
        out = out.casefold()
    return out


def normalize_string(value: str, config: NormalizationConfig | None = None) -> str | None:
    """Normalize a string while preserving V1 and historical placeholders verbatim."""
    cfg = config or NormalizationConfig()
    trimmed = value.strip()

    if cfg.normalize_null_strings and (
        trimmed == "" or (not contains_placeholder(trimmed) and trimmed.lower() in _NULL_LITERALS)
    ):
        return None

    if cfg.normalize_dates and not contains_placeholder(trimmed):
        iso_date = _parse_complete_date(trimmed)
        if iso_date is not None:
            return iso_date

    # Split around placeholders so placeholder tokens are NEVER modified
    parts = _ANY_PLACEHOLDER_RE.split(trimmed)
    rebuilt: list[str] = []
    for part in parts:
        if not part:
            continue
        if _ANY_PLACEHOLDER_RE.fullmatch(part):
            rebuilt.append(part)  # preserved verbatim
        else:
            rebuilt.append(_normalize_text_segment(part, cfg))

    joined = "".join(rebuilt)
    if cfg.collapse_whitespace:
        joined = " ".join(joined.split())
    return joined


def normalize_value(value: Any, config: NormalizationConfig | None = None) -> Any:
    """Recursively normalize any JSON-compatible value according to *config*."""
    cfg = config or NormalizationConfig()

    if value is None:
        return None

    # bool must precede int check because isinstance(True, int) is True in Python
    if isinstance(value, bool):
        return value

    if isinstance(value, (int, float)):
        if not cfg.normalize_numbers:
            return value
        # Avoid inf / nan crashing downstream comparisons
        if isinstance(value, float):
            if value != value or value in (float("inf"), float("-inf")):
                return value
            if value.is_integer():
                return int(value)
            return round(value, 9)
        return value

    if isinstance(value, str):
        return normalize_string(value, cfg)

    if isinstance(value, (list, tuple)):
        return [normalize_value(item, cfg) for item in value]

    if isinstance(value, dict):
        return {str(k): normalize_value(v, cfg) for k, v in value.items()}

    return value
