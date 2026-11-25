import { useNavigate } from "react-router-dom";
import { ArrowRight, FileText, FileCheck, User } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Separator } from "../components/ui/Separator";
import { Logo } from "../components/branding/Logo";
import { useI18n } from "../i18n/index";
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";

const PIPELINE_STEPS = [
  { key: "step1", local: true },
  { key: "step2", local: true },
  { key: "step3", local: true },
  { key: "step4", local: true },
  { key: "step5", local: false },
  { key: "step6", local: true },
] as const;

const DOC_ICONS = {
  contract: FileText,
  invoice: FileCheck,
  cv: User,
};

export function HomePage() {
  const { t } = useI18n();
  const navigate = useNavigate();

  return (
    <div className="bg-[#FFFEF8]">
      {/* ─── Hero ───────────────────────────────────── */}
      <section className="border-b border-[#E2DDD4]">
        <div className="mx-auto max-w-7xl px-6 py-20 grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
          <div>
            <p className="font-mono text-xs tracking-[0.25em] text-[#842D42] uppercase mb-6">
              {t.landing.eyebrow}
            </p>
            <h1 className="font-editorial text-5xl lg:text-6xl font-light leading-[1.1] text-[#20201E] mb-6 whitespace-pre-line">
              {t.landing.headline}
            </h1>
            <p className="text-[#66645F] text-lg leading-relaxed mb-10 max-w-lg">
              {t.landing.subheadline}
            </p>
            <div className="flex flex-wrap gap-3">
              <Button size="lg" onClick={() => navigate("/upload")}>
                {t.landing.cta} <ArrowRight size={16} />
              </Button>
              <Button size="lg" variant="secondary" onClick={() => navigate("/upload?demo=1")}>
                {t.landing.ctaDemo}
              </Button>
            </div>
          </div>

          {/* Animated placeholder demo */}
          <div className="bg-[#F4F0E6] rounded-sm border border-[#E2DDD4] p-6 font-mono text-sm leading-loose">
            <p className="font-mono text-xs tracking-widest text-[#66645F] mb-3 uppercase">
              Before → After
            </p>
            <div className="text-[#20201E] space-y-1">
              <p>Contrat de travail entre <span className="line-through text-[#66645F]">Sophie Martin</span> <span className="placeholder-token">[GIVENNAME_2] [SURNAME_2]</span></p>
              <p>Née le <span className="line-through text-[#66645F]">12 mars 1988</span> <span className="placeholder-token">[DATE_1]</span></p>
              <p>Salaire : <span className="line-through text-[#66645F]">4 200 €</span> <span className="placeholder-token">[SALARY_1]</span></p>
              <p>SS : <span className="line-through text-[#66645F]">2 88 03 75 014 042 17</span> <span className="placeholder-token">[SOCIALNUM_1]</span></p>
            </div>
            <p className="mt-4 text-xs text-[#66645F]">12 entities protected · Original stays on your device</p>
          </div>
        </div>
      </section>

      {/* ─── Architecture ────────────────────────────── */}
      <section className="border-b border-[#E2DDD4]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-12 items-start">
            <div className="lg:col-span-1">
              <h2 className="font-editorial text-3xl font-light text-[#20201E] mb-4">
                {t.landing.architectureTitle}
              </h2>
              <p className="text-[#66645F] leading-relaxed">{t.landing.architectureBody}</p>
            </div>
            <div className="lg:col-span-2">
              {/* Pipeline steps */}
              <div className="space-y-1">
                {PIPELINE_STEPS.map((step, i) => {
                  const label = t.landing[step.key];
                  return (
                    <div key={step.key} className="flex items-center gap-4">
                      <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-mono font-medium flex-shrink-0 ${step.local ? "bg-[#C3C9AA] text-[#3D4A2A]" : "bg-[#842D42] text-[#FFFEF8]"}`}>
                        {i + 1}
                      </div>
                      <div className={`flex-1 flex items-center justify-between py-3 border-b border-[#E2DDD4]`}>
                        <span className="text-sm text-[#20201E]">{label}</span>
                        <Badge tone={step.local ? "local" : "cloud"}>
                          {step.local ? t.landing.phaseLocal : t.landing.phaseCloud}
                        </Badge>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── 22 categories ───────────────────────────── */}
      <section className="border-b border-[#E2DDD4] bg-[#F4F0E6]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <h2 className="font-editorial text-3xl font-light text-[#20201E] mb-2">{t.landing.categoriesTitle}</h2>
          <Separator className="mb-8" />
          <div className="mb-6">
            <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">NER — 19 categories</p>
            <div className="flex flex-wrap gap-2">
              {NER_CATEGORIES.map((cat) => (
                <Badge key={cat} tone="ner">{cat}</Badge>
              ))}
            </div>
          </div>
          <div>
            <p className="font-mono text-xs tracking-widest text-[#66645F] uppercase mb-3">Rule-based — 3 categories</p>
            <div className="flex flex-wrap gap-2">
              {RULE_CATEGORIES.map((cat) => (
                <Badge key={cat} tone="rule">{cat}</Badge>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ─── Document types ──────────────────────────── */}
      <section className="border-b border-[#E2DDD4]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <h2 className="font-editorial text-3xl font-light text-[#20201E] mb-8">{t.landing.docTypesTitle}</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {(["contract", "invoice", "cv"] as const).map((type) => {
              const Icon = DOC_ICONS[type];
              return (
                <div key={type} className="border border-[#E2DDD4] rounded-sm p-6 bg-[#FFFEF8] hover:border-[#842D42] transition-colors">
                  <Icon size={24} className="text-[#842D42] mb-3" />
                  <p className="font-editorial text-xl font-light text-[#20201E]">{t.landing[type]}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ─── Privacy architecture note ───────────────── */}
      <section className="border-b border-[#E2DDD4]">
        <div className="mx-auto max-w-7xl px-6 py-16 grid grid-cols-1 md:grid-cols-2 gap-12">
          <div>
            <h2 className="font-editorial text-3xl font-light text-[#20201E] mb-4">{t.landing.privacyTitle}</h2>
            <p className="text-[#66645F] leading-relaxed">{t.landing.privacyBody}</p>
          </div>
          <div>
            <h2 className="font-editorial text-3xl font-light text-[#20201E] mb-4">{t.landing.langTitle}</h2>
            <p className="text-[#66645F] leading-relaxed">{t.landing.langBody}</p>
          </div>
        </div>
      </section>

      {/* ─── CTA footer ──────────────────────────────── */}
      <section className="bg-[#20201E] text-[#FFFEF8]">
        <div className="mx-auto max-w-7xl px-6 py-16 flex flex-col md:flex-row items-center justify-between gap-8">
          <Logo size={36} showTagline />
          <Button size="lg" onClick={() => navigate("/upload")}>
            {t.landing.cta} <ArrowRight size={16} />
          </Button>
        </div>
      </section>
    </div>
  );
}
