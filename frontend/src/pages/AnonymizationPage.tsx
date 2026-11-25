import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle, ChevronRight, Eye } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { CodeBlock } from "../components/ui/CodeBlock";
import { Separator } from "../components/ui/Separator";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import type { DetectedEntity } from "../types/contracts";
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";

const ALL_CATEGORIES = [...NER_CATEGORIES, ...RULE_CATEGORIES];

function tokenizeWithPlaceholders(text: string): Array<{ type: "text" | "token"; value: string }> {
  const tokenRegex = /\[[A-Z]+_\d+\]/g;
  const parts: Array<{ type: "text" | "token"; value: string }> = [];
  let last = 0;
  let match: RegExpExecArray | null;
  while ((match = tokenRegex.exec(text)) !== null) {
    if (match.index > last) parts.push({ type: "text", value: text.slice(last, match.index) });
    parts.push({ type: "token", value: match[0] });
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push({ type: "text", value: text.slice(last) });
  return parts;
}

function ProtectedTextPanel({ text }: { text: string }) {
  const parts = tokenizeWithPlaceholders(text);
  return (
    <pre className="font-mono text-sm leading-loose whitespace-pre-wrap text-[#20201E] bg-[#FFFEF8] border border-[#E2DDD4] rounded-sm p-5 overflow-auto max-h-80">
      {parts.map((p, i) =>
        p.type === "token" ? (
          <span key={i} className="placeholder-token">{p.value}</span>
        ) : (
          <span key={i}>{p.value}</span>
        )
      )}
    </pre>
  );
}

function EntityRow({ entity, onRemove }: { entity: DetectedEntity; onRemove: (id: string) => void }) {
  const { t } = useI18n();
  const isNer = NER_CATEGORIES.includes(entity.category as typeof NER_CATEGORIES[number]);
  return (
    <div className="flex items-center gap-3 py-2 border-b border-[#E2DDD4] last:border-0">
      <Badge tone={isNer ? "ner" : "rule"}>{entity.category}</Badge>
      <span className="font-mono text-xs text-[#66645F] flex-1">→ {entity.pseudonym}</span>
      <span className="text-xs text-[#66645F]">{isNer ? "NER" : "Rule"}</span>
      <button onClick={() => onRemove(entity.id)} className="text-xs text-red-600 hover:underline">
        {t.privacyLens.removeEntity}
      </button>
    </div>
  );
}

export function AnonymizationPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { state, approve, submitToCloud } = usePipeline();
  const [entities, setEntities] = useState<DetectedEntity[]>([]);
  const [showPayload, setShowPayload] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [addMode, setAddMode] = useState(false);
  const [newEntityValue, setNewEntityValue] = useState("");
  const [newEntityCategory, setNewEntityCategory] = useState<string>(NER_CATEGORIES[0]);

  useEffect(() => {
    if (state.session) setEntities(state.session.entities);
  }, [state.session]);

  useEffect(() => {
    if (state.stage === "complete") navigate("/results");
  }, [state.stage, navigate]);

  if (!state.session) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-14">
        <p className="text-[#66645F]">{t.errors.noDocument}</p>
        <Button variant="secondary" className="mt-4" onClick={() => navigate("/upload")}>{t.back}</Button>
      </div>
    );
  }

  const { session } = state;
  const entityCount = entities.length;

  const egress = {
    schema_version: "1.0",
    document_id: session.documentId,
    document_type: session.documentType,
    language: session.language,
    anonymized_text: session.pseudonymizedText,
  };

  const handleApproveAndSubmit = async () => {
    approve();
    setSubmitting(true);
    await submitToCloud();
  };

  const handleRemove = (id: string) => {
    setEntities(prev => prev.filter(e => e.id !== id));
  };

  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <div className="mb-8">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.privacyLens.title}</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.privacyLens.title}</h1>
      </div>

      {/* Mode indicator */}
      {state.mode === "mock" && (
        <div className="mb-6 flex items-center gap-3 p-3 bg-[#F4F0E6] border border-[#E2DDD4] rounded-sm">
          <Badge tone="demo">{t.demoMode}</Badge>
          <span className="text-sm text-[#66645F]">Document: {session.documentId}</span>
        </div>
      )}

      {/* 3-panel layout */}
      <div className="grid grid-cols-1 lg:grid-cols-11 gap-0 border border-[#E2DDD4] rounded-sm overflow-hidden mb-8">
        {/* Original panel */}
        <div className="lg:col-span-5 bg-[#FFFEF8]">
          <div className="border-b border-[#E2DDD4] px-4 py-3 flex items-center justify-between">
            <span className="font-mono text-xs tracking-widest text-[#66645F] uppercase">{t.privacyLens.panelOriginal}</span>
            <Badge tone="local">{t.privacyLens.boundary}</Badge>
          </div>
          <pre className="p-5 font-mono text-sm leading-loose whitespace-pre-wrap text-[#20201E] overflow-auto max-h-80">
            {session.originalText}
          </pre>
        </div>

        {/* Divider */}
        <div className="lg:col-span-1 flex flex-col items-center justify-center bg-[#20201E] py-6 px-2 gap-4">
          <div className="writing-mode-vertical text-[10px] font-mono tracking-widest text-[#D8CDBD] uppercase rotate-180" style={{ writingMode: "vertical-rl" }}>
            Privacy boundary
          </div>
          <div className="w-px flex-1 bg-[#D8CDBD]/20" />
          <ChevronRight size={16} className="text-[#842D42]" />
          <div className="w-px flex-1 bg-[#D8CDBD]/20" />
        </div>

        {/* Protected panel */}
        <div className="lg:col-span-5 bg-[#F4F0E6]">
          <div className="border-b border-[#E2DDD4] px-4 py-3 flex items-center justify-between">
            <span className="font-mono text-xs tracking-widest text-[#66645F] uppercase">{t.privacyLens.panelProtected}</span>
            <Badge tone="cloud">{t.privacyLens.cloudLabel}</Badge>
          </div>
          <div className="p-5">
            <ProtectedTextPanel text={session.pseudonymizedText} />
          </div>
        </div>
      </div>

      {/* Entity list */}
      <div className="mb-8 border border-[#E2DDD4] rounded-sm overflow-hidden">
        <div className="border-b border-[#E2DDD4] px-5 py-3 bg-[#F4F0E6] flex items-center justify-between">
          <span className="font-mono text-xs tracking-widest text-[#66645F] uppercase">
            {entityCount} {entityCount === 1 ? t.privacyLens.entityCount : t.privacyLens.entityCountPlural}
          </span>
          <button onClick={() => setAddMode(!addMode)} className="text-xs text-[#842D42] hover:underline font-mono">
            + {t.privacyLens.addEntity}
          </button>
        </div>
        <div className="p-5 max-h-64 overflow-auto">
          {entities.map(e => <EntityRow key={e.id} entity={e} onRemove={handleRemove} />)}
        </div>
        {addMode && (
          <div className="border-t border-[#E2DDD4] p-4 bg-[#FFFEF8] flex flex-wrap items-end gap-3">
            <div>
              <label className="font-mono text-xs text-[#66645F] uppercase block mb-1">{t.privacyLens.categoryLabel}</label>
              <select value={newEntityCategory} onChange={e => setNewEntityCategory(e.target.value)} className="border border-[#E2DDD4] rounded px-2 py-1 text-sm font-mono bg-white">
                {ALL_CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="flex-1">
              <label className="font-mono text-xs text-[#66645F] uppercase block mb-1">Original value</label>
              <input value={newEntityValue} onChange={e => setNewEntityValue(e.target.value)} className="w-full border border-[#E2DDD4] rounded px-3 py-1.5 text-sm font-mono" placeholder="e.g. Jean Dupont" />
            </div>
            <Button size="sm" variant="secondary" onClick={() => { setAddMode(false); setNewEntityValue(""); }}>
              {t.cancel}
            </Button>
          </div>
        )}
      </div>

      {/* Cloud payload inspector */}
      <div className="mb-8">
        <button
          onClick={() => setShowPayload(!showPayload)}
          className="flex items-center gap-2 font-mono text-xs tracking-widest text-[#66645F] uppercase hover:text-[#842D42] transition-colors"
        >
          <Eye size={14} />
          {t.privacyLens.payloadInspector}
          <span className="text-[10px]">{showPayload ? "▲" : "▼"}</span>
        </button>
        {showPayload && (
          <div className="mt-3 stage-enter">
            <p className="text-xs text-[#66645F] mb-3">{t.privacyLens.payloadNote}</p>
            <CodeBlock value={egress} label="outgoing payload — 5 fields only" />
          </div>
        )}
      </div>

      <Separator className="mb-8" />

      {/* Approval section */}
      {state.session?.approvalInvalidated && (
        <div className="mb-4 flex items-start gap-3 p-4 bg-amber-50 border border-amber-200 rounded-sm text-amber-800 text-sm">
          <AlertTriangle size={16} className="mt-0.5 flex-shrink-0" />
          {t.privacyLens.approvalInvalidated}
        </div>
      )}

      {state.session?.userApproved && state.stage !== "awaiting_approval" ? (
        <div className="flex items-center gap-3 p-4 bg-emerald-50 border border-emerald-200 rounded-sm text-emerald-800 text-sm">
          <CheckCircle size={16} />
          {t.privacyLens.approved}
        </div>
      ) : (
        <div className="p-5 bg-[#F5EEF0] border border-[#D4B0B8] rounded-sm">
          <p className="text-sm text-[#66645F] mb-4">{t.privacyLens.approvalWarning}</p>
          <Button
            size="lg"
            loading={submitting}
            onClick={handleApproveAndSubmit}
          >
            {t.privacyLens.approveBtn} <ChevronRight size={16} />
          </Button>
        </div>
      )}
    </div>
  );
}
