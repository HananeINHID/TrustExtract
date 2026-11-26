import type { JsonValue } from "../../types/contracts";

interface CodeBlockProps {
  value: JsonValue;
  label?: string;
  maxHeight?: string;
}

function stringify(val: JsonValue, indent = 2): string {
  return JSON.stringify(val, null, indent);
}

export function CodeBlock({ value, label, maxHeight = "400px" }: CodeBlockProps) {
  const text = typeof value === "string" ? value : stringify(value);
  return (
    <div className="rounded border border-[#E2DDD4] overflow-hidden">
      {label && (
        <div className="bg-[#F4F0E6] border-b border-[#E2DDD4] px-4 py-2">
          <span className="font-mono text-xs tracking-widest text-[#66645F] uppercase">{label}</span>
        </div>
      )}
      <pre
        className="font-mono text-sm text-[#20201E] bg-[#FFFEF8] p-4 overflow-auto leading-relaxed"
        style={{ maxHeight }}
      >
        {text}
      </pre>
    </div>
  );
}
