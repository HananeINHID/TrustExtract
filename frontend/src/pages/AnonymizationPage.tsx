import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, ChevronRight, Download, Eye, EyeOff, Plus, X } from "lucide-react";
import { Button } from "../components/ui/Button";
import { useI18n } from "../i18n/index";
import { hasApprovedPreview, usePipeline } from "../contexts/PipelineContext";
import type { DetectedEntity, PseudonymCategory } from "../types/contracts";
import { buildExtractionPayload } from "../services/api";
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";

const ALL_CATEGORIES = [...NER_CATEGORIES, ...RULE_CATEGORIES];

/** Tokenize pseudonymized text into text segments and placeholder tokens */
function tokenizeText(text: string): Array<{ type: "text" | "token"; value: string }> {
  const regex = /\[([A-Z]+)_(\d+)\]/g;
  const parts: Array<{ type: "text" | "token"; value: string }> = [];
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = regex.exec(text)) !== null) {
    if (m.index > last) parts.push({ type: "text", value: text.slice(last, m.index) });
    parts.push({ type: "token", value: m[0] });
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push({ type: "text", value: text.slice(last) });
  return parts;
}

const CATEGORY_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  GIVENNAME:    { bg: "#F5EEF0", border: "#D4B0B8", text: "#842D42" },
  SURNAME:      { bg: "#F5EEF0", border: "#D4B0B8", text: "#842D42" },
  DATE:         { bg: "#F5F0D8", border: "#D8C87A", text: "#5A4A1A" },
  COMPANY:      { bg: "#EEF2E8", border: "#A8B890", text: "#3D4A2A" },
  SALARY:       { bg: "#EEF2E8", border: "#A8B890", text: "#3D4A2A" },
  AMOUNT:       { bg: "#EEF2E8", border: "#A8B890", text: "#3D4A2A" },
  SOCIALNUM:    { bg: "#F0ECF8", border: "#B0A0D0", text: "#3A2A5A" },
  EMAIL:        { bg: "#E8F0F8", border: "#90B0D8", text: "#1A3A5A" },
  TELEPHONENUM: { bg: "#E8F0F8", border: "#90B0D8", text: "#1A3A5A" },
  STREET:       { bg: "#F8F0E8", border: "#D8B890", text: "#5A3A1A" },
  CITY:         { bg: "#F8F0E8", border: "#D8B890", text: "#5A3A1A" },
  ZIPCODE:      { bg: "#F8F0E8", border: "#D8B890", text: "#5A3A1A" },
  BUILDINGNUM:  { bg: "#F8F0E8", border: "#D8B890", text: "#5A3A1A" },
  default:      { bg: "#F4F0E6", border: "#D8CDBD", text: "#66645F" },
};

function categoryColor(cat: string) {
  return CATEGORY_COLORS[cat] ?? CATEGORY_COLORS.default;
}

function ProtectedTextPanel({ text }: { text: string }) {
  const parts = tokenizeText(text);
  return (
    <pre className="font-mono text-xs text-[#20201E] bg-[#FFFEF8] leading-[2] whitespace-pre-wrap overflow-auto max-h-72 p-4">
      {parts.map((p, i) => {
        if (p.type !== "token") return <span key={i}>{p.value}</span>;
        const cat = p.value.match(/\[([A-Z]+)_\d+\]/)?.[1] ?? "default";
        const c = categoryColor(cat);
        return (
          <span
            key={i}
            className="rounded-[2px] border px-1 py-0 text-[9px] font-mono inline-flex items-baseline gap-0.5"
            style={{ background: c.bg, borderColor: c.border, color: c.text }}
          >
            {p.value}
          </span>
        );
      })}
    </pre>
  );
}

function EntityRow({ entity, onRemove, onReclassify }: {
  entity: DetectedEntity;
  onRemove?: (id: string) => void;
  onReclassify?: (id: string, category: PseudonymCategory) => void;
}) {
  const c = categoryColor(entity.category);
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] md:grid-cols-[120px_minmax(0,1.5fr)_28px_150px_72px] gap-3 items-center py-2.5 border-b border-[#F4F0E6] last:border-0 text-xs">
      {/* Category */}
      <select
        aria-label="Change entity category"
        className="font-mono text-[9px] px-1.5 py-0.5 border rounded-[2px] justify-self-start max-w-full"
        style={{ background: c.bg, borderColor: c.border, color: c.text }}
        value={entity.category}
        disabled={!onReclassify}
        onChange={event => onReclassify?.(entity.id, event.target.value as PseudonymCategory)}
      >
        {ALL_CATEGORIES.map(category => <option key={category}>{category}</option>)}
      </select>
      {/* Original value */}
      <span className="font-mono text-[11px] text-[#20201E] truncate" title={entity.originalValue}>
        "{entity.originalValue}"
      </span>
      {/* Arrow */}
      <span className="hidden md:block text-[#8E8A82] text-center">→</span>
      {/* Pseudonym */}
      <span
        className="font-mono text-[9px] px-1.5 py-0.5 border rounded-[2px] justify-self-start"
        style={{ background: c.bg, borderColor: c.border, color: c.text }}
      >
        {entity.pseudonym}
      </span>
      {/* Source + remove */}
      <div className="flex items-center justify-end gap-2">
        <span className="font-mono text-[8px] text-[#66645F] uppercase">{entity.source}</span>
        <button
          disabled={!onRemove}
          onClick={() => onRemove?.(entity.id)}
          className="text-[#8E8A82] hover:text-red-600 transition-colors"
          aria-label={`Remove ${entity.category} entity`}
        >
          <X size={12} />
        </button>
      </div>
    </div>
  );
}

export function AnonymizationPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { state, setApproval, addEntity, removeEntity, reclassifyEntity, submitToCloud, cancel } = usePipeline();
  const [showPayload, setShowPayload] = useState(false);
  const [addMode, setAddMode] = useState(false);
  const [newEntityValue, setNewEntityValue] = useState("");
  const [newEntityCategory, setNewEntityCategory] = useState<PseudonymCategory>(NER_CATEGORIES[0]);

  useEffect(() => {
    if (state.stage === "complete") navigate("/results");
  }, [state.stage, navigate]);

  if (!state.session) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-20 text-center">
        <div className="mb-6 text-6xl font-editorial font-light text-[#D8CDBD]">∅</div>
        <p className="font-editorial text-2xl font-light text-[#20201E] mb-3">No document loaded</p>
        <p className="text-[#66645F] mb-6">{t.errors.noDocument}</p>
        <Button variant="secondary" onClick={() => navigate("/upload")}>← {t.newCase.title}</Button>
      </div>
    );
  }

  const { session } = state;
  const { entities } = session;
  const entityCount = entities.length;
  const editable = state.stage === "awaiting_approval";
  const submitting = state.stage === "transmitting" || state.stage === "extracting_structured";
  const confirmed = hasApprovedPreview(session);
  const egress = buildExtractionPayload(session);

  const handleAddEntity = () => {
    addEntity(session, newEntityCategory, newEntityValue.trim());
  };


  return (
    <div className="bg-[#FFFEF8] min-h-screen">
      {/* ── Page header ──────────────────────────────────────── */}
      <div className="border-b border-[#E2DDD4] bg-[#F4F0E6] px-6 py-5">
        <div className="mx-auto max-w-7xl flex items-center justify-between gap-4 flex-wrap">
          <div>
            <p className="font-mono text-[9px] tracking-[0.25em] text-[#842D42] uppercase mb-1">
              {t.privacyLens.title}
            </p>
            <h1 className="font-editorial text-3xl font-light text-[#20201E]">Privacy Lens</h1>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            <span className="font-mono text-[9px] text-[#66645F] border border-[#E2DDD4] px-2 py-1 rounded-sm">
              {session.documentId}
            </span>
            <span className="font-mono text-[9px] text-[#66645F] border border-[#E2DDD4] px-2 py-1 rounded-sm uppercase">
              {session.documentType.replace(/_/g, " ")} · {session.language.toUpperCase()}
            </span>
            {state.mode === "mock" && (
              <span className="font-mono text-[9px] border border-[#D8CDBD] text-[#66645F] px-2 py-1 rounded-sm uppercase tracking-widest">
                Demo
              </span>
            )}
            {state.mode === "real" && (
              <span className="font-mono text-[9px] border border-[#C3C9AA] text-[#3D4A2A] bg-[#C3C9AA]/20 px-2 py-1 rounded-sm uppercase tracking-widest">
                Local AI
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-7xl px-6 py-8">

        {/* ── 3-panel document viewer ───────────────────────── */}
        <div className="grid grid-cols-1 md:grid-cols-[minmax(0,1fr)_40px_minmax(0,1fr)] border border-[#E2DDD4] overflow-hidden mb-6">

          {/* Original panel */}
          <div className="bg-[#FFFEF8]">
            <div className="border-b border-[#E2DDD4] px-5 py-3 flex items-center justify-between bg-[#F4F0E6]">
              <div>
                <p className="font-mono text-[9px] tracking-[0.2em] text-[#66645F] uppercase">01 — Original document</p>
                <p className="font-mono text-[8px] text-[#8E8A82] mt-0.5">Stays on your device · Never transmitted</p>
              </div>
              <span className="font-mono text-[8px] text-[#3D4A2A] border border-[#C3C9AA] bg-[#C3C9AA]/20 px-2 py-0.5 rounded-sm uppercase tracking-widest">
                Local
              </span>
            </div>
            <div className="p-5">
              <pre className="font-mono text-xs text-[#20201E] leading-loose whitespace-pre-wrap overflow-auto max-h-72">
                {session.originalText}
              </pre>
            </div>
          </div>

          {/* Boundary divider */}
          <div className="bg-[#20201E] flex md:flex-col items-center justify-center gap-2 py-2 md:py-4 relative">
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-px h-full bg-[#842D42]/30" />
            </div>
            <div
              className="relative z-10 font-mono text-[8px] tracking-[0.25em] text-[#C3C9AA] uppercase md:[writing-mode:vertical-rl]"
            >
              Privacy boundary
            </div>
            <div className="relative z-10 w-6 h-6 rounded-full bg-[#842D42] flex items-center justify-center">
              <ChevronRight size={12} className="text-[#F4F0E6]" />
            </div>
          </div>

          {/* Protected panel */}
          <div className="bg-[#F4F0E6]">
            <div className="border-b border-[#E2DDD4] px-5 py-3 flex items-center justify-between bg-[#EBE7DD]">
              <div>
                <p className="font-mono text-[9px] tracking-[0.2em] text-[#66645F] uppercase">02 — Protected version</p>
                <p className="font-mono text-[8px] text-[#8E8A82] mt-0.5">Cloud-eligible · Entities replaced by tokens</p>
              </div>
              <span className="font-mono text-[8px] text-[#842D42] border border-[#D4B0B8] bg-[#F5EEF0] px-2 py-0.5 rounded-sm uppercase tracking-widest">
                Cloud-eligible
              </span>
            </div>
            <div className="p-5">
              <ProtectedTextPanel text={session.pseudonymizedText} />
            </div>
          </div>
        </div>

        {/* ── Entity list ──────────────────────────────────────── */}
        <div className="border border-[#E2DDD4] overflow-hidden mb-6">
          <div className="border-b border-[#E2DDD4] px-5 py-3 bg-[#F4F0E6] flex items-center justify-between">
            <div className="flex items-center gap-3">
              <p className="font-mono text-[9px] tracking-[0.2em] text-[#66645F] uppercase">
                Detected entities
              </p>
              <span className="font-mono text-[9px] text-[#842D42] border border-[#D4B0B8] px-2 py-0.5 rounded-sm bg-[#F5EEF0]">
                {entityCount}
              </span>
            </div>
            <button
              disabled={!editable}
              onClick={() => setAddMode(!addMode)}
              className="flex items-center gap-1 text-[10px] font-mono text-[#842D42] hover:text-[#6E2537] transition-colors"
            >
              <Plus size={12} />
              {t.privacyLens.addEntity}
            </button>
          </div>

          <p className="px-5 py-2 text-xs text-[#66645F]">
            Remove only false positives. Removing a span reveals that text in the outgoing preview.
          </p>

          {/* Headers */}
          <div className="hidden md:grid grid-cols-[120px_minmax(0,1.5fr)_28px_150px_72px] gap-3 px-5 py-2 bg-[#FFFEF8] border-b border-[#F4F0E6]">
            <span className="font-mono text-[8px] tracking-widest text-[#66645F] uppercase">Category</span>
            <span className="font-mono text-[8px] tracking-widest text-[#66645F] uppercase">Original value</span>
            <span />
            <span className="font-mono text-[8px] tracking-widest text-[#66645F] uppercase">Token</span>
            <span className="font-mono text-[8px] tracking-widest text-[#66645F] uppercase text-right">Source</span>
          </div>

          <div className="px-5 max-h-64 overflow-auto bg-[#FFFEF8]">
            {entities.length === 0 ? (
              <p className="text-[#66645F] text-sm py-4 text-center font-mono">No entities</p>
            ) : (
              entities.map(e => <EntityRow key={e.id} entity={e} onRemove={editable ? id => removeEntity(session, id) : undefined}
                onReclassify={editable ? (id, category) => reclassifyEntity(session, id, category) : undefined} />)
            )}
          </div>

          {/* Add entity form */}
          {addMode && editable && (
            <div className="border-t border-[#E2DDD4] px-5 py-4 bg-[#F4F0E6] flex flex-wrap items-end gap-3">
              <div>
                <label className="font-mono text-[9px] text-[#66645F] uppercase block mb-1">Category</label>
                <select
                  value={newEntityCategory}
                  onChange={e => setNewEntityCategory(e.target.value as PseudonymCategory)}
                  className="border border-[#E2DDD4] bg-white rounded-sm px-2 py-1.5 text-xs font-mono"
                >
                  {ALL_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="flex-1 min-w-[160px]">
                <label className="font-mono text-[9px] text-[#66645F] uppercase block mb-1">Original value</label>
                <input
                  value={newEntityValue}
                  onChange={e => setNewEntityValue(e.target.value)}
                  className="w-full border border-[#E2DDD4] rounded-sm px-3 py-1.5 text-xs font-mono bg-white"
                  placeholder="e.g. Jean Dupont"
                />
              </div>
              <Button size="sm" variant="primary" onClick={handleAddEntity} disabled={!newEntityValue.trim()}>
                {t.privacyLens.addEntity}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => { setAddMode(false); setNewEntityValue(""); }}>
                {t.cancel}
              </Button>
            </div>
          )}
        </div>

        {/* ── Cloud payload inspector ──────────────────────────── */}
        {session.downloadUrl && session.processingMode === "local" && (
          <div className="mb-6 p-5 border border-[#C3C9AA] bg-[#C3C9AA]/10">
            <div className="flex items-center justify-between gap-4 flex-wrap">
              <div>
                <p className="font-mono text-[9px] tracking-[0.2em] text-[#3D4A2A] uppercase mb-1">
                  PDF anonymisé disponible
                </p>
                <p className="text-xs text-[#66645F]">
                  Le document a été anonymisé localement par XLM-RoBERTa. Téléchargez le PDF anonymisé ci-dessous.
                </p>
              </div>
              <a
                href={session.downloadUrl}
                download="document_anonymise.pdf"
                className="inline-flex items-center gap-2 px-4 py-2 text-sm font-interface border border-[#842D42] text-[#842D42] bg-[#F5EEF0] hover:bg-[#EDD8DE] transition-colors rounded-sm"
              >
                <Download size={14} />
                Télécharger le PDF anonymisé
              </a>
            </div>
          </div>
        )}

        <div className="mb-6">
          <button
            onClick={() => setShowPayload(!showPayload)}
            className="flex items-center gap-2 font-mono text-[9px] tracking-[0.2em] text-[#66645F] hover:text-[#842D42] uppercase transition-colors mb-3"
          >
            {showPayload ? <EyeOff size={13} /> : <Eye size={13} />}
            {t.privacyLens.payloadInspector}
            <span className="text-[8px]">{showPayload ? "▲" : "▼"}</span>
          </button>
          {showPayload && (
            <div className="border border-[#E2DDD4] overflow-hidden stage-enter">
              <div className="bg-[#20201E] px-4 py-2 flex items-center justify-between">
                <span className="font-mono text-[9px] tracking-widest text-[#C3C9AA] uppercase">
                  Outgoing cloud payload — 5 fields only
                </span>
                <span className="font-mono text-[8px] text-[#66645F]">{state.mode === "mock" ? "Local demo" : "Firebase AI Logic"}</span>
              </div>
              <div className="p-4 bg-[#FFFEF8]">
                <p className="font-mono text-[9px] text-[#66645F] mb-3">{t.privacyLens.payloadNote}</p>
                <pre className="font-mono text-xs text-[#20201E] overflow-auto max-h-48 leading-loose">
                  {JSON.stringify(egress, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>

        {/* ── Approval gate ────────────────────────────────────── */}
        <div className="border border-[#E2DDD4] overflow-hidden">
          <div className="bg-[#20201E] px-5 py-3">
            <p className="font-mono text-[9px] tracking-[0.2em] text-[#C3C9AA] uppercase">
              03 — Approval gate
            </p>
          </div>

          {state.session?.approvalInvalidated && (
            <div className="flex items-start gap-3 p-4 bg-amber-50 border-b border-amber-200 text-amber-800 text-sm">
              <AlertTriangle size={15} className="mt-0.5 flex-shrink-0" />
              <span className="font-mono text-xs">{t.privacyLens.approvalInvalidated}</span>
            </div>
          )}

          {state.error && (
            <p role="alert" className="border-b border-red-200 bg-red-50 p-4 text-sm text-red-800">{state.error}</p>
          )}
            <div className="p-5 bg-[#FFFEF8]">
              <p className="text-sm text-[#66645F] mb-4 max-w-2xl leading-relaxed">
                {state.mode === "mock" ? "Review the protected synthetic example before running the local demo." : t.privacyLens.approvalWarning}
              </p>

              <label className="flex items-start gap-3 mb-5 p-3.5 bg-[#F4F0E6] border border-[#D8CDBD] cursor-pointer select-none max-w-2xl">
                <input
                  type="checkbox"
                  checked={confirmed}
                  disabled={!editable && !submitting}
                  onChange={(e) => setApproval(session, e.target.checked)}
                  className="mt-0.5 h-4 w-4 accent-[#842D42] rounded-sm cursor-pointer"
                />
                <span className="font-interface text-xs text-[#20201E] leading-relaxed">
                  {state.mode === "mock" ? "I have reviewed this synthetic example and approve running the local demo." : (
                    <>I have reviewed the pseudonymized version and explicitly approve transmitting these{" "}
                      <strong className="font-medium">5 protected V1 payload fields</strong> to Firebase AI Logic.</>
                  )}
                </span>
              </label>

              <div className="flex flex-wrap items-center gap-4">
                <Button size="lg" loading={submitting} disabled={!confirmed || !editable} onClick={() => { submitToCloud(session); navigate("/extraction"); }}>
                  {state.error && confirmed ? "Retry extraction" : state.mode === "mock" ? "Approve & run demo" : t.privacyLens.approveBtn} <ChevronRight size={15} />
                </Button>
                {submitting && <Button variant="ghost" onClick={cancel}>{t.cancel}</Button>}
                <div className="font-mono text-[9px] text-[#66645F] space-y-1">
                  <p>· {entityCount} entities will be pseudonymized</p>
                  <p>· Payload: 5 fields. The original document and mapping stay local.</p>
                  <p>{state.mode === "mock" ? "Synthetic response (no network request)" : "Gemini via Firebase AI Logic"}</p>
                </div>
              </div>
            </div>
        </div>
      </div>
    </div>
  );
}
