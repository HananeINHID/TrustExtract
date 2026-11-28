import { useNavigate } from "react-router-dom";
import { FilePlus } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import { isFirebaseConfigured } from "../config/firebase";

export function DashboardPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { state, setMode } = usePipeline();
  const firebaseConfigured = state.mode === "real" && isFirebaseConfigured();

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
            Real Mode — Local AI + Firebase
          </button>
        </div>
        {state.mode === "mock" && <p className="text-xs text-[#66645F] mt-3">Using synthetic fixtures. No real documents or API calls.</p>}
        {state.mode === "real" && <p className="text-xs text-[#66645F] mt-3">The Local AI Companion processes PDFs on this device. Firebase AI Logic extracts fields after you approve the privacy preview.</p>}
      </div>

      {/* Service status */}
      <div className="mb-10 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Local AI Companion</p>
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full pulse-dot bg-[#C3C9AA]" />
            <span className="text-sm text-[#20201E]">XLM-RoBERTa</span>
          </div>
          <Badge tone="demo" className="mt-2">Connection checked on upload</Badge>
        </div>

        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Firebase AI Logic</p>
          <span className="text-sm text-[#20201E]">{state.mode === "mock"
            ? "Inactive in Mock Mode"
            : firebaseConfigured ? "Configured for approved extraction" : "Firebase configuration missing"}</span>
        </div>

        <div className="border border-[#E2DDD4] rounded-sm p-4 bg-[#FFFEF8]">
          <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-3">Academic FastAPI backend</p>
          <span className="text-sm text-[#66645F]">Local benchmark and evaluation only</span>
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
