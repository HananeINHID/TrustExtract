import type { SensitiveSpan } from "../privacy/reviewSpans";
import type { DocumentType, Language } from "../types/contracts";

/** Signal an unsupported file without exposing a file name or runtime error. */
export class UnsupportedLocalFileError extends Error {}

export class LocalCompanionError extends Error {
  constructor(readonly code: "address" | "pairing-required" | "invalid-token" | "not-ready" | "connection" | "response" | "expired", message: string) {
    super(message);
  }
}

export interface LocalDocumentInput {
  file: File;
  documentType: DocumentType;
  language: Language;
}

export interface LocalDocumentResult {
  originalText: string;
  spans: readonly SensitiveSpan[];
  /** Private, single-use companion reference. It must not be used as a document ID. */
  downloadUrl?: string;
}

/**
 * Implemented by the Local AI owner. Keep the file and results local.
 * Return unique, non-overlapping spans with UTF-16 offsets into originalText.
 * Honor the abort signal and reject file types the runtime cannot process.
 */
export type LocalDocumentProcessor = (
  input: LocalDocumentInput,
  signal: AbortSignal,
) => Promise<LocalDocumentResult>;
