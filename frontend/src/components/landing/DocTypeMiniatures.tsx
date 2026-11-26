/**
 * DocTypeMiniatures — Three custom illustrated document miniatures.
 * Each has a distinct visual structure reflecting its document category.
 * Uses synthetic/redacted content only.
 */

function ContractMiniature() {
  return (
    <div className="bg-[#FFFEF8] border border-[#D8CDBD] p-4 font-mono shadow-[2px_4px_16px_rgba(32,32,30,0.08)] h-full">
      {/* Header */}
      <div className="border-b-2 border-[#20201E] pb-2 mb-3">
        <div className="text-[7px] tracking-widest text-[#66645F] uppercase">Contrat de Travail</div>
        <div className="text-[6px] text-[#D8CDBD] mt-0.5">CDI · Document N° ——</div>
      </div>
      {/* Parties section */}
      <div className="mb-3 space-y-1">
        <div className="text-[7px] text-[#66645F] uppercase tracking-wider">Entre</div>
        <div className="flex items-center gap-1">
          <div className="text-[7px] text-[#20201E]">La société</div>
          <div className="h-3 bg-[#20201E] rounded-[1px] w-16" />
        </div>
        <div className="flex items-center gap-1">
          <div className="text-[7px] text-[#20201E]">et</div>
          <div className="h-3 bg-[#20201E] rounded-[1px] w-20" />
        </div>
      </div>
      {/* Clauses */}
      <div className="space-y-1.5 mb-3">
        {["Article 1 — Poste", "Article 2 — Rémunération", "Article 3 — Durée"].map((art) => (
          <div key={art}>
            <div className="text-[7px] font-medium text-[#20201E]">{art}</div>
            <div className="mt-0.5 space-y-0.5">
              <div className="h-[5px] bg-[#20201E]/10 rounded-full w-full" />
              <div className="h-[5px] bg-[#20201E]/10 rounded-full w-5/6" />
            </div>
          </div>
        ))}
      </div>
      {/* Redacted salary line */}
      <div className="flex items-center gap-1 mt-2 pt-2 border-t border-[#E2DDD4]">
        <div className="text-[7px] text-[#20201E]">Salaire :</div>
        <div className="h-3 bg-[#842D42] rounded-[1px] w-12 opacity-70" />
        <div className="text-[6px] text-[#842D42]">[SALARY_1]</div>
      </div>
    </div>
  );
}

function InvoiceMiniature() {
  const rows = [
    { desc: "Service A", qty: "1", price: "—" },
    { desc: "Service B", qty: "3", price: "—" },
    { desc: "Service C", qty: "2", price: "—" },
  ];
  return (
    <div className="bg-[#FFFEF8] border border-[#D8CDBD] p-4 font-mono shadow-[2px_4px_16px_rgba(32,32,30,0.08)] h-full">
      {/* Invoice header */}
      <div className="flex items-start justify-between pb-2 mb-3 border-b border-[#E2DDD4]">
        <div>
          <div className="text-[8px] font-semibold text-[#20201E] tracking-tight">FACTURE</div>
          <div className="text-[6px] text-[#D8CDBD]">N° 2024-0042</div>
        </div>
        <div className="text-right">
          <div className="text-[6px] text-[#66645F]">Date :</div>
          <div className="h-3 bg-[#20201E] rounded-[1px] w-14 mt-0.5" />
        </div>
      </div>
      {/* Bill-to block */}
      <div className="mb-3">
        <div className="text-[6px] text-[#66645F] uppercase mb-0.5">Facturé à</div>
        <div className="h-3 bg-[#20201E] rounded-[1px] w-20 mb-0.5" />
        <div className="h-[5px] bg-[#20201E]/10 rounded-full w-24" />
        <div className="h-[5px] bg-[#20201E]/10 rounded-full w-16 mt-0.5" />
      </div>
      {/* Table */}
      <table className="w-full text-[6px] border border-[#E2DDD4]">
        <thead>
          <tr className="bg-[#F4F0E6] text-[#66645F]">
            <th className="text-left p-1">Description</th>
            <th className="text-center p-1">Qté</th>
            <th className="text-right p-1">Montant</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.desc} className="border-t border-[#E2DDD4]">
              <td className="p-1 text-[#20201E]">{r.desc}</td>
              <td className="p-1 text-center text-[#66645F]">{r.qty}</td>
              <td className="p-1 text-right">
                <div className="inline-block h-2 bg-[#842D42] rounded-[1px] w-6 opacity-70" />
              </td>
            </tr>
          ))}
          <tr className="border-t-2 border-[#20201E]">
            <td colSpan={2} className="p-1 text-right font-semibold text-[#20201E]">Total</td>
            <td className="p-1 text-right">
              <div className="inline-block h-3 bg-[#842D42] rounded-[1px] w-10 opacity-80" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function CvMiniature() {
  return (
    <div className="bg-[#FFFEF8] border border-[#D8CDBD] font-mono shadow-[2px_4px_16px_rgba(32,32,30,0.08)] h-full overflow-hidden">
      {/* CV Header band */}
      <div className="bg-[#20201E] text-[#F4F0E6] p-4 pb-3">
        <div className="h-4 bg-[#D8CDBD] rounded-[1px] w-24 mb-1" />
        <div className="flex items-center gap-1 text-[6px] text-[#C3C9AA]">
          <div className="h-2 bg-[#C3C9AA] rounded-[1px] w-20 opacity-50" />
          <span>·</span>
          <div className="h-2 bg-[#C3C9AA] rounded-[1px] w-16 opacity-50" />
        </div>
      </div>
      {/* Body */}
      <div className="p-4 space-y-3">
        {/* Education */}
        <div>
          <div className="text-[6px] font-semibold text-[#20201E] uppercase tracking-widest mb-1">Education</div>
          <div className="text-[7px] text-[#20201E]">BSc Computer Science</div>
          <div className="flex items-center gap-1 text-[6px] text-[#66645F]">
            <span>Stanford University</span>
            <span>·</span>
            <span className="text-[#842D42]">[DATE_1]</span>
          </div>
        </div>
        {/* Skills */}
        <div>
          <div className="text-[6px] font-semibold text-[#20201E] uppercase tracking-widest mb-1">Skills</div>
          <div className="flex flex-wrap gap-1">
            {["Python", "TypeScript", "NLP", "ML"].map((s) => (
              <span key={s} className="text-[6px] border border-[#E2DDD4] px-1 py-0.5 text-[#66645F]">{s}</span>
            ))}
          </div>
        </div>
        {/* Contact — redacted */}
        <div className="border-t border-[#E2DDD4] pt-2">
          <div className="text-[6px] font-semibold text-[#20201E] uppercase tracking-widest mb-1">Contact</div>
          <div className="flex items-center gap-1">
            <div className="text-[6px] text-[#66645F]">Email:</div>
            <div className="h-2 bg-[#842D42] rounded-[1px] w-20 opacity-70" />
          </div>
          <div className="flex items-center gap-1 mt-0.5">
            <div className="text-[6px] text-[#66645F]">Tel:</div>
            <div className="h-2 bg-[#842D42] rounded-[1px] w-16 opacity-70" />
          </div>
        </div>
      </div>
    </div>
  );
}

export function DocTypeMiniatures({ onDemo: _onDemo }: { onDemo?: () => void }) {
  const docs = [
    {
      type: "employment_contract",
      title: "Employment Contract",
      subtitle: "Contrat de travail",
      entities: "12 categories detected",
      Mini: ContractMiniature,
    },
    {
      type: "invoice",
      title: "Invoice",
      subtitle: "Facture",
      entities: "Financial amounts · Parties",
      Mini: InvoiceMiniature,
    },
    {
      type: "cv",
      title: "CV / Résumé",
      subtitle: "Curriculum vitae",
      entities: "9 categories detected",
      Mini: CvMiniature,
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      {docs.map(({ type, title, subtitle, entities, Mini }) => (
        <div key={type} className="group">
          {/* Document miniature */}
          <div className="mb-4 transition-transform duration-300 group-hover:-translate-y-1">
            <Mini />
          </div>
          {/* Label */}
          <div className="border-t border-[#F4F0E6]/25 pt-4">
            <p className="font-editorial text-xl font-light text-[#FFFEF8]">{title}</p>
            <p className="font-mono text-[9px] tracking-widest text-[#C3C9AA] uppercase mt-0.5">{subtitle}</p>
            <p className="font-mono text-[9px] text-[#F4F0E6]/85 mt-2">{entities}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
