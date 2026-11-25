import { getAI, getGenerativeModel, GoogleAIBackend, InferenceMode } from "firebase/ai";
import { getFirebaseClients, isFirebaseConfigured } from "../config/firebase";
import { recordInferenceSource } from "./inferenceAudit";

export async function initializeOnDeviceModel(onProgress?: (value: number) => void): Promise<void> {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase AI Logic is not configured.");
  }
  const { app } = getFirebaseClients();
  const ai = getAI(app, { backend: new GoogleAIBackend() });
  const model = getGenerativeModel(ai, { mode: InferenceMode.ONLY_ON_DEVICE });
  await model.initializeDeviceModel((value) => onProgress?.(value));
}

export async function generateOnDevice(prompt: string): Promise<string> {
  if (!isFirebaseConfigured()) {
    throw new Error("Firebase AI Logic is not configured. On-device Gemini Nano is unavailable until then.");
  }
  const { app } = getFirebaseClients();
  const ai = getAI(app, { backend: new GoogleAIBackend() });
  const model = getGenerativeModel(ai, { mode: InferenceMode.ONLY_ON_DEVICE });
  const result = await model.generateContent(prompt);
  const rawSource = result.response.inferenceSource;
  const source = rawSource === "in_cloud" ? "IN_CLOUD" : "ON_DEVICE";
  recordInferenceSource(source, "ONLY_ON_DEVICE");
  if (source !== "ON_DEVICE") {
    throw new Error("On-device inference was expected. Refusing to treat a cloud result as local processing.");
  }
  return result.response.text();
}
