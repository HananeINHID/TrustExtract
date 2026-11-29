# Frontend

The React, TypeScript, and Vite application defaults to Mock Mode. Bundled synthetic cases run without Firebase configuration or a companion. Real Mode uses both the loopback companion and Firebase AI Logic.

## Run locally

Use the [root developer quick start](../README.md#develop-and-deploy-the-frontend). The dev server opens at `http://127.0.0.1:5173`. Configure the [Firebase Web SDK and App Check](../docs/FIREBASE_SETUP.md) to exercise Real Mode.

## Pair the Local AI Companion

Follow the [Real Mode quick start](../README.md#real-mode) and [companion setup guide](../local-ai/README.md). The browser retains the pairing token in runtime memory and sends it only to the local upload endpoint. **Connect** checks readiness. A successful upload confirms that the token works. Disconnect, a page reload, or switching to Mock Mode clears the token. A readable 401 means the token was rejected. If the browser reports a connection error, check loopback permission, the allowed origin, and the companion first.

The anonymized PDF is a one-time download of the companion’s initial redactions. Privacy Lens edits apply to the extraction preview and local reconstruction. Reprocess the PDF if its download expires or has already been used.

## Integration entry points

- [main.tsx](src/main.tsx) registers the [local companion adapter](src/services/localApiAdapter.ts). It sends a paired multipart upload to loopback, validates returned offsets and the download reference, and rejects redirects.
- [PipelineContext.tsx](src/contexts/PipelineContext.tsx) manages case state and approval. [reviewSpans.ts](src/privacy/reviewSpans.ts) regenerates placeholders and the local mapping from reviewed UTF-16 spans.
- [cloudInference.ts](src/ai/cloudInference.ts) obtains App Check attestation, sends the approved [V1 payload](../shared/interface_contract_v1.md) through Firebase AI Logic, and validates the document-specific response.
- [api.ts](src/services/api.ts) reconstructs extracted string values in the browser. Reconstructed exports can contain original sensitive values.

## Checks and scope

Run the [frontend checks](../README.md#testing-and-validation). Vitest uses jsdom, synthetic files, and mocked boundaries. Hosted Real Mode was manually exercised by the team.

Case history and reconstruction data live in memory. Login and registration are demo screens. The document workflow uses local downloads and exports.
