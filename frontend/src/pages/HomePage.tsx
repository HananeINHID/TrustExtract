import { useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { Button } from "../components/ui/Button";
import { NER_CATEGORIES, RULE_CATEGORIES } from "../types/contracts";
import { HeroDocumentStack } from "../components/landing/HeroDocument";
import { InteractiveDemo } from "../components/landing/InteractiveDemo";
import { ArchitectureDiagram } from "../components/landing/ArchitectureDiagram";
import { DocTypeMiniatures } from "../components/landing/DocTypeMiniatures";
import { Ticker } from "../components/landing/Ticker";

export function HomePage() {
  const navigate = useNavigate();

  return (
    <div className="bg-[#FFFEF8] overflow-x-hidden">

      {/* ══════════════════════════════════════════════════════
          §1 — HERO  (ivory bg, full-bleed editorial)
         ══════════════════════════════════════════════════════ */}
      <section id="hero" className="bg-[#F4F0E6] border-b border-[#D8CDBD] overflow-hidden">
        <div className="mx-auto max-w-7xl px-6 pt-16 pb-0 grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">

          {/* Left — editorial headline */}
          <div className="pb-16 lg:pb-20">
            <p className="font-mono text-[10px] tracking-[0.3em] text-[#842D42] uppercase mb-8">
              Privacy-first hybrid AI · Firebase BuildHybridAI Hackathon 2026
            </p>

            {/* Large editorial headline */}
            <h1 className="font-editorial font-extralight leading-[1.05] text-[#20201E] mb-6"
                style={{ fontSize: "clamp(44px, 5.5vw, 76px)" }}>
              Reveal what{" "}
              <em className="not-italic text-[#842D42] italic">matters.</em>
              <br />
              Conceal what
              <br />
              <span className="relative inline-block">
                belongs to you.
                <span
                  className="absolute bottom-0 left-0 w-full h-[2px] bg-[#842D42]"
                  style={{ bottom: "-4px" }}
                />
              </span>
            </h1>

            {/* Slogan */}
            <p className="font-mono text-xs tracking-[0.2em] text-[#66645F] uppercase mt-10 mb-6">
              Protect locally. Extract intelligently.
            </p>

            <p className="text-[#66645F] text-base leading-relaxed mb-10 max-w-md">
              TrustExtract pseudonymizes sensitive entities on your device using a fine-tuned bilingual model.
              Only the approved, masked text reaches cloud AI — never your originals.
            </p>

            <div className="flex flex-wrap gap-3">
              <Button size="lg" onClick={() => navigate("/upload")}>
                Open a document <ArrowRight size={15} />
              </Button>
              <Button size="lg" variant="secondary" onClick={() => navigate("/upload?demo=1")}>
                Try synthetic demo
              </Button>
            </div>

            {/* Stats row */}
            <div className="flex gap-8 mt-12 pt-8 border-t border-[#D8CDBD]">
              <div>
                <p className="font-editorial text-3xl font-light text-[#20201E]">22</p>
                <p className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase">Protected categories</p>
              </div>
              <div>
                <p className="font-editorial text-3xl font-light text-[#20201E]">2</p>
                <p className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase">AI systems, one boundary</p>
              </div>
              <div>
                <p className="font-editorial text-3xl font-light text-[#20201E]">0</p>
                <p className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase">Original values transmitted</p>
              </div>
            </div>
          </div>

          {/* Right — document stack visual */}
          <div className="hidden lg:block self-center pb-8">
            <HeroDocumentStack />
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          Ticker
         ══════════════════════════════════════════════════════ */}
      <Ticker />

      {/* ══════════════════════════════════════════════════════
          §2 — INTERACTIVE DEMO  (deep ink section)
         ══════════════════════════════════════════════════════ */}
      <section className="bg-[#20201E] text-[#F4F0E6] border-b border-[#2E2C2A]">
        <div className="mx-auto max-w-7xl px-6 py-16 grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
          <div>
            <div className="relative">
              <span className="section-number text-[#F4F0E6]">02</span>
            </div>
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#C3C9AA] uppercase mb-4">
              Document transformation
            </p>
            <h2 className="font-editorial font-light text-[#F4F0E6] mb-4"
                style={{ fontSize: "clamp(32px, 4vw, 52px)", lineHeight: 1.1 }}>
              Four states.<br />
              One{" "}
              <em className="italic text-[#E58DA1]">privacy</em> boundary.
            </h2>
            <p className="text-[#C3C9AA] leading-relaxed mb-6 max-w-md">
              Explore how a French employment contract moves through the pipeline —
              from raw document to protected payload to structured extraction to local reconstruction.
              Synthetic data only.
            </p>
            <div className="space-y-3">
              {[
                ["01 Original", "Full document on your device"],
                ["02 Protected", "Sensitive entities replaced by tokens"],
                ["03 Extracted", "Structured fields from cloud AI"],
                ["04 Restored", "Original values reconstructed locally"],
              ].map(([step, desc]) => (
                <div key={step} className="flex items-baseline gap-3">
                  <span className="font-mono text-[9px] text-[#E58DA1] w-24 flex-shrink-0">{step}</span>
                  <span className="font-mono text-[10px] text-[#C3C9AA]">{desc}</span>
                </div>
              ))}
            </div>
          </div>
          <div>
            <InteractiveDemo />
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          §3 — ARCHITECTURE  (ivory section)
         ══════════════════════════════════════════════════════ */}
      <section id="architecture" className="bg-[#F4F0E6] border-b border-[#D8CDBD]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <div className="relative mb-10">
            <span className="section-number">03</span>
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#842D42] uppercase mb-3">
              Hybrid AI architecture
            </p>
            <h2 className="font-editorial font-light text-[#20201E] mb-3"
                style={{ fontSize: "clamp(28px, 3.5vw, 48px)", lineHeight: 1.1 }}>
              Two AIs. One boundary.
            </h2>
            <p className="text-[#66645F] max-w-xl leading-relaxed mb-2">
              A bilingual XLM-RoBERTa model and rule engine run entirely on your device.
              The approved V1 JSON payload — containing only pseudonymized text — crosses to Gemini.
            </p>
            <p className="font-mono text-[9px] text-[#842D42]">
              ⚠ Detection accuracy depends on model performance. Not all sensitive entities may be detected.
            </p>
          </div>
          <ArchitectureDiagram />
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          §4 — 22 CATEGORIES  (full deep-ink, typographic)
         ══════════════════════════════════════════════════════ */}
      <section id="categories" className="bg-[#20201E] border-b border-[#2E2C2A]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <div className="relative mb-10">
            <span className="section-number text-[#F4F0E6]">04</span>
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#C3C9AA] uppercase mb-3">
              22 protected categories
            </p>
            <h2 className="font-editorial font-light text-[#F4F0E6]"
                style={{ fontSize: "clamp(28px, 3.5vw, 48px)", lineHeight: 1.1 }}>
              Named entity recognition<br />
              <em className="italic text-[#E58DA1]">+ rule-based</em> detection.
            </h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-12">
            <div>
              <p className="font-mono text-[9px] tracking-[0.25em] text-[#C3C9AA] uppercase mb-4 pb-2 border-b border-[#2E2C2A]">
                NER model — 19 categories
              </p>
              <div className="flex flex-wrap gap-2">
                {NER_CATEGORIES.map((cat) => (
                  <span
                    key={cat}
                    className="font-mono text-[10px] px-2 py-1 border border-[#D8CDBD]/25 text-[#D8CDBD] hover:border-[#E58DA1] hover:text-[#F4F0E6] transition-colors cursor-default"
                  >
                    {cat}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <p className="font-mono text-[9px] tracking-[0.25em] text-[#C3C9AA] uppercase mb-4 pb-2 border-b border-[#2E2C2A]">
                Rule-based — 3 categories
              </p>
              <div className="flex flex-wrap gap-2 mb-6">
                {RULE_CATEGORIES.map((cat) => (
                  <span
                    key={cat}
                    className="font-mono text-[10px] px-2.5 py-1 border border-[#E58DA1]/50 bg-[#842D42]/20 text-[#F4B8C6] hover:border-[#E58DA1] hover:bg-[#842D42]/35 transition-colors cursor-default"
                  >
                    {cat}
                  </span>
                ))}
              </div>
              <div className="border border-[#2E2C2A] bg-[#191917] p-4">
                <p className="font-mono text-[9px] text-[#C3C9AA] uppercase mb-2">Pseudonym format</p>
                <p className="font-mono text-sm text-[#E58DA1]">
                  [GIVENNAME_1] · [DATE_2] · [SALARY_1]
                </p>
                <p className="font-mono text-[9px] text-[#A8A49B] mt-2">
                  Independent counters per category, reset per document.
                  Same value → same token within a document.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          §5 — DOCUMENT TYPES  (full burgundy section)
         ══════════════════════════════════════════════════════ */}
      <section id="documents" className="bg-[#842D42] border-b border-[#6E2537]">
        <div className="mx-auto max-w-7xl px-6 py-16">
          <div className="relative mb-10">
            <span className="section-number text-[#F4F0E6]">05</span>
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#F4F0E6]/60 uppercase mb-3">
              Supported document types
            </p>
            <h2 className="font-editorial font-light text-[#F4F0E6]"
                style={{ fontSize: "clamp(28px, 3.5vw, 48px)", lineHeight: 1.1 }}>
              Three document archetypes,<br />
              <em className="italic">each with distinct privacy needs.</em>
            </h2>
          </div>
          <DocTypeMiniatures onDemo={() => { }} />
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          §6 — LANGUAGE + PRIVACY  (paper white)
         ══════════════════════════════════════════════════════ */}
      <section className="bg-[#FFFEF8] border-b border-[#E2DDD4]">
        <div className="mx-auto max-w-7xl px-6 py-16 grid grid-cols-1 md:grid-cols-2 gap-0">
          {/* Bilingual */}
          <div className="pr-0 md:pr-16 pb-10 md:pb-0 md:border-r border-[#E2DDD4]">
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#842D42] uppercase mb-4">Bilingual support</p>
            <h3 className="font-editorial text-3xl font-light text-[#20201E] mb-4">
              French &amp; English,<br />
              <em className="italic text-[#66645F]">including mixed documents.</em>
            </h3>
            <p className="text-[#66645F] leading-relaxed">
              The XLM-RoBERTa model is trained on bilingual data.
              Mixed French/English documents are accepted.
              The primary language is specified at document intake.
            </p>
            <div className="flex gap-4 mt-6">
              <div className="border border-[#E2DDD4] px-4 py-3">
                <p className="font-mono text-xs font-medium text-[#20201E]">fr</p>
                <p className="font-mono text-[9px] text-[#66645F]">French</p>
              </div>
              <div className="border border-[#E2DDD4] px-4 py-3">
                <p className="font-mono text-xs font-medium text-[#20201E]">en</p>
                <p className="font-mono text-[9px] text-[#66645F]">English</p>
              </div>
              <div className="border border-dashed border-[#D8CDBD] px-4 py-3">
                <p className="font-mono text-xs font-medium text-[#20201E]">fr/en</p>
                <p className="font-mono text-[9px] text-[#66645F]">Mixed</p>
              </div>
            </div>
          </div>
          {/* Privacy */}
          <div className="pl-0 md:pl-16 pt-10 md:pt-0">
            <p className="font-mono text-[10px] tracking-[0.25em] text-[#842D42] uppercase mb-4">Privacy architecture</p>
            <h3 className="font-editorial text-3xl font-light text-[#20201E] mb-4">
              Original values<br />
              <em className="italic text-[#66645F]">stay on your device.</em>
            </h3>
            <p className="text-[#66645F] leading-relaxed mb-4">
              The original document text, entity mapping table and original values
              are stored only in your browser session.
              They are never serialized into the outgoing cloud payload.
            </p>
            <div className="border border-[#E2DDD4] p-4 font-mono text-[10px]">
              <p className="text-[#66645F] mb-2 uppercase tracking-widest text-[9px]">V1 payload — 5 fields only</p>
              {["schema_version", "document_id", "document_type", "language", "anonymized_text"].map((f) => (
                <div key={f} className="flex items-center gap-2 py-0.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#C3C9AA] flex-shrink-0" />
                  <span className="text-[#20201E]">{f}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ══════════════════════════════════════════════════════
          §7 — CTA FOOTER  (deep ink)
         ══════════════════════════════════════════════════════ */}
      <section className="bg-[#20201E]">
        <div className="mx-auto max-w-7xl px-6 py-20 grid grid-cols-1 md:grid-cols-2 gap-12 items-end">
          <div>
            <h2 className="font-editorial font-light text-[#F4F0E6] mb-4"
                style={{ fontSize: "clamp(32px, 4vw, 56px)", lineHeight: 1.1 }}>
              Process sensitive documents<br />
              <em className="italic text-[#E58DA1]">with confidence.</em>
            </h2>
            <p className="font-mono text-[10px] tracking-[0.2em] text-[#C3C9AA] uppercase">
              Protect locally · Extract intelligently
            </p>
          </div>
          <div className="flex flex-col items-start md:items-end gap-4">
            <Button size="lg" onClick={() => navigate("/upload")}>
              Open a document <ArrowRight size={15} />
            </Button>
            <Button size="lg" variant="secondary" onClick={() => navigate("/upload?demo=1")}>
              Explore with synthetic data
            </Button>
            <p className="font-mono text-[9px] text-[#A8A49B] text-left md:text-right max-w-xs">
              Firebase BuildHybridAI Hackathon 2026 ·
              Branch Hanane · Interface contract V1.1
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
