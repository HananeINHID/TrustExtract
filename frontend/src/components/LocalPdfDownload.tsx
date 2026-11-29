import { Download } from "lucide-react";
import { usePipeline } from "../contexts/PipelineContext";
import { useI18n } from "../i18n";
import { Button } from "./ui/Button";

export function LocalPdfDownload() {
  const { localPdf } = usePipeline();
  const { locale } = useI18n();
  return (
    <div>
      <Button variant="secondary" size="sm" loading={localPdf.pending} disabled={localPdf.consumed}
        onClick={() => void localPdf.download()}>
        <Download size={14} /> {locale === "fr" ? "Télécharger le PDF anonymisé" : "Download anonymized PDF"}
      </Button>
      {localPdf.message && <p role="status" className="mt-2 text-xs text-[#66645F]">{localPdf.message}</p>}
    </div>
  );
}
