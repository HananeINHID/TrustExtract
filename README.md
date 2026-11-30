# TrustExtract

**Protect locally. Extract intelligently.**

TrustExtract is a privacy-first hybrid AI application for extracting structured information from sensitive PDFs. It detects and pseudonymizes sensitive text on your computer, lets you inspect and correct the exact extraction request, and sends the approved text to Gemini for document-specific extraction.

[![React](https://img.shields.io/badge/frontend-React%20%2B%20TypeScript-149ECA)](frontend/README.md)
[![Local AI](https://img.shields.io/badge/local%20AI-XLM--RoBERTa-425C43)](local-ai/README.md)
[![Cloud AI](https://img.shields.io/badge/cloud-Firebase%20AI%20Logic-DD7327)](docs/FIREBASE_SETUP.md)
[![License](https://img.shields.io/badge/license-Apache%202.0-555555)](LICENSE)

[Open TrustExtract](https://trustextract.web.app) · [Source repository](https://github.com/HananeINHID/TrustExtract) · [Companion setup](local-ai/README.md) · [Security](docs/SECURITY.md) · [Evaluation](#scientific-evaluation)

## Overview

Contracts, invoices, and CVs can contain names, contact details, and other private information. Sending an original document to a remote model gives the service access to its contents. Running all extraction locally can also be constrained by hardware and model capabilities. TrustExtract uses an on-device model for sensitive-entity detection and a cloud model for structured extraction after human review.

## Key features

- **Local document processing.** The paired Local AI Companion extracts selectable PDF text and combines fine-tuned XLM-RoBERTa named-entity recognition with rules and contextual detection. It generates pseudonymized text and a locally redacted PDF.
- **Privacy Lens.** Review highlighted entities, adjust redactions, and inspect the exact V1 payload before approval. Edits invalidate approval for the previous revision.
- **Structured extraction.** Firebase AI Logic calls Gemini using a document-specific JSON schema. The browser validates and displays the response.
- **Local reconstruction and exports.** Download the anonymized PDF, export pseudonymized JSON, or explicitly export reconstructed JSON containing restored values. The PDF reflects the companion’s initial redactions. Privacy Lens edits affect the extraction request and reconstruction.
- **Privacy Receipt.** The printable receipt summarizes the case, approval, and reported inference source. It does not measure residual sensitive information.
- **Two modes.** Mock Mode uses bundled synthetic examples and simulated results. Real Mode uses the paired companion and Firebase AI Logic.

## Hybrid architecture

```mermaid
flowchart LR
  subgraph Device["User device · local trust boundary"]
    direction TB
    subgraph Browser["Browser application"]
      PDF["Original PDF"]
      Lens["Privacy Lens and explicit approval"]
      Download["Anonymized PDF download"]
      Map["In-memory reconstruction mapping"]
      Export["Local reconstruction, JSON exports and receipt"]
    end
    subgraph Companion["Local AI Companion · loopback"]
      Parse["PDF parsing and text extraction"]
      NER["XLM-RoBERTa and detection rules"]
      Redact["Local pseudonymization and PDF redaction"]
    end
    PDF -->|Paired upload| Parse
    Parse --> NER --> Redact
    Redact -->|Text and detected spans| Lens
    Redact -->|One-time capability| Download
    Lens --> Map --> Export
  end
  subgraph Remote["Remote services"]
    Hosting["Firebase Hosting"]
    Attest["App Check · reCAPTCHA Enterprise"]
    Logic["Firebase AI Logic"]
    Gemini["Gemini Developer API · cloud inference"]
    Attest -->|App attestation| Logic
    Logic --> Gemini
  end
  Hosting -->|Static web assets| Browser
  Lens -->|Approved pseudonymized V1 payload| Logic
  Logic -->|Structured JSON response| Export
```

The original PDF, original text, pairing token, private download link, and reconstruction mapping stay on the user’s device. The cloud extraction request carries the approved five-field document payload. Firebase exchanges separate app-attestation and service metadata. The companion runs locally so detection and PDF redaction can use the original document on the user’s computer. [Architecture details](docs/ARCHITECTURE.md) · [V1 contract](shared/interface_contract_v1.md)

## Technology stack

| Component | Technologies |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Local AI | Python, FastAPI, Uvicorn, PyMuPDF, PyTorch CPU, Hugging Face Transformers and XLM-RoBERTa |
| Cloud extraction | Firebase Web SDK, Firebase AI Logic, Gemini Developer API, `gemini-3.5-flash-lite` |
| Hosting and security | Firebase Hosting, App Check with reCAPTCHA Enterprise, loopback HTTP, explicit origin allowlist and local pairing |
| Testing | Vitest, Testing Library, jsdom, pytest |
| Scientific evaluation | Standalone Python FastAPI pipeline, Google Gen AI SDK, Pydantic, frozen synthetic corpus and reference annotations |

## Supported documents

Employment contracts, invoices, and CVs have extraction schemas for **French** and **English**. Real Mode requires a PDF with selectable text, up to **20 MiB**, **100 pages**, and **200,000 extracted characters**. Scanned-only PDFs require OCR before upload. The companion does not include OCR.

## Get started

### Mock Mode

Open the [hosted application](https://trustextract.web.app), choose **Mock Mode** in the new-case screen, and select a bundled example such as the French contract or English CV. Follow the privacy review through to the simulated result. This path requires no companion, pairing, or real inference.

### Real Mode

1. Install 64-bit Python **3.11–3.13** and obtain the owner-approved model bundle privately. A practical starting point is **8 GB RAM** (16 GB recommended), a CPU, and **3 GB free disk space**. The weights alone are about **1.11 GB**. Use the [model directory layout and SHA-256 instructions](local-ai/README.md#model-package-and-integrity).
2. Run the setup and startup scripts from the repository root. Setup creates the dedicated environment, generates the pairing token if needed, and checks model integrity.

   | Platform | Install | Start |
   | --- | --- | --- |
   | Windows PowerShell | `.\scripts\setup_local_ai.ps1` | `.\scripts\start_local_ai.ps1` |
   | Linux | `bash scripts/setup_local_ai.sh` | `bash scripts/start_local_ai.sh` |

3. Keep the companion running. Check [`/health`](http://127.0.0.1:8000/health) for liveness and [`/ready`](http://127.0.0.1:8000/ready) for model and pairing readiness.
4. Select **Real Mode**. In **Settings → Local AI Companion** or on the upload screen, paste the private `LOCAL_API_TOKEN` from your ignored `local-ai/.env` and choose **Connect**. Grant the browser loopback permission if prompted.
5. Start with a selectable-text PDF containing fictitious values. Choose the document type and language, start analysis, review the Privacy Lens and exact payload, and approve only when you are satisfied with what will leave the device. The first successful upload confirms pairing.

Windows is the verified companion platform. The Linux scripts are supplied, with execution unverified for this release. The [local model bundle is available in this Drive folder](https://drive.google.com/drive/folders/1muKeVCuqwE5xRDbljBRMjVMVl0STVVPD?usp=sharing); use it in accordance with the applicable access and redistribution terms. The [companion guide](local-ai/README.md) covers setup and troubleshooting.

### Develop and deploy the frontend

Use Git and Node.js **22.13+ on the 22.x line, or 24+**. From the repository root, run `npm --prefix frontend ci` and `npm --prefix frontend run dev`. On Windows, use `npm.cmd` if PowerShell blocks the npm wrapper. See the [frontend guide](frontend/README.md) and [Firebase setup](docs/FIREBASE_SETUP.md) for Web SDK configuration and development-only App Check debugging.

Firebase Hosting serves `frontend/dist` and rewrites SPA routes to `index.html`. Production uses reCAPTCHA Enterprise App Check and disables the Debug Provider. Authorized maintainers can build the frontend and deploy with `firebase deploy --only hosting --project trustextract`. The academic Cloud AI FastAPI service is a separate evaluation path. [Deployment guide](docs/DEPLOYMENT.md)

## Security and privacy

- The companion binds to loopback, validates Host and browser origin, authenticates uploads with a pairing token, and enforces file and request limits. The browser keeps the token in runtime memory and rejects redirects for local requests.
- The companion removes temporary originals after processing. The anonymized PDF link is claimed once and expires after 30 minutes. Treat it as private.
- The frontend binds approval to the exact payload and case revision, invalidates approval after edits, checks outbound data, and requires App Check attestation before inference. Firebase AI Logic enforces App Check at the service boundary.
- Reconstruction runs in the browser. Reconstructed exports can contain sensitive originals and should be saved only in a trusted location. NER and rules can miss sensitive information or mark ordinary text. Inspect the payload even when the receipt shows that the app omitted raw fields and the mapping.

[Security controls and limitations](docs/SECURITY.md)

## Scientific evaluation

| Evaluation | Result | Scope |
| --- | --- | --- |
| Local XLM-RoBERTa | **94.18% reported validation F1** | Local NER validation. The report does not provide enough split and scoring detail to independently reproduce this figure. |
| Standalone Gemini | **96.78% field micro-F1**, **42/60 exact documents**, **319/319 expected pseudonyms preserved** | One frozen bilingual run of the standalone Python pipeline. |

The cloud corpus contains 60 manually authored synthetic pseudonymized text excerpts, split evenly by language (30 French, 30 English) and document type (20 each). Each of the six type/language groups includes four easy, four medium, and two difficult samples using editorial difficulty labels. The evaluator compares structured fields with frozen annotations and checks exact expected placeholder tokens separately. The results describe a synthetic corpus and a single run. They do not measure the deployed Firebase pipeline end to end or show that the input was free of residual sensitive text.

[Scientific report](cloud-ai/docs/cloud_ai_evaluation_report.md) · [Frozen results](cloud-ai/benchmark-results/full.json) · [Corpus documentation](cloud-ai/datasets/evaluation/README.md)

## Testing and validation

| Check | Evidence |
| --- | --- |
| Frontend | **43 tests passed**, covering workflow logic and mocked integration in Vitest/jsdom. Production build succeeded. The reported npm audit found zero vulnerabilities. |
| Local AI | **37 tests passed** across NER, detection rules, and API behavior. Some API tests stub the detector. |
| Real local inference | Authenticated HTTP uploads passed with the installed model on French and English synthetic PDFs, including a three-page, 1,591-token CV. UTF-16 spans, mappings, redacted PDFs, and single-use downloads were checked. |
| Hosted hybrid workflow | The team reports a successful manual run from Firebase Hosting. This is separate from automated tests and frozen benchmarks. |

Run these commands from the repository root. Install frontend dependencies and the companion first. Add `pytest` to the companion venv if it was installed with runtime-only requirements.

```sh
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit
```

```powershell
.\local-ai\.venv\Scripts\python.exe -m pip install pytest
.\local-ai\.venv\Scripts\python.exe -m pytest local-ai/tests -q
.\local-ai\.venv\Scripts\python.exe -m pip check
.\local-ai\.venv\Scripts\python.exe scripts/verify_local_model.py
```

On Linux, use `local-ai/.venv/bin/python` in the same commands. The [Cloud AI guide](cloud-ai/README.md#offline-checks) documents the standalone offline checks. Follow the Real Mode quick start with a synthetic PDF for a manual hosted test. Approving extraction in Real Mode uses cloud quota.

## Repository structure

```text
TrustExtract/
├── frontend/        React app, privacy review, Firebase adapter, and tests
├── local-ai/        Companion API, NER, PDF processing, tests, model manifest
├── cloud-ai/        Academic extraction API, benchmark corpus, reports, results
├── firebase/        Firebase rules and emulator configuration documentation
├── shared/          V1 interface contract, schemas, and examples
├── scripts/         Companion setup, startup, and model verification
├── docs/            Architecture, deployment, security, and project guides
├── benchmarks/      Project benchmark index and reserved directories
├── firebase.json    Hosting rewrites, rules paths, and emulator configuration
└── LICENSE          Apache License 2.0
```

## Limitations and future work

Real Mode requires local setup, sufficient disk and memory for the model, and browser permission to reach loopback. CPU inference takes longer on large PDFs. Scanned-only PDFs require external offline OCR. User review is necessary because entity detection has false positives and false negatives. Cloud extraction requires Internet access and available Firebase/Gemini quota. Public distribution of the fine-tuned weights is unresolved.

Possible improvements include ONNX conversion, CPU model compression, browser-native inference with WebGPU, local OCR, broader evaluated language coverage, and a simpler companion installer.

## Hackathon status

TrustExtract uses a local XLM-RoBERTa companion and cloud Gemini through Firebase AI Logic. The official web-track requirement specifies Gemini Nano 4 via Firebase AI Logic. That integration is absent, so the current implementation falls short of the web-track requirement as written. Model access for judges also remains unresolved. [Eligibility and submission notes](docs/HACKATHON_COMPLIANCE.md)

## Contributors and licensing

- **Hanane Inhid** (GitHub `HananeINHID`) worked on Cloud AI extraction and evaluation.
- **Karima** (Git history `karimaboutskaouin`, branch `karimak__`) worked on Local AI and privacy, including NER and the companion.
- The team shared frontend integration and deployment.

The repository software is under the [Apache License 2.0](LICENSE). The separately distributed fine-tuned model has unresolved redistribution terms.
