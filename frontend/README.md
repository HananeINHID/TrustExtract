# Frontend

TrustExtract is a React, TypeScript, and Vite application. Mock Mode is the
default and can run without Firebase configuration.

## Firebase Web SDK and App Check

1. From the frontend directory, copy `.env.example` to `.env.local` if it
   does not already exist. Git ignores `.env.local`.
2. Set `VITE_FIREBASE_API_KEY` to the Firebase Web API key for TrustExtract-Web.
   The other five Firebase Web app settings are prefilled for `trustextract`.
3. Set `VITE_FIREBASE_APP_CHECK_SITE_KEY` to the public reCAPTCHA Enterprise
   site key registered for TrustExtract-Web. Leave
   `VITE_FIREBASE_APP_CHECK_DEBUG=false` for normal use.

Vite exposes `VITE_` variables in the browser. Keep the standalone Gemini
Developer API key and all App Check tokens out of these variables.

Protected Firebase adapters should obtain their app with
`getFirebaseClients()` from `src/config/firebase.ts` before accessing Firebase
services. The function lazily initializes and caches the app and its
reCAPTCHA Enterprise App Check instance, with automatic token refresh.
Incomplete configuration blocks protected clients and leaves Mock Mode
available.

## Verify App Check locally

1. Set `VITE_FIREBASE_APP_CHECK_DEBUG=true` in `.env.local` and restart
   the dev server with `npm.cmd run dev`.
2. Open `http://127.0.0.1:5173` and run this in the browser DevTools console:

   ```js
   await (await import("/src/config/firebase.ts")).verifyFirebaseAppCheck()
   ```
3. Firebase logs a **registration debug token** in DevTools. In the Firebase
   console, open the `trustextract` project and go to **App Check → Apps →
   TrustExtract-Web → Manage debug tokens**. Register the generated value
   privately. The first probe may report failure until registration.
4. Reload on the same origin in the same browser profile and run the command
   again. Expect **Firebase App Check verification succeeded.** The probe
   forces an App Check exchange and returns a status message.
5. Set debug mode back to `false` and restart Vite when finished. Debug
   activation requires both Vite development mode and a loopback hostname.

[Firebase debug-provider guide](https://firebase.google.com/docs/app-check/web/debug-provider)
· [reCAPTCHA Enterprise guide](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider)

## Environment variables

| Variables | Purpose |
|---|---|
| `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID` | Public Web SDK configuration for TrustExtract-Web |
| `VITE_FIREBASE_APP_CHECK_SITE_KEY` | Public Enterprise site key |
| `VITE_FIREBASE_APP_CHECK_DEBUG` | Defaults to false. Enable only for development on a loopback origin. |
| `VITE_LOCAL_API_BASE_URL` | Local AI Companion at `http://127.0.0.1:8000`. The previous `VITE_API_BASE_URL` is accepted as a fallback. Other destinations are rejected. |

Use `npm.cmd run dev` on Windows and `npm run dev` on Linux. See the
[repository setup](../README.md#setup) for the complete setup on both systems.

## Pair the Local AI Companion

Install Python and the approved CPU model package as described in the
[Local AI installation guide](../local-ai/README.md). From the repository root,
run `./scripts/setup_local_ai.ps1` and `./scripts/start_local_ai.ps1` on Windows,
or `bash scripts/setup_local_ai.sh` and `bash scripts/start_local_ai.sh` on Linux.
Keep the companion running on `127.0.0.1:8000` and free port 8000 if the academic
backend is using it.

1. Open the ignored `local-ai/.env` in a local editor and copy the value of
   `LOCAL_API_TOKEN`. Keep the value private. Clear the clipboard after pasting.
2. In **Settings → Local AI Companion** or on the Real Mode upload page, paste
   the token into the masked input and click **Connect**. Allow access to the
   loopback network in the browser permission prompt if one appears. If the
   companion is unreachable, check the server, browser site permissions,
   exact allowed origin, and browser compatibility.
3. `/health` checks that the companion responds. `/ready` checks that the
   model is loaded and the server has a pairing token configured. The browser
   confirms pairing only after your first successful, deliberate PDF upload.
   Firebase App Check separately attests Firebase requests. The pairing token
   is sent only to the local PDF upload endpoint.
4. **Disconnect** clears the in-memory token and current case. Reloading the
   page or switching to Mock Mode also clears the token. To rotate it, stop
   the companion, replace `LOCAL_API_TOKEN` in `local-ai/.env` with a new
   randomly generated token, restart, and reconnect with the new value.

For a readable **401**, enter the current token again. Some companion upload
errors, including early **401** responses in the current backend, lack CORS
headers. The browser reports an unreadable connection error in that case.
Confirm the origin and permissions, then reconnect using the current token.
For a **503**, confirm the setup completed, the model loaded, and the server
pairing configuration is present, then retry the readiness check.

The anonymized PDF download is available through the current case until the
companion expires it (up to 30 minutes) or serves it once. The PDF reflects the
companion's initial redactions. Privacy Lens edits apply to the extraction
preview and reconstructed results. Reprocess the document if the PDF download
has expired or already been used.

## Teammate integration handoff

1. **Local document entry point.** Implement the following exported type from
   [src/services/localDocuments.ts](src/services/localDocuments.ts).
   Pass the implementation as `localProcessor={processor}` on
   `<PipelineProvider>` in [src/main.tsx](src/main.tsx).
   The existing **Begin Analysis** action calls
   `usePipeline().startLocalPipeline(input)` in Real Mode. Keep file
   contents and processing local, honor `AbortSignal`, and use
   `UnsupportedLocalFileError` for unsupported files.

   ```ts
   type LocalDocumentProcessor = (
     input: { file: File; documentType: DocumentType; language: Language },
     signal: AbortSignal,
   ) => Promise<LocalDocumentResult>;
   ```

2. **Detected spans and placeholders.** A `SensitiveSpan` has
   `id: string`, `category: PseudonymCategory`, `startOffset: number`,
   `endOffset: number`, and `source: "ner" | "rule" | "manual"`.
   Return unique IDs and non-overlapping, start-inclusive/end-exclusive
   **UTF-16** offsets into the exact returned `originalText`. Convert Python
   code-point offsets when needed and resolve overlaps before returning.
   [src/privacy/reviewSpans.ts](src/privacy/reviewSpans.ts) exports
   `renderPseudonyms(originalText: string, spans: readonly SensitiveSpan[])`.
   It generates bracketed `[CATEGORY_N]` tokens, reuses tokens for equal values
   in the same category, and skips literal source-token collisions. It returns
   `{ entities, pseudonymizedText, mappingTable }`. The map points from token
   to original text. The processor returns source text, spans, and an optional
   private PDF download reference. The browser builds its own mapping and
   document ID and keeps the download reference out of V1 requests and exports.

3. **Reviewed payload and App Check.** Keep the reducer in
   [src/contexts/PipelineContext.tsx](src/contexts/PipelineContext.tsx)
   authoritative. Approval is bound to the session revision and exact payload.
   `hasApprovedPreview(session: DocumentSession): boolean` verifies that
   binding. In [src/services/api.ts](src/services/api.ts),
   `buildExtractionPayload(session: DocumentSession): V1ExtractionRequest`
   builds the review preview. The reducer passes the approved five-field
   snapshot to the Firebase adapter only after explicit approval. Editing the
   preview invalidates approval. Real Mode rejects unchanged original text.

4. **Firebase AI Logic.** [src/ai/cloudInference.ts](src/ai/cloudInference.ts)
   exports
   `generateInCloud(payload: V1ExtractionRequest, containsRawConfidential: boolean, signal?: AbortSignal): Promise<ExtractionResponse>`.
   It uses the existing App Check initialization, the Gemini Developer API,
   and `gemini-3.5-flash-lite`. The payload is sent as JSON separate from the
   extraction instructions. The browser validates document-specific fields,
   removes invalid placeholders with diagnostic warnings, and builds the V1
   response. Mock Mode uses synthetic results. The standalone FastAPI Cloud
   AI backend is used separately for academic evaluation.

5. **Local reconstruction and joint end-to-end check.**
   [src/services/api.ts](src/services/api.ts) exports
   `reconstructValues(fields: Record<string, JsonValue>, mappingTable: Record<string, string>): Record<string, JsonValue>`.
   Run it on response `extracted_fields` locally. It changes string values
   recursively and preserves keys. Keep the map out of requests, logs, and
   cloud persistence. Confirm App Check on the target origin, then use a
   synthetic file to verify real local intake, correct spans and preview,
   approval revocation after an edit, the exact outbound data, failure and
   cancellation behavior, and separate protected and sensitive exports.
   Compare observed network traffic against the
   [approved V1 contract](../shared/interface_contract_v1.md).
   Live inference and deployment require joint authorization.


## Local checks

From the frontend directory:

```powershell
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
```

```bash
npm test
npm run typecheck
npm run build
```

Vitest exercises the React routes in jsdom with synthetic files, a stub Local
AI adapter, and mocked fetch and Firebase operations. The suite makes no
live Gemini or App Check exchanges.

## Known limitations

Session history and mapping data are in memory. Login and registration are
demo entry screens. Hosted Real Mode requires the loopback companion to allow
the hosted origin and the browser to allow loopback access. Production App
Check and live extraction still require joint end-to-end verification with
a synthetic PDF. The frontend locks the patched Node gRPC dependency via an
npm override.
