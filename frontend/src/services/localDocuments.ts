import type { SensitiveSpan } from "../privacy/reviewSpans";
import type { DocumentType, Language } from "../types/contracts";

/** Signal an unsupported file without exposing a file name or runtime error. */
export class UnsupportedLocalFileError extends Error {}

export interface LocalDocumentInput {
  file: File;
  documentType: DocumentType;
  language: Language;
}

/**
 * Implemented by the Local AI owner. Keep the file and results local.
 * Return unique, non-overlapping spans with UTF-16 offsets into originalText.
 * Honor the abort signal and reject file types the runtime cannot process.
 */
export type LocalDocumentProcessor = (
  input: LocalDocumentInput,
  signal: AbortSignal,
) => Promise<{ originalText: string; spans: readonly SensitiveSpan[] }>;
