import { isFirebaseConfigured } from "../config/firebase";
import { useI18n } from "../i18n/index";
import { Badge } from "../components/ui/Badge";

export function SettingsPage() {
  const { t } = useI18n();
  const firebaseOk = isFirebaseConfigured();
  return (
    <div className="mx-auto max-w-2xl px-6 py-14">
      <div className="mb-8">
        <p className="font-mono text-xs tracking-widest text-[#842D42] uppercase mb-2">{t.nav.settings}</p>
        <h1 className="font-editorial text-4xl font-light text-[#20201E]">{t.nav.settings}</h1>
      </div>

      <div className="border border-[#E2DDD4] rounded-sm overflow-hidden mb-6">
        <div className="bg-[#F4F0E6] border-b border-[#E2DDD4] px-5 py-3">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase">Firebase</p>
        </div>
        <div className="p-5 bg-[#FFFEF8] space-y-3 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-[#20201E]">Configuration</span>
            <Badge tone={firebaseOk ? "local" : "demo"}>{firebaseOk ? "Configured" : "Not configured"}</Badge>
          </div>
          {!firebaseOk && (
            <p className="text-xs text-[#66645F]">
              Copy <code className="font-mono bg-[#F4F0E6] px-1">frontend/.env.example</code> to <code className="font-mono bg-[#F4F0E6] px-1">frontend/.env.local</code> and fill in your Firebase Web settings and App Check site key.
            </p>
          )}
        </div>
      </div>

      <div className="border border-[#E2DDD4] rounded-sm overflow-hidden mb-6">
        <div className="bg-[#F4F0E6] border-b border-[#E2DDD4] px-5 py-3">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase">Local AI Companion</p>
        </div>
        <div className="p-5 bg-[#FFFEF8] text-sm">
          <div className="flex items-center justify-between">
            <span className="text-[#20201E]">Base URL</span>
            <code className="font-mono text-xs bg-[#F4F0E6] px-2 py-1 rounded">
              {import.meta.env.VITE_LOCAL_API_BASE_URL ?? import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"}
            </code>
          </div>
          <p className="text-xs text-[#66645F] mt-2">Set <code className="font-mono bg-[#F4F0E6] px-1">VITE_LOCAL_API_BASE_URL</code> in <code className="font-mono bg-[#F4F0E6] px-1">.env</code> to override.</p>
        </div>
      </div>

      <div className="border border-[#E2DDD4] rounded-sm overflow-hidden">
        <div className="bg-[#F4F0E6] border-b border-[#E2DDD4] px-5 py-3">
          <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase">About</p>
        </div>
        <div className="p-5 bg-[#FFFEF8] text-sm space-y-2 text-[#66645F]">
          <p>TrustExtract v0.1.0 · Firebase BuildHybridAI Hackathon 2026</p>
          <p>Branch: Hanane · Interface contract: V1.1</p>
          <p>Supported languages: French (fr), English (en)</p>
          <p>Supported document types: employment_contract, invoice, cv</p>
          <p className="text-xs pt-2 italic">Original PDFs are processed by the loopback companion. Firebase AI Logic receives only the approved pseudonymized request. Reconstruction stays in the browser.</p>
        </div>
      </div>
    </div>
  );
}
