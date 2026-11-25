# Architecture & System Design

**TrustExtract — Protect locally. Extract intelligently.**

TrustExtract is a hybrid AI system designed to resolve the fundamental conflict between **data privacy** and **cloud LLM information extraction**.

---

## 1. End-to-End System Flow

```mermaid
flowchart TD
  user([User / Client]) -->|1. Uploads PDF/TXT/Image| app[TrustExtract Web App]
  
  subgraph LocalBoundary ["Local Device Security Perimeter (Member 1 / Local Vault)"]
    app -->|2. Extract text locally| localExtract[Local Extraction / OCR]
    localExtract -->|3. Raw text| localModel[Local NER / Gemini Nano]
    localModel -->|4. Detect PII| pseudo[Pseudonymization Engine]
    pseudo -->|Store mappings| vault[(Local Secure Vault\nIndexedDB / Local Storage)]
    pseudo -->|5. Present sanitized text| review{User Privacy Review}
  end

  review -->|Rejected / Nano Missing| failClosed[Fail-Closed: Process Aborted\nNo Network Egress]
  
  review -->|6. User Explicit Approval| egressGuard[Egress Boundary Guard]
  
  subgraph CloudBoundary ["Remote Cloud Perimeter (Member 2 / Google Cloud & Firebase)"]
    egressGuard -->|Track A: Academic Path| fastapi[FastAPI Cloud AI Service\nuvicorn 8000]
    egressGuard -->|Track B: Hackathon Web Path| firebaseAI[Firebase AI Logic\nin-cloud mode]
    
    fastapi -->|google-genai SDK| geminiApi[Gemini API\n2.5 / 1.5 Flash]
    firebaseAI -->|App Check Attestation| geminiCloud[Gemini Cloud Inference]
    
    geminiApi -->|7. Structured JSON| jsonResponse[Validated JSON Output]
    geminiCloud -->|Structured Output| jsonResponse
    
    jsonResponse -->|8. Store non-sensitive results| firestore[(Cloud Firestore\n& Firebase Storage)]
  end

  firestore -->|9. Sync results| app
  vault -.->|10. Local Re-identification| app
  app -->|Display with original context| user

  classDef localZone fill:#14B8A6,stroke:#0F172A,stroke-width:2px,color:#fff;
  classDef cloudZone fill:#2563EB,stroke:#0F172A,stroke-width:2px,color:#fff;
  classDef dangerZone fill:#EF4444,stroke:#7F1D1D,stroke-width:2px,color:#fff;
  class vault,localModel,pseudo localZone;
  class geminiApi,geminiCloud,firestore,fastapi cloudZone;
  class failClosed dangerZone;
```

---

## 2. The 10-Step Operational Lifecycle

1. **Document Import**: The user loads a confidential document (PDF, TXT, or scan) in the local frontend application.
2. **Local Text Extraction**: Text is extracted in the local environment using PyMuPDF / Tesseract (or browser-based canvas/pdf parser).
3. **Sensitive Entity Detection**: A local AI model (CamemBERT / XLM-RoBERTa fine-tuned for NER or Chrome on-device Gemini Nano) identifies personal identifiable information (PII) such as names, organizations, IBANs, dates, and emails.
4. **Consistent Pseudonymization**: PII instances are replaced with deterministic placeholder tokens (`PERSON_001`, `COMPANY_001`, `DATE_001`). The correspondence table mapping placeholders to true values is written **only** to the user's local vault.
5. **Human-in-the-Loop Validation**: The user visually reviews the pseudonymized text, entity counts, and proposed requested fields.
6. **Egress Guard Verification**: The sanitized payload is checked against strict security constraints (approval status must be `"approved"`, no original PII allowed).
7. **Remote AI Extraction**: The approved pseudonymized text is processed by Gemini (via FastAPI academic backend or Firebase AI Logic) with zero-shot/few-shot prompts to extract key-value entities.
8. **Structured JSON Validation**: The remote service validates that extracted fields preserve all pseudonym tokens and returns a schema-conformant JSON object.
9. **Secure Storage**: Pseudonymized documents and extraction results are saved to Cloud Firestore and Firebase Storage using restrictive security rules.
10. **Local Reconstruction & Inspection**: The user consults the final results in the application. Placeholders may be safely resolved locally against the user's on-device vault without ever exposing raw private data to external servers.

---

## 3. Dual-Track Architecture

To fulfill both **academic research requirements** and **Google #BuildHybridAI 2026 Hackathon standards**, TrustExtract implements two interchangeable paths sharing unified data contracts (`shared/schemas/`):

### Track A: Academic Research Pipeline
- **Local AI (`local-ai/`)**: Python environment with PyTorch, Hugging Face Transformers (CamemBERT / XLM-RoBERTa), PyMuPDF, Scikit-learn, and token classification metrics (Precision, Recall, F1).
- **Remote AI (`cloud-ai/`)**: FastAPI service running Uvicorn, consuming the Google Gen AI SDK (`google-genai`), Pydantic validation models, and Docker containerization.

### Track B: Hackathon Web Pipeline
- **On-Device AI**: Firebase AI Logic configured with `InferenceMode.ONLY_ON_DEVICE` leveraging Gemini Nano inside Google Chrome (Prompt API / Multimodal Input).
- **Cloud AI**: Firebase AI Logic configured with `InferenceMode.ONLY_IN_CLOUD` backed by Gemini Cloud.
- **Security & Integrity**: Firebase App Check protecting AI Logic endpoints against abuse; explicit `inferenceSource` audit logging in the client UI.

---

## 4. Privacy Boundary & Egress Guard Rules

- **Fail-Closed Principle**: If Gemini Nano or the local NER model is unavailable, raw confidential text **must never** automatically fall back to cloud inference. In Firebase AI Logic, `InferenceMode.PREFER_ON_DEVICE` is strictly avoided for confidential content to prevent silent cloud failovers.
- **Unidirectional Egress**: Only user-approved payloads conforming to `shared/schemas/pseudonymized_document.schema.json` are permitted through the egress gate.
- **Local Vault Isolation**: Correspondence tables are saved in local storage / IndexedDB and are never transmitted over HTTP or stored in Cloud Firestore.
- **Post-Execution Observability**: In the frontend, `result.response.inferenceSource` is recorded for audit transparency, but the application treats this strictly as telemetry, not as an egress prevention control. Preventive enforcement occurs upstream at the `egressGuard`.
