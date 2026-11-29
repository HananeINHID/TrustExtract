import { LocalCompanionError, UnsupportedLocalFileError, type LocalDocumentInput, type LocalDocumentResult } from "./localDocuments";
import type { PseudonymCategory } from "../types/contracts";

export const LOCAL_COMPANION_ORIGIN = "http://127.0.0.1:8000";
const configuredBase = import.meta.env.VITE_LOCAL_API_BASE_URL ?? import.meta.env.VITE_API_BASE_URL
  ?? LOCAL_COMPANION_ORIGIN;
const anonymizePath = "/api/v1/anonymize";
const downloadPath = /^\/api\/v1\/download\/[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const localFetchOptions: RequestInit & { targetAddressSpace: "loopback" } = {
  targetAddressSpace: "loopback",
  credentials: "omit",
  redirect: "error",
  referrerPolicy: "no-referrer",
  cache: "no-store",
};

function companionUrl(path: string) {
  if (configuredBase !== LOCAL_COMPANION_ORIGIN && configuredBase !== LOCAL_COMPANION_ORIGIN + "/") {
    throw new LocalCompanionError("address", "Local AI requires the loopback API URL http://127.0.0.1:8000.");
  }
  return LOCAL_COMPANION_ORIGIN + path;
}

function downloadUrl(path: string) {
  if (path.match(downloadPath)?.[0] !== path) {
    throw new LocalCompanionError("response", "The Local AI Companion supplied an invalid PDF download reference.");
  }
  return companionUrl(path);
}

export async function checkLocalApiHealth(signal?: AbortSignal): Promise<boolean> {
  try {
    const timeout = AbortSignal.timeout(3000);
    const response = await fetch(companionUrl("/health"), {
      ...localFetchOptions, signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    if (!response.ok) return false;
    const body = await response.json();
    return body?.status === "ok" && body?.service === "TrustExtract Local API";
  } catch {
    return false;
  }
}

export type CompanionReadiness = "unavailable" | "not-ready" | "pairing-not-configured" | "ready" | "connection-error";

export async function checkLocalReadiness(signal: AbortSignal): Promise<CompanionReadiness> {
  if (!await checkLocalApiHealth(signal)) return "unavailable";
  signal.throwIfAborted();
  try {
    const response = await fetch(companionUrl("/ready"), {
      ...localFetchOptions, signal: AbortSignal.any([signal, AbortSignal.timeout(3000)]),
    });
    const body = await response.json();
    if (response.status === 503 && body?.status === "not_ready") {
      return body.pairing_configured === false ? "pairing-not-configured" : "not-ready";
    }
    return response.status === 200 && body?.status === "ready" && body.model_loaded === true &&
      body.model_artifacts_present === true && body.pairing_configured === true ? "ready" : "connection-error";
  } catch {
    return "connection-error";
  }
}

export function validLocalPairingToken(token: string) {
  return token.match(/^[!-~]{32,}$/)?.[0] === token;
}

export async function localApiProcessor(
  input: LocalDocumentInput,
  signal: AbortSignal,
  token?: string,
): Promise<LocalDocumentResult> {
  if (!input.file.name.toLowerCase().endsWith(".pdf")) {
    throw new UnsupportedLocalFileError("Local processing currently supports PDF files only.");
  }
  const url = companionUrl(anonymizePath);
  if (!token || !validLocalPairingToken(token)) {
    throw new LocalCompanionError("pairing-required", "Enter the Local AI pairing token before uploading.");
  }
  signal.throwIfAborted();
  const body = new FormData();
  body.append("file", input.file);

  let response: Response;
  try {
    response = await fetch(url, {
      ...localFetchOptions, method: "POST", headers: { "X-TrustExtract-Local-Token": token }, body, signal,
    });
  } catch {
    signal.throwIfAborted();
    throw new LocalCompanionError("connection", "The companion response could not be read. Check the server, browser loopback access, and CORS. Confirm the pairing token and reconnect.");
  }
  signal.throwIfAborted();
  if (response.status === 401) throw new LocalCompanionError("invalid-token", "The Local AI pairing token was rejected. Re-enter the current token.");
  if (response.status === 503) throw new LocalCompanionError("not-ready", "The Local AI Companion is not ready. Check model loading and pairing configuration, then retry readiness.");
  if (!response.ok) throw new LocalCompanionError("response", "The companion could not process the PDF. Check the file and companion setup.");

  const result: {
    originalText?: unknown;
    sessionId?: unknown;
    downloadUrl?: unknown;
    entities?: { category: string; startOffset: number; endOffset: number }[];
  } | null = await response.json().catch(() => null);
  signal.throwIfAborted();
  if (typeof result?.originalText !== "string" || !result.originalText.trim() ||
      !Array.isArray(result.entities) || typeof result.sessionId !== "string" ||
      result.downloadUrl !== "/api/v1/download/" + result.sessionId) {
    throw new LocalCompanionError("response", "The Local AI Companion returned an incomplete response.");
  }
  downloadUrl(result.downloadUrl);
  return {
    originalText: result.originalText,
    spans: result.entities.map((entity, index) => ({
      id: "local-span-" + index, category: entity.category as PseudonymCategory,
      startOffset: entity.startOffset, endOffset: entity.endOffset, source: "ner",
    })),
    downloadUrl: result.downloadUrl,
  };
}

export async function fetchLocalPdf(path: string, signal: AbortSignal): Promise<Blob> {
  const url = downloadUrl(path);
  let response: Response;
  try {
    response = await fetch(url, { ...localFetchOptions, signal });
  } catch {
    signal.throwIfAborted();
    throw new LocalCompanionError("connection", "The PDF download could not be read. Check the companion and browser loopback access.");
  }
  if (response.status === 404 || response.status === 410) {
    throw new LocalCompanionError("expired", "This PDF download expired or was already used. Process the PDF again to create a new download.");
  }
  if (!response.ok || response.headers.get("Content-Type")?.split(";")[0].trim().toLowerCase() !== "application/pdf") {
    throw new LocalCompanionError("response", "The companion did not return an anonymized PDF.");
  }
  return response.blob();
}
