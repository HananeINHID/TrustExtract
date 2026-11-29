/**
 * Local AI API Adapter
 *
 * Connects the React frontend to the FastAPI local anonymization backend.
 * Implements the LocalDocumentProcessor interface expected by PipelineContext.
 *
 * The adapter:
 * - Sends PDFs to POST /api/v1/anonymize via multipart/form-data.
 * - Converts the FastAPI response into the { originalText, spans } format
 *   that PipelineContext.localProcessor expects.
 * - Stores the session metadata (downloadUrl, sessionId, mappingTable) so it
 *   can be attached to the DocumentSession after processing.
 * - Rejects non-PDF files before any network request.
 *
 * No original document content is ever sent to Firebase or any cloud service.
 */

import type { LocalDocumentInput, LocalDocumentProcessor } from "./localDocuments";
import { UnsupportedLocalFileError } from "./localDocuments";
import type { SensitiveSpan } from "../privacy/reviewSpans";
import type { PseudonymCategory } from "../types/contracts";

const LOCAL_API_BASE = import.meta.env.VITE_LOCAL_API_BASE_URL
  ?? import.meta.env.VITE_API_BASE_URL
  ?? "http://127.0.0.1:8000";

function localApiUrl(path: string): string {
  const base = new URL(LOCAL_API_BASE);
  if (
    !["http:", "https:"].includes(base.protocol) ||
    !["localhost", "127.0.0.1", "[::1]"].includes(base.hostname) ||
    base.username || base.password
  ) {
    throw new Error("Local AI requires a loopback API URL.");
  }
  return `${base.origin}${base.pathname.replace(/\/$/, "")}${path}`;
}

// ─── FastAPI response shape ────────────────────────────────────────────

interface FastApiEntity {
  category: string;
  originalValue: string;
  pseudonym: string;
  startOffset: number;
  endOffset: number;
}

interface FastApiAnonymizeResponse {
  sessionId: string;
  originalText: string;
  pseudonymizedText: string;
  entities: FastApiEntity[];
  mappingTable: Record<string, string>;
  downloadUrl: string;
}

// ─── Shared session metadata ───────────────────────────────────────────
// After the localProcessor resolves, PipelineContext builds a DocumentSession.
// We store the extra metadata from the FastAPI response here so it can be
// attached to the session by PipelineContext (via getLastLocalResult).

export interface LocalApiResult {
  sessionId: string;
  downloadUrl: string;
  mappingTable: Record<string, string>;
  pseudonymizedText: string;
}

let _lastResult: LocalApiResult | null = null;

/** Retrieve and clear the metadata from the most recent local API call. */
export function getLastLocalResult(): LocalApiResult | null {
  const result = _lastResult;
  _lastResult = null;
  return result;
}

// ─── Health check ──────────────────────────────────────────────────────

export async function checkLocalApiHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const timeout = AbortSignal.timeout(3000);
    const res = await fetch(localApiUrl("/health"), {
      redirect: "error",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    if (!res.ok) return false;
    const body = await res.json();
    return body?.status === "ok";
  } catch {
    return false;
  }
}

// ─── Processor implementation ──────────────────────────────────────────

function mapCategory(raw: string): PseudonymCategory {
  // The Python model may return categories that the frontend contract accepts.
  // Pass them through; unknown categories fall back to a safe default grouping
  // but we let them through as-is since PseudonymCategory includes all NER +
  // RULE categories plus URL.
  return raw as PseudonymCategory;
}

export const localApiProcessor: LocalDocumentProcessor = async (
  input: LocalDocumentInput,
  signal: AbortSignal,
): Promise<{ originalText: string; spans: readonly SensitiveSpan[] }> => {
  // ── 1. Reject non-PDF files ──────────────────────────────────────────
  const fileName = input.file.name.toLowerCase();
  if (!fileName.endsWith(".pdf")) {
    throw new UnsupportedLocalFileError(
      "Le traitement local prend actuellement en charge uniquement les fichiers PDF. " +
      "Local processing currently supports PDF files only."
    );
  }

  const anonymizeUrl = localApiUrl("/api/v1/anonymize");

  // ── 2. Build multipart/form-data ─────────────────────────────────────
  const formData = new FormData();
  formData.append("file", input.file);

  // ── 3. Send to FastAPI ───────────────────────────────────────────────
  let res: Response;
  try {
    res = await fetch(anonymizeUrl, {
      method: "POST",
      redirect: "error",
      body: formData,
      signal,
    });
  } catch (err) {
    if (signal.aborted) throw err;
    throw new Error(
      "Impossible de joindre l'API locale. Vérifiez que le serveur FastAPI est démarré sur " +
      `${LOCAL_API_BASE}. / Could not reach the local API. Make sure the FastAPI server is running.`
    );
  }

  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(
      `L'API locale a retourné une erreur (HTTP ${res.status}). ${detail}`
    );
  }

  // ── 4. Parse response ────────────────────────────────────────────────
  const body: FastApiAnonymizeResponse = await res.json();

  if (!body.originalText || !body.entities || !body.sessionId) {
    throw new Error("La réponse de l'API locale est incomplète.");
  }

  // ── 5. Convert entities to SensitiveSpan[] ───────────────────────────
  // PipelineContext.localProcessor must return spans with
  // { id, category, startOffset, endOffset, source }.
  // renderPseudonyms() will then recompute pseudonyms and the mapping table.
  const spans: SensitiveSpan[] = body.entities.map((entity, index) => ({
    id: `local-${body.sessionId}-${index}`,
    category: mapCategory(entity.category),
    startOffset: entity.startOffset,
    endOffset: entity.endOffset,
    source: "ner" as const,
  }));

  // ── 6. Store result metadata for PipelineContext ─────────────────────
  // Build the absolute download URL from the relative path returned by FastAPI.
  const absoluteDownloadUrl = body.downloadUrl.startsWith("http")
    ? body.downloadUrl
    : `${LOCAL_API_BASE}${body.downloadUrl}`;

  _lastResult = {
    sessionId: body.sessionId,
    downloadUrl: absoluteDownloadUrl,
    mappingTable: body.mappingTable,
    pseudonymizedText: body.pseudonymizedText,
  };

  return { originalText: body.originalText, spans };
};
