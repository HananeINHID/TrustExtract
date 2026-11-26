/**
 * HeroDocumentStack — The signature visual centerpiece of TrustExtract.
 *
 * Three overlapping paper documents at controlled rotations:
 * — Back:   Original document, partially redacted, stamped CONFIDENTIEL
 * — Middle: Pseudonymized version with bracketed placeholder tokens
 * — Front:  Extracted JSON structured fields (dark card)
 *
 * A fine technical grid and annotation callouts complete the composition.
 * All content is synthetic / simulated.
 */
export function HeroDocumentStack() {
  return (
    <div className="relative w-full h-[480px] select-none" aria-hidden="true">
      {/* Fine measurement grid */}
      <svg
        className="absolute inset-0 w-full h-full opacity-[0.07] pointer-events-none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#20201E" strokeWidth="0.5" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#grid)" />
      </svg>

      {/* ── Back: Original document ─────────────────────────── */}
      <div
        className="absolute top-12 left-[2%] w-52 bg-[#FFFEF8] border border-[#D8CDBD] p-5 shadow-[2px_4px_20px_rgba(32,32,30,0.12)]"
        style={{ transform: "rotate(-5deg)", zIndex: 1 }}
      >
        {/* Header */}
        <div className="border-b border-[#E2DDD4] pb-2 mb-3">
          <div className="font-mono text-[7px] tracking-[0.25em] text-[#842D42] uppercase">Doc. N° 2024-FR-0042</div>
          <div className="font-editorial text-[11px] font-light text-[#20201E] mt-0.5">Contrat de Travail</div>
        </div>
        {/* Content lines with redactions */}
        <div className="space-y-2">
          <div className="h-[7px] bg-[#20201E]/10 rounded-full w-full" />
          <div className="flex items-center gap-1">
            <div className="h-[7px] bg-[#20201E]/10 rounded-full w-16" />
            {/* Redaction bar */}
            <div className="h-5 bg-[#20201E] rounded-[1px] w-24 flex items-center px-1">
              <div className="h-[3px] w-full bg-white/10 rounded-full" />
            </div>
          </div>
          <div className="flex items-center gap-1">
            <div className="h-[7px] bg-[#20201E]/10 rounded-full w-10" />
            <div className="h-5 bg-[#20201E] rounded-[1px] w-20" />
          </div>
          <div className="h-[7px] bg-[#20201E]/10 rounded-full w-5/6" />
          <div className="flex items-center gap-1">
            <div className="h-[7px] bg-[#20201E]/10 rounded-full w-14" />
            <div className="h-5 bg-[#842D42] rounded-[1px] w-24 opacity-80" />
          </div>
          <div className="h-[7px] bg-[#20201E]/10 rounded-full w-3/4" />
          <div className="h-[7px] bg-[#20201E]/10 rounded-full w-full" />
        </div>
        {/* Stamp */}
        <div
          className="absolute bottom-5 right-5 border-2 border-[#842D42] rounded-full px-2 py-1"
          style={{ transform: "rotate(12deg)" }}
        >
          <span className="font-mono text-[7px] tracking-[0.2em] text-[#842D42] uppercase">Confidentiel</span>
        </div>
      </div>

      {/* ── Middle: Pseudonymized document ──────────────────── */}
      <div
        className="absolute top-6 left-[17%] w-56 bg-[#F4F0E6] border border-[#C3C9AA] p-5 shadow-[4px_8px_28px_rgba(32,32,30,0.15)]"
        style={{ transform: "rotate(1deg)", zIndex: 2 }}
      >
        <div className="border-b border-[#D8CDBD] pb-2 mb-3">
          <div className="font-mono text-[7px] tracking-[0.25em] text-[#3D4A2A] uppercase">Version Pseudonymisée</div>
          <div className="font-editorial text-[11px] font-light text-[#20201E] mt-0.5">Contrat de Travail</div>
        </div>
        <div className="font-mono text-[8.5px] text-[#20201E] space-y-1.5 leading-relaxed">
          <p>Entre la société</p>
          <p>
            <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[COMPANY_1]</span>
          </p>
          <p>représentée par M.</p>
          <p>
            <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[GIVENNAME_1]</span>
            {" "}
            <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[SURNAME_1]</span>
          </p>
          <p>et Mme</p>
          <p>
            <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[GIVENNAME_2]</span>
            {" "}
            <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[SURNAME_2]</span>
          </p>
          <p>née le <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[DATE_1]</span></p>
          <p>Salaire: <span className="bg-[#F5EEF0] border border-[#D4B0B8] text-[#842D42] px-1 py-0.5 rounded-[2px]">[SALARY_1]</span></p>
        </div>
        {/* Local device badge */}
        <div className="mt-3 pt-2 border-t border-[#D8CDBD]">
          <span className="font-mono text-[7px] tracking-widest text-[#3D4A2A] uppercase bg-[#C3C9AA]/30 px-1.5 py-0.5 rounded-[2px]">
            Local device only
          </span>
        </div>
      </div>

      {/* ── Front: Extracted JSON (dark) ─────────────────────── */}
      <div
        className="absolute top-16 left-[54%] w-56 bg-[#20201E] border border-[#D8CDBD]/15 p-5 shadow-[6px_12px_36px_rgba(32,32,30,0.25)]"
        style={{ transform: "rotate(3deg)", zIndex: 3 }}
      >
        <div className="border-b border-[#D8CDBD]/15 pb-2 mb-3">
          <div className="font-mono text-[7px] tracking-[0.25em] text-[#C3C9AA] uppercase">Extracted Fields</div>
          <div className="font-mono text-[7px] text-[#A8A49B] mt-0.5">status: success · source: gemini</div>
        </div>
        <div className="font-mono text-[8px] space-y-1.5">
          <p><span className="text-[#C3C9AA]">employee_name</span></p>
          <p className="text-[#D8CDBD] pl-2">"Sophie Martin"</p>
          <p><span className="text-[#C3C9AA]">start_date</span></p>
          <p className="text-[#D8CDBD] pl-2">"1 février 2024"</p>
          <p><span className="text-[#C3C9AA]">position</span></p>
          <p className="text-[#D8CDBD] pl-2">"Resp. marketing"</p>
          <p><span className="text-[#C3C9AA]">contract_type</span></p>
          <p className="text-[#D8CDBD] pl-2">"CDI"</p>
        </div>
        {/* Cloud badge */}
        <div className="mt-3 pt-2 border-t border-[#D8CDBD]/15">
          <span className="font-mono text-[7px] tracking-widest text-[#E58DA1] uppercase bg-[#842D42]/25 px-1.5 py-0.5 rounded-[2px]">
            Reconstructed locally
          </span>
        </div>
      </div>

      {/* ── Annotation callouts ─────────────────────────────── */}
      {/* Arrow from middle doc to front doc */}
      <svg
        className="absolute pointer-events-none"
        style={{ top: 156, left: "48%", zIndex: 4 }}
        width="56"
        height="30"
        viewBox="0 0 60 30"
        fill="none"
      >
        <path d="M4 15 Q30 4 56 15" stroke="#842D42" strokeWidth="1" strokeDasharray="3 2" />
        <polygon points="52,10 60,15 52,20" fill="#842D42" opacity="0.7" />
      </svg>

      {/* Privacy boundary label — positioned in the clear gap between local and cloud cards */}
      <div
        className="absolute font-mono text-[8px] tracking-[0.22em] text-[#842D42] uppercase bg-[#F4F0E6] px-1.5 py-0.5 border border-[#842D42]/30"
        style={{ top: 10, left: "50.5%", transform: "translateX(-50%)", zIndex: 5 }}
      >
        Privacy boundary
      </div>
      <div
        className="absolute w-px bg-[#842D42]/35"
        style={{ top: 32, left: "50.5%", height: 400, zIndex: 1 }}
      />

      {/* Document number annotation */}
      <div className="absolute top-4 right-[6%] font-mono text-[9px] text-[#66645F] text-right" style={{ zIndex: 5 }}>
        <div>12 entities</div>
        <div>protected</div>
        <div className="mt-1 w-6 h-px bg-[#842D42]/40 ml-auto" />
      </div>

      {/* Simulated label */}
      <div className="absolute bottom-2 right-4 font-mono text-[8px] tracking-widest text-[#66645F] uppercase" style={{ zIndex: 5 }}>
        — Simulated · Synthetic data only —
      </div>
    </div>
  );
}
