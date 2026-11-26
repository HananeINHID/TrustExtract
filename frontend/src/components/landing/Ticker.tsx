/** Editorial ticker — continuous horizontal scroll of product concepts */
const CONCEPTS = [
  "Local Processing",
  "XLM-RoBERTa NER",
  "22 Protected Categories",
  "Privacy Review",
  "V1 JSON Payload",
  "Gemini Extraction",
  "Local Reconstruction",
  "Zero Data Leakage",
  "French · English",
  "Human Approval Required",
];

export function Ticker() {
  // Double the array so the seamless loop works
  const items = [...CONCEPTS, ...CONCEPTS];

  return (
    <div
      className="overflow-hidden border-y border-[#2E2C2A] bg-[#20201E] py-3"
      aria-hidden="true"
    >
      <div className="ticker-track flex gap-0 whitespace-nowrap">
        {items.map((concept, i) => (
          <span key={i} className="inline-flex items-center gap-6 px-6">
            <span className="font-mono text-[10px] tracking-[0.25em] text-[#C3C9AA] uppercase">
              {concept}
            </span>
            <span className="text-[#842D42] text-xs">·</span>
          </span>
        ))}
      </div>
    </div>
  );
}
