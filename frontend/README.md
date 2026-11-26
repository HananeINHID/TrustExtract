# Frontend

TrustExtract is a React, TypeScript, and Vite application. Mock Mode is the
default and can run without Firebase configuration.

## Firebase Web SDK

1. From the frontend directory, copy .env.example to .env.local.
2. Set VITE_FIREBASE_API_KEY to the Firebase Web API key for TrustExtract-Web.
   The other five required settings are prefilled for the trustextract project.
3. Restart the Vite dev server after changing environment settings.

.env.local is ignored by Git. Vite exposes VITE_ variables in the browser.
Keep the standalone Gemini Developer API key in the server environment.

The app validates all six Firebase settings and initializes the Firebase app
lazily when an adapter requests it. App Check and Firebase AI Logic activation
are deferred to the next integration step.

## Local checks

Run npm run typecheck and npm run build from the frontend directory.
