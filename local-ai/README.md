# TrustExtract Local AI Companion

The Local AI Companion runs document parsing and XLM-RoBERTa NER on the user's
computer. Firebase Hosting serves only the React frontend; it cannot run this
Python model. Original PDFs are sent to `127.0.0.1` on the same computer, never
to Firebase or Gemini. Only the reviewed, pseudonymized V1 payload is eligible
for Firebase AI Logic extraction.

## Current capabilities and limits

- Input: PDF files with selectable text, up to 20 MiB, 100 pages, and 200,000
  extracted characters.
- Scanned-only PDFs are rejected. The OCR module is not implemented, so users
  must OCR those files locally before selecting them.
- Other file types are rejected. Do not describe DOCX, images, or scanned PDFs
  as supported.
- NER uses the provided XLM-RoBERTa token-classification model. The API also
  applies email/phone rules and contextual company/URL rules. This is not a
  guarantee that every sensitive value will be found; users must review and
  correct the privacy preview before approval.
- Inference runs on CPU. The implementation creates overlapping token windows
  for long text rather than silently truncating at 512 tokens.

## Model package and integrity

The model weights are **1,109,956,244 bytes** (about 1.11 GB); the tokenizer and
configuration bring the complete artifact to about 1.13 GB. Keep the artifact
outside Git. The expected directory is:

```text
local-ai/model_artifacts/fine_tuned/xlm_roberta/
  config.json
  label2id.json
  model.safetensors
  tokenizer.json
  tokenizer_config.json
```

Before distribution, the model owner must confirm the model's redistribution
license. No public artifact URL is configured or approved. For the hackathon,
transfer the verified directory using an owner-approved private channel or
encrypted offline media. Do not upload it publicly until the license is checked.

`local-ai/MODEL_MANIFEST.sha256` pins SHA-256 digests for the required files.
The verifier compares every file with this manifest and checks the expected
XLM-RoBERTa architecture and 39 BIO labels. The current local weight digest is
`9a42099a629f6f294dfd7ca1f266c24acf1fd316267df6c6a16a9ed2f9af10ad`.

Set `NER_MODEL_PATH` in the ignored `local-ai/.env` to the model directory. The
default relative path is `model_artifacts/fine_tuned/xlm_roberta`. Model loading
is offline (`local_files_only=True`); the server never downloads weights.

Recommended target: 64-bit Windows or Linux, Python 3.11–3.13, a CPU, at least
8 GB RAM (16 GB recommended), and 3 GB free disk space for the environment and
model. GPU acceleration is not used. These are practical estimates, not a
benchmark guarantee.

## Install on Windows

1. Install 64-bit Python 3.11, 3.12, or 3.13.
2. Obtain the approved model package and place its files in the directory above.
3. From the repository root, run in PowerShell:

   ```powershell
   .\scripts\setup_local_ai.ps1
   ```

The script creates or reuses `local-ai/.venv`, installs CPU-only PyTorch and
the runtime dependencies, creates `local-ai/.env` if needed, generates a
private pairing token if none exists, and verifies the model hashes. It does
not overwrite non-empty local settings.

## Install on Linux

1. Install 64-bit Python 3.11, 3.12, or 3.13 and the `venv`/`pip` packages for
   that Python version.
2. Obtain the approved model package and place its files in the directory above.
3. From the repository root, run:

   ```bash
   bash scripts/setup_local_ai.sh
   ```

The script uses the CPU-only PyTorch wheel index, installs runtime dependencies,
prepares the ignored local settings, and verifies the model.

To manually configure the model path, edit `local-ai/.env`:

```dotenv
NER_MODEL_PATH=model_artifacts/fine_tuned/xlm_roberta
```

Verify a copied or downloaded model at any time:

```powershell
local-ai\.venv\Scripts\python.exe scripts\verify_local_model.py
```

```bash
local-ai/.venv/bin/python scripts/verify_local_model.py
```

Add `--load-model` to also load the tokenizer and weights on CPU. This can take
time and requires memory for the full model.

## Start, health, and stop

From the repository root, start the companion:

```powershell
.\scripts\start_local_ai.ps1
```

```bash
bash scripts/start_local_ai.sh
```

The scripts check the Python version, port 8000, model hashes, and server
readiness. The server binds only to `127.0.0.1:8000`; keep the terminal open and
press **Ctrl+C** to stop it. The academic Cloud AI server also commonly uses
port 8000, so stop that service before starting the Local AI Companion.

- `GET http://127.0.0.1:8000/health` reports process liveness and model state.
- `GET http://127.0.0.1:8000/ready` returns success only when the model is
  loaded and local pairing is configured.
- `POST /api/v1/anonymize` accepts PDF uploads only after pairing.

The server does not bind to `0.0.0.0`, open a tunnel, or require a remote Python
service. It allows only these browser origins by default:

```text
http://localhost:5173
http://127.0.0.1:5173
https://trustextract.web.app
https://trustextract.firebaseapp.com
```

Use `LOCAL_API_ALLOWED_ORIGINS` for an explicit comma-separated override. The
server rejects other origins and non-loopback Host values; CORS is only one
browser control, not authentication. `LOCAL_API_TOKEN` is generated and stored
in the ignored `local-ai/.env`. The upload request must include it in
`X-TrustExtract-Local-Token`. The anonymized download uses a random, short-lived
session URL as a one-time capability (some browsers omit Origin on direct file
downloads; if Origin is present, it must match the allowlist). Original PDFs are removed after processing;
temporary anonymized PDFs expire after 30 minutes, after download, or on graceful
server shutdown. A process crash can leave a temporary directory until the next
startup's stale-session cleanup.

**Frontend pairing integration is still required in this checkout.** The
current `frontend/src/services/localApiAdapter.ts` does not send the pairing
header or offer a pairing UI. Until the frontend owner integrates that header
without exposing the token in a public build, hosted Real Mode uploads are
intentionally rejected. Do not place `LOCAL_API_TOKEN` in a `VITE_` variable or
commit it. The hosted-origin CORS allowlist alone does not make uploads usable.

## Browser permissions and privacy

Open `https://trustextract.web.app` and grant its Local Network / Loopback
Network permission when the browser asks to connect to the companion. Chrome
142+ gates public-site requests to loopback behind Local Network Access
permission; Microsoft documents the same restriction as shipping by default
in Edge 143+. The HTTPS page is
required for these permissions. See the [Chrome Local Network Access guide](https://developer.chrome.com/docs/modern-web-guidance/guides/security/local-network-access)
and [Edge Local Network Access guidance](https://learn.microsoft.com/en-us/deployedge/ms-edge-local-network-access).
Firefox behavior is not certified by this repository and remains a manual
compatibility check. Do not disable browser security, use insecure launch
flags, or treat a CORS error as a reason to bypass browser protection.

Mock Mode needs no Local AI installation and uses only built-in synthetic
examples without external inference. Real Mode requires this companion for
local PDF processing and Firebase AI Logic for cloud extraction of the reviewed
pseudonymized text. The original PDF and local reconstruction mapping must
remain on the device.

## Troubleshooting

- **Python not found / unsupported version:** install Python 3.11–3.13 (64-bit)
  and rerun setup.
- **Missing dependencies:** rerun the setup script; it reuses the virtual
  environment and installs runtime packages.
- **Model directory missing or SHA mismatch:** obtain the authorized artifact
  again, set `NER_MODEL_PATH`, and rerun `verify_local_model.py`.
- **Model loading failure:** rerun the verifier with `--load-model`; inspect the
  required files and available memory.
- **Port 8000 in use:** stop the academic Cloud AI server or identify the local
  process using the port before retrying.
- **Browser says permission denied:** grant loopback/local-network access for
  `https://trustextract.web.app` in site settings, then retry. A denied browser
  permission cannot be repaired by changing CORS.
- **No text found:** the PDF is likely image-only. OCR is not currently
  supported; do not upload the original PDF to an online OCR service.
- **Sensitive entities are missing or wrong:** correct the local preview before
  approving extraction. The NER model is fallible and spans may need review.
- **API unavailable:** confirm `/health` first, then `/ready`; inspect whether
  the server is running, the model is loaded, and pairing has been completed.
