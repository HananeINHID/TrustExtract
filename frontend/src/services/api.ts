import type { V1ExtractionRequest, ExtractionResponse, DocumentType, Language, DetectedEntity, DocumentSession } from "../types/contracts";
import { ALLOWED_EGRESS_KEYS } from "../types/contracts";

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

// ─── Egress Guard ──────────────────────────────────────────────────────
export class EgressBlockedError extends Error {
  constructor(msg: string) { super(msg); this.name = "EgressBlockedError"; }
}

/** Validates the outgoing payload has EXACTLY the 5 V1 fields — no originals ever. */
export function validateEgressPayload(payload: V1ExtractionRequest): void {
  const keys = Object.keys(payload);
  for (const k of keys) {
    if (!ALLOWED_EGRESS_KEYS.has(k)) {
      throw new EgressBlockedError(`Privacy guard: forbidden key "${k}" in cloud payload.`);
    }
  }
  if (!payload.anonymized_text.trim()) {
    throw new EgressBlockedError("Empty anonymized_text — nothing to send.");
  }
  if (payload.language !== "fr" && payload.language !== "en") {
    throw new EgressBlockedError(`Unsupported language: ${payload.language}. Only fr and en are accepted.`);
  }
}

// ─── Health check ──────────────────────────────────────────────────────
export async function fetchHealth(): Promise<{ status: string; gemini_configured: boolean }> {
  const res = await fetch(`${BASE_URL}/health`);
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json() as Promise<{ status: string; gemini_configured: boolean }>;
}

// ─── V1 Cloud extraction ───────────────────────────────────────────────
export async function extractDocument(
  session: DocumentSession,
  approved: boolean,
): Promise<ExtractionResponse> {
  if (!approved) {
    throw new EgressBlockedError("User approval is required before transmitting to cloud AI.");
  }

  const payload: V1ExtractionRequest = {
    schema_version: "1.0",
    document_id: session.documentId,
    document_type: session.documentType,
    language: session.language,
    anonymized_text: session.pseudonymizedText,
  };

  validateEgressPayload(payload);

  const res = await fetch(`${BASE_URL}/api/v1/extract`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json() as ExtractionResponse;
  if (!res.ok) {
    const detail = (body as { detail?: string }).detail ?? "Extraction failed";
    throw new Error(detail);
  }
  return body;
}

// ─── Mock pipeline ────────────────────────────────────────────────────
const MOCK_DELAY = (ms: number) => new Promise(r => setTimeout(r, ms));

function makeMockSession(
  documentId: string,
  documentType: DocumentType,
  language: Language,
  originalText: string,
  entities: DetectedEntity[],
  pseudonymizedText: string,
): DocumentSession {
  const mapping: Record<string, string> = {};
  for (const e of entities) mapping[e.pseudonym] = e.originalValue;
  return {
    sessionId: `mock_${Date.now()}`,
    documentId,
    documentType,
    language,
    originalText,
    pseudonymizedText,
    entities,
    mappingTable: mapping,
    userApproved: false,
    approvalInvalidated: false,
  };
}

export const MOCK_SESSIONS: Record<string, () => DocumentSession> = {
  "HYBRID_DEV_FR_CONTRACT_001": () => makeMockSession(
    "HYBRID_DEV_FR_CONTRACT_001",
    "employment_contract",
    "fr",
    // Original text — stays local
    "CONTRAT DE TRAVAIL À DURÉE INDÉTERMINÉE\n\nEntre la société Dupont & Associés SAS, représentée par M. Jean-Marc Dupont, et\nMme Sophie Martin, née le 12 mars 1988, demeurant au 7 rue des Lilas, 75011 Paris.\n\nDate d'entrée : 1er février 2024\nPoste : Responsable marketing senior\nSalaire brut mensuel : 4 200 € par mois\nNuméro de sécurité sociale : 2 88 03 75 014 042 17",
    // Entities
    [
      { id: "e1", category: "COMPANY",   originalValue: "Dupont & Associés SAS", pseudonym: "[COMPANY_1]", startOffset: 44, endOffset: 65, source: "rule" },
      { id: "e2", category: "GIVENNAME", originalValue: "Jean-Marc",             pseudonym: "[GIVENNAME_1]", startOffset: 85, endOffset: 94, source: "ner" },
      { id: "e3", category: "SURNAME",   originalValue: "Dupont",                pseudonym: "[SURNAME_1]", startOffset: 95, endOffset: 101, source: "ner" },
      { id: "e4", category: "GIVENNAME", originalValue: "Sophie",                pseudonym: "[GIVENNAME_2]", startOffset: 107, endOffset: 113, source: "ner" },
      { id: "e5", category: "SURNAME",   originalValue: "Martin",                pseudonym: "[SURNAME_2]", startOffset: 114, endOffset: 120, source: "ner" },
      { id: "e6", category: "DATE",      originalValue: "12 mars 1988",          pseudonym: "[DATE_1]", startOffset: 131, endOffset: 143, source: "ner" },
      { id: "e7", category: "STREET",    originalValue: "7 rue des Lilas",       pseudonym: "[STREET_1]", startOffset: 157, endOffset: 173, source: "ner" },
      { id: "e8", category: "ZIPCODE",   originalValue: "75011",                 pseudonym: "[ZIPCODE_1]", startOffset: 175, endOffset: 180, source: "ner" },
      { id: "e9", category: "CITY",      originalValue: "Paris",                 pseudonym: "[CITY_1]", startOffset: 181, endOffset: 186, source: "ner" },
      { id: "e10", category: "DATE",     originalValue: "1er février 2024",      pseudonym: "[DATE_2]", startOffset: 201, endOffset: 217, source: "ner" },
      { id: "e11", category: "SALARY",   originalValue: "4 200 €",               pseudonym: "[SALARY_1]", startOffset: 263, endOffset: 270, source: "rule" },
      { id: "e12", category: "SOCIALNUM", originalValue: "2 88 03 75 014 042 17", pseudonym: "[SOCIALNUM_1]", startOffset: 311, endOffset: 332, source: "ner" },
    ],
    "CONTRAT DE TRAVAIL À DURÉE INDÉTERMINÉE\n\nEntre la société [COMPANY_1], représentée par M. [GIVENNAME_1] [SURNAME_1], et\nMme [GIVENNAME_2] [SURNAME_2], née le [DATE_1], demeurant au [STREET_1], [ZIPCODE_1] [CITY_1].\n\nDate d'entrée : [DATE_2]\nPoste : Responsable marketing senior\nSalaire brut mensuel : [SALARY_1] par mois\nNuméro de sécurité sociale : [SOCIALNUM_1]",
  ),
  "HYBRID_DEV_EN_CV_001": () => makeMockSession(
    "HYBRID_DEV_EN_CV_001",
    "cv",
    "en",
    "CURRICULUM VITAE\n\nAlice Chen\nalice.chen@gmail.com | +1 (555) 234-5678\n15 Oak Avenue, San Francisco, CA 94102\n\nEDUCATION\nBSc Computer Science — Stanford University (2019)\n\nSKILLS\nPython, TypeScript, Machine Learning, NLP\n\nLANGUAGES\nEnglish (native), Mandarin (fluent), French (intermediate)",
    [
      { id: "e1", category: "GIVENNAME",   originalValue: "Alice",          pseudonym: "[GIVENNAME_1]", startOffset: 17, endOffset: 22, source: "ner" },
      { id: "e2", category: "SURNAME",     originalValue: "Chen",           pseudonym: "[SURNAME_1]", startOffset: 23, endOffset: 27, source: "ner" },
      { id: "e3", category: "EMAIL",       originalValue: "alice.chen@gmail.com", pseudonym: "[EMAIL_1]", startOffset: 28, endOffset: 48, source: "rule" },
      { id: "e4", category: "TELEPHONENUM", originalValue: "+1 (555) 234-5678", pseudonym: "[TELEPHONENUM_1]", startOffset: 51, endOffset: 68, source: "rule" },
      { id: "e5", category: "BUILDINGNUM", originalValue: "15",             pseudonym: "[BUILDINGNUM_1]", startOffset: 69, endOffset: 71, source: "ner" },
      { id: "e6", category: "STREET",      originalValue: "Oak Avenue",     pseudonym: "[STREET_1]", startOffset: 72, endOffset: 82, source: "ner" },
      { id: "e7", category: "CITY",        originalValue: "San Francisco",  pseudonym: "[CITY_1]", startOffset: 84, endOffset: 97, source: "ner" },
      { id: "e8", category: "ZIPCODE",     originalValue: "94102",          pseudonym: "[ZIPCODE_1]", startOffset: 102, endOffset: 107, source: "ner" },
      { id: "e9", category: "DATE",        originalValue: "2019",           pseudonym: "[DATE_1]", startOffset: 165, endOffset: 169, source: "ner" },
    ],
    "CURRICULUM VITAE\n\n[GIVENNAME_1] [SURNAME_1]\n[EMAIL_1] | [TELEPHONENUM_1]\n[BUILDINGNUM_1] [STREET_1], [CITY_1], CA [ZIPCODE_1]\n\nEDUCATION\nBSc Computer Science — Stanford University ([DATE_1])\n\nSKILLS\nPython, TypeScript, Machine Learning, NLP\n\nLANGUAGES\nEnglish (native), Mandarin (fluent), French (intermediate)",
  ),
};

export async function runMockPipeline(
  fixtureId: string,
  onStage: (s: string) => void,
): Promise<DocumentSession> {
  const builder = MOCK_SESSIONS[fixtureId];
  if (!builder) throw new Error(`Unknown fixture ID: ${fixtureId}`);
  onStage("importing"); await MOCK_DELAY(600);
  onStage("extracting_text"); await MOCK_DELAY(500);
  onStage("detecting_entities"); await MOCK_DELAY(900);
  onStage("pseudonymizing"); await MOCK_DELAY(500);
  onStage("awaiting_approval");
  return builder();
}

export const MOCK_CLOUD_RESPONSES: Record<string, ExtractionResponse> = {
  "HYBRID_DEV_FR_CONTRACT_001": {
    document_id: "HYBRID_DEV_FR_CONTRACT_001",
    status: "success",
    document_type: "employment_contract",
    extracted_fields: {
      employee_name: "[GIVENNAME_2] [SURNAME_2]",
      employer_name: "[COMPANY_1]",
      start_date: "[DATE_2]",
      position: "Responsable marketing senior",
      gross_monthly_salary: "[SALARY_1]",
      social_security_number: "[SOCIALNUM_1]",
      work_location: "[STREET_1], [ZIPCODE_1] [CITY_1]",
      contract_type: "CDI",
    },
    warnings: [],
    inference_source: "academic_gemini_api",
  },
  "HYBRID_DEV_EN_CV_001": {
    document_id: "HYBRID_DEV_EN_CV_001",
    status: "success",
    document_type: "cv",
    extracted_fields: {
      full_name: "[GIVENNAME_1] [SURNAME_1]",
      email: "[EMAIL_1]",
      phone: "[TELEPHONENUM_1]",
      address: "[BUILDINGNUM_1] [STREET_1], [CITY_1], CA [ZIPCODE_1]",
      education: [
        { degree: "BSc Computer Science", institution: "Stanford University", graduation_year: "[DATE_1]" }
      ],
      skills: ["Python", "TypeScript", "Machine Learning", "NLP"],
      languages: ["English (native)", "Mandarin (fluent)", "French (intermediate)"],
    },
    warnings: [],
    inference_source: "academic_gemini_api",
  },
};

export async function runMockCloudExtraction(session: DocumentSession): Promise<ExtractionResponse> {
  await MOCK_DELAY(1200);
  const response = MOCK_CLOUD_RESPONSES[session.documentId];
  if (!response) {
    return {
      document_id: session.documentId,
      status: "error",
      document_type: session.documentType,
      extracted_fields: {},
      warnings: ["No mock response for this fixture."],
      inference_source: null,
    };
  }
  return response;
}

/** Reconstruct original values from pseudonymized extracted_fields. Local only. */
export function reconstructValues(
  extractedFields: Record<string, import("../types/contracts").JsonValue>,
  mappingTable: Record<string, string>,
): Record<string, import("../types/contracts").JsonValue> {
  function recReplace(val: import("../types/contracts").JsonValue): import("../types/contracts").JsonValue {
    if (typeof val === "string") {
      let result = val;
      for (const [pseudo, original] of Object.entries(mappingTable)) {
        result = result.replaceAll(pseudo, original);
      }
      return result;
    }
    if (Array.isArray(val)) return val.map(recReplace);
    if (val !== null && typeof val === "object") {
      const out: Record<string, import("../types/contracts").JsonValue> = {};
      for (const [k, v] of Object.entries(val)) out[k] = recReplace(v);
      return out;
    }
    return val;
  }
  const out: Record<string, import("../types/contracts").JsonValue> = {};
  for (const [k, v] of Object.entries(extractedFields)) out[k] = recReplace(v);
  return out;
}
