# API contract

The [approved V1 interface](../shared/interface_contract_v1.md) defines the cloud request, response, and placeholder rules. See [shared examples](../shared/examples/) for synthetic request and response bodies.

| Service | Interface | Purpose |
| --- | --- | --- |
| Local AI Companion | `GET /health`, `GET /ready` | Loopback liveness and readiness. |
| Local AI Companion | `POST /api/v1/anonymize` | Authenticated multipart PDF upload. Returns local text, detected UTF-16 spans, mappings, and a private download reference. |
| Local AI Companion | `GET /api/v1/download/{session_id}` | One-time loopback download of the anonymized PDF. |
| Hosted app | Firebase AI Logic Web SDK | Sends only the approved V1 document payload for Gemini extraction. |
| Academic Cloud AI | `POST /api/v1/extract` | Standalone evaluation service with development/testing loopback restrictions. |

See the [companion guide](../local-ai/README.md) and [academic Cloud AI guide](../cloud-ai/README.md) for transport details. Mapping data belongs to the local companion and browser boundary and is absent from V1 cloud requests.
