import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import { Badge } from "../components/ui/Badge";

export function HistoryPage() {
  const { t } = useI18n();
  const { state } = usePipeline();
  return (
    <div className="mx-auto max-w-4xl px-6 py-14">
      <div className="mb-8">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.nav.history}</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.nav.history}</h1>
      </div>
      {state.session ? (
        <div className="border border-[#E2DDD4] rounded-sm overflow-hidden">
          <div className="bg-[#F4F0E6] border-b border-[#E2DDD4] px-5 py-3">
            <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase">Current session</p>
          </div>
          <div className="p-5 flex items-center gap-4">
            <div className="flex-1">
              <p className="font-mono text-sm text-[#20201E]">{state.session.documentId}</p>
              <p className="text-xs text-[#66645F] mt-1">{state.session.documentType} · {state.session.language.toUpperCase()}</p>
            </div>
            <Badge tone="neutral">{state.stage}</Badge>
            {state.mode === "mock" && <Badge tone="demo">{t.demoMode}</Badge>}
          </div>
        </div>
      ) : (
        <div className="text-center py-16 border-2 border-dashed border-[#E2DDD4] rounded-sm">
          <p className="font-editorial text-2xl font-light text-[#20201E] mb-2">No history yet</p>
          <p className="text-[#66645F] text-sm">Session history is kept locally and resets when you refresh.</p>
        </div>
      )}
    </div>
  );
}
