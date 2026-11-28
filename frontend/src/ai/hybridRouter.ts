import type { V1ExtractionRequest as ExtractionRequest } from "../types/contracts";
import { generateInCloud } from "./cloudInference";
import { generateOnDevice } from "./localInference";
import { recordInferenceSource } from "./inferenceAudit";

/**
 * Privacy-first router.
 *
 * PREFER_ON_DEVICE is intentionally not used for raw documents: Firebase would
 * fall back to cloud if Gemini Nano is unavailable. Confidential raw text must
 * fail closed instead.
 */
export async function routeInference(options: {
  promptOrPayload: string | ExtractionRequest;
  containsRawConfidential: boolean;
  userApprovedCloud: boolean;
}): Promise<{ text: string; intended: "on-device" | "in-cloud" }> {
  const { promptOrPayload, containsRawConfidential, userApprovedCloud } = options;

  if (containsRawConfidential) {
    if (typeof promptOrPayload !== "string") {
      throw new Error("Raw confidential documents must be processed as local text, never as a cloud payload.");
    }
    try {
      const text = await generateOnDevice(promptOrPayload);
      return { text, intended: "on-device" };
    } catch (error) {
      recordInferenceSource("UNAVAILABLE", "ONLY_ON_DEVICE");
      throw new Error(
        `On-device model unavailable. Cloud fallback is blocked for confidential content. ${String(error)}`,
      );
    }
  }

  if (!userApprovedCloud || typeof promptOrPayload === "string") {
    throw new Error("Cloud inference requires an approved ExtractionRequest payload.");
  }

  const response = await generateInCloud(promptOrPayload, false);
  return { text: JSON.stringify(response), intended: "in-cloud" };
}
