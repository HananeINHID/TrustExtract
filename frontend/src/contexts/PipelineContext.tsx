import {
  createContext,
  useContext,
  useReducer,
  useCallback,
  type ReactNode,
} from "react";
import type { PipelineState, PipelineStage, DocumentSession, ExtractionResponse } from "../types/contracts";
import {
  runMockPipeline,
  runMockCloudExtraction,
  extractDocument,
  reconstructValues,
} from "../services/api";

type Action =
  | { type: "SET_STAGE"; stage: PipelineStage }
  | { type: "SET_SESSION"; session: DocumentSession }
  | { type: "SET_CLOUD_RESPONSE"; response: ExtractionResponse }
  | { type: "SET_ERROR"; error: string }
  | { type: "APPROVE" }
  | { type: "INVALIDATE_APPROVAL" }
  | { type: "RESET" }
  | { type: "SET_MODE"; mode: "mock" | "real" };

function reducer(state: PipelineState, action: Action): PipelineState {
  switch (action.type) {
    case "SET_STAGE":
      return { ...state, stage: action.stage, error: null };
    case "SET_SESSION":
      return { ...state, session: action.session };
    case "SET_CLOUD_RESPONSE":
      return { ...state, cloudResponse: action.response, stage: "complete" };
    case "SET_ERROR":
      return { ...state, stage: "error", error: action.error };
    case "APPROVE":
      if (!state.session) return state;
      return {
        ...state,
        session: {
          ...state.session,
          userApproved: true,
          approvedAt: new Date().toISOString(),
          approvalInvalidated: false,
        },
      };
    case "INVALIDATE_APPROVAL":
      if (!state.session) return state;
      return {
        ...state,
        session: { ...state.session, userApproved: false, approvalInvalidated: true },
      };
    case "RESET":
      return { stage: "idle", session: null, cloudResponse: null, error: null, mode: state.mode };
    case "SET_MODE":
      return { ...state, mode: action.mode };
    default:
      return state;
  }
}

const initial: PipelineState = {
  stage: "idle",
  session: null,
  cloudResponse: null,
  error: null,
  mode: "mock",
};

interface PipelineContextValue {
  state: PipelineState;
  startMockPipeline: (fixtureId: string) => Promise<void>;
  approve: () => void;
  submitToCloud: () => Promise<void>;
  reset: () => void;
  setMode: (m: "mock" | "real") => void;
  reconstructed: Record<string, import("../types/contracts").JsonValue> | null;
}

const PipelineContext = createContext<PipelineContextValue | null>(null);

export function PipelineProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initial);

  const startMockPipeline = useCallback(async (fixtureId: string) => {
    dispatch({ type: "RESET" });
    dispatch({ type: "SET_STAGE", stage: "importing" });
    try {
      const session = await runMockPipeline(fixtureId, (s) =>
        dispatch({ type: "SET_STAGE", stage: s as PipelineStage }),
      );
      dispatch({ type: "SET_SESSION", session });
    } catch (e) {
      dispatch({ type: "SET_ERROR", error: String(e) });
    }
  }, []);

  const approve = useCallback(() => {
    dispatch({ type: "APPROVE" });
  }, []);

  const submitToCloud = useCallback(async () => {
    if (!state.session) return;
    dispatch({ type: "SET_STAGE", stage: "transmitting" });
    try {
      let response: ExtractionResponse;
      if (state.mode === "mock") {
        response = await runMockCloudExtraction(state.session);
      } else {
        dispatch({ type: "SET_STAGE", stage: "transmitting" });
        response = await extractDocument(state.session, state.session.userApproved);
      }
      dispatch({ type: "SET_STAGE", stage: "reconstructing" });
      await new Promise(r => setTimeout(r, 300));
      dispatch({ type: "SET_CLOUD_RESPONSE", response });
    } catch (e) {
      dispatch({ type: "SET_ERROR", error: String(e) });
    }
  }, [state.session, state.mode]);

  const reset = useCallback(() => dispatch({ type: "RESET" }), []);
  const setMode = useCallback((m: "mock" | "real") => dispatch({ type: "SET_MODE", mode: m }), []);

  const reconstructed =
    state.cloudResponse && state.session
      ? reconstructValues(state.cloudResponse.extracted_fields, state.session.mappingTable)
      : null;

  return (
    <PipelineContext.Provider
      value={{ state, startMockPipeline, approve, submitToCloud, reset, setMode, reconstructed }}
    >
      {children}
    </PipelineContext.Provider>
  );
}

export function usePipeline(): PipelineContextValue {
  const ctx = useContext(PipelineContext);
  if (!ctx) throw new Error("usePipeline must be used inside PipelineProvider");
  return ctx;
}
