# Architecture

The [architecture diagram](../README.md#hybrid-architecture) shows the browser, companion, and cloud trust boundary.

1. Firebase Hosting serves the single-page React app. Mock Mode processes bundled examples and simulated extraction locally.
2. In Real Mode, the browser sends a PDF by authenticated multipart HTTP to the companion on the same device. PyMuPDF extracts selectable text and word coordinates. Fine-tuned XLM-RoBERTa, regexes, and contextual rules identify candidate spans. The companion resolves overlap, generates a redacted PDF, and returns text and spans using UTF-16 offsets.
3. Privacy Lens lets the user review and correct spans. The browser derives placeholders and holds the reconstruction mapping in memory. The anonymized PDF download reflects the initial companion redactions.
4. The user approves a specific revision of the [five-field V1 payload](../shared/interface_contract_v1.md). Changes invalidate the approval. The browser checks the request again and obtains App Check attestation before calling Firebase AI Logic.
5. Firebase AI Logic uses the Gemini Developer API for schema-constrained cloud inference. The browser validates the returned fields and can reconstruct and export values locally.

The approved pseudonymized text and its schema version, opaque document ID, document type, and language cross the extraction boundary. Original files, raw text, mapping data, and the download capability remain on the device. [Security details](SECURITY.md)

The [standalone Cloud AI pipeline](../cloud-ai/README.md) uses the Python Google Gen AI SDK for academic evaluation. The hosted app accesses Firebase AI Logic directly through its Web SDK.
