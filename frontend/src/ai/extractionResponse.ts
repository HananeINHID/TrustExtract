import type { DocumentType, ExtractionResponse, JsonValue, V1ExtractionRequest } from "../types/contracts";
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";
import { V1_TOKEN } from "../privacy/reviewSpans";

type FieldKind = "string" | "integer" | "number" | "boolean" | "list" | "date" | "year";

// V1 field names and types mirror the academic extraction models.
const fields: Record<DocumentType, Record<string, FieldKind>> = {
  employment_contract: {
    employee: "string", employer: "string", position: "string", department: "string",
    start_date: "date", end_date: "date", duration_months: "integer", contract_type: "string",
    gross_monthly_salary: "string", currency: "string", work_location: "string",
    remote_work: "boolean", trial_period_weeks: "integer", weekly_hours: "number", governing_law: "string",
  },
  invoice: {
    invoice_number: "string", issue_date: "date", due_date: "date", issuer: "string", recipient: "string",
    total_amount_excl_tax: "string", total_amount_incl_tax: "string", tax_rate_percent: "number",
    currency: "string", service_description: "string", payment_method: "string",
  },
  cv: {
    candidate: "string", email: "string", phone: "string", location: "string", current_title: "string",
    total_experience_years: "number", skills: "list", languages: "list", highest_degree: "string",
    field_of_study: "string", graduation_year: "year",
  },
};

// Keep diagnostics under application control instead of displaying arbitrary model prose.
const warningsByCode = {
  AMBIGUOUS_SOURCE: "AMBIGUOUS_SOURCE: Some source information is ambiguous.",
  INCOMPLETE_SOURCE: "INCOMPLETE_SOURCE: Some source information is missing.",
};

const person = ["GIVENNAME", "SURNAME", "TITLE"];
const company = ["COMPANY", "GIVENNAME", "SURNAME"];
const money = ["AMOUNT", "SALARY"];
const location = ["CITY", "STREET", "ZIPCODE"];
const expectedCategories: Record<string, string[]> = {
  employee: person, candidate: person, employer: company, issuer: company, recipient: company,
  gross_monthly_salary: money, total_amount_excl_tax: money, total_amount_incl_tax: money,
  email: ["EMAIL"], phone: ["TELEPHONENUM"], work_location: location, location,
};
const categories = new Set<string>([...NER_CATEGORIES, ...RULE_CATEGORIES]);
const legacyPrefixes = [...categories, "PERSON", "ORG", "LOC", "LOCATION", "PHONE", "ADDRESS", "ID", "IBAN"];
const malformedToken = new RegExp(
  String.raw`\b(?:${legacyPrefixes.join("|")})\s*_\s*\d+\b|\[\s*[A-Z][A-Z0-9]*\s*_\s*\d*`,
  "i",
);

export const extractionInstructions: Record<DocumentType, string> = {
  employment_contract: "Extract the employment contract. Distinguish start and end dates from signature dates. Use null for an unspecified end date, duration, or remote-work policy. Use stated monthly gross salary and copy salary placeholders.",
  invoice: "Extract the invoice. Distinguish issue and due dates, issuer and recipient, and totals before and after tax. Return plainly visible amounts as strings. Use numeric tax percentages only when explicitly stated.",
  cv: "Extract the CV. Preserve composite name placeholders, listed skills and languages, and the highest degree. Use the stated four-digit graduation year as an integer (1900 to 2100), its exact DATE placeholder, or null. Never use an unrelated four-digit number.",
};

function fieldSchema(kind: FieldKind) {
  if (kind === "list") return { type: "array", items: { type: "string" } };
  if (kind === "year") return { anyOf: [{ type: "integer", minimum: 1900, maximum: 2100 }, { type: "string" }, { type: "null" }] };
  return { type: [kind === "date" ? "string" : kind, "null"] };
}

export function extractionSchema(type: DocumentType) {
  return {
    type: "object",
    additionalProperties: false,
    required: ["status", "extracted_fields", "warnings"],
    properties: {
      status: { type: "string", enum: ["success", "partial"] },
      warnings: { type: "array", items: { type: "string", enum: Object.keys(warningsByCode) } },
      extracted_fields: {
        type: "object", additionalProperties: false, required: Object.keys(fields[type]),
        properties: Object.fromEntries(Object.entries(fields[type]).map(([field, kind]) => [field, fieldSchema(kind)])),
      },
    },
  };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function invalidResponse(): never {
  throw new Error("Firebase AI Logic returned an invalid structured extraction. Please retry.");
}

function isValidField(value: unknown, kind: FieldKind): value is JsonValue {
  if (kind === "list") return Array.isArray(value) && value.every(item => typeof item === "string");
  if (value === null) return true;
  if (kind === "integer") return typeof value === "number" && Number.isSafeInteger(value);
  if (kind === "number") return typeof value === "number" && Number.isFinite(value);
  if (kind === "year") return typeof value === "string" ||
    (typeof value === "number" && Number.isInteger(value) && value >= 1900 && value <= 2100);
  return typeof value === (kind === "date" ? "string" : kind);
}

function placeholderProblem(value: string, source: Set<string>, expected?: string[]): string | undefined {
  if (malformedToken.test(value.replace(V1_TOKEN, ""))) return "MALFORMED_PLACEHOLDER";
  for (const [token] of value.matchAll(V1_TOKEN)) {
    const category = token.slice(1, token.indexOf("_"));
    if (!categories.has(category)) return "UNKNOWN_CATEGORY";
    if (!source.has(token)) return "PLACEHOLDER_NOT_IN_SOURCE";
    if (expected && !expected.includes(category)) return "INCOMPATIBLE_CATEGORY";
  }
}

export function parseExtraction(text: string, payload: V1ExtractionRequest): ExtractionResponse {
  let data: unknown;
  try {
    data = JSON.parse(text) as unknown;
  } catch {
    throw new Error("Firebase AI Logic returned invalid JSON. Please retry.");
  }
  if (!isObject(data) || Object.keys(data).length !== 3 || !isObject(data.extracted_fields) ||
      (data.status !== "success" && data.status !== "partial") || !Array.isArray(data.warnings) ||
      !data.warnings.every(code => typeof code === "string" && Object.hasOwn(warningsByCode, code))) {
    invalidResponse();
  }
  const schema = fields[payload.document_type];
  const keys = Object.keys(data.extracted_fields);
  if (keys.length === 0 || keys.some(key => !Object.hasOwn(schema, key))) invalidResponse();

  const sourceTokens = new Set([...payload.anonymized_text.matchAll(V1_TOKEN)].map(([token]) => token));
  const warnings = new Set<string>(data.warnings.map(code => warningsByCode[code as keyof typeof warningsByCode]));
  const extracted_fields: Record<string, JsonValue> = {};
  for (const [field, kind] of Object.entries(schema)) {
    const value = Object.hasOwn(data.extracted_fields, field)
      ? data.extracted_fields[field]
      : kind === "list" ? [] : null;
    if (!isValidField(value, kind)) invalidResponse();
    const expected = kind === "date" || kind === "year" ? ["DATE"] : expectedCategories[field];
    const safeText = (textValue: string) => {
      const problem = placeholderProblem(textValue, sourceTokens, expected);
      if (problem) {
        warnings.add(problem + ": Removed an invalid placeholder from " + field + ".");
        return false;
      }
      if ((kind === "date" || kind === "year") && !/^\[DATE_[1-9]\d*\]$/.test(textValue)) {
        const date = /^\d{4}-\d{2}-\d{2}$/.test(textValue) ? Date.parse(textValue) : NaN;
        if (kind === "year" || !Number.isFinite(date) || new Date(date).toISOString().slice(0, 10) !== textValue) {
          warnings.add("INVALID_DATE: Removed an invalid date from " + field + ".");
          return false;
        }
      }
      return true;
    };
    extracted_fields[field] = Array.isArray(value)
      ? (value as string[]).filter(safeText)
      : typeof value === "string" && !safeText(value) ? null : value;
  }
  if (Object.values(extracted_fields).every(value => value === null || (Array.isArray(value) && value.length === 0))) {
    warnings.add("EMPTY_EXTRACTION: No usable fields were extracted.");
  }
  return {
    document_id: payload.document_id,
    document_type: payload.document_type,
    status: data.status === "partial" || warnings.size ? "partial" : "success",
    extracted_fields, warnings: [...warnings],
    inference_source: "firebase_ai_in_cloud",
  };
}
