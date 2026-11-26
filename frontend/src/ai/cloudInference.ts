import { getAI, getGenerativeModel, GoogleAIBackend, InferenceMode } from "firebase/ai";
import { getFirebaseClients, isFirebaseConfigured } from "../config/firebase";
import type { V1ExtractionRequest as ExtractionRequest } from "../types/contracts";
import { assertCloudAllowed } from "../privacy/egressGuard";
import { recordInferenceSource } from "./inferenceAudit";

export async function generateInCloud(payload: ExtractionRequest, containsRawConfidential: boolean): Promise<string> {
  assertCloudAllowed(payload, containsRawConfidential);
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase AI Logic is not configured.");
  }
  const { app } = getFirebaseClients();
  const ai = getAI(app, { backend: new GoogleAIBackend() });
  const model = getGenerativeModel(ai, { mode: InferenceMode.ONLY_IN_CLOUD });
  const result = await model.generateContent(payload.anonymized_text);
  recordInferenceSource("IN_CLOUD", "ONLY_IN_CLOUD");
  return result.response.text();
}
