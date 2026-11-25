# TrustExtract — V1 Integration Contract

**Version:** 1.0  
**Status:** Approved  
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
- The exact format of the cloud request.
- The placeholder convention shared by both modules.
- Decisions that are approved, and decisions that still require Member 1 confirmation.

---

## 2. Approved V1 Decisions

The following decisions were jointly approved and must not be revisited independently.

| # | Decision |
|---|---|
| 1 | Supported languages: **fr** (French) and **en** (English) exclusively. |
| 2 | Supported document types: **employment_contract**, **invoice**, **cv**. |
| 3 | The user selects the document type before processing. |
| 4 | Local AI uses **XLM-RoBERTa** for 19 sensitive entity NER categories. |
| 5 | Three complementary categories are detected locally using **rules** (not NER BIO classes). |
| 6 | Placeholders use the format **`[CATEGORY_INDEX]`** (e.g. `[GIVENNAME_1]`). |
| 7 | Counters are **independent for each category** and **reset for each document**. |
| 8 | The **same value** within the same category receives the **same placeholder** in a document. |
| 9 | All invoice financial amounts are **pseudonymized by default**. |
| 10 | Financial calculations requiring original values are performed **locally only**. |
| 11 | Dates, cities and detected addresses are **pseudonymized**. |
| 12 | **Privacy preview and user validation** are mandatory before cloud transmission. |
| 13 | Manual corrections update pseudonymized text, detected entities and local mapping consistently. |
| 14 | Original text, original values and the mapping table **never leave the local environment**. |

---

## 3. Placeholder Convention

### 3.1 Format

```
[CATEGORY_INDEX]
```

- **Brackets** `[` and `]` are mandatory. A missing bracket is a validation error.
- **CATEGORY** is one of the 22 approved categories (all caps, no spaces).
- **INDEX** is a positive integer starting at **1**, independent per category, per document.
- Composite names use multiple placeholders: `[GIVENNAME_1] [SURNAME_1]`

### 3.2 Approved Categories (22 total)

#### NER categories (detected by XLM-RoBERTa, 19 total)

| Category | Description |
|---|---|
| `AGE` | Age of a person |
| `BUILDINGNUM` | Building number |
| `CITY` | City name |
| `CREDITCARDNUMBER` | Credit card number |
| `DATE` | Date that may identify a person |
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
> in a cloud request. Schema validation at the cloud boundary rejects these fields.

### 4.2 Cloud-authorized data (transmitted only after user approval)

Only the following five fields may be sent to the cloud extraction service.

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
| `document_id` | string | Yes | Non-empty; must not contain original personal values |
| `document_type` | string | Yes | One of: `employment_contract`, `invoice`, `cv` |
| `language` | string | Yes | One of: `fr`, `en` |
| `anonymized_text` | string | Yes | Non-empty; content already validated locally |

**Unknown fields are rejected.** The cloud endpoint uses strict validation
(`extra = "forbid"`). Sending `original_text`, `source_text`, `original_values`,
`mapping`, `entities`, or `privacy_mask` will result in HTTP 422.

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

### 5.2 English CV

```json
{
  "schema_version": "1.0",
  "document_id": "DOC_2026_042",
  "document_type": "cv",
  "language": "en",
  "anonymized_text": "Name: [GIVENNAME_1] [SURNAME_1]\nEmail: [EMAIL_1]\nPhone: [TELEPHONENUM_1]\nLocation: [CITY_1]\n\nSummary: Experienced software engineer with 5 years in cloud infrastructure."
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

## 6. Cloud Response

> **Note:** The cloud response envelope format is defined by Member 2 (`cloud-ai/`).
> The following is the current implementation. Changes that affect the local
> reconstruction logic require Member 1 confirmation before deployment.

```json
{
  "document_id": "DOC_2026_001",
  "status": "success",
  "document_type": "employment_contract",
  "extracted_fields": {
    "employee": "[GIVENNAME_1] [SURNAME_1]",
    "employer": "[COMPANY_1]",
    "position": "Développeur Backend",
    "start_date": "[DATE_1]",
    "gross_monthly_salary": "[SALARY_1]",
    "currency": "EUR",
    "contract_type": "CDI"
  },
  "warnings": [],
  "inference_source": "academic_gemini_api"
}
```

---

## 7. Privacy Guarantees and Limitations

- Schema validation at the cloud boundary prevents accidental transmission of known forbidden fields.
- Schema validation **does not prove** the absence of all sensitive data within `anonymized_text`. NER systems and manual review can miss entities.
- Document identifiers (`document_id`) must not contain original personal values.
- The cloud service never logs the full document text. Only type, ID, and size are logged.
- The local mapping table is never serialized or transmitted.

---

## 8. Decisions Requiring Member 1 Confirmation

The following questions require Member 1 input before implementation. Cloud AI continues
with independent tasks in the meantime.

| # | Question |
|---|---|
| Q1 | What fields does the local reconstruction logic read from the cloud response `extracted_fields`? This determines whether renaming response fields is breaking. |
| Q2 | How are overlapping entity spans resolved (e.g. `[GIVENNAME_1] [SURNAME_1]` vs. a single `[PERSON_1]` token from an older format)? |
| Q3 | What is the collision handling strategy when two different original values map to the same category and index across documents? |
| Q4 | How should the cloud service respond when `language` is `fr` but the document appears to be in another language? |
| Q5 | Are there additional sensitive entity categories planned beyond the current 22 for the final benchmark? |

---

## 9. Versioning

| Version | Date | Notes |
|---|---|---|
| 0.1 | Pre-Phase-2 | Informal, no shared document |
| 0.9 | Phase 2 completion | Old `PERSON_001` format, `privacy_review` field |
| **1.0** | **2026-11-25** | **V1 bracket format `[CATEGORY_INDEX]`, 22 categories, strict 5-field request** |
