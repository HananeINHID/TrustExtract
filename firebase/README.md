# Firebase (shared project)

One Firebase project is used by both members. Do not create separate projects.

This folder contains **local configuration templates only**. No remote project, billing account, or production resource was created during initialization.

## Manual steps

1. Create a Firebase project in the [Firebase console](https://console.firebase.google.com/).
2. Enable Authentication (email/password to start).
3. Create a Cloud Firestore database (start in production mode; rules in this repo are restrictive).
4. Enable Storage.
5. In **AI Services > AI Logic**, complete the guided setup (Gemini Developer API is enough to start without billing).
6. Enforce App Check for Firebase AI Logic.
7. Register the web app and copy config values into `frontend/.env` (never commit that file).
8. Copy `.firebaserc.example` to `.firebaserc` and set the project id.
9. Install the Firebase CLI: `npm install -g firebase-tools` then `firebase login`.
10. For local development, use the Emulator Suite: `firebase emulators:start`.

## Collections

| Collection | Purpose | Forbidden content |
|---|---|---|
| `users` | Profile metadata | Correspondence tables, API keys |
| `documents` | User-approved **pseudonymized** documents | Original PDFs/images, raw PII |
| `extraction_results` | Structured extraction JSON | Reconstructed confidential values |
| `audit_events` | Inference source and privacy-review metadata | Original text, PII values |

`contains_original_pii` must remain `false` for every Firestore document write.
