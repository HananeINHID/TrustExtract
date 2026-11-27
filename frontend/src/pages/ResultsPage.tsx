import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, FileText, RotateCcw, AlertTriangle } from "lucide-react";
import { Button } from "../components/ui/Button";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import type { JsonValue } from "../types/contracts";

type View = "structured" | "json" | "reconstructed";

/** Recursively render a JsonValue with visual differentiation for tokens */
function FieldValue({ value, depth = 0 }: { value: JsonValue; depth?: number }) {
  if (value === null) return <span className="font-mono text-[11px] text-[#66645F] italic">null</span>;
  if (typeof value === "boolean") return <span className="font-mono text-[11px] text-[#842D42]">{String(value)}</span>;
  if (typeof value === "number") return <span className="font-mono text-[11px] text-[#3D4A2A]">{value}</span>;
  if (typeof value === "string") {
    const parts = value.split(/(\[[A-Z]+_\d+\])/g);
    return (
      <span className="font-mono text-[11px] text-[#20201E] [overflow-wrap:anywhere]">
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
      <div className={depth > 0 ? "min-w-0 sm:ml-3" : ""}>
        {value.map((item, i) => (
          <div key={i} className="flex min-w-0 items-start gap-2 py-0.5">
            <span className="font-mono text-[9px] text-[#66645F] mt-0.5 w-5 flex-shrink-0">[{i}]</span>
            <FieldValue value={item} depth={depth + 1} />
          </div>
        ))}
      </div>
    );
  }
  // Object
  return (
    <div className={depth > 0 ? "min-w-0 border-l border-[#E2DDD4] pl-2 sm:ml-3 sm:pl-3" : ""}>
      {Object.entries(value).map(([k, v]) => (
        <div key={k} className="flex min-w-0 flex-col items-start gap-1 py-0.5 sm:flex-row sm:gap-2">
          <span className="font-mono text-[9px] text-[#66645F] mt-0.5 break-all sm:w-28 sm:flex-none">{k}:</span>
          <FieldValue value={v} depth={depth + 1} />
        </div>
      ))}
    </div>
  );
}

function PrivacyReceipt({ onClose }: { onClose: () => void }) {
  const { t } = useI18n();
  const { state } = usePipeline();
  if (!state.session || !state.cloudResponse) return null;
  const { session, cloudResponse } = state;
  const issuedAt = new Date().toISOString();

  return (
    <div className="border border-[#E2DDD4] overflow-hidden mt-8">
      {/* Receipt header */}
      <div className="bg-[#20201E] text-[#F4F0E6] px-6 py-5 flex items-start justify-between">
        <div>
          <p className="font-mono text-[9px] tracking-[0.25em] text-[#C3C9AA] uppercase mb-1">
            Privacy Processing Receipt
          </p>
          <p className="font-editorial text-2xl font-light">{t.receipt.title}</p>
        </div>
        <button onClick={onClose} className="font-mono text-[10px] text-[#C3C9AA] hover:text-white mt-1">✕</button>
      </div>

      {/* Dossier fields */}
      <div className="bg-[#FFFEF8] grid grid-cols-2 md:grid-cols-3 gap-0 font-mono text-xs">
        {[
          [t.receipt.docId,           session.documentId],
          [t.receipt.docType,         session.documentType.replace(/_/g, " ")],
          [t.receipt.language,        session.language.toUpperCase()],
          [t.receipt.entitiesProtected, String(session.entities.length)],
          [t.receipt.approvedAt,      session.approval?.approvedAt ?? "—"],
          [t.receipt.inferenceSource, state.mode === "mock" ? "Synthetic fixture" : (cloudResponse.inference_source ?? "—")],
        ].map(([label, value]) => (
          <div key={label} className="border-b border-r border-[#E2DDD4] p-4">
            <p className="text-[9px] tracking-widest text-[#66645F] uppercase mb-1">{label}</p>
            <p className="text-[11px] text-[#20201E]">{value}</p>
          </div>
        ))}
        <div className="border-b border-r border-[#E2DDD4] p-4 col-span-2">
          <p className="text-[9px] tracking-widest text-[#66645F] uppercase mb-1">{t.receipt.originalDataLeft}</p>
          <p className="text-[11px] text-[#3D4A2A] font-semibold">{t.receipt.no} — 0 original values serialized</p>
        </div>
        <div className="border-b border-[#E2DDD4] p-4">
          <p className="text-[9px] tracking-widest text-[#66645F] uppercase mb-1">Receipt issued</p>
          <p className="text-[9px] text-[#66645F]">{issuedAt}</p>
        </div>
      </div>

      {/* Footer seal */}
      <div className="border-t border-[#E2DDD4] px-5 py-4 bg-[#F4F0E6] flex items-center justify-between gap-4">
        <p className="font-mono text-[9px] text-[#66645F] italic max-w-lg">{t.receipt.receiptNote}</p>
        <div className="border-2 border-[#842D42] rounded-full px-3 py-1 flex-shrink-0" style={{ transform: "rotate(-8deg)" }}>
          <span className="font-mono text-[7px] tracking-[0.2em] text-[#842D42] uppercase">Processed</span>
        </div>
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
  const receiptRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (showReceipt && receiptRef.current) {
      receiptRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [showReceipt]);

  if (!state.cloudResponse || !state.session) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-20 text-center">
        <div className="mb-4 text-5xl font-editorial font-light text-[#D8CDBD]">∅</div>
        <p className="font-editorial text-2xl font-light text-[#20201E] mb-3">{t.results.noResults}</p>
        <Button variant="secondary" className="mt-4" onClick={() => navigate("/upload")}>← {t.back}</Button>
      </div>
    );
  }

  const { cloudResponse, session } = state;
  const fields = cloudResponse.extracted_fields;
  const displayFields = view === "reconstructed" ? (reconstructed ?? fields) : fields;

  const handleExport = (exportView: "pseudonymized" | "reconstructed") => {
    if (exportView === "reconstructed" && (!reconstructed || !window.confirm(
      "This download contains original sensitive values. Save it only in a trusted local location. Continue?",
    ))) return;

    const exportData = {
      document_id: cloudResponse.document_id,
      document_type: cloudResponse.document_type,
      status: cloudResponse.status,
      inference_source: cloudResponse.inference_source,
      view: exportView,
      mode: state.mode,
      extracted_fields: exportView === "reconstructed" ? reconstructed : fields,
    };
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${session.documentId}_${exportView}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusColor = cloudResponse.status === "success"
    ? "text-[#3D4A2A] border-[#C3C9AA] bg-[#C3C9AA]/20"
    : cloudResponse.status === "partial"
    ? "text-amber-700 border-amber-300 bg-amber-50"
    : "text-red-700 border-red-300 bg-red-50";

  return (
    <div className="bg-[#FFFEF8] min-h-screen">
      {/* ── Page header ──────────────────────────────────────── */}
      <div className="border-b border-[#E2DDD4] bg-[#F4F0E6] px-6 py-5">
        <div className="mx-auto max-w-6xl flex items-center justify-between gap-4 flex-wrap">
          <div>
            <p className="font-mono text-[9px] tracking-[0.25em] text-[#842D42] uppercase mb-1">Dossier extraction</p>
            <h1 className="font-editorial text-3xl font-light text-[#20201E]">{t.results.title}</h1>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            <span className={`font-mono text-[9px] border px-2 py-1 rounded-sm uppercase tracking-widest ${statusColor}`}>
              {cloudResponse.status}
            </span>
            <span className="font-mono text-[9px] text-[#66645F] border border-[#E2DDD4] px-2 py-1 rounded-sm">
              {session.documentId}
            </span>
            {state.mode === "mock" && (
              <span className="font-mono text-[9px] border border-[#D8CDBD] text-[#66645F] px-2 py-1 rounded-sm uppercase tracking-widest">Demo</span>
            )}
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-6xl px-6 py-8">

        {/* Warnings */}
        {cloudResponse.status === "partial" && cloudResponse.warnings.length > 0 && (
          <div className="mb-6 flex items-start gap-3 p-4 bg-amber-50 border border-amber-200 text-amber-800 text-sm">
            <AlertTriangle size={15} className="mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-mono text-[9px] font-medium uppercase tracking-widest mb-1">{t.results.warnings}</p>
              {cloudResponse.warnings.map((w, i) => (
                <p key={i} className="font-mono text-[10px]">{w}</p>
              ))}
            </div>
          </div>
        )}

        {/* View toggle */}
        <div className="flex flex-wrap gap-0 mb-6 border border-[#E2DDD4] w-fit max-w-full">
          {(["structured", "json", "reconstructed"] as View[]).map((v, i) => (
            <button
              key={v}
              onClick={() => setView(v)}
              className={`flex items-baseline gap-2 px-3 py-2.5 text-xs sm:px-5 sm:text-sm font-interface border-r last:border-r-0 border-[#E2DDD4] transition-colors ${
                view === v ? "bg-[#20201E] text-[#F4F0E6]" : "bg-[#F4F0E6] text-[#66645F] hover:text-[#20201E]"
              }`}
            >
              <span className={`font-mono text-[9px] ${view === v ? "text-[#E58DA1]" : "text-[#66645F]"}`}>
                {String(i + 1).padStart(2, "0")}
              </span>
              {v === "structured" ? t.results.viewStructured : v === "json" ? t.results.viewJson : t.results.viewReconstructed}
            </button>
          ))}
        </div>

        {/* Content panel */}
        <div className="border border-[#E2DDD4] overflow-hidden mb-6">
          <div className="border-b border-[#E2DDD4] px-5 py-3 bg-[#20201E] flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-3">
              <span className="font-mono text-[9px] tracking-[0.2em] text-[#C3C9AA] uppercase">
                {view === "structured" ? "Extracted fields · Protected" : view === "json" ? "Raw JSON · Protected" : "Reconstructed · Original values"}
              </span>
              {view === "reconstructed" && (
                <span className="font-mono text-[8px] text-[#C3C9AA] border border-[#C3C9AA]/20 px-1.5 py-0.5 rounded-sm">
                  Reconstructed locally
                </span>
              )}
            </div>
            <span className="font-mono text-[9px] text-[#66645F]">
              {Object.keys(fields).length} fields
            </span>
          </div>

          {view === "json" ? (
            <pre className="font-mono text-xs text-[#20201E] bg-[#FFFEF8] p-6 overflow-auto max-h-[500px] leading-relaxed">
              {JSON.stringify(fields, null, 2)}
            </pre>
          ) : (
            <div className="bg-[#FFFEF8] divide-y divide-[#F4F0E6]">
              {Object.entries(displayFields).map(([key, value]) => (
                <div key={key} className="grid grid-cols-1 gap-2 px-4 py-4 sm:grid-cols-[minmax(0,12rem)_minmax(0,1fr)] sm:gap-6 sm:px-6 hover:bg-[#F4F0E6]/50 transition-colors">
                  <div className="min-w-0 break-all">
                    <p className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase">{key.replace(/_/g, " ")}</p>
                  </div>
                  <div className="min-w-0">
                    <FieldValue value={value} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Action bar */}
        <div className="flex flex-wrap items-center gap-3 mb-2 pb-6 border-b border-[#E2DDD4]">
          {session.downloadUrl && session.processingMode === "local" && (
            <a
              href={session.downloadUrl}
              download="document_anonymise.pdf"
              className="inline-flex items-center gap-2 px-4 py-2 text-sm font-interface border border-[#842D42] text-white bg-[#842D42] hover:bg-[#6E2537] transition-colors rounded-sm"
            >
              <Download size={14} />
              Télécharger le PDF anonymisé
            </a>
          )}
          <Button variant="secondary" onClick={() => handleExport("pseudonymized")}>
            <Download size={14} /> Export pseudonymized JSON
          </Button>
          <Button variant="secondary" disabled={!reconstructed} onClick={() => handleExport("reconstructed")}>
            <Download size={14} /> Export reconstructed JSON (sensitive)
          </Button>
          <Button variant="ghost" onClick={() => setShowReceipt(!showReceipt)}>
            <FileText size={14} /> {t.results.printReceipt}
          </Button>
          <Button variant="ghost" onClick={() => { reset(); navigate("/upload"); }}>
            <RotateCcw size={14} /> New case
          </Button>

          {/* Metadata */}
          <div className="ml-auto font-mono text-[9px] text-[#66645F] text-right space-y-0.5">
            <p>Inference: {state.mode === "mock" ? "Synthetic fixture" : (cloudResponse.inference_source ?? "—")}</p>
            <p>Document: {session.documentType} · {session.language.toUpperCase()}</p>
          </div>
        </div>

        {/* Privacy Receipt */}
        {showReceipt && (
          <div ref={receiptRef}>
            <PrivacyReceipt onClose={() => setShowReceipt(false)} />
          </div>
        )}
      </div>
    </div>
  );
}
