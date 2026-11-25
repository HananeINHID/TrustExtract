import type { ExtractionRequest } from "../types/contracts";

export class EgressBlockedError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "EgressBlockedError";
  }
}

export function assertCloudAllowed(payload: ExtractionRequest, containsRawConfidential: boolean): void {
  if (containsRawConfidential) {
    throw new EgressBlockedError(
      "Raw confidential content cannot be sent to cloud inference. Process it on-device only.",
    );
  }
  if (payload.privacy_review.status !== "approved") {
    throw new EgressBlockedError(
      "Cloud inference requires an explicit user privacy review with status=approved.",
    );
  }
  if (!payload.pseudonymized_text.trim()) {
    throw new EgressBlockedError("Empty payload cannot be sent to the cloud.");
  }
}
