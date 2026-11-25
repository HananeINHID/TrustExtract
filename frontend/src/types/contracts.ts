export type PrivacyReviewStatus = "approved" | "rejected" | "pending";

export interface ExtractionRequest {
  document_id: string;
  document_type: string;
  language: string;
  pseudonymized_text: string;
  privacy_review: {
    status: PrivacyReviewStatus;
    detected_entities_count: number;
    reviewed_at?: string;
  };
  requested_fields: string[];
}

export interface ExtractionResponse {
  document_id: string;
  status: "success" | "partial" | "error";
  document_type: string;
  extracted_fields: Record<string, string | number | boolean | null>;
  warnings: string[];
  inference_source?:
    | "academic_gemini_api"
    | "firebase_ai_on_device"
    | "firebase_ai_in_cloud"
    | "unavailable";
}

export type InferenceSource = "ON_DEVICE" | "IN_CLOUD" | "UNAVAILABLE";
