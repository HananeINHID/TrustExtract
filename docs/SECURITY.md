# Security & Privacy Policy

TrustExtract is designed around the principles of **Data Minimization**, **Zero-Knowledge Cloud Processing**, and **Fail-Closed Privacy Guarantees**.

---

## 1. Threat Model & Security Perimeter

The system differentiates between two trust perimeters:

1. **Local Security Perimeter (Trusted)**:
   - User device / workstation.
   - Houses original PDF, TXT, and image documents.
   - Houses local correspondence tables and mapping registries (in local vault).
   - Houses local OCR engines and local NER / on-device models.

2. **Cloud Security Perimeter (Semi-Trusted / Untrusted for Raw PII)**:
   - External Gemini API via FastAPI or Firebase AI Logic.
   - Cloud Firestore and Firebase Storage.
   - Must receive **only** pseudonymized, approved text and non-sensitive structured metadata.

---

## 2. Mandatory Security Rules

### Secret Management
- **No Gemini API keys in the frontend**: The Gemini API key is strictly maintained on the backend in `cloud-ai/.env`. The frontend must never consume or expose Google Gen AI keys.
- **Git Exclusion**: `.env`, `.env.*`, `serviceAccount*.json`, `*-firebase-adminsdk-*.json`, `*.pem`, `*.key`, and App Check debug tokens are strictly excluded in `.gitignore`.
- Only sanitized `.env.example` templates may be committed.

### Local Vault & Mapping Isolation
- Mapping tables (e.g. `{"PERSON_001": "Ada Lovelace"}`) must never be transmitted over the network or saved in remote databases.
- Vault files are stored locally in IndexedDB / on-disk vault directories (`local-ai/privacy/local_vault.py`).

### Egress Guard & Cloud Fallback Prohibition
- In `frontend/src/privacy/egressGuard.ts` and `frontend/src/ai/hybridRouter.ts`, any request containing raw confidential content is blocked from cloud execution.
- If on-device inference (Gemini Nano) is unavailable, the application **fails closed**. Silent fallback via `InferenceMode.PREFER_ON_DEVICE` is strictly forbidden for confidential inputs.

### Firestore Security Enforcement
- `contains_original_pii` must be explicitly set to `false`.
- `privacy_review_status` must be `"approved"`.
- Audit logs in `audit_events` strictly forbid sensitive keys (`original_text`, `correspondence_table`, `pii_values`) and disallow modifications (`allow update, delete: if false`).

### App Check Enforcement
- All Firebase AI Logic and Firestore requests in production require Firebase App Check attestation (reCAPTCHA Enterprise or Play Integrity).
- Debug tokens are restricted to local developer machines and must never be committed.

---

## 3. Incident Response & Vulnerability Reporting

If sensitive data or unintended egress is detected:
1. Revoke exposed API keys immediately in Google Cloud Console.
2. Invalidate leaked tokens in Firebase Console.
3. Purge unauthorized Firestore documents and Storage objects.
4. Report findings to the team security lead.
