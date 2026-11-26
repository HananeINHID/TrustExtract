# TrustExtract — Hybrid Integration Guide (Local AI ↔ Cloud AI V1)

**Target Audience:** Member 1 (Local AI / Reconstruction) & Member 2 (Cloud AI)  
**Contract Reference:** `shared/interface_contract_v1.md`  
**Schema Reference:** `shared/schemas/extraction_result.schema.json`

---

## 1. Starting the Cloud AI Backend

From `cloud-ai/`:

```powershell
# Activate the existing virtual environment
.\.venv\Scripts\Activate.ps1

# Start FastAPI on the configured host and port (Settings defaults: 127.0.0.1:8000)
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Configuration defaults (`app/config.py`):
- `api_host`: `127.0.0.1`
- `api_port`: `8000`
- `cors_origins`: `http://127.0.0.1:5173,http://localhost:5173`
- `app_env`: `development` (note: legacy `/api/v1/extract/legacy` is disabled automatically when `app_env=production`)
- Required environment variables in `cloud-ai/.env`: `GEMINI_API_KEY`, `GEMINI_MODEL`

Health check (works without Gemini key):
```text
GET http://127.0.0.1:8000/health
```

---

## 2. V1 Cloud Extraction Endpoint

### Endpoint
```text
POST http://127.0.0.1:8000/api/v1/extract
Content-Type: application/json
```

### Supported Languages & Document Types
- **Languages (`language`):** `"fr"` or `"en"` exclusively. Mixed French/English documents are accepted under the primary language (`"fr"` or `"en"`). Any other language must be blocked or reviewed locally before calling the Cloud API.
- **Document Types (`document_type`):** `"employment_contract"`, `"invoice"`, `"cv"` (user-selected).

### Exact V1 Request Contract (5 Fields Only, `extra = "forbid"`)

```json
{
  "schema_version": "1.0",
  "document_id": "HYBRID_DEV_EN_CV_001",
  "document_type": "cv",
  "language": "en",
  "anonymized_text": "Name: [GIVENNAME_1] [SURNAME_1]\nEmail: [EMAIL_1]\nPhone: [TELEPHONENUM_1]\nCity: [CITY_1]\n\nCurrent Title: Cloud Data Engineer\nExperience: 4 years\n\nSkills: Python, FastAPI, PostgreSQL\nLanguages: English (native), French (B1)\n\nEducation\nMSc in Software Engineering — [DATE_1]"
}
```

### Exact V1 Response Contract (`ExtractionResponse`)

```json
{
  "document_id": "HYBRID_DEV_EN_CV_001",
  "status": "success",
  "document_type": "cv",
  "extracted_fields": {
    "document_type": "cv",
    "candidate": "[GIVENNAME_1] [SURNAME_1]",
    "email": "[EMAIL_1]",
    "phone": "[TELEPHONENUM_1]",
    "location": "[CITY_1]",
    "current_title": "Cloud Data Engineer",
    "total_experience_years": 4.0,
    "skills": ["Python", "FastAPI", "PostgreSQL"],
    "languages": ["English (native)", "French (B1)"],
    "highest_degree": "MSc",
    "field_of_study": "Software Engineering",
    "graduation_year": "[DATE_1]"
  },
  "warnings": [],
  "inference_source": "academic_gemini_api"
}
```

### How Member 1 Should Consume `extracted_fields`
- Only read and recursively reconstruct **JSON values** inside `response["extracted_fields"]` (strings, numbers, booleans, `null`, lists, nested objects).
- **Do not** alter JSON keys (`"candidate"`, `"skills"`, `"graduation_year"`, etc.).
- **Do not** reconstruct envelope metadata (`document_id`, `status`, `document_type`, `warnings`, `inference_source`).
- `graduation_year` on CVs may be an integer (`2021`), a masked `[DATE_N]` string (`"[DATE_1]"`), or `null`.

---

## 3. Error Response Behavior

| HTTP Status | Condition | Security Behavior |
|---|---|---|
| `422` | Forbidden extra field (`original_text`, `mapping`, `entities`, `source_text`, `original_values`, `privacy_mask`), invalid `schema_version`, unsupported language/type, or PII-like `document_id` | Custom `RequestValidationError` handler strips raw `"input"` values and never logs request payloads |
| `429` | Gemini quota / rate limit exceeded | Safe domain error; API key never exposed |
| `502` | Empty response, invalid JSON, or Gemini output failing Pydantic schema | Safe domain error; document values stripped (`include_input=False`) |
| `503` | Gemini unconfigured, authentication failure (`401`/`403`), or transient `503 UNAVAILABLE` after bounded retries | Safe domain error (`from None` chain); API key never logged |
| `504` | Gemini request timeout | Safe domain error |

---

## 4. Synthetic Hybrid Integration Fixtures

Location: `cloud-ai/datasets/synthetic/hybrid_integration_fixtures.json`

Two synthetic fixtures are provided strictly for development and integration testing (not the held-out benchmark):
1. `fr_employment_contract_v1` — French CDI contract (`HYBRID_DEV_FR_CONTRACT_001`)
2. `en_cv_masked_graduation_year_v1` — English CV with masked graduation year `[DATE_1]` (`HYBRID_DEV_EN_CV_001`)

Each fixture separates three sections:
- `local_only`: `original_document`, `expected_pseudonymized_text`, `local_mapping` (**stays strictly local**)
- `cloud_boundary`: `v1_request` (5 authorized fields only) and `expected_cloud_extraction`
- `local_reconstruction`: `expected_reconstructed_values`

**How to verify outgoing requests never leak local data:**
1. Construct the HTTP body exclusively from `fixture["cloud_boundary"]["v1_request"]`.
2. Assert `set(payload.keys()) == {"schema_version", "document_id", "document_type", "language", "anonymized_text"}`.
3. Assert no value from `fixture["local_only"]["local_mapping"]` appears anywhere in the serialized HTTP request.
4. Send an intentionally invalid payload containing `"original_text"` or `"mapping"` to `POST /api/v1/extract` and confirm HTTP `422` without echoing `"input"`.

---

## 5. Distinguishing Test Levels (Important)

| Test Category | What It Uses | Current Status |
|---|---|---|
| **Mocked Unit & Compatibility Tests** | FastAPI `TestClient` + mocked `GeminiService` (`tests/test_phase3_3_1_compatibility.py`, `tests/test_phase3_2_security.py`, `tests/test_phase3_2_smoke.py`) | Executed & verified offline (`pytest tests/`) |
| **Live Gemini Integration Tests** | Real Gemini API via `RUN_GEMINI_INTEGRATION=1` (opt-in only) | Available offline; requires manual opt-in and API key |
| **End-to-End Local AI + Cloud AI Hybrid Tests** | Real `local-ai/` XLM-RoBERTa NER + rule pseudonymizer → Cloud AI `/api/v1/extract` → Local reconstruction | **Pending execution** once Member 1 local pipeline integration is ready |

> Full end-to-end hybrid integration with Member 1's real local inference/pseudonymization pipeline must not be reported as passing until executed against the live local pipeline.
