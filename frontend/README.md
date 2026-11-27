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
| `VITE_API_BASE_URL` | Local academic endpoint, default `http://127.0.0.1:8000` |

Use `npm.cmd run dev` on Windows and `npm run dev` on Linux. See the
[repository setup](../README.md#setup) for the complete setup on both systems.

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
   ) => Promise<{ originalText: string; spans: readonly SensitiveSpan[] }>;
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
   to original text. The processor returns source text and spans only, so
   the UI does not reconcile separately generated text or maps.

3. **Reviewed payload and App Check.** Keep the reducer in
   [src/contexts/PipelineContext.tsx](src/contexts/PipelineContext.tsx)
   authoritative. Approval is bound to the session revision and exact payload.
   `hasApprovedPreview(session: DocumentSession): boolean` verifies that
   binding. In [src/services/api.ts](src/services/api.ts),
   `buildExtractionPayload(session: DocumentSession): V1ExtractionRequest`
   builds the review preview and
   `extractDocument(approvedPayload: V1ExtractionRequest, signal: AbortSignal): Promise<ExtractionResponse>`
   implements the current FastAPI submit path. The future Firebase transport
   must consume the approved snapshot from the same reducer. Call
   `getFirebaseClients(): FirebaseClients` in
   [src/config/firebase.ts](src/config/firebase.ts) before constructing
   any protected Firebase client.

4. **Firebase AI Logic.** The existing, disconnected interfaces are
   `generateInCloud(payload: V1ExtractionRequest, containsRawConfidential: boolean): Promise<string>`
   in [src/ai/cloudInference.ts](src/ai/cloudInference.ts),
   `initializeOnDeviceModel(onProgress?: (value: number) => void): Promise<void>`
   and `generateOnDevice(prompt: string): Promise<string>`
   in [src/ai/localInference.ts](src/ai/localInference.ts), and
   `routeInference(options): Promise<{ text: string; intended: "on-device" | "in-cloud" }>`
   in [src/ai/hybridRouter.ts](src/ai/hybridRouter.ts).
   The router options are `promptOrPayload: string | V1ExtractionRequest`,
   `containsRawConfidential: boolean`, and `userApprovedCloud: boolean`.
   When wiring the adapter, enforce the exact approved revision before cloud
   use, pass only the protected text into the model prompt, and validate and
   adapt its text response into the existing `ExtractionResponse` envelope.
   Verify SDK support on the target browser before sending confidential text to
   any device-model adapter. Require on-device-only execution and fail closed
   if unavailable. Current inference-source logging is insufficient evidence
   of the actual execution location. Preserve the reducer's cancellation and
   stale-result guards.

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
demo entry screens. Real file intake and hosted Firebase inference require
the joint handoff above. The installed Firebase/Firestore dependency chain
contains a Node gRPC package with server-side advisories. Firestore and
gRPC were absent from the checked static browser bundle. Reassess the chain
before introducing a Node service that uses it.
