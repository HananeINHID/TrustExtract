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
  const keys = Object.keys(payload);
  if (keys.length !== ALLOWED_EGRESS_KEYS.size || keys.some(key => !ALLOWED_EGRESS_KEYS.has(key)) ||
      payload.schema_version !== "1.0" || typeof payload.document_id !== "string" || !payload.document_id.trim() ||
      !["employment_contract", "invoice", "cv"].includes(payload.document_type) ||
      !["fr", "en"].includes(payload.language)) {
    throw new EgressBlockedError("Incomplete or invalid V1 extraction payload.");
  }
  if (typeof payload.anonymized_text !== "string" || !payload.anonymized_text.trim()) {
    throw new EgressBlockedError("Empty payload cannot be sent to the cloud.");
  }
}
