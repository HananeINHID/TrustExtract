import { Badge } from "../components/common/Badge";
import { isFirebaseConfigured } from "../config/firebase";

export function HomePage() {
  return (
    <section className="space-y-6">
      <p className="text-sm uppercase tracking-[0.2em] text-slateish">Hybrid AI for confidential documents</p>
      <h1 className="max-w-3xl text-4xl font-semibold leading-tight">
        Process sensitive files on the device, then extract structure from approved text only.
      </h1>
      <p className="max-w-2xl text-slateish">
        Original documents and correspondence tables never leave this machine. Cloud and Firebase AI Logic
        receive user-approved pseudonymized content, or nothing.
      </p>
      <div className="flex flex-wrap gap-3">
        <Badge tone="local">Local NER / Gemini Nano</Badge>
        <Badge tone="cloud">Gemini Cloud / FastAPI</Badge>
        <Badge tone="neutral">Firebase AI Logic planned after project setup</Badge>
      </div>
      <p className="text-sm text-slateish">
        Firebase configuration: {isFirebaseConfigured() ? "environment variables detected" : "not configured yet"}
      </p>
    </section>
  );
}
