
 // V1 Cloud API Contract — matches cloud-ai/app/schemas/request.py and response.py exactly.
 // Do NOT add fields. Do NOT send original_text, mapping, entities, original_values, or privacy_mask.

export type DocumentType = "employment_contract" | "invoice" | "cv";
export type Language = "fr" | "en";

/** Exactly the 5 fields accepted by POST /api/v1/extract. No extras allowed. */
export interface V1ExtractionRequest {
  schema_version: "1.0";
  document_id: string;
  document_type: DocumentType;
  language: Language;
  anonymized_text: string;
}

/** Recursive JSON value — matches cloud-ai dict[str, JsonValue]. */
export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue };

export interface ExtractionResponse {
  document_id: string;
  status: "success" | "partial" | "error";
  document_type: DocumentType;
  extracted_fields: Record<string, JsonValue>;
  warnings: string[];
  inference_source:
    | "academic_gemini_api"
    | "firebase_ai_on_device"
    | "firebase_ai_in_cloud"
    | null;
}

export type InferenceSource = "ON_DEVICE" | "IN_CLOUD" | "UNAVAILABLE";

// ─── V1 Pseudonym Categories ──────────────────────────────────────────
// 19 NER + 3 rule-based = 22 total
export const NER_CATEGORIES = [
  "AGE", "BUILDINGNUM", "CITY", "CREDITCARDNUMBER", "DATE",
  "DRIVERLICENSENUM", "EMAIL", "GENDER", "GIVENNAME", "IDCARDNUM",
  "PASSPORTNUM", "SEX", "SOCIALNUM", "STREET", "SURNAME",
  "TAXNUM", "TELEPHONENUM", "TITLE", "ZIPCODE",
] as const;

export const RULE_CATEGORIES = ["COMPANY", "SALARY", "AMOUNT"] as const;

export type NerCategory = typeof NER_CATEGORIES[number];
export type RuleCategory = typeof RULE_CATEGORIES[number];

// URL is included because the existing Python detector can return this category.
export type PseudonymCategory = NerCategory | RuleCategory | "URL";

// ─── Local pipeline types ──────────────────────────────────────────────

export interface DetectedEntity {
  id: string;
  category: PseudonymCategory;
  originalValue: string;
  pseudonym: string;
  startOffset: number;
  endOffset: number;
  source: "ner" | "rule" | "manual";
}

export interface DocumentSession {
  sessionId: string;
  documentId: string;
  documentType: DocumentType;
  language: Language;

  // Local sensitive data — NEVER send these fields to cloud.
  originalText: string;
  pseudonymizedText: string;
  entities: DetectedEntity[];
  mappingTable: Record<string, string>;

  // Approval and revision management.
  revision: number;
  origin: "fixture" | "local";
  approval: {
    revision: number;
    payload: V1ExtractionRequest;
    approvedAt: string;
  } | null;
  approvalInvalidated: boolean;

  // Python local processing information.
  downloadUrl?: string;
  processingMode?: "local" | "mock";
}

export type PipelineStage =
  | "idle"
  | "importing"
  | "extracting_text"
  | "detecting_entities"
  | "pseudonymizing"
  | "awaiting_approval"
  | "transmitting"
  | "extracting_structured"
  | "reconstructing"
  | "complete"
  | "error";

export interface PipelineState {
  stage: PipelineStage;
  session: DocumentSession | null;
  cloudResponse: ExtractionResponse | null;
  error: string | null;
  mode: "mock" | "real";
}

// ─── Mock fixture IDs ─────────────────────────────────────────────────
export const MOCK_FIXTURE_IDS = {
  FR_CONTRACT: "HYBRID_DEV_FR_CONTRACT_001",
  EN_CV: "HYBRID_DEV_EN_CV_001",
} as const;

// ─── Privacy egress contract ──────────────────────────────────────────
// Keys allowed in the outgoing cloud payload — strictly 5 fields.
export const ALLOWED_EGRESS_KEYS = new Set<string>([
  "schema_version",
  "document_id",
  "document_type",
  "language",
  "anonymized_text",
]);
