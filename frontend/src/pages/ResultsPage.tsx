import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, FileText, RotateCcw } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { CodeBlock } from "../components/ui/CodeBlock";
import { Separator } from "../components/ui/Separator";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import type { JsonValue } from "../types/contracts";

type View = "structured" | "json" | "reconstructed";

function JsonValueRenderer({ value, depth = 0 }: { value: JsonValue; depth?: number }) {
  if (value === null) return <span className="text-[#66645F] font-mono text-sm">null</span>;
  if (typeof value === "boolean") return <span className="text-[#842D42] font-mono text-sm">{String(value)}</span>;
  if (typeof value === "number") return <span className="text-[#3D4A2A] font-mono text-sm">{value}</span>;
  if (typeof value === "string") {
    // Highlight placeholder tokens within strings
    const parts = value.split(/(\[[A-Z]+_\d+\])/g);
    return (
      <span className="font-mono text-sm text-[#20201E]">
        {parts.map((p, i) =>
          /^\[[A-Z]+_\d+\]$/.test(p)
            ? <span key={i} className="placeholder-token">{p}</span>
            : <span key={i}>{p}</span>
        )}
      </span>
    );
  }
  if (Array.isArray(value)) {
    return (
      <div className={`${depth > 0 ? "ml-4" : ""}`}>
        {value.map((item, i) => (
          <div key={i} className="flex items-start gap-2 py-0.5">
            <span className="font-mono text-xs text-[#66645F] mt-0.5">[{i}]</span>
            <JsonValueRenderer value={item} depth={depth + 1} />
          </div>
        ))}
      </div>
    );
  }
  // Object
  return (
    <div className={`${depth > 0 ? "ml-4" : ""} space-y-1`}>
      {Object.entries(value).map(([k, v]) => (
        <div key={k} className="flex items-start gap-2">
          <span className="font-mono text-xs text-[#66645F] flex-shrink-0 mt-0.5">{k}:</span>
          <JsonValueRenderer value={v} depth={depth + 1} />
        </div>
      ))}
    </div>
  );
}

function PrivacyReceipt() {
  const { t } = useI18n();
  const { state } = usePipeline();
  if (!state.session || !state.cloudResponse) return null;
  const { session, cloudResponse } = state;
  return (
    <div className="border border-[#E2DDD4] rounded-sm overflow-hidden mt-8">
      <div className="bg-[#20201E] text-[#FFFEF8] px-5 py-4">
        <p className="font-editorial text-lg font-light">{t.receipt.title}</p>
        <p className="font-mono text-xs text-[#D8CDBD] tracking-widest uppercase mt-0.5">
          TrustExtract · Privacy-first hybrid AI
        </p>
      </div>
      <div className="p-5 bg-[#FFFEF8] grid grid-cols-2 gap-4 font-mono text-sm">
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.docId}</p><p>{session.documentId}</p></div>
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.docType}</p><p>{session.documentType}</p></div>
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.language}</p><p>{session.language.toUpperCase()}</p></div>
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.entitiesProtected}</p><p>{session.entities.length}</p></div>
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.approvedAt}</p><p className="text-xs">{session.approvedAt ?? "—"}</p></div>
        <div><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.inferenceSource}</p><p className="text-xs">{cloudResponse.inference_source ?? "—"}</p></div>
        <div className="col-span-2"><p className="text-xs text-[#66645F] uppercase tracking-widest">{t.receipt.originalDataLeft}</p><p className="text-[#3D4A2A] font-semibold">{t.receipt.no}</p></div>
      </div>
      <div className="border-t border-[#E2DDD4] px-5 py-3 bg-[#F4F0E6]">
        <p className="text-xs text-[#66645F] italic">{t.receipt.receiptNote}</p>
      </div>
    </div>
  );
}

export function ResultsPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { state, reconstructed, reset } = usePipeline();
  const [view, setView] = useState<View>("structured");
  const [showReceipt, setShowReceipt] = useState(false);

  if (!state.cloudResponse || !state.session) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-14">
        <p className="text-[#66645F]">{t.results.noResults}</p>
        <Button variant="secondary" className="mt-4" onClick={() => navigate("/upload")}>{t.back}</Button>
      </div>
    );
  }

  const { cloudResponse, session } = state;
  const fields = cloudResponse.extracted_fields;

  const exportData = {
    document_id: cloudResponse.document_id,
    document_type: cloudResponse.document_type,
    status: cloudResponse.status,
    inference_source: cloudResponse.inference_source,
    extracted_fields: view === "reconstructed" ? reconstructed : fields,
  };

  const handleExport = () => {
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${session.documentId}_extracted.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <div className="mb-8 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.results.title}</p>
          <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.results.title}</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge tone={cloudResponse.status === "success" ? "local" : cloudResponse.status === "partial" ? "warning" : "cloud"}>
            {cloudResponse.status.toUpperCase()}
          </Badge>
          {state.mode === "mock" && <Badge tone="demo">{t.demoMode}</Badge>}
        </div>
      </div>

      {cloudResponse.status === "partial" && cloudResponse.warnings.length > 0 && (
        <div className="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-sm text-sm text-amber-800">
          <p className="font-medium mb-1">{t.results.warnings}</p>
          {cloudResponse.warnings.map((w, i) => <p key={i} className="font-mono text-xs">{w}</p>)}
        </div>
      )}

      {/* View toggle */}
      <div className="flex gap-1 mb-6 border border-[#E2DDD4] rounded-sm w-fit p-1">
        {(["structured", "json", "reconstructed"] as View[]).map((v) => (
          <button
            key={v}
            onClick={() => setView(v)}
            className={`px-4 py-1.5 text-sm font-interface rounded transition-colors ${
              view === v ? "bg-[#20201E] text-[#FFFEF8]" : "text-[#66645F] hover:text-[#20201E]"
            }`}
          >
            {v === "structured" ? t.results.viewStructured : v === "json" ? t.results.viewJson : t.results.viewReconstructed}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="border border-[#E2DDD4] rounded-sm overflow-hidden mb-8">
        {view === "structured" && (
          <div className="p-6 bg-[#FFFEF8] space-y-4">
            {Object.entries(fields).map(([key, value]) => (
              <div key={key} className="border-b border-[#F4F0E6] pb-3 last:border-0 last:pb-0">
                <p className="font-mono text-xs text-[#66645F] uppercase tracking-widest mb-1">{key}</p>
                <JsonValueRenderer value={value} />
              </div>
            ))}
          </div>
        )}
        {view === "json" && (
          <CodeBlock value={fields} label="Protected extracted fields (pseudonymized)" maxHeight="500px" />
        )}
        {view === "reconstructed" && reconstructed && (
          <div className="p-6 bg-[#FFFEF8] space-y-4">
            {Object.entries(reconstructed).map(([key, value]) => (
              <div key={key} className="border-b border-[#F4F0E6] pb-3 last:border-0 last:pb-0">
                <p className="font-mono text-xs text-[#66645F] uppercase tracking-widest mb-1">{key}</p>
                <JsonValueRenderer value={value} />
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex flex-wrap gap-3 mb-8">
        <Button variant="secondary" onClick={handleExport}>
          <Download size={15} /> {t.results.exportJson}
        </Button>
        <Button variant="ghost" onClick={() => setShowReceipt(!showReceipt)}>
          <FileText size={15} /> {t.results.printReceipt}
        </Button>
        <Button variant="ghost" onClick={() => { reset(); navigate("/upload"); }}>
          <RotateCcw size={15} /> New case
        </Button>
      </div>

      <Separator />

      {showReceipt && <PrivacyReceipt />}
    </div>
  );
}
