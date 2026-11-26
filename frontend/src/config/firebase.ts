import { initializeApp, type FirebaseApp } from "firebase/app";
import type { AppCheck } from "firebase/app-check";

export type FirebaseClients = {
  app: FirebaseApp;
  appCheck: AppCheck | null;
};

const envNames = {
  apiKey: "VITE_FIREBASE_API_KEY",
  authDomain: "VITE_FIREBASE_AUTH_DOMAIN",
  projectId: "VITE_FIREBASE_PROJECT_ID",
  storageBucket: "VITE_FIREBASE_STORAGE_BUCKET",
  messagingSenderId: "VITE_FIREBASE_MESSAGING_SENDER_ID",
  appId: "VITE_FIREBASE_APP_ID",
} as const;

const config = Object.fromEntries(
  Object.entries(envNames).map(([key, envName]) => [key, import.meta.env[envName]?.trim()]),
);
const missingVariables = Object.entries(envNames)
  .filter(([key]) => !config[key])
  .map(([, envName]) => envName);

export function isFirebaseConfigured(): boolean {
  return missingVariables.length === 0;
}

let cached: FirebaseClients | undefined;

export function getFirebaseClients(): FirebaseClients {
  if (!isFirebaseConfigured()) {
    throw new Error(
      `Firebase is not configured. Set ${missingVariables.join(", ")} in frontend/.env.local.`,
    );
  }

  // The SDK also reuses the default app with identical options across hot reloads.
  cached ??= { app: initializeApp(config), appCheck: null };
  return cached;
}
