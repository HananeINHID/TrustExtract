import { getFirestore, type Firestore } from "firebase/firestore";
import { getFirebaseClients, isFirebaseConfigured } from "../config/firebase";

export function getDb(): Firestore {
  if (!isFirebaseConfigured()) {
    throw new Error("Cloud Firestore is not configured.");
  }
  return getFirestore(getFirebaseClients().app);
}
