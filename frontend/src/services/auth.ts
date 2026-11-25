import { getAuth, type Auth } from "firebase/auth";
import { getFirebaseClients, isFirebaseConfigured } from "../config/firebase";

export function getAuthClient(): Auth {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase Authentication is not configured.");
  }
  return getAuth(getFirebaseClients().app);
}
