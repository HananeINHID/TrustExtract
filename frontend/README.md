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

## Local checks

From the frontend directory, run npm.cmd test, npm.cmd run typecheck, and
npm.cmd run build. Vitest exercises the React routes in jsdom with synthetic
files, a stub Local AI adapter, and mocked fetch and Firebase operations.
There is no live Gemini or App Check exchange in this suite.
