import { useState, useRef, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Upload, FileText, FileCheck, User, ChevronRight } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Separator } from "../components/ui/Separator";
import { Badge } from "../components/ui/Badge";
import { useI18n } from "../i18n/index";
import { usePipeline } from "../contexts/PipelineContext";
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
  const starting = requested.current &&
    ["importing", "extracting_text", "detecting_entities", "pseudonymizing"].includes(state.stage);

  useEffect(() => {
    if (searchParams.get("demo") === "1" && !autoStarted.current) {
      autoStarted.current = true;
      requested.current = true;
      setMode("mock");
      startMockPipeline(MOCK_FIXTURE_IDS.FR_CONTRACT);
    }
  }, [searchParams, setMode, startMockPipeline]);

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

      {/* Demo shortcuts */}
      <div className="mb-10 p-5 bg-[#F4F0E6] border border-[#E2DDD4] rounded-sm">
        <div className="flex items-center gap-3 mb-4">
          <Badge tone={state.mode === "mock" ? "demo" : "local"}>{state.mode === "mock" ? "Mock Mode" : "Real Mode"}</Badge>
          <p className="text-sm text-[#66645F]">{t.newCase.tryDemo}</p>
        </div>
        {state.mode === "real" && (
          <p className="mb-3 text-xs">These built-in synthetic examples use the real Cloud AI endpoint after approval.</p>
        )}
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" size="sm" loading={starting} onClick={() => startFixture(MOCK_FIXTURE_IDS.FR_CONTRACT)}>
            <FileText size={14} /> FR — Contrat CDI <ChevronRight size={13} />
          </Button>
          <Button variant="secondary" size="sm" loading={starting} onClick={() => startFixture(MOCK_FIXTURE_IDS.EN_CV)}>
            <User size={14} /> EN — CV (masked graduation year) <ChevronRight size={13} />
          </Button>
        </div>
      </div>

      <Separator label="or upload a real document" className="mb-10" />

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
        <p className="text-xs text-[#66645F] mt-4">{t.newCase.supported}</p>
        <input ref={fileRef} type="file" aria-label={t.newCase.browse} className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) selectFile(f); }} />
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
  );
}
