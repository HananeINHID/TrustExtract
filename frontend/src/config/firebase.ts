import { initializeApp, type FirebaseApp } from "firebase/app";
import { initializeAppCheck, ReCaptchaV3Provider, type AppCheck } from "firebase/app-check";

export type FirebaseClients = {
  app: FirebaseApp;
  appCheck: AppCheck | null;
};

function readConfig() {
  return {
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
    messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
    appId: import.meta.env.VITE_FIREBASE_APP_ID,
  };
}

export function isFirebaseConfigured(): boolean {
  const config = readConfig();
  return Boolean(config.apiKey && config.projectId && config.appId);
}

let cached: FirebaseClients | null = null;

export function getFirebaseClients(): FirebaseClients {
  if (!isFirebaseConfigured()) {
    throw new Error(
      "Firebase is not configured. Copy frontend/.env.example to frontend/.env after creating the shared Firebase project.",
    );
  }
  if (cached) {
    return cached;
  }
  const app = initializeApp(readConfig());
  let appCheck: AppCheck | null = null;
  const siteKey = import.meta.env.VITE_FIREBASE_APPCHECK_SITE_KEY;
  if (import.meta.env.DEV) {
    // Debug token must be registered in the Firebase console. Never commit the token.
    (self as Window & { FIREBASE_APPCHECK_DEBUG_TOKEN?: boolean }).FIREBASE_APPCHECK_DEBUG_TOKEN = true;
  }
  if (siteKey) {
    appCheck = initializeAppCheck(app, {
      provider: new ReCaptchaV3Provider(siteKey),
      isTokenAutoRefreshEnabled: true,
    });
  }
  cached = { app, appCheck };
  return cached;
}
