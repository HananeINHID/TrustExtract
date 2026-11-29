# Cloud AI (Member 2)

Academic remote extraction service using **Gemini API** through the current **Google Gen AI SDK** (`google-genai`) and FastAPI.

This module does **not** train or host an open-source LLM.

## Run locally

From the `cloud-ai` directory, install `requirements.txt` into a Python virtual
environment and configure GEMINI_API_KEY and GEMINI_MODEL in the ignored
.env file. Keep both values server-side. Start the academic backend on the
loopback interface:

```powershell
$env:APP_ENV = 'development'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

On Linux, from the cloud-ai directory:

```bash
APP_ENV=development .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

The Local AI Companion also uses port 8000 by default. Run the academic API
on a different port if both services are needed.

GET /health remains available without Gemini. The V1 extraction request
and response contracts are unchanged. The legacy extraction route remains
available for local compatibility unless explicitly disabled.

## Environment variables and V1 contract

Create the ignored `cloud-ai/.env` locally. `GEMINI_API_KEY` is the
standalone server credential and `GEMINI_MODEL` is the configured model.
Neither belongs in Vite variables. `APP_ENV=development` enables the
loopback academic routes. `CORS_ORIGINS` defaults to the loopback Vite
origins. `GEMINI_HTTP_REQUESTS_PER_MINUTE` configures HTTP extraction pacing.
`GEMINI_BENCHMARK_REQUESTS_PER_MINUTE` is a separate setting for the
standalone runner. `RUN_GEMINI_INTEGRATION=0` keeps live tests disabled.

`POST /api/v1/extract` accepts exactly `schema_version` (`"1.0"`),
`document_id` (opaque), `document_type` (`employment_contract`, `invoice`,
or `cv`), `language` (`fr` or `en`), and `anonymized_text`. Send it
only after local approval. The response has `document_id`, `status`,
`document_type`, recursive JSON `extracted_fields`, `warnings`, and
`inference_source`. Use
[the approved V1 contract](../shared/interface_contract_v1.md) for response
semantics and the placeholder vocabulary.


## Deployment boundary

The hosted frontend uses Firebase AI Logic through the Firebase Web SDK.
This standalone FastAPI service is used for academic evaluation and local
API development. See the [hosted architecture](../docs/ARCHITECTURE.md).

The Gemini HTTP routes (model listing, V1 extraction and legacy extraction)
are disabled for production and unrecognized APP_ENV values. The Docker
image defaults to production. In development/testing they accept direct
loopback peers and loopback hosts, reject forwarding headers, and check
browser Origin against the configured allowlist. Keep the academic backend
bound to loopback and off public proxies or tunnels. A local process can still
call it. This boundary does not provide caller authentication.

Any future public FastAPI path requires joint agreement on user identity,
server-side authorization, abuse limits, and gateway topology before enabling
an endpoint. Firebase App Check on the web client does not automatically
protect arbitrary FastAPI routes. No Firebase token verification or public
authentication architecture is introduced here.

## Pacing and diagnostics

GEMINI_HTTP_REQUESTS_PER_MINUTE defaults to 6 and accepts 1 through 6.
HTTP extraction services share one limiter per process for this setting.
It paces SDK request starts and retries, honors Retry-After, and keeps pacing
wait outside the inference retry budget. There is no shared quota counter
across workers, replicas, or standalone benchmarks, so run one local worker
and account for any other API activity. A daily-quota stop is process-local.

HTTP warnings preserve diagnostic codes and known schema field names.
Logs omit document IDs, untrusted request paths and violation excerpts.
SDK diagnostics expose allowlisted status names and numeric HTTP codes.
The authorized V1 response still returns extracted fields. Placeholder
checks do not prove that arbitrary model output is free of sensitive data.

These safeguards were added after the frozen scientific evaluation.
That evaluation used the standalone runner and its own pacing configuration.
The change affects runtime exposure, HTTP pacing and diagnostic text.
The frozen corpus, ground truth, prompts, model settings, scores and saved
live outputs were preserved. [Scientific report](docs/cloud_ai_evaluation_report.md)

## Offline checks

```powershell
$env:RUN_GEMINI_INTEGRATION = '0'
.\.venv\Scripts\python.exe -m pytest -m 'not integration' -q
.\.venv\Scripts\python.exe scripts/run_benchmark.py dry-run --dataset evaluation_v1_bilingual
```

On Linux, from the cloud-ai directory:

```bash
RUN_GEMINI_INTEGRATION=0 .venv/bin/python -m pytest -m 'not integration' -q
.venv/bin/python scripts/run_benchmark.py dry-run --dataset evaluation_v1_bilingual
```
