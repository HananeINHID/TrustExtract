# Security and privacy

| Boundary | Controls |
| --- | --- |
| Local upload | The companion binds to `127.0.0.1:8000`, validates Host, checks an explicit browser origin allowlist, and authenticates uploads with a pairing header. The browser holds the token in runtime memory. The API validates the file and enforces request, file, page, and extracted-text limits. |
| Local download | The browser validates the capability path and rejects redirects on companion HTTP requests. The companion claims the one-time link before streaming. Unclaimed links expire after 30 minutes. Treat the capability as private. |
| Temporary files | The companion removes originals after processing and cleans up on handled failures. It removes anonymized PDFs after download, prunes expired sessions, and cleans registered sessions on graceful shutdown. A crash can leave files until stale-session cleanup. |
| Cloud extraction | Explicit approval binds an exact V1 snapshot to the current revision. Edits invalidate that approval. The browser checks the payload and requires App Check attestation before sending it through Firebase AI Logic, where App Check is enforced. |
| Reconstruction | The browser holds the reconstruction mapping in memory and reconstructs locally. Reconstructed exports can contain sensitive values. |

The approved [V1 document request](../shared/interface_contract_v1.md) carries schema version, opaque document ID, document type, language, and reviewed pseudonymized text. The original PDF, raw text, original values in the reconstruction mapping, pairing token, and PDF download capability stay on the device. Firebase also exchanges app-attestation or service metadata as part of its SDK operation.

NER and rule-based detection can miss sensitive content or mark ordinary text. Review the complete payload before approving extraction. Pseudonymized text can still be identifying through context, and the Privacy Receipt summarizes the workflow without measuring residual disclosure. The companion’s PDF uses initial detections, so inspect the resulting PDF independently before sharing it.

Keep private environment files, debug tokens, user documents, model weights, and local mappings out of Git. Report suspected disclosures privately to the maintainers and omit sensitive content from public issues.
