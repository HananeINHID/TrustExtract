# Shared contracts

JSON schemas and constants used by `local-ai/`, `cloud-ai/`, and `frontend/`.

- `schemas/document.schema.json` — local-only document metadata.
- `schemas/pseudonymized_document.schema.json` — payload allowed to leave the device after user approval.
- `schemas/extraction_result.schema.json` — remote extraction response.
- `constants/entity_types.json` — placeholder prefixes for the academic NER pipeline.

The correspondence table (original value ↔ placeholder) is **not** part of these contracts and must never be serialized into a network request.
