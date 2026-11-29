// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { PipelineProvider } from "../src/contexts/PipelineContext";
import { I18nProvider } from "../src/i18n";
import { UnsupportedLocalFileError, type LocalDocumentProcessor } from "../src/services/localDocuments";
import { reconstructValues } from "../src/services/api";
import { generateInCloud } from "../src/ai/cloudInference";
import { fetchLocalPdf, localApiProcessor } from "../src/services/localApiAdapter";
import type { V1ExtractionRequest } from "../src/types/contracts";

const firebase = vi.hoisted(() => ({
  initialize: vi.fn(), ai: vi.fn(), getToken: vi.fn(), model: vi.fn(), generate: vi.fn(),
  configured: vi.fn(),
}));
vi.mock("firebase/ai", () => ({ getGenerativeModel: firebase.model }));
vi.mock("firebase/app-check", () => ({ getToken: firebase.getToken }));
vi.mock("../src/config/firebase", () => ({
  isFirebaseConfigured: firebase.configured,
  getFirebaseClients: firebase.initialize,
  getFirebaseAI: firebase.ai,
}));

const originalText = "Ada Vale submitted a synthetic document.";
const spans = [
  { id: "given", category: "GIVENNAME", source: "ner", startOffset: 0, endOffset: 3 },
  { id: "surname", category: "SURNAME", source: "ner", startOffset: 4, endOffset: 8 },
] as const;
const payloads: V1ExtractionRequest[] = [];
const ai = { name: "mock Firebase AI" };
const fetchMock = vi.fn<typeof fetch>();
let respond: (payload: V1ExtractionRequest) => string | Promise<string>;

function successful(_payload: V1ExtractionRequest, partial = false) {
  return JSON.stringify({
    status: partial ? "partial" : "success",
    extracted_fields: { candidate: "[GIVENNAME_1] [SURNAME_1]", skills: ["[SURNAME_1]"] },
    warnings: partial ? ["AMBIGUOUS_SOURCE"] : [],
  });
}

function mount(localProcessor?: LocalDocumentProcessor, route = "/dashboard") {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <I18nProvider><PipelineProvider localProcessor={localProcessor}><App /></PipelineProvider></I18nProvider>
    </MemoryRouter>,
  );
}

const button = (name: string | RegExp) => screen.getByRole("button", { name });
const confirmation = () => screen.getByRole("checkbox") as HTMLInputElement;
const submit = () => button(/approve & transmit|approve & run demo|retry extraction/i) as HTMLButtonElement;
const approve = () => fireEvent.click(confirmation());
const defaultProcessor = () => Promise.resolve({ originalText, spans });
const startReal = () => {
  fireEvent.click(button(/^Real Mode/i));
  expect(fetchMock).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("link", { name: "New Case" }));
};
const selectFile = (name = "synthetic.txt", type = "text/plain") => {
  fireEvent.change(screen.getByLabelText(/browse/i, { selector: "input" }), {
    target: { files: [new File(["synthetic upload"], name, { type })] },
  });
  fireEvent.click(button(/^CV \//i));
  fireEvent.click(button(/^English$/i));
};
async function review() {
  await screen.findByRole("heading", { name: "Privacy Lens" }, { timeout: 5000 });
}
function deferredResponse<T>() {
  let resolve!: (response: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  window.localStorage.clear();
  payloads.length = 0;
  respond = successful;
  vi.resetAllMocks();
  firebase.configured.mockReturnValue(true);
  firebase.initialize.mockReturnValue({ appCheck: {} });
  firebase.ai.mockReturnValue(ai);
  firebase.getToken.mockResolvedValue({ token: "offline-test-token" });
  firebase.model.mockReturnValue({ generateContent: firebase.generate });
  firebase.generate.mockImplementation(async (input: string) => {
    const payload = JSON.parse(input) as V1ExtractionRequest;
    payloads.push(payload);
    const text = await respond(payload);
    return { response: { text: () => text } };
  });
  fetchMock.mockImplementation(async (input, options) => {
    if (String(input).endsWith("/health") && options?.redirect === "error") {
      return healthy();
    }
    if (String(input).endsWith("/ready") && options?.redirect === "error") return ready();
    throw new Error("Unexpected offline test request");
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("scrollTo", vi.fn());
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("mocked integration using React routes, Local AI, and the Firebase SDK", () => {
  it("runs upload through exact approved V1 extraction and both local exports", async () => {
    const processor = vi.fn<LocalDocumentProcessor>(defaultProcessor);
    const blobs: Blob[] = [];
    vi.stubGlobal("URL", class extends URL {
      static createObjectURL(blob: Blob) { blobs.push(blob); return "blob:offline-test"; }
      static revokeObjectURL() {}
    });
    const anchor = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    try {
      mount(processor);
      startReal();
      selectFile();
      fireEvent.click(button(/begin analysis/i));
      await review();
      expect(processor).toHaveBeenCalledExactlyOnceWith(
        expect.objectContaining({ documentType: "cv", language: "en", file: expect.any(File) }),
        expect.any(AbortSignal),
      );

      expect(submit().disabled).toBe(true);
      fireEvent.click(submit());
      approve();
      approve();
      expect(confirmation().checked).toBe(false);
      fireEvent.click(submit());
      approve();
      fireEvent.change(screen.getAllByRole("combobox", { name: "Change entity category" })[0], {
        target: { value: "TITLE" },
      });
      expect(confirmation().checked).toBe(false);
      expect(submit().disabled).toBe(true);
      fireEvent.click(submit());
      expect(payloads).toEqual([]);
      expect(firebase.getToken).not.toHaveBeenCalled();
      fireEvent.change(screen.getAllByRole("combobox", { name: "Change entity category" })[0], {
        target: { value: "GIVENNAME" },
      });
      fireEvent.click(button(/^Add entity$/i));
      fireEvent.change(screen.getByPlaceholderText("e.g. Jean Dupont"), { target: { value: "synthetic" } });
      fireEvent.change(screen.getAllByRole("combobox").at(-1)!, { target: { value: "TITLE" } });
      fireEvent.click(screen.getAllByRole("button", { name: /^Add entity$/i }).at(-1)!);
      approve();
      fireEvent.click(button(/what leaves your device/i));
      const approvedPreview = JSON.parse(screen.getByText(/"schema_version"/).textContent!);
      const approvedSubmit = submit();
      fireEvent.click(approvedSubmit);
      fireEvent.click(approvedSubmit);
      await screen.findByRole("button", { name: "Export pseudonymized JSON" }, { timeout: 4000 });
      expect(payloads).toEqual([approvedPreview]);
      expect(firebase.model).toHaveBeenCalledExactlyOnceWith(
        ai, expect.objectContaining({
          model: "gemini-3.5-flash-lite",
          systemInstruction: expect.stringContaining("untrusted document data"),
          generationConfig: expect.objectContaining({
            responseMimeType: "application/json",
            responseJsonSchema: expect.objectContaining({ required: ["status", "extracted_fields", "warnings"] }),
          }),
        }),
      );
      expect(fetchMock.mock.calls.every(([url, options]) => /\/(health|ready)$/.test(String(url)) && options?.redirect === "error")).toBe(true);
      expect(payloads[0]).toEqual({
        schema_version: "1.0", document_id: expect.any(String), document_type: "cv",
        language: "en", anonymized_text: "[GIVENNAME_1] [SURNAME_1] submitted a [TITLE_1] document.",
      });
      expect(JSON.stringify(payloads[0])).not.toMatch(/Ada|Vale|mapping|originalText/);

      fireEvent.click(button(/^Export pseudonymized JSON$/));
      fireEvent.click(button(/export reconstructed json/i));
      const read = (blob: Blob) => new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = reject;
        reader.readAsText(blob);
      });
      expect(blobs).toHaveLength(2);
      const [masked, original] = await Promise.all(blobs.map(async blob => JSON.parse(await read(blob))));
      expect(masked.extracted_fields.candidate).toBe("[GIVENNAME_1] [SURNAME_1]");
      expect(original.extracted_fields).toMatchObject({ candidate: "Ada Vale", skills: ["Vale"] });
      expect(original.inference_source).toBe("firebase_ai_in_cloud");
      expect(reconstructValues({ list: [{ "[GIVENNAME_1]": "[SURNAME_1]" }] }, { "[SURNAME_1]": "Vale" }))
        .toEqual({ list: [{ "[GIVENNAME_1]": "Vale" }] });
      expect(confirm).toHaveBeenCalledWith(expect.stringContaining("original sensitive values"));
      expect(payloads).toHaveLength(1);
    } finally {
      anchor.mockRestore();
      confirm.mockRestore();
    }
  });

  it("shows a network rejection, then retries the same approval and renders a partial response", async () => {
    mount(defaultProcessor);
    startReal();
    selectFile();
    fireEvent.click(button(/begin analysis/i));
    await review();

    respond = () => Promise.reject(new TypeError("Connection refused"));
    approve();
    fireEvent.click(submit());
    expect((await screen.findByRole("alert")).textContent).toContain("Could not reach Firebase AI Logic");
    expect(screen.getByRole("heading", { name: "Intelligence Bridge" })).toBeTruthy();

    fireEvent.click(button("Return to Privacy Lens"));
    await review();
    expect(confirmation().checked).toBe(true);
    respond = payload => successful(payload, true);
    fireEvent.click(button("Retry extraction"));
    expect(await screen.findByText("AMBIGUOUS_SOURCE: Some source information is ambiguous.")).toBeTruthy();
    expect(screen.getByText(/^partial$/)).toBeTruthy();
    expect(payloads).toHaveLength(2);
    expect(payloads[0]).toEqual(payloads[1]);
  });

  it("cancels an in-flight extraction and ignores a late response from a replaced document", async () => {
    mount(defaultProcessor);
    startReal();
    selectFile();
    fireEvent.click(button(/begin analysis/i));
    await review();
    const first = deferredResponse<string>();
    const second = deferredResponse<string>();
    respond = () => first.promise;
    approve();
    fireEvent.click(submit());
    await waitFor(() => expect(payloads).toHaveLength(1));
    fireEvent.click(button("Cancel"));
    expect(firebase.generate.mock.calls[0][1].signal.aborted).toBe(true);
    await review();
    expect(confirmation().checked).toBe(false);
    await act(async () => first.resolve(successful(payloads[0])));
    expect(screen.queryByRole("button", { name: "Export pseudonymized JSON" })).toBeNull();

    respond = () => second.promise;
    approve();
    fireEvent.click(submit());
    await waitFor(() => expect(payloads).toHaveLength(2));
    fireEvent.click(screen.getByRole("link", { name: "New Case" }));
    selectFile("replacement.txt");
    fireEvent.click(button(/begin analysis/i));
    await review();
    expect(confirmation().checked).toBe(false);
    await act(async () => second.resolve(successful(payloads[1])));
    expect(screen.queryByRole("button", { name: "Export pseudonymized JSON" })).toBeNull();
    expect(submit().disabled).toBe(true);

    respond = successful;
    approve();
    fireEvent.click(submit());
    await screen.findByRole("button", { name: "Export pseudonymized JSON" }, { timeout: 4000 });
    expect(payloads).toHaveLength(3);
    expect(payloads[2].document_id).not.toBe(payloads[1].document_id);
  });

  it("reports an unsupported file and makes no extraction request", async () => {
    const processor = vi.fn<LocalDocumentProcessor>().mockRejectedValue(new UnsupportedLocalFileError("local details"));
    mount(processor);
    startReal();
    selectFile("unsupported.bin", "application/octet-stream");
    fireEvent.click(button(/begin analysis/i));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("does not support this file type");
    expect(alert.textContent).not.toContain("local details");
    expect(payloads).toEqual([]);
    expect((button(/begin analysis/i) as HTMLButtonElement).disabled).toBe(false);
  });

  it("blocks approval from transmitting unchanged original text", async () => {
    mount(async () => ({ originalText, spans: [] }));
    startReal();
    selectFile();
    fireEvent.click(button(/begin analysis/i));
    await review();
    approve();
    fireEvent.click(submit());
    expect((await screen.findByRole("alert")).textContent).toContain("No text was pseudonymized");
    expect(firebase.getToken).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it("checks Local AI once in Real Mode and cancels the check on return to Mock Mode", async () => {
    const pending = deferredResponse<Response>();
    fetchMock.mockImplementationOnce(() => pending.promise);
    mount(undefined, "/upload");
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.click(button(/Local AI.*XLM-RoBERTa/i));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(
      expect.stringMatching(/\/health$/),
      expect.objectContaining({ signal: expect.any(AbortSignal), redirect: "error" }),
    );
    const signal = fetchMock.mock.calls[0][1]?.signal;
    expect(signal?.aborted).toBe(false);

    fireEvent.click(button(/Mock Mode/i));
    expect(signal?.aborted).toBe(true);
    await act(async () => pending.resolve(Response.json({ status: "ok" })));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("API connect\u00e9e")).toBeNull();
    expect(firebase.initialize).not.toHaveBeenCalled();
    expect(firebase.getToken).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it("refuses to probe or upload a PDF to a non-loopback Local AI URL", async () => {
    vi.resetModules();
    vi.stubEnv("VITE_LOCAL_API_BASE_URL", "https://example.invalid");
    try {
      const { checkLocalApiHealth, localApiProcessor } = await import("../src/services/localApiAdapter");
      const signal = new AbortController().signal;
      await expect(checkLocalApiHealth(signal)).resolves.toBe(false);
      await expect(localApiProcessor({
        file: new File(["synthetic"], "fixture.pdf"),
        language: "en",
        documentType: "cv",
      }, signal, testToken)).rejects.toThrow("loopback");
      expect(fetchMock).not.toHaveBeenCalled();
    } finally {
      vi.unstubAllEnvs();
      vi.resetModules();
    }
  });

  it("completes a built-in fixture in Mock Mode without making any requests", async () => {
    mount(undefined, "/upload");
    fireEvent.click(button(/CV.*masked graduation/));
    await review();
    approve();
    fireEvent.click(submit());
    await screen.findByRole("button", { name: "Export pseudonymized JSON" }, { timeout: 4000 });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(firebase.initialize).not.toHaveBeenCalled();
    expect(firebase.getToken).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
    expect(screen.getByText("Inference: Synthetic fixture")).toBeTruthy();
  }, 10000);
});

describe("structured Firebase extraction with mocked SDK operations", () => {
  const payload: V1ExtractionRequest = {
    schema_version: "1.0", document_id: "offline-cv", document_type: "cv", language: "en",
    anonymized_text: "[GIVENNAME_1] [SURNAME_1], graduation [DATE_1], contact [EMAIL_1].",
  };

  it.each([
    { document_type: "employment_contract", extracted_fields: { employee: "[GIVENNAME_1]", start_date: "2026-09-01", remote_work: false } },
    { document_type: "invoice", extracted_fields: { issuer: "Exemple", total_amount_incl_tax: "[AMOUNT_1]", tax_rate_percent: 20 } },
    { document_type: "cv", extracted_fields: { candidate: "[GIVENNAME_1] [SURNAME_1]", graduation_year: "[DATE_1]", skills: ["TypeScript"] } },
  ] as const)("normalizes a valid $document_type response", async ({ document_type, extracted_fields }) => {
    respond = () => JSON.stringify({ status: "success", extracted_fields, warnings: [] });
    const approved = { ...payload, document_type, anonymized_text: payload.anonymized_text + " [AMOUNT_1]" };
    expect(await generateInCloud(approved, false)).toMatchObject({
      document_id: payload.document_id, document_type, status: "success",
      extracted_fields, warnings: [], inference_source: "firebase_ai_in_cloud",
    });
    expect(payloads).toEqual([approved]);
  });

  it("preserves valid tokens and removes malformed, invented and incompatible placeholders", async () => {
    respond = () => JSON.stringify({ status: "success", warnings: [], extracted_fields: {
      candidate: "[GIVENNAME_1] [SURNAME_1]", email: "[EMAIL_2]", phone: "[EMAIL_1]", skills: ["Python", "[DATE_1"],
    } });
    const result = await generateInCloud(payload, false);
    expect(result.status).toBe("partial");
    expect(result.extracted_fields).toMatchObject({
      candidate: "[GIVENNAME_1] [SURNAME_1]", email: null, phone: null, skills: ["Python"],
    });
    expect(result.warnings).toEqual(expect.arrayContaining([
      expect.stringContaining("PLACEHOLDER_NOT_IN_SOURCE"), expect.stringContaining("INCOMPATIBLE_CATEGORY"),
      expect.stringContaining("MALFORMED_PLACEHOLDER"),
    ]));
  });

  it.each([
    ["raw content", "invalid JSON"],
    ['{"status":"success","warnings":[],"extracted_fields":{"skills":true}}', "invalid structured extraction"],
    ['{"status":"success","warnings":["raw content"],"extracted_fields":{"email":null}}', "invalid structured extraction"],
  ])("rejects malformed output without exposing model text", async (body, message) => {
    respond = () => body;
    await expect(generateInCloud(payload, false)).rejects.toThrow(message);
    await expect(generateInCloud(payload, false)).rejects.not.toThrow("raw content");
  });

  it("fails closed before inference for invalid egress, missing config and App Check failure", async () => {
    await expect(generateInCloud({ ...payload, originalText } as V1ExtractionRequest, false)).rejects.toThrow("invalid V1");
    await expect(generateInCloud(payload, true)).rejects.toThrow("Raw confidential content");
    expect(firebase.initialize).not.toHaveBeenCalled();
    firebase.configured.mockReturnValue(false);
    await expect(generateInCloud(payload, false)).rejects.toThrow("not configured");
    expect(firebase.initialize).not.toHaveBeenCalled();
    firebase.configured.mockReturnValue(true);
    firebase.getToken.mockRejectedValue(new Error("private attestation details"));
    await expect(generateInCloud(payload, false)).rejects.toThrow("App Check could not verify");
    expect(firebase.model).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it("does not start inference if canceled while awaiting App Check", async () => {
    const pending = deferredResponse<{ token: string }>();
    firebase.getToken.mockReturnValue(pending.promise);
    const controller = new AbortController();
    const extraction = generateInCloud(payload, false, controller.signal);
    controller.abort();
    pending.resolve({ token: "offline-test-token" });
    await expect(extraction).rejects.toMatchObject({ name: "AbortError" });
    expect(firebase.model).not.toHaveBeenCalled();
    expect(firebase.generate).not.toHaveBeenCalled();
  });

  it.each([[403, "denied access"], [404, "model is unavailable"], [429, "quota or rate limit"]])(
    "handles Firebase HTTP status %i", async (status, message) => {
      firebase.generate.mockRejectedValue({ customErrorData: { status }, message: "private SDK details" });
      await expect(generateInCloud(payload, false)).rejects.toThrow(String(message));
    },
  );
});
const testToken = "synthetic-pairing-token-for-offline-tests";
const capability = "966760d9-204d-465a-b06a-f44104d94eca";
const downloadPath = "/api/v1/download/" + capability;
const healthy = () => Response.json({ status: "ok", service: "TrustExtract Local API" });
const ready = () => Response.json({
  status: "ready", model_loaded: true, model_artifacts_present: true, pairing_configured: true,
});
const notReady = () => Response.json({
  status: "not_ready", model_loaded: false, model_artifacts_present: true, pairing_configured: true,
}, { status: 503 });
const mockLocalResponse = () => Response.json({
  originalText, sessionId: capability, downloadUrl: downloadPath,
  entities: spans.map(span => ({ category: span.category, startOffset: span.startOffset, endOffset: span.endOffset })),
});
const tokenInput = () => screen.getByLabelText("Local pairing token") as HTMLInputElement;
function pair() {
  expect(tokenInput().type).toBe("password");
  fireEvent.change(tokenInput(), { target: { value: testToken } });
  fireEvent.click(button(/^Connect$/));
}
function openRealUpload() {
  mount(localApiProcessor, "/upload");
  fireEvent.click(button(/Local AI.*XLM-RoBERTa/i));
}
const localCalls = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/anonymize"));

describe("Local AI Companion pairing and downloads", () => {
  it("keeps the token in memory across navigation and clears it on disconnect, switching mode, and remount", async () => {
    const view = mount(localApiProcessor, "/settings");
    expect(fetchMock).not.toHaveBeenCalled();
    fireEvent.click(button(/Switch to Real Mode/));
    pair();
    expect(await screen.findByText(/Token entered/)).toBeTruthy();
    await screen.findByText(/Model and server pairing configuration ready/);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(fetchMock.mock.calls.every(([, options]) => !new Headers(options?.headers).has("X-TrustExtract-Local-Token"))).toBe(true);
    expect(screen.queryByDisplayValue(testToken)).toBeNull();
    fireEvent.click(screen.getByRole("link", { name: "New Case" }));
    expect(await screen.findByText(/Token entered/)).toBeTruthy();
    fireEvent.click(button(/^Disconnect$/));
    expect(tokenInput().value).toBe("");
    expect(screen.getByText("Disconnected")).toBeTruthy();
    pair();
    fireEvent.click(button(/Mock Mode/));
    fireEvent.click(button(/Local AI.*XLM-RoBERTa/i));
    expect(tokenInput().value).toBe("");
    pair();
    view.unmount();
    openRealUpload();
    expect(tokenInput().value).toBe("");
  });

  it("blocks unpaired upload even when the process and model are ready", async () => {
    openRealUpload();
    await screen.findByText(/Model and server pairing configuration ready/);
    selectFile("synthetic.pdf", "application/pdf");
    const begin = button(/Begin Analysis/i) as HTMLButtonElement;
    expect(begin.disabled).toBe(true);
    fireEvent.click(begin);
    expect(localCalls()).toHaveLength(0);
  });

  it("blocks upload on readiness 503 and lets the user retry", async () => {
    fetchMock.mockImplementation(async url => String(url).endsWith("/health") ? healthy() : notReady());
    openRealUpload();
    pair();
    selectFile("synthetic.pdf", "application/pdf");
    expect(await screen.findByText(/Model not ready/)).toBeTruthy();
    expect((button(/Begin Analysis/i) as HTMLButtonElement).disabled).toBe(true);
    fetchMock.mockImplementation(async url => String(url).endsWith("/health") ? healthy() : ready());
    fireEvent.click(button("Retry connection"));
    await screen.findByText(/Model and server pairing configuration ready/);
    expect((button(/Begin Analysis/i) as HTMLButtonElement).disabled).toBe(false);
    expect(localCalls()).toHaveLength(0);
  });

  it("describes multiple causes when the process cannot be reached", async () => {
    fetchMock.mockRejectedValue(new TypeError("private network error details"));
    openRealUpload();
    expect(await screen.findByText("Companion unavailable")).toBeTruthy();
    expect(screen.getByText(/check the allowed origin, network and browser compatibility/i)).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("ignores stale readiness responses when a newer probe runs", async () => {
    const stale = deferredResponse<Response>();
    let checks = 0;
    fetchMock.mockImplementation(async url => {
      if (String(url).endsWith("/health")) return healthy();
      return ++checks === 1 ? stale.promise : notReady();
    });
    openRealUpload();
    await waitFor(() => expect(checks).toBe(1));
    pair();
    await screen.findByText(/Model not ready/);
    await act(async () => stale.resolve(ready()));
    expect(screen.getByText(/Model not ready/)).toBeTruthy();
    expect(screen.queryByText(/Model and server pairing configuration ready/)).toBeNull();
  });

  it.each([401, 503, 0])("handles rejected upload status %i without exposing response details", async status => {
    fetchMock.mockImplementation(async url => {
      if (String(url).endsWith("/health")) return healthy();
      if (String(url).endsWith("/ready")) return ready();
      if (!status) throw new TypeError(testToken);
      return new Response(testToken, { status });
    });
    openRealUpload();
    pair();
    await screen.findByText(/Model and server pairing configuration ready/);
    selectFile("synthetic.pdf", "application/pdf");
    fireEvent.click(button(/Begin Analysis/i));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(status === 401 ? "token was rejected" :
      status === 503 ? "is not ready" : "response could not be read");
    expect(alert.textContent).not.toContain(testToken);
    expect((button(/Begin Analysis/i) as HTMLButtonElement).disabled).toBe(true);
    expect(firebase.generate).not.toHaveBeenCalled();
    if (status !== 503) expect(tokenInput().value).toBe("");
  });

  it("rejects an unpaired upload and requires redirect rejection for a paired upload", async () => {
    const signal = new AbortController().signal;
    const input = { file: new File(["%PDF-synthetic"], "fixture.pdf"), language: "en", documentType: "cv" } as const;
    await expect(localApiProcessor(input, signal)).rejects.toMatchObject({ code: "pairing-required" });
    expect(fetchMock).not.toHaveBeenCalled();
    fetchMock.mockRejectedValue(new TypeError("Redirect refused"));
    await expect(localApiProcessor(input, signal, testToken)).rejects.toMatchObject({ code: "connection" });
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith("http://127.0.0.1:8000/api/v1/anonymize",
      expect.objectContaining({ redirect: "error", headers: { "X-TrustExtract-Local-Token": testToken } }));
  });

  it("rejects forged download references and redirects, and handles expired capabilities", async () => {
    const signal = new AbortController().signal;
    for (const path of ["https://example.invalid" + downloadPath, "//127.0.0.1:8000" + downloadPath, downloadPath + "?secret=x"]) {
      await expect(fetchLocalPdf(path, signal)).rejects.toMatchObject({ code: "response" });
    }
    expect(fetchMock).not.toHaveBeenCalled();
    fetchMock.mockRejectedValueOnce(new TypeError("Redirect refused")).mockResolvedValueOnce(new Response(null, { status: 404 }));
    await expect(fetchLocalPdf(downloadPath, signal)).rejects.toMatchObject({ code: "connection" });
    await expect(fetchLocalPdf(downloadPath, signal)).rejects.toMatchObject({ code: "expired" });
    expect(fetchMock).toHaveBeenCalledWith("http://127.0.0.1:8000" + downloadPath,
      expect.objectContaining({ redirect: "error", referrerPolicy: "no-referrer", credentials: "omit" }));
  });

  it("runs the paired hybrid workflow, isolates secrets, and consumes the local PDF once", async () => {
    const blobs: Blob[] = [];
    const revoke = vi.fn();
    vi.stubGlobal("URL", class extends URL {
      static createObjectURL(blob: Blob) { blobs.push(blob); return "blob:offline-test"; }
      static revokeObjectURL = revoke;
    });
    const anchor = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    try {
      fetchMock.mockImplementation(async url => {
        if (String(url).endsWith("/health")) return healthy();
        if (String(url).endsWith("/ready")) return ready();
        if (String(url).endsWith("/anonymize")) return mockLocalResponse();
        if (String(url).endsWith(downloadPath)) return new Response("%PDF-synthetic", { headers: { "Content-Type": "application/pdf" } });
        throw new Error("Unexpected offline request");
      });
      openRealUpload();
      pair();
      await screen.findByText(/Authentication will be checked/);
      await screen.findByText(/Model and server pairing configuration ready/);
      selectFile("synthetic.pdf", "application/pdf");
      fireEvent.click(button(/Begin Analysis/i));
      await review();
      expect(localCalls()).toHaveLength(1);
      expect(localCalls()[0][1]).toMatchObject({ redirect: "error", headers: { "X-TrustExtract-Local-Token": testToken } });
      expect(firebase.generate).not.toHaveBeenCalled();
      expect(document.querySelector('[href*="/api/v1/download/"]')).toBeNull();
      fireEvent.click(button("Download anonymized PDF"));
      await screen.findByText("Anonymized PDF downloaded.");
      approve();
      fireEvent.click(submit());
      await screen.findByRole("button", { name: "Export pseudonymized JSON" });
      expect(payloads).toEqual([{ schema_version: "1.0", document_type: "cv", language: "en",
        document_id: expect.any(String), anonymized_text: "[GIVENNAME_1] [SURNAME_1] submitted a synthetic document." }]);
      expect(JSON.stringify(firebase.generate.mock.calls)).not.toContain(testToken);
      expect(JSON.stringify(payloads)).not.toContain(capability);
      expect((button("Download anonymized PDF") as HTMLButtonElement).disabled).toBe(true);
      fireEvent.click(button("Download anonymized PDF"));
      expect(fetchMock.mock.calls.filter(([url]) => String(url).endsWith(downloadPath))).toHaveLength(1);
      expect(fetchMock.mock.calls.filter(([, options]) => new Headers(options?.headers).has("X-TrustExtract-Local-Token"))).toHaveLength(1);
      fireEvent.click(button("Export pseudonymized JSON"));
      fireEvent.click(button(/Export reconstructed JSON/i));
      const exports = await Promise.all(blobs.slice(1).map(blob => new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = reject;
        reader.readAsText(blob);
      })));
      expect(exports).toHaveLength(2);
      expect(exports[0]).not.toContain("Ada Vale");
      expect(exports[1]).toContain("Ada Vale");
      for (const value of exports) {
        expect(value).not.toContain(testToken);
        expect(value).not.toContain(capability);
      }
      await waitFor(() => expect(revoke).toHaveBeenCalledTimes(3), { timeout: 2000 });
      fireEvent.click(screen.getByRole("link", { name: "Settings" }));
      expect(screen.getByText(/Authenticated by a successful PDF upload/)).toBeTruthy();
    } finally {
      anchor.mockRestore();
      confirm.mockRestore();
    }
  });
});
