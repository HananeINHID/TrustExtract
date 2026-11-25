# TrustExtract — V1 Integration Contract

**Version:** 1.0  
**Status:** Approved (updated for Phase 3.3.1 hybrid integration alignment)  
**Authors:** Member 1 (Local AI) · Member 2 (Cloud AI)  
**Branch:** Hanane  
**Last updated:** 2026-11-25

---

## 1. Purpose

This document defines the exact boundary between the **local pseudonymization pipeline**
(Member 1 — `local-ai/`) and the **cloud extraction service**
(Member 2 — `cloud-ai/`).

It specifies:
- What data may leave the local environment.
- The exact format of the cloud request and current cloud response envelope.
- The placeholder convention shared by both modules.
- Jointly approved V1 decisions, security guarantees, and open questions requiring Member 1 confirmation.

---

## 2. Approved V1 Decisions

The following decisions were jointly approved and must not be revisited independently.

### 2.1 Core Architecture & Pseudonymization Decisions

| # | Decision |
|---|---|
| 1 | Supported languages: **fr** (French) and **en** (English) exclusively. |
| 2 | Unsupported languages must be **blocked locally before cloud transmission**. |
| 3 | Supported document types: **employment_contract**, **invoice**, **cv**. |
| 4 | The user selects the document type before processing. |
| 5 | Local AI uses **XLM-RoBERTa** for 19 sensitive entity NER categories. |
| 6 | Three complementary categories are detected locally using **rules** (not NER BIO classes). |
| 7 | Exactly **22 pseudonym categories** are supported in V1. |
| 8 | Placeholders use the format **`[CATEGORY_INDEX]`** (e.g. `[GIVENNAME_1]`). |
| 9 | Counters are **independent for each category** and **reset for each document**. |
| 10 | The **same value** within the same category receives the **same placeholder** in a document. |
| 11 | All invoice financial amounts are **pseudonymized by default**. |
| 12 | Financial calculations requiring original values are performed **locally only**. |
| 13 | Dates, cities and detected addresses are **pseudonymized**. |
| 14 | **Privacy preview and user validation** are mandatory before cloud transmission. |
| 15 | Manual corrections update pseudonymized text, detected entities and local mapping consistently. |
| 16 | Original text, original values and the mapping table **never leave the local environment**. |

### 2.2 Hybrid Detection, Collision, Date & Reconstruction Decisions (Phase 3.3.1)

| # | Decision |
|---|---|
| 17 | **Recursive local reconstruction of JSON values only.** |
| 18 | **JSON keys and metadata must remain unchanged** during local reconstruction. |
| 19 | **Identical entity detections are merged locally.** |
| 20 | **Overlapping spans are resolved locally before pseudonymization.** *(Note: the exact NER vs. rule overlap priority policy is owned by Member 1 in `local-ai/` and is intentionally not prescribed here.)* |
| 21 | **Placeholder generation must avoid collisions** with existing source text (e.g., if `[DATE_1]` already appears literally in input text, generated indices must skip collisions). |
| 22 | **Graduation years and contextual chronological years** (e.g. degree graduation year on a CV) **may be masked as `DATE`** (e.g. `[DATE_1]`). Cloud AI supports either a numerical year, a `[DATE_N]` placeholder, or `null` for `graduation_year`. |
| 23 | **Arbitrary four-digit numbers must not automatically be classified as dates** (e.g. building numbers, reference codes, salaries, or IDs). |

---

## 3. Placeholder Convention

### 3.1 Format

```
[CATEGORY_INDEX]
```

- **Brackets** `[` and `]` are mandatory. A missing bracket is a validation error.
- **CATEGORY** is one of the 22 approved categories (all caps, no spaces).
- **INDEX** is a positive integer starting at **1**, independent per category, per document.
- Placeholder generation must avoid collisions with pre-existing literal tokens matching `[CATEGORY_INDEX]` in the source document.
- Composite names use multiple placeholders: `[GIVENNAME_1] [SURNAME_1]`

### 3.2 Approved Categories (22 total)

#### NER categories (detected by XLM-RoBERTa, 19 total)

| Category | Description |
|---|---|
| `AGE` | Age of a person |
| `BUILDINGNUM` | Building number |
| `CITY` | City name |
| `CREDITCARDNUMBER` | Credit card number |
| `DATE` | Date (or contextual chronological year, e.g. graduation year) that may identify a person |
| `DRIVERLICENSENUM` | Driver's licence number |
| `EMAIL` | Email address |
| `GENDER` | Gender |
| `GIVENNAME` | First name / given name |
| `IDCARDNUM` | National identity card number |
| `PASSPORTNUM` | Passport number |
| `SEX` | Biological sex |
| `SOCIALNUM` | Social security / social insurance number |
| `STREET` | Street name |
| `SURNAME` | Family name / surname |
| `TAXNUM` | Tax identification number |
| `TELEPHONENUM` | Telephone number |
| `TITLE` | Honorific / title (e.g. Dr., M., Mme) |
| `ZIPCODE` | Postal code |

#### Rule-based complementary categories (3 total — not NER BIO classes)

| Category | Description |
|---|---|
| `COMPANY` | Company, organisation or employer name |
| `SALARY` | Salary or compensation amount |
| `AMOUNT` | Other financial amounts (invoice items, totals, fees) |

### 3.3 Examples

```
[GIVENNAME_1] [SURNAME_1] travaille chez [COMPANY_1] depuis le [DATE_1].
Son salaire mensuel brut est de [SALARY_1] EUR.
Téléphone : [TELEPHONENUM_1] | Email : [EMAIL_1]
```

```
[GIVENNAME_1] [SURNAME_1] works at [COMPANY_1] as a Software Engineer.
MSc Computer Science — [DATE_1]
Phone: [TELEPHONENUM_1] | Email: [EMAIL_1]
```

---

## 4. Data Separation

### 4.1 Local-only data (never transmitted)

The following structure summarises data that must remain exclusively in the local environment.
It is defined here for documentation purposes only; Member 1 owns its exact implementation.

```json
{
  "original_text": "Full original document text — NEVER transmitted",
  "anonymized_text": "Pseudonymized text with [CATEGORY_INDEX] placeholders",
  "entities": [
    {
      "category": "GIVENNAME",
      "start": 0,
      "end": 7,
      "placeholder": "[GIVENNAME_1]"
    }
  ],
  "mapping": {
    "[GIVENNAME_1]": "original_value — NEVER transmitted",
    "[COMPANY_1]": "original_company — NEVER transmitted"
  },
  "status": "approved",
  "validated": true
}
```

> **Important:** `original_text`, `original_values`, and `mapping` must **never** appear
> in a cloud request. Schema validation at the cloud boundary rejects these fields, and
> HTTP 422 error responses must not echo back rejected input values.

### 4.2 Cloud-authorized data (transmitted only after user approval)

Only the following five fields may be sent to `POST /api/v1/extract`.

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_001",
  "document_type": "employment_contract",
  "language": "fr",
  "anonymized_text": "Validated pseudonymized content with [GIVENNAME_1] [SURNAME_1] placeholders"
}
```

**Field constraints:**

| Field | Type | Required | Constraint |
|---|---|---|---|
| `schema_version` | string | Yes | Must be exactly `"1.0"` |
| `document_id` | string | Yes | Non-empty (1–256 chars); must not contain original personal values |
| `document_type` | string | Yes | One of: `employment_contract`, `invoice`, `cv` |
| `language` | string | Yes | One of: `fr`, `en` (unsupported languages blocked locally before call) |
| `anonymized_text` | string | Yes | Non-empty (1–200,000 chars); content already validated locally |

**Unknown fields are rejected.** The cloud endpoint uses strict validation
(`extra = "forbid"`). Sending `original_text`, `source_text`, `original_values`,
`mapping`, `entities`, or `privacy_mask` results in HTTP 422 without echoing input values.

---

## 5. Cloud Request Examples

### 5.1 French employment contract

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_2026_001",
  "document_type": "employment_contract",
  "language": "fr",
  "anonymized_text": "[GIVENNAME_1] [SURNAME_1] est engagé(e) par [COMPANY_1] en qualité de Développeur Backend à compter du [DATE_1] pour une durée indéterminée. Le salaire mensuel brut est de [SALARY_1] EUR."
}
```

### 5.2 English CV (with masked graduation year)

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_2026_042",
  "document_type": "cv",
  "language": "en",
  "anonymized_text": "Name: [GIVENNAME_1] [SURNAME_1]\nEmail: [EMAIL_1]\nPhone: [TELEPHONENUM_1]\nLocation: [CITY_1]\n\nCurrent role: Software Engineer\nEducation: MSc Computer Science — [DATE_1]"
}
```

### 5.3 English invoice

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_2026_078",
  "document_type": "invoice",
  "language": "en",
  "anonymized_text": "Invoice #INV-2026-078\nIssuer: [COMPANY_1]\nRecipient: [COMPANY_2]\nDate: [DATE_1] | Due: [DATE_2]\nService: Cloud infrastructure consulting\nAmount excl. tax: [AMOUNT_1]\nVAT (20%): [AMOUNT_2]\nTotal: [AMOUNT_3]"
}
```

### 5.4 French invoice

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_2026_055",
  "document_type": "invoice",
  "language": "fr",
  "anonymized_text": "Facture N° FAC-2026-055\nÉmetteur : [COMPANY_1]\nDestinataire : [COMPANY_2]\nDate : [DATE_1] | Échéance : [DATE_2]\nPrestation : Conseil en transformation numérique\nMontant HT : [AMOUNT_1]\nTVA (20%) : [AMOUNT_2]\nTotal TTC : [AMOUNT_3]"
}
```

---

## 6. Cloud Response Contract (Current `ExtractionResponse`)

> **Note:** The cloud response envelope is defined by `cloud-ai/app/schemas/response.py`
> (`ExtractionResponse`) and `shared/schemas/extraction_result.schema.json`.
> Fields must **not** be renamed or modified without joint Member 1 and Member 2 approval.

### 6.1 Exact Response Envelope Schema

| Field | Type | Required | Description |
|---|---|---|---|
| `document_id` | `string` | Yes | Echoed opaque document identifier (metadata — do NOT reconstruct) |
| `status` | `Literal["success", "partial", "error"]` | Yes | `"success"` if valid, `"partial"` if pseudonym integrity warnings/violations occurred |
| `document_type` | `string` | Yes | Document type (`employment_contract`, `invoice`, `cv`) (metadata) |
| `extracted_fields` | `dict[str, str \| int \| float \| bool \| None]` *(see Q1/Q6 below)* | Yes | **Target object for recursive local reconstruction of JSON values only.** Keys remain unchanged. |
| `warnings` | `list[string]` | Yes (default `[]`) | Diagnostic/pseudonym warnings (metadata — do NOT reconstruct) |
| `inference_source` | `Literal["academic_gemini_api", "firebase_ai_on_device", "firebase_ai_in_cloud", "unavailable"] \| None` | No (default `None`) | Inference backend identifier (metadata) |

- **Field containing extracted document values:** `extracted_fields`.
- **Local reconstruction rule:** Member 1 performs **recursive reconstruction on JSON values inside `extracted_fields` only**, leaving all JSON keys (`employee`, `employer`, `graduation_year`, etc.) and envelope metadata (`document_id`, `status`, `document_type`, `warnings`, `inference_source`) unchanged.

### 6.2 Complete Synthetic Response Example (for Member 1)

```json
{
  "document_id": "DOC_2026_001",
  "status": "success",
  "document_type": "employment_contract",
  "extracted_fields": {
    "document_type": "employment_contract",
    "employee": "[GIVENNAME_1] [SURNAME_1]",
    "employer": "[COMPANY_1]",
    "position": "Développeur Backend",
    "department": "Ingénierie Cloud",
    "start_date": "[DATE_1]",
    "end_date": null,
    "duration_months": null,
    "contract_type": "CDI",
    "gross_monthly_salary": "[SALARY_1]",
    "currency": "EUR",
    "work_location": "[CITY_1]",
    "remote_work": true,
    "trial_period_weeks": 12,
    "weekly_hours": 35.0,
    "governing_law": "France"
  },
  "warnings": [],
  "inference_source": "academic_gemini_api"
}
```

> **Known CV Schema Alignment Item (Requires Member 1 Confirmation — Q6):**  
> `CVExtraction` produces `skills: list[str]` and `languages: list[str]` inside `extracted_fields`,
> whereas the current `ExtractionResponse` (`cloud-ai/app/schemas/response.py`) and
> `shared/schemas/extraction_result.schema.json` declare `extracted_fields` values as
> `str | int | float | bool | None` only (without `list[str]`). Widening `extracted_fields`
> to support `list[str]` (consistent with recursive JSON value reconstruction) requires joint approval.

---

## 7. Privacy Guarantees and Limitations

- Schema validation at the cloud boundary prevents accidental transmission of known forbidden fields (`extra = "forbid"`).
- HTTP 422 validation error responses strip raw `input` values and do not log payload values.
- Schema validation **does not prove** the absence of all sensitive data within `anonymized_text`. NER systems and manual review can miss entities.
- Document identifiers (`document_id`) must not contain original personal values.
- The cloud service never logs the full document text or API keys. Only document type, ID, and operational metadata are logged.
- The local mapping table is never serialized or transmitted.
- The legacy Phase-2 endpoint (`POST /api/v1/extract/legacy`) is gated to non-production environments only.

---

## 8. Decisions Requiring Member 1 Confirmation

| # | Question | Status / Notes |
|---|---|---|
| Q1 | Should `ExtractionResponse.extracted_fields` (and `shared/schemas/extraction_result.schema.json`) be widened to accept `list[str]` (or recursive JSON values) so `CVExtraction` (`skills`, `languages`) can pass HTTP response validation without a Pydantic error? | **Open — blocking full HTTP CV response serialization** |
| Q2 | Exact NER vs. rule overlap resolution priority order inside `local-ai/` (approved to be resolved locally before pseudonymization, priority owned by Member 1). | Local-only (info only) |
| Q3 | Exact collision-avoidance counter strategy when `[CATEGORY_N]` already exists literally in source text. | Local-only (info only) |
| Q4 | Expected cloud behavior if a request claims `language="fr"` or `"en"` after local language check, e.g., bilingual/mixed snippets inside a document. | Open |
| Q5 | Are any additional sensitive entity categories planned beyond the approved 22 for the 60-document benchmark? | Confirmed 22 for V1 |

---

## 9. Versioning

| Version | Date | Notes |
|---|---|---|
| 0.1 | Pre-Phase-2 | Informal, no shared document |
| 0.9 | Phase 2 completion | Old `PERSON_001` format, `privacy_review` field |
| 1.0 | 2026-11-25 | V1 bracket format `[CATEGORY_INDEX]`, 22 categories, strict 5-field request |
| **1.0.1** | **2026-11-25** | **Added Phase 3.3.1 hybrid decisions (recursive value-only reconstruction, span merging, collision avoidance, masked graduation_year, 4-digit rule, local language block) and exact response contract** |
