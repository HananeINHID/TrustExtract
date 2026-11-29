import { createContext, useContext, useReducer, useEffect, type ReactNode } from "react";
import type { PipelineState, PipelineStage, DocumentSession, ExtractionResponse, PseudonymCategory } from "../types/contracts";
import { LocalCompanionError, UnsupportedLocalFileError, type LocalDocumentInput, type LocalDocumentProcessor } from "../services/localDocuments";
import { addSensitiveValue, renderPseudonyms } from "../privacy/reviewSpans";
import { runMockPipeline, runMockCloudExtraction, buildExtractionPayload, reconstructValues } from "../services/api";
import { generateInCloud } from "../ai/cloudInference";
import { localApiProcessor } from "../services/localApiAdapter";
import { useLocalCompanion } from "./useLocalCompanion";
import { useLocalPdfDownload } from "./useLocalPdfDownload";

type Review = Pick<DocumentSession, "sessionId" | "revision">;
type Job =
  | { kind: "fixture"; fixtureId: string }
  | { kind: "local"; input: LocalDocumentInput }
  | { kind: "extract"; session: DocumentSession; mode: PipelineState["mode"] };

type Action =
  | { type: "FIXTURE"; fixtureId: string }
  | { type: "LOCAL"; input: LocalDocumentInput; available: boolean }
  | { type: "STAGE"; job: Job; stage: PipelineStage }
  | { type: "SESSION"; job: Job; session: DocumentSession }
  | { type: "RESPONSE"; job: Job; response: ExtractionResponse }
  | { type: "ERROR"; job: Job; error: string }
  | { type: "CONFIRM"; review: Review; checked: boolean; at: string }
  | { type: "ADD"; review: Review; category: PseudonymCategory; value: string }
  | { type: "REMOVE"; review: Review; id: string }
  | { type: "RECLASSIFY"; review: Review; id: string; category: PseudonymCategory }
  | { type: "SUBMIT"; review: Review }
  | { type: "CANCEL" }
  | { type: "RESET" }
  | { type: "MODE"; mode: PipelineState["mode"] };

type State = PipelineState & { job: Job | null };
const initial: State = { stage: "idle", session: null, cloudResponse: null, error: null, mode: "mock", job: null };

function invalidate(session: DocumentSession): DocumentSession {
  return { ...session, approval: null, approvalInvalidated: session.approval !== null || session.approvalInvalidated };
}

export function hasApprovedPreview(session: DocumentSession): boolean {
  const { approval } = session;
  if (!approval || approval.revision !== session.revision) return false;
  const payload = buildExtractionPayload(session);
  return Object.entries(payload).every(([key, value]) => approval.payload[key as keyof typeof payload] === value);
}

function reducer(state: State, action: Action): State {
  if ("job" in action && state.job !== action.job) return state;
  const session = state.session;
  if ("review" in action && (!session || session.sessionId !== action.review.sessionId ||
      session.revision !== action.review.revision ||
      (state.stage !== "awaiting_approval" && !(action.type === "CONFIRM" && !action.checked &&
        state.job?.kind === "extract")))) return state;

  switch (action.type) {
    case "FIXTURE":
      return { ...initial, mode: state.mode, stage: "importing", job: { kind: "fixture", fixtureId: action.fixtureId } };
    case "LOCAL":
      if (state.mode !== "real" || !action.available) {
        return { ...initial, mode: state.mode, stage: "error", error: state.mode === "mock"
          ? "Mock Mode only processes the built-in synthetic examples. Switch to Real Mode to analyze a file."
          : "Local AI is unavailable in this build. This file has not been processed or uploaded." };
      }
      return { ...initial, mode: state.mode, stage: "importing", job: { kind: "local", input: action.input } };
    case "STAGE":
      return { ...state, stage: action.stage };
    case "SESSION":
      return { ...state, job: null, session: action.session, stage: "awaiting_approval" };
    case "RESPONSE":
      return { ...state, job: null, cloudResponse: action.response, stage: "complete" };
    case "ERROR":
      return { ...state, job: null, error: action.error, stage: session ? "awaiting_approval" : "error" };
    case "CONFIRM":
      if (!session) return state;
      if (!action.checked) {
        return { ...state, job: null, stage: "awaiting_approval", error: null,
          session: { ...invalidate(session), approvalInvalidated: false } };
      }
      return { ...state, session: { ...session, approvalInvalidated: false, approval: {
        revision: session.revision, payload: buildExtractionPayload(session), approvedAt: action.at,
      } } };
    case "ADD":
    case "REMOVE":
    case "RECLASSIFY": {
      if (!session) return state;
      try {
        const preview = action.type === "ADD"
          ? addSensitiveValue(session.originalText, session.entities, action.category, action.value)
          : renderPseudonyms(session.originalText, action.type === "REMOVE"
            ? session.entities.filter(entity => entity.id !== action.id)
            : session.entities.map(entity => entity.id === action.id
              ? { ...entity, category: action.category, source: "manual" }
              : entity));
        return { ...state, error: null, session: {
          ...invalidate(session), ...preview, revision: session.revision + 1,
        } };
      } catch (error) {
        return { ...state, error: error instanceof Error ? error.message : "The preview could not be updated." };
      }
    }
    case "SUBMIT":
      if (!session || !hasApprovedPreview(session) || state.job) return state;
      if (state.mode === "real" && session.originalText === session.pseudonymizedText) {
        return { ...state, error: "No text was pseudonymized. Review the document and mark sensitive text before sending it." };
      }
      return { ...state, error: null, stage: "transmitting", job: { kind: "extract", session, mode: state.mode } };
    case "CANCEL":
      if (!state.job) return state;
      return session
        ? { ...state, job: null, session: invalidate(session), stage: "awaiting_approval",
            error: "Extraction canceled locally. Review and approve the preview before retrying." }
        : { ...initial, mode: state.mode };
    case "RESET":
      return { ...initial, mode: state.mode };
    case "MODE":
      return state.mode === action.mode ? state : { ...initial, mode: action.mode };
  }
}

interface PipelineContextValue {
  state: PipelineState;
  startMockPipeline: (fixtureId: string) => void;
  startLocalPipeline: (input: LocalDocumentInput) => void;
  setApproval: (review: Review, checked: boolean) => void;
  addEntity: (review: Review, category: PseudonymCategory, value: string) => void;
  removeEntity: (review: Review, id: string) => void;
  reclassifyEntity: (review: Review, id: string, category: PseudonymCategory) => void;
  submitToCloud: (review: Review) => void;
  cancel: () => void;
  reset: () => void;
  setMode: (mode: PipelineState["mode"]) => void;
  companion: Pick<ReturnType<typeof useLocalCompanion>, "readiness" | "pairing" | "check" | "connect" | "disconnect">;
  canStartLocal: boolean;
  localPdf: ReturnType<typeof useLocalPdfDownload>;
  reconstructed: Record<string, import("../types/contracts").JsonValue> | null;
}

const PipelineContext = createContext<PipelineContextValue | null>(null);

export function PipelineProvider({ children, localProcessor }: {
  children: ReactNode;
  localProcessor?: LocalDocumentProcessor;
}) {
  const [state, dispatch] = useReducer(reducer, initial);
  const { job } = state;
  const companion = useLocalCompanion();
  const localPdf = useLocalPdfDownload(state.session?.downloadUrl);
  const requiresPairing = localProcessor === localApiProcessor;
  const canStartLocal = !requiresPairing || companion.canUpload;

  useEffect(() => {
    if (!job) return;
    const controller = new AbortController();
    const { signal } = controller;
    const stage = (value: PipelineStage) => {
      if (!signal.aborted) dispatch({ type: "STAGE", job, stage: value });
    };

    async function run(current: Job) {
      try {
        if (current.kind === "extract") {
          const { session, mode } = current;
          if (!session.approval) return;
          stage("extracting_structured");
          const response = mode === "mock"
            ? await runMockCloudExtraction(session, signal)
            : await generateInCloud(session.approval.payload, false, signal);
          if (!signal.aborted) dispatch({ type: "RESPONSE", job: current, response });
          return;
        }
        let session: DocumentSession;
        if (current.kind === "fixture") {
          session = await runMockPipeline(current.fixtureId, stage, signal);
        } else {
          if (!localProcessor) throw new Error("Local processing is unavailable.");
          stage("extracting_text");
          const { input } = current;
          const { originalText, spans, downloadUrl } = requiresPairing
            ? await localApiProcessor(input, signal, companion.tokenForUpload())
            : await localProcessor(input, signal);
          if (signal.aborted) return;
          if (!originalText.trim()) throw new Error("No text was found.");
          // The server's session UUID is the private download capability.
          const documentId = crypto.randomUUID();
          const preview = renderPseudonyms(originalText, spans);
          session = {
            documentId, sessionId: documentId, revision: 0,
            documentType: input.documentType, language: input.language, originalText,
            ...preview, approval: null, approvalInvalidated: false,
            origin: "local",
            downloadUrl,
            processingMode: "local",
          };
          if (requiresPairing) companion.authenticated();
        }
        if (!signal.aborted) dispatch({ type: "SESSION", job: current, session });
      } catch (error) {
        if (signal.aborted) return;
        if (current.kind === "local" && error instanceof LocalCompanionError) companion.uploadFailed(error);
        dispatch({ type: "ERROR", job: current, error: current.kind === "local"
          ? (error instanceof UnsupportedLocalFileError
            ? "The Local AI adapter does not support this file type. Nothing was uploaded."
            : error instanceof LocalCompanionError ? error.message : "Local processing failed. Check the PDF and companion setup.")
          : error instanceof Error ? error.message : "The operation failed. Please retry." });
      }
    }

    // Strict Mode can dispose an effect before any network request starts.
    queueMicrotask(() => { if (!signal.aborted) void run(job); });
    return () => controller.abort();
  }, [job, localProcessor, requiresPairing]);

  const reconstructed = state.cloudResponse && state.session
    ? reconstructValues(state.cloudResponse.extracted_fields, state.session.mappingTable)
    : null;

  return (
    <PipelineContext.Provider value={{
      state, reconstructed, canStartLocal, localPdf,
      companion: {
        readiness: companion.readiness, pairing: companion.pairing,
        check: companion.check, connect: companion.connect,
        disconnect: () => { companion.disconnect(); dispatch({ type: "RESET" }); },
      },
      startMockPipeline: fixtureId => dispatch({ type: "FIXTURE", fixtureId }),
      startLocalPipeline: input => {
        if (canStartLocal) dispatch({ type: "LOCAL", input, available: Boolean(localProcessor) });
      },
      setApproval: (review, checked) => dispatch({ type: "CONFIRM", review, checked, at: new Date().toISOString() }),
      addEntity: (review, category, value) => dispatch({ type: "ADD", review, category, value }),
      removeEntity: (review, id) => dispatch({ type: "REMOVE", review, id }),
      reclassifyEntity: (review, id, category) => dispatch({ type: "RECLASSIFY", review, id, category }),
      submitToCloud: review => dispatch({ type: "SUBMIT", review }),
      cancel: () => dispatch({ type: "CANCEL" }),
      reset: () => dispatch({ type: "RESET" }),
      setMode: mode => {
        if (mode === "mock" && state.mode === "real") companion.disconnect();
        dispatch({ type: "MODE", mode });
      },
    }}>
      {children}
    </PipelineContext.Provider>
  );
}

export function usePipeline(): PipelineContextValue {
  const ctx = useContext(PipelineContext);
  if (!ctx) throw new Error("usePipeline must be used inside PipelineProvider");
  return ctx;
}
