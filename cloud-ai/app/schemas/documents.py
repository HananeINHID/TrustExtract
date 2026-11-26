"""Pydantic schemas for structured extraction output — Phase 3.2 (V1).

Each schema corresponds to a document type processed by the extraction pipeline.
All fields are Optional so Gemini can return null when information is absent.

V1 placeholder format:  ``[CATEGORY_INDEX]``  e.g. ``[GIVENNAME_1] [SURNAME_1]``
Legacy format (internal benchmarks only): ``PERSON_001``

Fields that may contain placeholders accept ``str | None`` so the model can
return either a placeholder verbatim, a normalised literal value, or null.
Numeric fields (amounts, durations) remain ``int | float | None`` since
financial amounts are always pseudonymized and must not be calculated from
placeholders; dates are ``str | None`` to accept both ISO-8601 and date
placeholders.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Employment contract
# ---------------------------------------------------------------------------


class EmploymentContractExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized employment contract.

    Placeholder-bearing fields accept str so Gemini can return either
    ``[GIVENNAME_1] [SURNAME_1]`` or a literal value where appropriate.
    """

    document_type: Literal["employment_contract"] = "employment_contract"

    # Parties
    employee: str | None = Field(
        default=None,
        description=(
            "Full name placeholder(s) of the employee as they appear in the document "
            "(e.g. '[GIVENNAME_1] [SURNAME_1]'). "
            "Copy every bracket token exactly. Never reconstruct a real name."
        ),
    )
    employer: str | None = Field(
        default=None,
        description=(
            "Company placeholder or name of the employer "
            "(e.g. '[COMPANY_1]'). Copy token exactly."
        ),
    )

    # Role
    position: str | None = Field(
        default=None,
        description=(
            "Job title or position as written in the document. "
            "Preserve the original language (French or English). "
            "Do not translate."
        ),
    )
    department: str | None = Field(
        default=None,
        description="Department or business unit if mentioned. Preserve original language.",
    )

    # Temporal — accept ISO-8601 dates or [DATE_N] placeholders
    start_date: str | None = Field(
        default=None,
        description=(
            "Contract start date. "
            "Return '[DATE_N]' if the date is masked. "
            "Normalize a complete unmasked date (day+month+year present) to YYYY-MM-DD. "
            "Return null for incomplete or ambiguous dates (month-only, year-only). "
            "Never default to the first of the month. "
            "Never infer missing date components. "
            "Distinguish employment start dates from signature dates."
        ),
    )
    end_date: str | None = Field(
        default=None,
        description=(
            "Contract end date. Same rules as start_date. "
            "Null for open-ended (CDI) contracts or when absent."
        ),
    )
    duration_months: int | None = Field(
        default=None,
        description="Duration in months when explicitly stated as a plain number. Null otherwise.",
    )
    contract_type: str | None = Field(
        default=None,
        description=(
            "Contract type as written (e.g. CDI, CDD, Stage, Alternance, Freelance, "
            "Permanent, Fixed-term). Preserve original language."
        ),
    )

    # Compensation — salary is always a placeholder in V1
    gross_monthly_salary: str | None = Field(
        default=None,
        description=(
            "Salary placeholder (e.g. '[SALARY_1]') or literal amount if unmasked. "
            "Never invent a figure. Never calculate from other fields."
        ),
    )
    currency: str | None = Field(
        default=None,
        description="Currency code (e.g. EUR, MAD, GBP) if explicitly stated.",
    )

    # Location
    work_location: str | None = Field(
        default=None,
        description=(
            "City placeholder (e.g. '[CITY_1]'), literal city, region, or 'remote'. "
            "Copy tokens exactly."
        ),
    )
    remote_work: bool | None = Field(
        default=None,
        description=(
            "True if remote work is explicitly allowed, False if prohibited, "
            "null if unspecified."
        ),
    )

    # Contract details
    trial_period_weeks: int | None = Field(
        default=None,
        description="Trial / probation period in weeks. Null if absent.",
    )
    weekly_hours: float | None = Field(
        default=None,
        description="Contractual weekly working hours if explicitly stated.",
    )
    governing_law: str | None = Field(
        default=None,
        description="Country or jurisdiction whose law governs the contract.",
    )


# ---------------------------------------------------------------------------
# Invoice
# ---------------------------------------------------------------------------


class InvoiceExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized invoice.

    Per V1 policy, all financial amounts are pseudonymized by default.
    Amount fields return placeholders (e.g. '[AMOUNT_1]').
    Never calculate a masked total from other masked fields.
    """

    document_type: Literal["invoice"] = "invoice"

    invoice_number: str | None = Field(
        default=None,
        description="Invoice reference number as written (e.g. 'INV-2026-001').",
    )
    issue_date: str | None = Field(
        default=None,
        description=(
            "Invoice issue date. Return '[DATE_N]' if masked. "
            "Normalize complete unmasked dates to YYYY-MM-DD. "
            "Return null for incomplete dates."
        ),
    )
    due_date: str | None = Field(
        default=None,
        description="Payment due date. Same rules as issue_date.",
    )

    # Parties
    issuer: str | None = Field(
        default=None,
        description=(
            "Company placeholder or name of the entity that issued the invoice "
            "(e.g. '[COMPANY_1]'). Copy token exactly."
        ),
    )
    recipient: str | None = Field(
        default=None,
        description=(
            "Company placeholder or name of the invoice recipient "
            "(e.g. '[COMPANY_2]'). Copy token exactly."
        ),
    )

    # Amounts — always str to hold [AMOUNT_N] placeholders
    total_amount_excl_tax: str | None = Field(
        default=None,
        description=(
            "Total amount excluding taxes as a placeholder (e.g. '[AMOUNT_1]') "
            "or literal value. Never invent a figure. "
            "Never calculate from other masked amounts."
        ),
    )
    total_amount_incl_tax: str | None = Field(
        default=None,
        description=(
            "Total amount including taxes as a placeholder or literal. "
            "Never calculate from masked amounts."
        ),
    )
    tax_rate_percent: float | None = Field(
        default=None,
        description=(
            "Applicable VAT / tax rate as a percentage (e.g. 20.0) "
            "if explicitly stated as a plain number. Null if masked or absent."
        ),
    )
    currency: str | None = Field(
        default=None,
        description="Currency code (e.g. EUR, MAD, GBP) if explicitly stated.",
    )

    # Service
    service_description: str | None = Field(
        default=None,
        description=(
            "Brief description of the service or product invoiced. "
            "Preserve original language."
        ),
    )
    payment_method: str | None = Field(
        default=None,
        description="Payment method specified in the invoice (e.g. virement, carte).",
    )


# ---------------------------------------------------------------------------
# Curriculum Vitae (CV / Resume)
# ---------------------------------------------------------------------------


class CVExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized CV / resume."""

    document_type: Literal["cv"] = "cv"

    # Candidate identity — always placeholders in V1
    candidate: str | None = Field(
        default=None,
        description=(
            "Full name placeholder(s) of the candidate "
            "(e.g. '[GIVENNAME_1] [SURNAME_1]'). "
            "Copy every bracket token exactly. Never reconstruct a real name."
        ),
    )
    email: str | None = Field(
        default=None,
        description=(
            "Email placeholder (e.g. '[EMAIL_1]') or literal email. "
            "Never reconstruct a real address."
        ),
    )
    phone: str | None = Field(
        default=None,
        description=(
            "Phone placeholder (e.g. '[TELEPHONENUM_1]'). "
            "Copy token exactly."
        ),
    )
    location: str | None = Field(
        default=None,
        description=(
            "City / region placeholder (e.g. '[CITY_1]') or literal location. "
            "Copy token exactly."
        ),
    )

    # Professional
    current_title: str | None = Field(
        default=None,
        description=(
            "Current or most recent job title. "
            "Preserve original language. Do not translate."
        ),
    )
    total_experience_years: float | None = Field(
        default=None,
        description="Total years of professional experience if calculable or explicitly stated.",
    )
    skills: list[str] = Field(
        default_factory=list,
        description=(
            "Technical tools, languages, frameworks, and soft skills listed in the CV. "
            "Preserve original language. Do not translate skill names."
        ),
    )
    languages: list[str] = Field(
        default_factory=list,
        description="Languages spoken and their proficiency levels as stated.",
    )

    # Education
    highest_degree: str | None = Field(
        default=None,
        description="Highest academic degree obtained (e.g. Master, Licence, Bachelor).",
    )
    field_of_study: str | None = Field(
        default=None,
        description="Field of study or specialization of the highest degree.",
    )
    graduation_year: int | str | None = Field(
        default=None,
        description=(
            "Graduation year for the highest degree. "
            "Return a '[DATE_N]' placeholder if the year is masked, "
            "a plain 4-digit integer (e.g. 2019) if visibly stated, "
            "or null if absent or ambiguous."
        ),
    )

    @field_validator("graduation_year", mode="before")
    @classmethod
    def _validate_graduation_year(cls, value: object) -> int | str | None:
        """Accept only null, a plausible 4-digit year int, or a bracketed [DATE_N] placeholder."""
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("graduation_year must be a 4-digit year integer or a '[DATE_N]' placeholder.")
        if isinstance(value, int):
            if 1900 <= value <= 2100:
                return value
            raise ValueError("graduation_year integer must be a valid 4-digit year between 1900 and 2100.")
        if isinstance(value, str):
            stripped = value.strip()
            date_match = re.fullmatch(r"\[DATE_(\d+)\]", stripped)
            if date_match and int(date_match.group(1)) >= 1:
                return stripped
            if re.fullmatch(r"\d{4}", stripped):
                year = int(stripped)
                if 1900 <= year <= 2100:
                    return year
            raise ValueError(
                "graduation_year must be a valid 4-digit year (1900-2100), "
                "a valid '[DATE_N]' placeholder, or null."
            )
        raise ValueError("graduation_year must be a 4-digit year integer, a '[DATE_N]' placeholder, or null.")
