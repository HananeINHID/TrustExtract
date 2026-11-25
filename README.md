# TrustExtract

**Protect locally. Extract intelligently.**

TrustExtract is a hybrid AI system for privacy-preserving document processing and intelligent information extraction.

## Problem

Confidential documents cannot be sent whole to a cloud LLM. Sensitive values must stay on the user device, while still allowing structured extraction of the information the user chooses to share.

## Value

- Local extraction of PDF, TXT, and images
- Local detection of sensitive entities and consistent pseudonymization
- Human review before any network call
- Remote Gemini extraction on approved text only
- Firebase persistence of pseudonymized artifacts and results, never of original files or correspondence tables

## Architecture

Two paths share `shared/schemas/`:

1. **Academic path** — Member 1 NER in `local-ai/` and Member 2 FastAPI + Gemini API in `cloud-ai/`
2. **Hackathon web path** — Firebase AI Logic with Gemini Nano on-device and Gemini Cloud, plus App Check

See `docs/ARCHITECTURE.md`.

## Technologies

Python, PyTorch, Hugging Face, PyMuPDF, FastAPI, google-genai, React, TypeScript, Vite, Tailwind CSS, Firebase (Auth, Firestore, Storage, AI Logic, App Check, Hosting), Docker, GitHub Actions.

## Layout

- `local-ai/` — Member 1
- `cloud-ai/` — Member 2
- `frontend/` — shared application
- `firebase/` — rules and emulator config
- `shared/` — JSON contracts
- `docs/` — architecture and setup

## Responsibilities

See `docs/TASK_DISTRIBUTION.md`. Member 2 does not train or host an open-source LLM.

## Prerequisites

- Python 3.11+ (`py -3` on Windows)
- Node.js 22+
- Git
- Docker (optional, for the academic API image)
- Firebase CLI (optional until the shared project exists)
- Tesseract OCR (Member 1, later)

## Install

Windows:

```powershell
.\scripts\setup.ps1
```

Linux / macOS:

```bash
chmod +x scripts/setup.sh
./scripts/setup.sh
```

## Environment variables

Copy examples; never commit real secrets:

- `local-ai/.env.example`
- `cloud-ai/.env.example` (`GEMINI_API_KEY`, leave `GEMINI_MODEL` empty until the probe lists models)
- `frontend/.env.example` (Firebase web config only — no Gemini key)

## Start

Local module:

```powershell
cd local-ai
.\.venv\Scripts\Activate.ps1
python -m trustextract_local.main
```

Cloud API:

```powershell
cd cloud-ai
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm run dev
```

## Firebase AI Logic

Adapters live in `frontend/src/ai/`. They use `getGenerativeModel` with `InferenceMode.ONLY_ON_DEVICE` for confidential text and `ONLY_IN_CLOUD` after the egress guard. They throw until Firebase env vars exist. `inferenceSource` is logged after execution and is not a leak-prevention control.

## Privacy policy (product)

Original documents and correspondence tables remain on the user machine. Cloud services receive only user-approved pseudonymized text. Firestore and Storage reject original PII by rule design.

## License

Apache License 2.0. See `LICENSE`.
