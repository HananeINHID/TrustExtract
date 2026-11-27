import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { CheckCircle, AlertTriangle, Loader2 } from "lucide-react";
import { Button } from "../components/ui/Button";
import { usePipeline } from "../contexts/PipelineContext";
import { useI18n } from "../i18n/index";
import type { PipelineStage } from "../types/contracts";

interface StageInfo {
  stage: PipelineStage;
  system: "local" | "cloud" | "reconstruct";
}

const STAGES: StageInfo[] = [
  { stage: "importing",             system: "local" },
  { stage: "extracting_text",       system: "local" },
  { stage: "detecting_entities",    system: "local" },
  { stage: "pseudonymizing",        system: "local" },
  { stage: "awaiting_approval",     system: "local" },
  { stage: "transmitting",          system: "cloud" },
  { stage: "extracting_structured", system: "cloud" },
  { stage: "reconstructing",        system: "reconstruct" },
  { stage: "complete",              system: "reconstruct" },
];

function getStageIndex(s: PipelineStage): number {
  return STAGES.findIndex(st => st.stage === s);
}

const systemColors: Record<string, string> = {
  local:       "text-[#3D4A2A] bg-[#C3C9AA]/30 border-[#C3C9AA]",
  cloud:       "text-[#842D42] bg-[#F5EEF0] border-[#D4B0B8]",
  reconstruct: "text-[#20201E] bg-[#F4F0E6] border-[#D8CDBD]",
};

const systemLabels: Record<string, string> = {
  local:       "XLM-RoBERTa (local)",
  cloud:       "Gemini (cloud)",
  reconstruct: "Local reconstruction",
};

export function ExtractionPage() {
  const { t } = useI18n();
  const { state, cancel } = usePipeline();
  const pending = state.stage === "transmitting" || state.stage === "extracting_structured";
  const navigate = useNavigate();
  const currentIdx = getStageIndex(state.stage);

  useEffect(() => {
    if (state.stage === "complete") {
      navigate("/results");
    }
  }, [state.stage, navigate]);

  const stageLabelKey = `stage_${state.stage}` as keyof typeof t.bridge;

  return (
    <div className="mx-auto max-w-2xl px-6 py-14">
      <div className="mb-10">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.bridge.title}</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.bridge.title}</h1>
      </div>

      {state.error && (
        <div role="alert" className="mb-6 flex items-start gap-3 p-4 bg-red-50 border border-red-200 rounded-sm text-red-800 text-sm">
          <AlertTriangle size={16} className="mt-0.5 flex-shrink-0" />
          {state.error}
        </div>
      )}

      <div className="space-y-1">
        {STAGES.map((stageInfo, idx) => {
          const isComplete = currentIdx > idx;
          const isActive = currentIdx === idx;
          const isPending = currentIdx < idx;
          const labelKey = `stage_${stageInfo.stage}` as keyof typeof t.bridge;
          const label = t.bridge[labelKey] ?? stageInfo.stage;

          return (
            <div
              key={stageInfo.stage}
              className={`flex items-center gap-4 py-3 px-4 rounded-sm transition-all ${
                isActive ? "bg-[#F4F0E6]" : ""
              }`}
            >
              {/* Status indicator */}
              <div className="flex-shrink-0 w-6 h-6 flex items-center justify-center">
                {isComplete ? (
                  <CheckCircle size={18} className="text-[#3D4A2A]" />
                ) : isActive ? (
                  <Loader2 size={18} className="text-[#842D42] animate-spin" />
                ) : (
                  <div className="w-4 h-4 rounded-full border border-[#D8CDBD]" />
                )}
              </div>

              {/* Label */}
              <span className={`flex-1 text-sm ${isActive ? "font-medium text-[#20201E]" : isPending ? "text-[#66645F]" : "text-[#20201E]"}`}>
                {label as string}
              </span>

              {/* System badge */}
              {(isActive || isComplete) && (
                <span className={`font-mono text-[10px] px-2 py-0.5 rounded border ${systemColors[stageInfo.system]}`}>
                  {state.mode === "mock" && stageInfo.system !== "reconstruct" ? "Synthetic fixture" : systemLabels[stageInfo.system]}
                </span>
              )}
            </div>
          );
        })}
      </div>

      {state.stage === "awaiting_approval" && (
        <div className="mt-8 p-5 bg-[#F5EEF0] border border-[#D4B0B8] rounded-sm text-sm text-[#66645F]">
          <p className="font-medium text-[#20201E] mb-1">{state.error ? "Extraction did not complete" : "Waiting for your approval"}</p>
          <p>{state.error ? "Return to the reviewed preview to retry." : t.privacyLens.approvalWarning}</p>
          <Button variant="secondary" className="mt-4" onClick={() => navigate("/anonymization")}>Return to Privacy Lens</Button>
        </div>
      )}

      {pending && <Button variant="secondary" className="mt-6" onClick={() => { cancel(); navigate("/anonymization"); }}>{t.cancel}</Button>}

      {state.stage === "idle" && (
        <div className="mt-8 text-sm text-[#66645F]">
          <p>No pipeline is running. <a href="/upload" className="text-[#842D42] hover:underline">Start a new case.</a></p>
        </div>
      )}

      {/* Stage description */}
      {state.stage !== "idle" && state.stage !== "complete" && state.stage !== "error" && (
        <div className="mt-8 p-4 border border-[#E2DDD4] rounded-sm bg-[#FFFEF8]">
          <p className="font-mono text-xs text-[#66645F] uppercase tracking-widest mb-1">Current stage</p>
          <p className="text-sm text-[#20201E]">{t.bridge[stageLabelKey] as string}</p>
        </div>
      )}
    </div>
  );
}
