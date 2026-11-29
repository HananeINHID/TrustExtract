# Firebase setup

Firebase Hosting delivers the React SPA. Firebase AI Logic provides the browser-facing inference SDK and routes requests to the Gemini Developer API. Firebase App Check attests the web app through the reCAPTCHA Enterprise provider, part of the app’s abuse and fraud defenses. The Web client requires a token before inference, and Firebase AI Logic enforces App Check at the service boundary.

## Web configuration

Copy [the frontend template](../frontend/.env.example) to ignored `frontend/.env.local` for development. Supply the configuration from the registered Firebase Web app and the public reCAPTCHA Enterprise site key. Configure the permitted domains for that registration in Firebase.

| Variables | Purpose |
| --- | --- |
| `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID` | Client-facing Firebase Web SDK configuration |
| `VITE_FIREBASE_APP_CHECK_SITE_KEY` | Public reCAPTCHA Enterprise site key |
| `VITE_FIREBASE_APP_CHECK_DEBUG` | Defaults to `false`. The Debug Provider requires a development build and loopback hostname. |
| `VITE_LOCAL_API_BASE_URL` | Companion origin, normally `http://127.0.0.1:8000`. |

Vite exposes `VITE_` values to browsers. Keep standalone Gemini credentials, App Check debug tokens, and companion pairing tokens out of frontend build variables and Git.

### Local App Check debugging

1. Set `VITE_FIREBASE_APP_CHECK_DEBUG=true` locally and restart Vite.
2. In the browser console at `http://127.0.0.1:5173`, call `await (await import("/src/config/firebase.ts")).verifyFirebaseAppCheck()`.
3. Register the generated debug token privately in the Firebase Console under the web app’s App Check debug tokens. Reload and repeat the check.
4. Set the debug flag back to `false` and restart Vite after testing.

Production builds disable the Debug Provider and use reCAPTCHA Enterprise. See the [deployment guide](DEPLOYMENT.md) and [Firebase App Check documentation](https://firebase.google.com/docs/app-check/web/recaptcha-enterprise-provider).

## Other Firebase resources

The repository includes restrictive Firestore and Storage rules and emulator configuration. The hosted document workflow keeps case state in browser memory and uses local exports. Authentication screens are demos. See the [Firebase configuration index](../firebase/README.md).
