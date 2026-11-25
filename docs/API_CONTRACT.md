# API contract

Academic service: TrustExtract Cloud AI API v0.1.0

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/` | none | Service name |
| GET | `/health` | none | Works without Gemini |
| GET | `/api/v1/models` | none in init | 503 if Gemini is not configured |
| POST | `/api/v1/extract` | none in init | Requires `privacy_review.status=approved`; 503 without Gemini; 501 until the pipeline exists |

Request and response examples live in `shared/examples/`.

Mandatory rules:

- Never send the correspondence table.
- Never guess original values.
- Preserve placeholders such as `PERSON_001`.
- Return `null` for missing fields.
- Do not invent information.
- User approval is not a cryptographic proof of zero residual PII.
