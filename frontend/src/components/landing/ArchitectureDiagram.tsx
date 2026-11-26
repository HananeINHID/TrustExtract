/**
 * ArchitectureDiagram — Custom visualization of the hybrid AI pipeline.
 * Shows the PRIVATE ENVIRONMENT and CLOUD ENVIRONMENT with the boundary as
 * the central visual element. Accurate technical labels only.
 */
export function ArchitectureDiagram() {
  const LOCAL_STEPS = [
    { label: "XLM-RoBERTa", sublabel: "Bilingual NER · 19 categories", color: "#C3C9AA", text: "#3D4A2A" },
    { label: "Rule Engine", sublabel: "COMPANY · SALARY · AMOUNT", color: "#C3C9AA", text: "#3D4A2A" },
    { label: "Pseudonymizer", sublabel: "22 categories · per-document counters", color: "#D8CDBD", text: "#66645F" },
    { label: "Privacy Review", sublabel: "Human approval required", color: "#F4F0E6", text: "#20201E", border: true },
  ];
  const CLOUD_STEPS = [
    { label: "Gemini Flash", sublabel: "Structured extraction", color: "#F5EEF0", text: "#842D42", border: true },
    { label: "V1 JSON Response", sublabel: "dict[str, JsonValue] · recursive", color: "#F5EEF0", text: "#66645F" },
  ];
  const LOCAL_AFTER = [
    { label: "Local Reconstruction", sublabel: "Mapping table · never transmitted", color: "#C3C9AA", text: "#3D4A2A" },
  ];

  return (
    <div className="w-full overflow-x-auto">
      <div className="min-w-[700px] flex gap-0 items-stretch">

        {/* ── Private Environment ─────────────────── */}
        <div className="flex-1 bg-[#F4F0E6] border border-[#D8CDBD] p-5">
          <div className="font-mono text-[9px] tracking-[0.25em] text-[#3D4A2A] uppercase mb-4 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#C3C9AA] inline-block" />
            Private Environment
          </div>
          <div className="space-y-2">
            {LOCAL_STEPS.map((s, i) => (
              <div
                key={i}
                className={`flex items-center gap-3 p-2.5 ${s.border ? "border border-[#D8CDBD] bg-[#FFFEF8]" : ""}`}
                style={{ background: !s.border ? s.color + "33" : undefined }}
              >
                <div className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: s.color === "#F4F0E6" ? "#D8CDBD" : s.color }} />
                <div>
                  <p className="font-mono text-[10px] font-medium" style={{ color: s.text }}>{s.label}</p>
                  <p className="font-mono text-[8px] opacity-70" style={{ color: s.text }}>{s.sublabel}</p>
                </div>
              </div>
            ))}
            {/* After cloud */}
            <div className="border-t border-dashed border-[#D8CDBD] pt-2 mt-2" />
            {LOCAL_AFTER.map((s, i) => (
              <div key={i} className="flex items-center gap-3 p-2.5" style={{ background: s.color + "33" }}>
                <div className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: s.color }} />
                <div>
                  <p className="font-mono text-[10px] font-medium" style={{ color: s.text }}>{s.label}</p>
                  <p className="font-mono text-[8px] opacity-70" style={{ color: s.text }}>{s.sublabel}</p>
                </div>
              </div>
            ))}
          </div>
          {/* Never leaves label */}
          <div className="mt-4 border-t border-[#D8CDBD] pt-3">
            <p className="font-mono text-[8px] text-[#66645F] uppercase tracking-widest">Never transmitted:</p>
            <p className="font-mono text-[8px] text-[#66645F] mt-1">· Original text</p>
            <p className="font-mono text-[8px] text-[#66645F]">· Mapping table</p>
            <p className="font-mono text-[8px] text-[#66645F]">· Entity source values</p>
          </div>
        </div>

        {/* ── Boundary column ─────────────────────── */}
        <div className="w-14 bg-[#20201E] flex flex-col items-center justify-center gap-3 relative flex-shrink-0">
          <div className="absolute inset-0 flex flex-col items-center">
            {/* Dashed line */}
            <div className="flex-1 w-px border-l border-dashed border-[#842D42]/40" />
          </div>
          {/* V1 Payload bubble */}
          <div className="relative bg-[#842D42] text-[#F4F0E6] rounded-full w-10 h-10 flex items-center justify-center z-10">
            <span className="font-mono text-[7px] tracking-tight text-center leading-tight">V1</span>
          </div>
          {/* Arrow down */}
          <div className="relative z-10 text-[#842D42] text-lg">↓</div>
          {/* Label sideways */}
          <div
            className="relative z-10 font-mono text-[7px] tracking-[0.2em] text-[#C3C9AA] uppercase"
            style={{ writingMode: "vertical-rl", textOrientation: "mixed" }}
          >
            Privacy boundary
          </div>
        </div>

        {/* ── Cloud Environment ────────────────────── */}
        <div className="flex-1 bg-[#FFFEF8] border border-[#E2DDD4] p-5">
          <div className="font-mono text-[9px] tracking-[0.25em] text-[#842D42] uppercase mb-4 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#842D42] inline-block" />
            Cloud Environment
          </div>
          <div className="space-y-2">
            {CLOUD_STEPS.map((s, i) => (
              <div
                key={i}
                className={`flex items-center gap-3 p-2.5 ${s.border ? "border border-[#E2DDD4]" : ""}`}
                style={{ background: !s.border ? s.color : undefined }}
              >
                <div className="w-1.5 h-1.5 rounded-full flex-shrink-0 bg-[#842D42]" />
                <div>
                  <p className="font-mono text-[10px] font-medium" style={{ color: s.text }}>{s.label}</p>
                  <p className="font-mono text-[8px] opacity-70" style={{ color: s.text }}>{s.sublabel}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 border-t border-[#E2DDD4] pt-3">
            <p className="font-mono text-[8px] text-[#66645F] uppercase tracking-widest">Receives only:</p>
            <p className="font-mono text-[8px] text-[#66645F] mt-1">· Pseudonymized text</p>
            <p className="font-mono text-[8px] text-[#66645F]">· Document type</p>
            <p className="font-mono text-[8px] text-[#66645F]">· Language code</p>
          </div>
          <div className="mt-3 p-2 bg-amber-50 border border-amber-200 rounded-sm">
            <p className="font-mono text-[7px] text-amber-700">
              Detection accuracy depends on model performance. Not all entities may be detected.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
