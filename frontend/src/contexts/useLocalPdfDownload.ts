import { useEffect, useRef, useState } from "react";
import { fetchLocalPdf } from "../services/localApiAdapter";
import { LocalCompanionError } from "../services/localDocuments";

type DownloadState = { pending: boolean; consumed: boolean; message: string | null };
const available: DownloadState = { pending: false, consumed: false, message: null };

export function useLocalPdfDownload(capability: string | undefined) {
  const request = useRef<AbortController | null>(null);
  const consumed = useRef(false);
  const [status, setStatus] = useState(available);

  useEffect(() => {
    consumed.current = false;
    setStatus(available);
    return () => {
      request.current?.abort();
      request.current = null;
    };
  }, [capability]);

  async function download() {
    if (!capability || request.current || consumed.current) return;
    const controller = new AbortController();
    request.current = controller;
    setStatus({ ...available, pending: true });
    try {
      const blob = await fetchLocalPdf(capability, controller.signal);
      controller.signal.throwIfAborted();
      consumed.current = true;
      const url = URL.createObjectURL(blob);
      try {
        const link = document.createElement("a");
        link.href = url;
        link.download = "document_anonymise.pdf";
        link.rel = "noreferrer";
        link.click();
      } finally {
        // Give the browser time to take ownership of the Blob before revoking.
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
      setStatus({ pending: false, consumed: true, message: "Anonymized PDF downloaded." });
    } catch (error) {
      if (controller.signal.aborted) return;
      if (error instanceof LocalCompanionError && error.code === "expired") consumed.current = true;
      setStatus({
        pending: false, consumed: consumed.current,
        message: error instanceof LocalCompanionError ? error.message : "The anonymized PDF could not be downloaded.",
      });
    } finally {
      if (request.current === controller) request.current = null;
    }
  }

  return { ...status, download };
}
