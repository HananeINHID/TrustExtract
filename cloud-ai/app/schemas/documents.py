"""Pydantic schemas for structured extraction output.

Each schema corresponds to a document type processed by the extraction pipeline.
All fields are Optional so Gemini can return null when information is absent.
Pseudonym placeholders (e.g., PERSON_001) are preserved verbatim.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Employment contract
# ---------------------------------------------------------------------------


class EmploymentContractExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized employment contract."""

    document_type: Literal["employment_contract"] = "employment_contract"

    # Parties
    employee: str | None = Field(
        default=None,
        description=(
            "Pseudonym of the employee exactly as it appears in the document "
            "(e.g. PERSON_001). Never guess real identity."
        ),
    )
    employer: str | None = Field(
        default=None,
        description="Pseudonym or name of the employer / company (e.g. COMPANY_001).",
    )

    # Role
    position: str | None = Field(
        default=None,
        description="Job title or position offered in the contract.",
    )
    department: str | None = Field(
        default=None,
        description="Department or business unit, if mentioned.",
    )

    # Temporal
    start_date: str | None = Field(
        default=None,
        description="Contract start date normalized to YYYY-MM-DD. Null if absent.",
    )
    end_date: str | None = Field(
        default=None,
        description=(
            "Contract end date in YYYY-MM-DD. Null for open-ended contracts "
            "or when absent."
        ),
    )
    duration_months: int | None = Field(
        default=None,
        description="Duration in months when explicitly stated. Null otherwise.",
    )
    contract_type: str | None = Field(
        default=None,
        description=(
            "Contract type as written in the document (e.g. CDI, CDD, Stage, "
            "Alternance, Freelance)."
        ),
    )

    # Compensation
    gross_monthly_salary: str | None = Field(
        default=None,
        description=(
            "Pseudonym representing the salary (e.g. SALARY_001) or the literal "
            "amount if present. Never invent a figure."
        ),
    )
    currency: str | None = Field(
        default=None,
        description="Currency code (e.g. EUR, MAD) if explicitly stated.",
    )

    # Location
    work_location: str | None = Field(
        default=None,
        description="City, region or remote status of the work location.",
    )
    remote_work: bool | None = Field(
        default=None,
        description="True if remote work is explicitly allowed, False if prohibited, null if unspecified.",
    )

    # Misc
    trial_period_weeks: int | None = Field(
        default=None,
        description="Trial / probation period in weeks. Null if absent.",
    )
    weekly_hours: float | None = Field(
        default=None,
        description="Contractual weekly working hours if stated.",
    )
    governing_law: str | None = Field(
        default=None,
        description="Country or jurisdiction whose law governs the contract.",
    )


# ---------------------------------------------------------------------------
# Invoice
# ---------------------------------------------------------------------------


class InvoiceExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized invoice."""

    document_type: Literal["invoice"] = "invoice"

    invoice_number: str | None = Field(
        default=None,
        description="Invoice reference number as written in the document.",
    )
    issue_date: str | None = Field(
        default=None,
        description="Invoice issue date in YYYY-MM-DD.",
    )
    due_date: str | None = Field(
        default=None,
        description="Payment due date in YYYY-MM-DD.",
    )

    # Parties
    issuer: str | None = Field(
        default=None,
        description="Pseudonym or name of the entity that issued the invoice.",
    )
    recipient: str | None = Field(
        default=None,
        description="Pseudonym or name of the invoice recipient.",
    )

    # Amounts
    total_amount_excl_tax: str | None = Field(
        default=None,
        description=(
            "Total amount excluding taxes as written or as a pseudonym. "
            "Never invent a figure."
        ),
    )
    total_amount_incl_tax: str | None = Field(
        default=None,
        description="Total amount including taxes as written or as a pseudonym.",
    )
    tax_rate_percent: float | None = Field(
        default=None,
        description="Applicable VAT / tax rate as a percentage (e.g. 20.0).",
    )
    currency: str | None = Field(
        default=None,
        description="Currency code (e.g. EUR, MAD).",
    )

    # Service
    service_description: str | None = Field(
        default=None,
        description="Brief description of the service or product invoiced.",
    )
    payment_method: str | None = Field(
        default=None,
        description="Payment method specified in the invoice.",
    )


# ---------------------------------------------------------------------------
# Curriculum Vitae (CV / Resume)
# ---------------------------------------------------------------------------


class CVExtraction(BaseModel):
    """Structured fields extracted from a pseudonymized CV / resume."""

    document_type: Literal["cv"] = "cv"

    # Candidate
    candidate: str | None = Field(
        default=None,
        description="Pseudonym of the candidate (e.g. PERSON_001).",
    )
    email: str | None = Field(
        default=None,
        description=(
            "Pseudonym representing the email (e.g. EMAIL_001). "
            "Never reconstruct a real address."
        ),
    )
    phone: str | None = Field(
        default=None,
        description="Pseudonym representing the phone number (e.g. PHONE_001).",
    )
    location: str | None = Field(
        default=None,
        description="City or region of residence if stated.",
    )

    # Professional
    current_title: str | None = Field(
        default=None,
        description="Current or most recent job title.",
    )
    total_experience_years: float | None = Field(
        default=None,
        description="Total years of professional experience if calculable or stated.",
    )
    skills: list[str] = Field(
        default_factory=list,
        description="List of technical or professional skills listed in the CV.",
    )
    languages: list[str] = Field(
        default_factory=list,
        description="Languages spoken and their proficiency levels as stated.",
    )

    # Education
    highest_degree: str | None = Field(
        default=None,
        description="Highest academic degree obtained (e.g. Master, Licence).",
    )
    field_of_study: str | None = Field(
        default=None,
        description="Field of study or specialization of the highest degree.",
    )
    graduation_year: int | None = Field(
        default=None,
        description="Graduation year for the highest degree.",
    )
