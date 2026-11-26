import { useState } from "react";

type DemoState = "original" | "protected" | "extracted" | "restored";

const STATES: { key: DemoState; label: string; num: string }[] = [
  { key: "original",  label: "Original",  num: "01" },
  { key: "protected", label: "Protected", num: "02" },
  { key: "extracted", label: "Extracted", num: "03" },
  { key: "restored",  label: "Restored",  num: "04" },
];

/* Synthetic document fixture — matches MOCK_FIXTURE_IDS.FR_CONTRACT */
const DOCUMENT_LINES = [
  { id: "l1", text: "CONTRAT DE TRAVAIL À DURÉE INDÉTERMINÉE", isHeading: true },
  { id: "l2", text: "", isSpacer: true },
  { id: "l3", text: "Entre la société ", tail: { original: "Dupont & Associés SAS", token: "[COMPANY_1]", cat: "COMPANY" } },
  { id: "l4", text: "représentée par M. ", tail: { original: "Jean-Marc Dupont", token: "[GIVENNAME_1] [SURNAME_1]", cat: "PERSON" } },
  { id: "l5", text: "et Mme ", tail: { original: "Sophie Martin", token: "[GIVENNAME_2] [SURNAME_2]", cat: "PERSON" } },
  { id: "l6", text: "née le ", tail: { original: "12 mars 1988", token: "[DATE_1]", cat: "DATE" } },
  { id: "l7", text: "demeurant au ", tail: { original: "7 rue des Lilas, 75011 Paris", token: "[STREET_1], [ZIPCODE_1] [CITY_1]", cat: "ADDRESS" } },
  { id: "l8", text: "", isSpacer: true },
  { id: "l9", text: "Date d'entrée : ", tail: { original: "1er février 2024", token: "[DATE_2]", cat: "DATE" } },
  { id: "l10", text: "Poste : Responsable marketing senior", isPlain: true },
  { id: "l11", text: "Salaire brut mensuel : ", tail: { original: "4 200 €", token: "[SALARY_1]", cat: "SALARY" } },
  { id: "l12", text: "N° de sécurité sociale : ", tail: { original: "2 88 03 75 014 042 17", token: "[SOCIALNUM_1]", cat: "SOCIALNUM" } },
] as const;

const EXTRACTED_FIELDS: Array<[string, string]> = [
  ["employee_name",        "Sophie Martin"],
  ["employer_name",        "Dupont & Associés SAS"],
  ["start_date",           "1er février 2024"],
  ["position",             "Responsable marketing senior"],
  ["gross_monthly_salary", "4 200 €"],
  ["contract_type",        "CDI"],
];

const CAT_COLORS: Record<string, string> = {
  COMPANY:   "text-[#3D4A2A] bg-[#C3C9AA]/30 border-[#C3C9AA]",
  PERSON:    "text-[#842D42] bg-[#F5EEF0] border-[#D4B0B8]",
  DATE:      "text-[#5A4A1A] bg-[#F5F0D8] border-[#D8C87A]",
  ADDRESS:   "text-[#1A3A5A] bg-[#D8EAF5] border-[#7AAAD8]",
  SALARY:    "text-[#3D4A2A] bg-[#C3C9AA]/30 border-[#C3C9AA]",
  SOCIALNUM: "text-[#5A1A3A] bg-[#F5D8E8] border-[#D87AAA]",
};

type LineWithTail = {
  id: string;
  text: string;
  tail?: { original: string; token: string; cat: string };
  isHeading?: boolean;
  isPlain?: boolean;
  isSpacer?: boolean;
};

export function InteractiveDemo() {
  const [active, setActive] = useState<DemoState>("original");

  return (
    <div className="bg-[#FFFEF8] border border-[#E2DDD4] overflow-hidden">
      {/* State selector tabs */}
      <div className="flex border-b border-[#E2DDD4]">
        {STATES.map((s) => (
          <button
            key={s.key}
            onClick={() => setActive(s.key)}
            className={`flex-1 flex items-baseline justify-center gap-2 py-3 px-2 text-sm font-interface transition-colors border-r last:border-r-0 border-[#E2DDD4] ${
              active === s.key
                ? "bg-[#20201E] text-[#F4F0E6]"
                : "bg-[#F4F0E6] text-[#66645F] hover:text-[#20201E] hover:bg-[#EAE6DC]"
            }`}
          >
            <span className={`font-mono text-[9px] tracking-widest ${active === s.key ? "text-[#E58DA1]" : "text-[#66645F]"}`}>
              {s.num}
            </span>
            <span className="text-xs">{s.label}</span>
          </button>
        ))}
      </div>

      {/* Document area */}
      <div className="relative min-h-[320px] p-6">
        {/* ── 01 Original ─────────────────────────── */}
        {active === "original" && (
          <div className="stage-enter">
            <div className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase mb-4">
              Document source · Données synthétiques
            </div>
            <div className="font-mono text-[11px] text-[#20201E] leading-loose space-y-0.5">
              {(DOCUMENT_LINES as readonly LineWithTail[]).map((line) => {
                if (line.isSpacer) return <div key={line.id} className="h-2" />;
                if (line.isHeading) return <p key={line.id} className="font-semibold tracking-wide">{line.text}</p>;
                return (
                  <p key={line.id}>
                    {line.text}
                    {line.tail && <span className="text-[#20201E]">{line.tail.original}</span>}
                  </p>
                );
              })}
            </div>
          </div>
        )}

        {/* ── 02 Protected ─────────────────────────── */}
        {active === "protected" && (
          <div className="stage-enter">
            <div className="font-mono text-[9px] tracking-widest text-[#842D42] uppercase mb-4">
              Pseudonymisé · Approuvé pour transmission
            </div>
            <div className="font-mono text-[11px] text-[#20201E] leading-loose space-y-0.5">
              {(DOCUMENT_LINES as readonly LineWithTail[]).map((line) => {
                if (line.isSpacer) return <div key={line.id} className="h-2" />;
                if (line.isHeading) return <p key={line.id} className="font-semibold tracking-wide">{line.text}</p>;
                return (
                  <p key={line.id}>
                    {line.text}
                    {line.tail && (
                      <span
                        className={`inline-flex items-center gap-0.5 rounded-[2px] border px-1 py-0 text-[9px] font-mono ${CAT_COLORS[line.tail.cat] ?? "text-[#842D42] bg-[#F5EEF0] border-[#D4B0B8]"}`}
                      >
                        {line.tail.token}
                        <span className="text-[7px] opacity-65 ml-0.5">{line.tail.cat}</span>
                      </span>
                    )}
                  </p>
                );
              })}
            </div>
          </div>
        )}

        {/* ── 03 Extracted ─────────────────────────── */}
        {active === "extracted" && (
          <div className="stage-enter">
            <div className="font-mono text-[9px] tracking-widest text-[#3D4A2A] uppercase mb-3">
              Extracted by Gemini · Protected JSON fields
            </div>
            <div className="bg-[#20201E] border border-[#2E2C2A] p-4 font-mono text-[11px] leading-relaxed">
              <p className="text-[#A8A49B]">{"{"}</p>
              <div className="pl-4 space-y-1">
                {EXTRACTED_FIELDS.map(([key]) => (
                  <div key={key}>
                    <span className="text-[#C3C9AA]">"{key}"</span>
                    <span className="text-[#A8A49B]">: </span>
                    <span className="text-[#E58DA1]">"[…protected…]"</span>
                    <span className="text-[#A8A49B]">,</span>
                  </div>
                ))}
              </div>
              <p className="text-[#A8A49B]">{"}"}</p>
            </div>
            <div className="mt-3 font-mono text-[9px] text-[#66645F]">
              Original values never transmitted · Mapping table stays local
            </div>
          </div>
        )}

        {/* ── 04 Restored ─────────────────────────── */}
        {active === "restored" && (
          <div className="stage-enter">
            <div className="font-mono text-[9px] tracking-widest text-[#3D4A2A] uppercase mb-4">
              Reconstruit localement · Valeurs originales restaurées
            </div>
            <div className="space-y-3">
              {EXTRACTED_FIELDS.map(([key, value]) => (
                <div key={key} className="flex items-baseline gap-3 border-b border-[#F4F0E6] pb-2">
                  <span className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase w-40 flex-shrink-0">
                    {key.replace(/_/g, " ")}
                  </span>
                  <span className="font-interface text-[12px] text-[#20201E]">{value}</span>
                </div>
              ))}
            </div>
            <div className="mt-4 font-mono text-[9px] text-[#3D4A2A]">
              ✓ Reconstruction performed locally · Zero cloud exposure of originals
            </div>
          </div>
        )}
      </div>

      {/* Footer info bar */}
      <div className="border-t border-[#E2DDD4] px-6 py-3 bg-[#F4F0E6] flex items-center justify-between">
        <span className="font-mono text-[9px] tracking-widest text-[#66645F] uppercase">
          Synthetic data · Simulated pipeline
        </span>
        <span className="font-mono text-[9px] text-[#66645F]">
          12 entities · employment_contract · fr
        </span>
      </div>
    </div>
  );
}
