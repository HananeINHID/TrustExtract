# Frontend

React + TypeScript + Vite application for TrustExtract.

## Status after initialization

Implemented:

- Layout, home page, and primary routes
- Design tokens (Midnight Navy, Trust Blue, Privacy Teal)
- Firebase config loader that stays inert until env vars exist
- Firebase AI Logic adapters using `getAI`, `getGenerativeModel`, `InferenceMode`, `initializeDeviceModel`, and `response.inferenceSource`
- Egress guard that blocks raw confidential cloud fallback

Not implemented:

- Authentication UI
- Upload / review / extraction workflows
- Live Firebase AI Logic calls (requires a Firebase project)

Gemini API keys must never be added here.
