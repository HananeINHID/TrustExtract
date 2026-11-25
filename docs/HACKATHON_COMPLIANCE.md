# Hackathon compliance — Google #BuildHybridAI 2026

References:

- https://firebase.google.com/docs/ai-logic/hybrid
- https://firebase.google.com/docs/ai-logic
- https://firebasehybridaihackathon.devpost.com/rules

## Already in the repository (scaffolding only)

- Dual-path architecture (academic NER + FastAPI, and Firebase AI Logic web adapters)
- Shared JSON contracts
- Restrictive Firestore and Storage rules templates
- App Check initialization pattern (debug token in development only)
- Hybrid router that **does not** auto-fallback raw confidential text to cloud
- UI distinction between local and cloud processing
- `inferenceSource` audit hook (observability, not a security control)

## Not implemented yet

- Live Firebase AI Logic inference (no Firebase project credentials)
- Gemini Nano download / Chrome Prompt API user-activation flow in the UI
- Production App Check attestation
- Full on-device PII pipeline in the browser
- End-to-end hackathon demo on Firebase Hosting

## Manual configuration required

- Create the shared Firebase project
- Enable AI Logic and enforce App Check
- Register the web app and debug tokens
- Chrome Desktop 139+ with `chrome://flags/#prompt-api-for-gemini-nano-multimodal-input`
- Call `initializeDeviceModel()` from a user gesture before on-device prompts

SDK functions used (Firebase JS v12.5+ / current docs):

- `getAI`, `GoogleAIBackend`, `getGenerativeModel`
- `InferenceMode.ONLY_ON_DEVICE` / `ONLY_IN_CLOUD`
- `initializeDeviceModel`
- `result.response.inferenceSource` (`ON_DEVICE` | `IN_CLOUD`)
