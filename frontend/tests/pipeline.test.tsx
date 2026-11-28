// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { PipelineProvider } from "../src/contexts/PipelineContext";
import { I18nProvider } from "../src/i18n";
import { UnsupportedLocalFileError, type LocalDocumentProcessor } from "../src/services/localDocuments";
import type { V1ExtractionRequest } from "../src/types/contracts";

const firebaseInitialize = vi.hoisted(() => vi.fn());
vi.mock("../src/config/firebase", () => ({
  isFirebaseConfigured: () => false,
  getFirebaseClients: firebaseInitialize,
}));

const originalText = "Ada Vale submitted a synthetic document.";
const spans = [
  { id: "given", category: "GIVENNAME", source: "ner", startOffset: 0, endOffset: 3 },
  { id: "surname", category: "SURNAME", source: "ner", startOffset: 4, endOffset: 8 },
] as const;
const payloads: V1ExtractionRequest[] = [];
const fetchMock = vi.fn<typeof fetch>();
let respond: (payload: V1ExtractionRequest) => Response | Promise<Response>;

function successful(payload: V1ExtractionRequest, partial = false) {
  return Response.json({
    document_id: payload.document_id, document_type: payload.document_type,
    status: partial ? "partial" : "success",
    extracted_fields: { candidate: "[GIVENNAME_1] [SURNAME_1]", list: [{ "[GIVENNAME_1]": "[SURNAME_1]" }] },
    warnings: partial ? ["INCOMPATIBLE_CATEGORY: Review this field."] : [],
    inference_source: "academic_gemini_api",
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
  fireEvent.click(button(/Real Mode.*Local FastAPI/i));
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
function deferredResponse() {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(done => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  localStorage.clear();
  payloads.length = 0;
  respond = successful;
  fetchMock.mockReset().mockImplementation(async (input, options) => {
    const url = String(input);
    if (url.endsWith("/health")) return Response.json({ status: "ok", gemini_configured: true });
    if (!url.endsWith("/api/v1/extract") || typeof options?.body !== "string") {
      throw new Error("Unexpected offline test request");
    }
    const payload = JSON.parse(options.body) as V1ExtractionRequest;
    payloads.push(payload);
    return respond(payload);
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("scrollTo", vi.fn());
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("mocked integration using React routes, a Local AI fake, and intercepted fetch", () => {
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
      fireEvent.click(submit());
      await screen.findByRole("button", { name: "Export pseudonymized JSON" }, { timeout: 4000 });
      expect(payloads).toEqual([approvedPreview]);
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
      expect(original.extracted_fields).toEqual({ candidate: "Ada Vale", list: [{ "[GIVENNAME_1]": "Vale" }] });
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
    expect((await screen.findByRole("alert")).textContent).toContain("Connection refused");
    expect(screen.getByRole("heading", { name: "Intelligence Bridge" })).toBeTruthy();

    fireEvent.click(button("Return to Privacy Lens"));
    await review();
    expect(confirmation().checked).toBe(true);
    respond = payload => successful(payload, true);
    fireEvent.click(button("Retry extraction"));
    expect(await screen.findByText("INCOMPATIBLE_CATEGORY: Review this field.")).toBeTruthy();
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
    const first = deferredResponse();
    const second = deferredResponse();
    respond = () => first.promise;
    approve();
    fireEvent.click(submit());
    await waitFor(() => expect(payloads).toHaveLength(1));
    fireEvent.click(button("Cancel"));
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

  it("checks Local AI once in Real Mode and cancels the check on return to Mock Mode", async () => {
    const pending = deferredResponse();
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
    expect(firebaseInitialize).not.toHaveBeenCalled();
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
      }, signal)).rejects.toThrow("loopback");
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
    expect(firebaseInitialize).not.toHaveBeenCalled();
    expect(screen.getByText("Inference: Synthetic fixture")).toBeTruthy();
  }, 10000);
});
