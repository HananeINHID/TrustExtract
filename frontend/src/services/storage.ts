import { getStorage, type FirebaseStorage } from "firebase/storage";
import { getFirebaseClients, isFirebaseConfigured } from "../config/firebase";

export function getStorageClient(): FirebaseStorage {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase Storage is not configured.");
  }
  return getStorage(getFirebaseClients().app);
}
