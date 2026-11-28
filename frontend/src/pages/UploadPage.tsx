import { useState, useRef, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Upload, FileText, FileCheck, User, ChevronRight, Cpu, FlaskConical, Wifi, WifiOff } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Separator } from "../components/ui/Separator";
import { Badge } from "../components/ui/Badge";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
import { checkLocalApiHealth } from "../services/localApiAdapter";
import type { DocumentType, Language } from "../types/contracts";
import { MOCK_FIXTURE_IDS } from "../types/contracts";

const DOC_TYPES: { type: DocumentType; icon: typeof FileText; labelKey: "contract" | "invoice" | "cv" }[] = [
  { type: "employment_contract", icon: FileText, labelKey: "contract" },
  { type: "invoice", icon: FileCheck, labelKey: "invoice" },
  { type: "cv", icon: User, labelKey: "cv" },
];

export function UploadPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { startMockPipeline, startLocalPipeline, reset, cancel, setMode, state } = usePipeline();
  const [dragging, setDragging] = useState(false);
  const [docType, setDocType] = useState<DocumentType | "">("");
  const [lang, setLang] = useState<Language | "">("");
  const [file, setFile] = useState<File | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const requested = useRef(false);
  const autoStarted = useRef(false);
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);
  const starting = requested.current &&
    ["importing", "extracting_text", "detecting_entities", "pseudonymizing"].includes(state.stage);

  const [healthAttempt, setHealthAttempt] = useState(0);
  const shouldStartDemo = searchParams.get("demo") === "1" && !autoStarted.current;

  useEffect(() => {
    setApiHealthy(null);
    if (state.mode !== "real" || shouldStartDemo) return;

    const controller = new AbortController();
    queueMicrotask(() => {
      if (controller.signal.aborted) return;
      void checkLocalApiHealth(controller.signal).then(ok => {
        if (!controller.signal.aborted) setApiHealthy(ok);
      });
    });
    return () => controller.abort();
  }, [state.mode, shouldStartDemo, healthAttempt]);

  const switchMode = (mode: "mock" | "real") => {
    if (state.mode === mode) return;
    requested.current = false;
    setFile(null);
    if (fileRef.current) fileRef.current.value = "";
    setMode(mode);
  };

  useEffect(() => {
    if (shouldStartDemo && !autoStarted.current) {
      autoStarted.current = true;
      requested.current = true;
      setMode("mock");
      startMockPipeline(MOCK_FIXTURE_IDS.FR_CONTRACT);
    }
  }, [shouldStartDemo, setMode, startMockPipeline]);

  useEffect(() => {
    if (requested.current && state.stage === "awaiting_approval" && state.session) {
      requested.current = false;
      navigate("/anonymization");
    }
  }, [state.stage, state.session, navigate]);

  const startFixture = (fixtureId: string) => {
    requested.current = true;
    setFile(null);
    if (fileRef.current) fileRef.current.value = "";
    startMockPipeline(fixtureId);
  };

  const selectFile = (selection: File) => {
    requested.current = false;
    reset();
    setFile(selection);
  };

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    setDragging(false);
    const selection = event.dataTransfer.files[0];
    if (selection) selectFile(selection);
  };

  const beginAnalysis = () => {
    if (!file || !docType || !lang) return;
    requested.current = true;
    startLocalPipeline({ file, documentType: docType, language: lang });
  };

  return (
    <div className="mx-auto max-w-4xl px-6 py-14">
      <div className="mb-10">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.nav.newCase}</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.newCase.title}</h1>
      </div>

      {/* ── Mode selector ──────────────────────────────────── */}
      <div className="mb-10">
        <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Processing mode</p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {/* Mock Mode */}
          <button
            onClick={() => switchMode("mock")}
            className={`flex items-start gap-4 p-5 border rounded-sm text-left transition-colors ${
              state.mode === "mock"
                ? "border-[#842D42] bg-[#F5EEF0]"
                : "border-[#E2DDD4] hover:border-[#842D42] bg-[#FFFEF8]"
            }`}
          >
            <FlaskConical size={20} className={state.mode === "mock" ? "text-[#842D42] mt-0.5" : "text-[#66645F] mt-0.5"} />
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className={`text-sm font-interface font-medium ${state.mode === "mock" ? "text-[#842D42]" : "text-[#20201E]"}`}>
                  Mock Mode
                </span>
                <Badge tone="demo">Demo</Badge>
              </div>
              <p className="text-xs text-[#66645F] leading-relaxed">
                Exemples synthétiques intégrés. Aucune API requise.
              </p>
            </div>
          </button>

          {/* Local AI Mode */}
          <button
            onClick={() => switchMode("real")}
            className={`flex items-start gap-4 p-5 border rounded-sm text-left transition-colors ${
              state.mode === "real"
                ? "border-[#3D4A2A] bg-[#C3C9AA]/15"
                : "border-[#E2DDD4] hover:border-[#3D4A2A] bg-[#FFFEF8]"
            }`}
          >
            <Cpu size={20} className={state.mode === "real" ? "text-[#3D4A2A] mt-0.5" : "text-[#66645F] mt-0.5"} />
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className={`text-sm font-interface font-medium ${state.mode === "real" ? "text-[#3D4A2A]" : "text-[#20201E]"}`}>
                  Local AI
                </span>
                <Badge tone="local">XLM-RoBERTa</Badge>
                {state.mode === "real" && apiHealthy === true && (
                  <span className="inline-flex items-center gap-1 text-[9px] font-mono text-emerald-700">
                    <Wifi size={10} /> API connectée
                  </span>
                )}
                {state.mode === "real" && apiHealthy === false && (
                  <span className="inline-flex items-center gap-1 text-[9px] font-mono text-red-600">
                    <WifiOff size={10} /> API hors ligne
                  </span>
                )}
              </div>
              <p className="text-xs text-[#66645F] leading-relaxed">
                Traitement local avec votre modèle Python. PDF uniquement. Aucune donnée envoyée au cloud.
              </p>
            </div>
          </button>
        </div>
      </div>

      {/* ── Mock: Demo shortcuts ─────────────────────────────── */}
      {state.mode === "mock" && (
        <div className="mb-10 p-5 bg-[#F4F0E6] border border-[#E2DDD4] rounded-sm">
          <div className="flex items-center gap-3 mb-4">
            <Badge tone="demo">Mock Mode</Badge>
            <p className="text-sm text-[#66645F]">{t.newCase.tryDemo}</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" size="sm" loading={starting} onClick={() => startFixture(MOCK_FIXTURE_IDS.FR_CONTRACT)}>
              <FileText size={14} /> FR — Contrat CDI <ChevronRight size={13} />
            </Button>
            <Button variant="secondary" size="sm" loading={starting} onClick={() => startFixture(MOCK_FIXTURE_IDS.EN_CV)}>
              <User size={14} /> EN — CV (masked graduation year) <ChevronRight size={13} />
            </Button>
          </div>
        </div>
      )}

      {/* ── Local AI: file upload ────────────────────────────── */}
      {state.mode === "real" && (
        <div>
          {apiHealthy === false && (
            <div className="mb-6 p-4 border border-red-200 bg-red-50 rounded-sm">
              <p className="text-sm text-red-800 font-medium mb-1">API locale indisponible</p>
              <p className="text-xs text-red-700">
                Lancez le serveur FastAPI avec : <code className="bg-red-100 px-1 py-0.5 rounded text-[11px]">uvicorn trustextract_local.api:app --host 127.0.0.1 --port 8000</code>
              </p>
              <button onClick={() => setHealthAttempt(attempt => attempt + 1)} className="mt-2 text-xs text-red-800 underline hover:no-underline">
                Réessayer la connexion
              </button>
            </div>
          )}

          <Separator label="Importer un document PDF" className="mb-10" />

          {/* Dropzone */}
          <div
            className={`border-2 border-dashed rounded-sm flex flex-col items-center justify-center py-16 px-8 text-center cursor-pointer transition-colors mb-8 ${
              dragging ? "border-[#842D42] bg-[#F5EEF0]" : "border-[#D8CDBD] hover:border-[#842D42] bg-[#FFFEF8]"
            }`}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileRef.current?.click()}
          >
            <Upload size={32} className="text-[#842D42] mb-4" />
            <p className="font-editorial text-xl font-light text-[#20201E] mb-2 break-all">{file ? file.name : t.newCase.dropzone}</p>
            <p className="text-[#66645F] text-sm mb-4">{t.newCase.dropzoneOr}</p>
            <Button variant="secondary" size="sm" onClick={(e) => { e.stopPropagation(); fileRef.current?.click(); }}>
              {t.newCase.browse}
            </Button>
            <p className="text-xs text-[#66645F] mt-4">PDF uniquement — traitement 100% local</p>
            <input ref={fileRef} type="file" accept=".pdf,application/pdf" aria-label={t.newCase.browse} className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) selectFile(f); }} />
          </div>

          {/* Document type */}
          <div className="mb-6">
            <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">{t.newCase.docType}</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {DOC_TYPES.map(({ type, icon: Icon, labelKey }) => (
                <button
                  key={type}
                  onClick={() => { if (docType !== type) { requested.current = false; reset(); setDocType(type); } }}
                  className={`flex items-center gap-3 p-4 border rounded-sm text-sm font-interface text-left transition-colors ${
                    docType === type
                      ? "border-[#842D42] bg-[#F5EEF0] text-[#842D42]"
                      : "border-[#E2DDD4] hover:border-[#842D42] text-[#20201E]"
                  }`}
                >
                  <Icon size={16} />
                  {t.newCase[labelKey]}
                </button>
              ))}
            </div>
          </div>

          {/* Language */}
          <div className="mb-10">
            <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">{t.newCase.langLabel}</p>
            <div className="flex gap-3 mb-2">
              {(["fr", "en"] as Language[]).map((l) => (
                <button
                  key={l}
                  onClick={() => { if (lang !== l) { requested.current = false; reset(); setLang(l); } }}
                  className={`px-5 py-2 border rounded-sm text-sm font-interface transition-colors ${
                    lang === l
                      ? "border-[#842D42] bg-[#F5EEF0] text-[#842D42]"
                      : "border-[#E2DDD4] hover:border-[#842D42] text-[#20201E]"
                  }`}
                >
                  {l === "fr" ? t.newCase.fr : t.newCase.en}
                </button>
              ))}
            </div>
            <p className="text-xs text-[#66645F]">{t.newCase.langNote}</p>
          </div>

          {requested.current && state.error && (
            <p role="alert" className="mb-4 border border-red-200 bg-red-50 p-3 text-sm text-red-800">{state.error}</p>
          )}
          <Button
            size="lg"
            onClick={beginAnalysis}
            loading={starting}
            disabled={!file || !docType || !lang}
            className="w-full justify-center"
          >
            {t.newCase.beginAnalysis} <ChevronRight size={16} />
          </Button>
          {starting && <Button variant="ghost" onClick={() => { requested.current = false; cancel(); }}>{t.cancel}</Button>}
        </div>
      )}
    </div>
  );
}
