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
  const { startMockPipeline, state } = usePipeline();

  const [dragging, setDragging] = useState(false);
  const [docType, setDocType] = useState<DocumentType | "">("");
  const [lang, setLang] = useState<Language | "">("");
  const [_file, setFile] = useState<File | null>(null);
  const [_fileName, setFileName] = useState("");
  const [starting, setStarting] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  // Auto-trigger demo if ?demo=1
  useEffect(() => {
    if (searchParams.get("demo") === "1") {
      void handleDemoFr();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // If pipeline is in awaiting_approval, navigate to privacy lens
  useEffect(() => {
    if (state.stage === "awaiting_approval") {
      navigate("/anonymization");
    }
  }, [state.stage, navigate]);

  const handleDemoFr = async () => {
    setStarting(true);
    await startMockPipeline(MOCK_FIXTURE_IDS.FR_CONTRACT);
  };

  const handleDemoEn = async () => {
    setStarting(true);
    await startMockPipeline(MOCK_FIXTURE_IDS.EN_CV);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) { setFile(f); setFileName(f.name); }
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
          <Badge tone="demo">{t.demoMode}</Badge>
          <p className="text-sm text-[#66645F]">{t.newCase.tryDemo}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" size="sm" loading={starting} onClick={handleDemoFr}>
            <FileText size={14} /> FR — Contrat CDI <ChevronRight size={13} />
          </Button>
          <Button variant="secondary" size="sm" loading={starting} onClick={handleDemoEn}>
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
        <p className="font-editorial text-xl font-light text-[#20201E] mb-2">{t.newCase.dropzone}</p>
        <p className="text-[#66645F] text-sm mb-4">{t.newCase.dropzoneOr}</p>
        <Button variant="secondary" size="sm" onClick={(e) => { e.stopPropagation(); fileRef.current?.click(); }}>
          {t.newCase.browse}
        </Button>
        <p className="text-xs text-[#66645F] mt-4">{t.newCase.supported}</p>
        <input ref={fileRef} type="file" accept=".pdf,.docx,.txt" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) { setFile(f); setFileName(f.name); } }} />
      </div>

      {/* Document type */}
      <div className="mb-6">
        <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">{t.newCase.docType}</p>
        <div className="grid grid-cols-3 gap-3">
          {DOC_TYPES.map(({ type, icon: Icon, labelKey }) => (
            <button
              key={type}
              onClick={() => setDocType(type)}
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
              onClick={() => setLang(l)}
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

      <Button
        size="lg"
        disabled={!docType || !lang}
        className="w-full justify-center"
      >
        {t.newCase.beginAnalysis} <ChevronRight size={16} />
      </Button>
    </div>
  );
}
