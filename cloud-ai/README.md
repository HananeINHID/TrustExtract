# Cloud AI (Member 2)

Academic remote extraction service using **Gemini API** through the current **Google Gen AI SDK** (`google-genai`) and FastAPI.

This module does **not** train or host an open-source LLM.

## Status after initialization

Implemented:

- FastAPI app `TrustExtract Cloud AI API` v0.1.0
- `GET /`, `GET /health` (work without a Gemini key)
- `GET /api/v1/models` and `POST /api/v1/extract` (explicit 503 until Gemini is configured)
- Pydantic contracts aligned with `shared/schemas/`
- Connection probe script

Not implemented:

- Prompt engineering and full extraction pipeline
- Firebase Admin writes
- Scientific extraction benchmarks

## Setup

```powershell
cd cloud-ai
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Add `GEMINI_API_KEY`. Leave `GEMINI_MODEL` empty until `python scripts/test_gemini_connection.py` lists models you can actually use.

## Run

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/health and http://127.0.0.1:8000/docs

## Tests

```powershell
pytest tests -q
```

Live Gemini tests are not part of CI. Use `scripts/test_gemini_connection.py` locally when a key is available.
