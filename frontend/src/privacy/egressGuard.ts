import type { V1ExtractionRequest } from "../types/contracts";
import { ALLOWED_EGRESS_KEYS } from "../types/contracts";

export class EgressBlockedError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "EgressBlockedError";
  }
}

/**
 * Validates an outgoing V1 payload.
 * - Only the 5 allowed keys are permitted.
 * - The anonymized_text must be non-empty.
 * - Approval is enforced at the call site using the approved preview, outside the V1 payload.
 */
export function assertCloudAllowed(payload: V1ExtractionRequest, containsRawConfidential: boolean): void {
  if (containsRawConfidential) {
    throw new EgressBlockedError(
      "Raw confidential content cannot be sent to cloud inference. Process it on-device only.",
    );
  }
  for (const k of Object.keys(payload)) {
    if (!ALLOWED_EGRESS_KEYS.has(k)) {
      throw new EgressBlockedError(`Privacy guard: forbidden key "${k}" in cloud payload.`);
    }
  }
  if (!payload.anonymized_text.trim()) {
    throw new EgressBlockedError("Empty payload cannot be sent to the cloud.");
  }
}
