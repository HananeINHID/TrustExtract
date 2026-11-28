
import { initializeApp, type FirebaseApp } from "firebase/app";
import {
  getToken,
  initializeAppCheck,
  ReCaptchaEnterpriseProvider,
  type AppCheck,
} from "firebase/app-check";
import {
  getAI,
  GoogleAIBackend,
  type AI,
} from "firebase/ai";

export type FirebaseClients = {
  app: FirebaseApp;
  appCheck: AppCheck;
};

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY?.trim(),
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN?.trim(),
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID?.trim(),
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET?.trim(),
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID?.trim(),
  appId: import.meta.env.VITE_FIREBASE_APP_ID?.trim(),
};

const siteKey = import.meta.env.VITE_FIREBASE_APP_CHECK_SITE_KEY?.trim();

const missingVariables = [
  ["VITE_FIREBASE_API_KEY", config.apiKey],
  ["VITE_FIREBASE_AUTH_DOMAIN", config.authDomain],
  ["VITE_FIREBASE_PROJECT_ID", config.projectId],
  ["VITE_FIREBASE_STORAGE_BUCKET", config.storageBucket],
  ["VITE_FIREBASE_MESSAGING_SENDER_ID", config.messagingSenderId],
  ["VITE_FIREBASE_APP_ID", config.appId],
  ["VITE_FIREBASE_APP_CHECK_SITE_KEY", siteKey],
]
  .filter(([, value]) => !value)
  .map(([name]) => name);

export function isFirebaseConfigured(): boolean {
  return missingVariables.length === 0;
}

let cached: FirebaseClients | undefined;

/** Obtain the Firebase app only after App Check has been activated. */
export function getFirebaseClients(): FirebaseClients {
  if (!siteKey || !isFirebaseConfigured()) {
    throw new Error(
      `Firebase is not configured. Set ${missingVariables.join(", ")} in frontend/.env.local.`,
    );
  }

  if (cached) return cached;

  if (
    import.meta.env.DEV &&
    import.meta.env.VITE_FIREBASE_APP_CHECK_DEBUG === "true"
  ) {
    const loopbackHosts = ["localhost", "127.0.0.1", "[::1]"];

    if (!loopbackHosts.includes(window.location.hostname)) {
      throw new Error(
        "Firebase App Check debug mode requires a loopback address.",
      );
    }

    // Firebase generates and stores its debug token in this browser.
    (self as typeof self & {
      FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean;
    }).FIREBASE_APPCHECK_DEBUG_TOKEN = true;
  }

  const app = initializeApp(config);

  const appCheck = initializeAppCheck(app, {
    provider: new ReCaptchaEnterpriseProvider(siteKey),
    isTokenAutoRefreshEnabled: true,
  });

  cached = { app, appCheck };

  return cached;
}

let cachedAI: AI | undefined;

/**
 * Initialize Firebase AI Logic with the Gemini Developer API.
 * App Check is initialized first through getFirebaseClients().
 */
export function getFirebaseAI(): AI {
  if (cachedAI) return cachedAI;

  const { app } = getFirebaseClients();

  cachedAI = getAI(app, {
    backend: new GoogleAIBackend(),
  });

  return cachedAI;
}

/** DevTools-only probe for Firebase App Check. */
export async function verifyFirebaseAppCheck(): Promise<string> {
  if (import.meta.env.DEV) {
    try {
      await getToken(getFirebaseClients().appCheck, true);

      return "Firebase App Check verification succeeded.";
    } catch {
      return "Firebase App Check verification failed. Check local configuration and debug-token registration.";
    }
  }

  return "Firebase App Check verification is available only in development.";
}
