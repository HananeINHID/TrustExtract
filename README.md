# TrustExtract

TrustExtract separates local document review from cloud extraction. The
frontend defaults to **Mock Mode**, which runs synthetic examples without
credentials. **Real Mode** currently uses the local academic FastAPI service
after explicit approval. Real uploads still require the Local AI adapter.

## Setup

Use Git, Python 3.11+, and Node 22.13+ on the Node 22 line or Node 24+.
Run the commands below from the repository root.

### Windows PowerShell

```powershell
py -3 -m venv cloud-ai/.venv
.\cloud-ai\.venv\Scripts\python.exe -m pip install -r cloud-ai/requirements.txt
py -3 -m venv local-ai/.venv
.\local-ai\.venv\Scripts\python.exe -m pip install -r local-ai/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

### Linux

```bash
python3 -m venv cloud-ai/.venv
cloud-ai/.venv/bin/python -m pip install -r cloud-ai/requirements.txt
python3 -m venv local-ai/.venv
local-ai/.venv/bin/python -m pip install -r local-ai/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run dev
```

The frontend opens at `http://127.0.0.1:5173`. The two Python modules use
separate virtual environments for tests because both have evaluation modules.
See [Frontend setup and integration](frontend/README.md) for Firebase
environment variables, App Check, Debug Provider, and the Local AI handoff.
See [Cloud AI setup](cloud-ai/README.md) for server-only configuration, the
academic API, and offline test commands.
For the end-user Local AI Companion installation, model integrity checks,
startup, browser permissions, and troubleshooting, see
[Local AI Companion setup](local-ai/README.md).

## Integration status

| Feature | Freeze status |
|---|---|
| Browser Firebase App Check | Implemented with reCAPTCHA Enterprise. Localhost debug verification was previously confirmed. Hosted attestation needs joint verification. |
| Synthetic frontend workflow | Verified with browser smoke checks and mocked integration tests. Mock Mode uses canned synthetic outputs. |
| Real file intake | Blocked on the teammate's production Local AI processor. The frontend exposes a typed local boundary and fails closed without it. |
| Academic FastAPI extraction | Verified offline and in the earlier live evaluation. The configured HTTP routes are restricted to direct loopback in approved local environments. |
| Hosted Firebase AI Logic | Adapter interfaces exist. Wiring the approved V1 revision to the Firebase path and validating its runtime behavior are joint tasks. |
| Auth, persistence, and deployment | Joint integration tasks. The current account pages are demo entry screens. |

The [approved V1 contract](shared/interface_contract_v1.md) defines the
five-field cloud request and the response envelope. Original files, source
text, and the correspondence table stay local. Review protects the chosen
payload, and placeholder integrity alone cannot establish that every sensitive
value was detected. Reconstructed downloads can contain original values.

## Scientific evaluation

The completed standalone Gemini benchmark used `gemini-3.5-flash-lite` on
60 frozen synthetic pseudonymized documents. It measured **96.78% micro-F1**,
**42/60 exact document matches**, and **319/319 expected pseudonym tokens
preserved**. This measures standalone cloud extraction and does not measure
Local AI detection, Firebase AI Logic, or end-to-end privacy.

[Scientific report](cloud-ai/docs/cloud_ai_evaluation_report.md) ·
[Hackathon summary](cloud-ai/docs/hackathon_results_summary.md) ·
[Full JSON results](cloud-ai/benchmark-results/full.json) ·
[Full CSV results](cloud-ai/benchmark-results/full.csv)

## Ownership and freeze

Local AI is owned by Member 1. Cloud AI and the standalone benchmark are
owned by Member 2. Frontend integration and deployment are joint work.
Keep the approved contract and frozen benchmark artifacts intact.

Apache License 2.0. See [LICENSE](LICENSE).
