import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FilePlus, AlertCircle, CheckCircle } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import { fetchHealth } from "../services/api";

export function DashboardPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { state, setMode } = usePipeline();
  const [health, setHealth] = useState<{ status: string; gemini_configured: boolean } | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    if (state.mode !== "real") return;
    let current = true;
    setHealth(null);
    setHealthError(false);
    fetchHealth()
      .then(result => { if (current) setHealth(result); })
      .catch(() => { if (current) setHealthError(true); });
    return () => { current = false; };
  }, [state.mode]);

  return (
    <div className="mx-auto max-w-6xl px-6 py-14">
      <div className="mb-10">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">Workspace</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">Every document has a story.</h1>
        <p className="text-[#66645F] mt-2">Process it with confidence.</p>
      </div>

      {/* Mode toggle */}
      <div className="mb-10 p-5 border border-[#E2DDD4] rounded-sm bg-[#F4F0E6]">
        <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Operating mode</p>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => setMode("mock")}
            className={`px-4 py-2 text-sm border rounded-sm font-interface transition-colors ${state.mode === "mock" ? "border-[#842D42] bg-[#F5EEF0] text-[#842D42]" : "border-[#E2DDD4] text-[#66645F] hover:border-[#842D42]"}`}
          >
            Mock Mode — Synthetic data
          </button>
          <button
            onClick={() => setMode("real")}
            className={`px-4 py-2 text-sm border rounded-sm font-interface transition-colors ${state.mode === "real" ? "border-[#842D42] bg-[#F5EEF0] text-[#842D42]" : "border-[#E2DDD4] text-[#66645F] hover:border-[#842D42]"}`}
          >
            Real Mode — Local FastAPI
          </button>
        </div>
        {state.mode === "mock" && <p className="text-xs text-[#66645F] mt-3">Using synthetic fixtures. No real documents or API calls.</p>}
        {state.mode === "real" && <p className="text-xs text-[#66645F] mt-3">Uses the local FastAPI endpoint after approval. Real files also require the Local AI adapter.</p>}
      </div>

      {/* Service status */}
      <div className="mb-10 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Local AI</p>
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full pulse-dot bg-[#C3C9AA]" />
            <span className="text-sm text-[#20201E]">XLM-RoBERTa</span>
          </div>
          <Badge tone="demo" className="mt-2">Integration pending</Badge>
        </div>

        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Cloud AI</p>
          <div className="flex items-center gap-2">
            {state.mode === "mock" ? (
              <span className="text-sm text-[#66645F]">Inactive in Mock Mode</span>
            ) : healthError ? (
              <><AlertCircle size={14} className="text-red-500" /><span className="text-sm text-red-700">Unreachable</span></>
            ) : health ? (
              <><CheckCircle size={14} className="text-[#3D4A2A]" /><span className="text-sm text-[#20201E]">{health.status}</span></>
            ) : (
              <><span className="w-2 h-2 rounded-full bg-[#D8CDBD] shimmer" /><span className="text-sm text-[#66645F]">Checking…</span></>
            )}
          </div>
          {state.mode === "real" && health && <Badge tone={health.gemini_configured ? "local" : "warning"} className="mt-2">{health.gemini_configured ? "Gemini configured" : "Gemini not configured"}</Badge>}
        </div>

        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Firebase</p>
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#D8CDBD]" />
            <span className="text-sm text-[#66645F]">AI Logic adapter pending</span>
          </div>
          <Badge tone="demo" className="mt-2">Planned</Badge>
        </div>
      </div>

      {/* Empty state */}
      {state.stage === "idle" && (
        <div className="text-center py-16 border-2 border-dashed border-[#E2DDD4] rounded-sm">
          <p className="font-editorial text-2xl font-light text-[#20201E] mb-3">No documents yet</p>
          <p className="text-[#66645F] mb-6">Start by opening a document or trying a synthetic sample.</p>
          <Button onClick={() => navigate("/upload")}>
            <FilePlus size={16} /> {t.nav.newCase}
          </Button>
        </div>
      )}

      {/* Active session indicator */}
      {state.stage !== "idle" && (
        <div className="p-5 border border-[#E2DDD4] rounded-sm bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-2">Active session</p>
          <p className="text-sm text-[#20201E]">{state.session?.documentId ?? "—"}</p>
          <div className="flex gap-2 mt-3">
            <Badge tone="neutral">{state.stage}</Badge>
            {state.session && <Badge tone="demo">{state.session.documentType}</Badge>}
          </div>
          <Button variant="secondary" size="sm" className="mt-4" onClick={() => navigate(state.cloudResponse ? "/results" : state.session ? "/anonymization" : "/upload")}>
            Continue →
          </Button>
        </div>
      )}
    </div>
  );
}
