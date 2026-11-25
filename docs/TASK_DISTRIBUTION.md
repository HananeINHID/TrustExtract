# Task distribution

Do not swap these folders or responsibilities.

## Member 1 — Local AI & Privacy

Primary workspace: `local-ai/`

Also owns the local privacy adapters used by the web app:

- `frontend/src/privacy/`
- local inference adapter `frontend/src/ai/localInference.ts` (shared integration, Member 1 implements the academic NER side)

Responsibilities:

- NER study, dataset preparation, annotation
- Fine-tuning CamemBERT or XLM-RoBERTa
- Local OCR and text extraction
- Sensitive-entity detection and pseudonymization
- Precision / Recall / F1 evaluation
- Optional quantization and local deployment
- Local module UI pieces (`AnonymizationPage`, upload handling)

## Member 2 — Cloud AI & Information Extraction

Primary workspace: `cloud-ai/`

Also owns:

- `frontend/src/ai/cloudInference.ts`
- FastAPI extraction contract consumption in `frontend/src/services/api.ts`

Responsibilities:

- Gemini model comparison using the live model list (do not guess IDs)
- Gemini API via `google-genai`
- Extraction pipeline, prompt engineering, classification
- Structured JSON validation
- Extraction quality evaluation
- FastAPI REST API and Docker deployment of the academic service

Member 2 must not train or host an open-source LLM.

## Common work

- `frontend/` application shell, routing, design system
- `firebase/` Authentication, Firestore, Storage, AI Logic, App Check, Hosting
- `shared/` contracts
- `docs/`, `benchmarks/`, GitHub Actions, end-to-end tests, final deployment
