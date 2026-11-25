import type { ExtractionRequest, ExtractionResponse } from "../types/contracts";

const baseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export async function fetchHealth(): Promise<{ status: string; gemini_configured: boolean }> {
  const response = await fetch(`${baseUrl}/health`);
  if (!response.ok) {
    throw new Error(`Health check failed (${response.status})`);
  }
  return response.json();
}

export async function extractDocument(payload: ExtractionRequest): Promise<ExtractionResponse> {
  const response = await fetch(`${baseUrl}/api/v1/extract`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.detail ?? "Extraction failed");
  }
  return body as ExtractionResponse;
}
