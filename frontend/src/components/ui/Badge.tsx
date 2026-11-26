import type { ReactNode } from "react";

type Tone = "ner" | "rule" | "local" | "cloud" | "demo" | "neutral" | "warning" | "success";

const toneClasses: Record<Tone, string> = {
  ner:     "badge-ner border",
  rule:    "badge-rule border",
  local:   "badge-local border",
  cloud:   "badge-cloud border",
  demo:    "badge-demo border",
  neutral: "bg-[#F4F0E6] text-[#66645F] border border-[#E2DDD4]",
  warning: "bg-amber-50 text-amber-800 border border-amber-200",
  success: "bg-emerald-50 text-emerald-800 border border-emerald-200",
};

interface BadgeProps {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}

export function Badge({ children, tone = "neutral", className = "" }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-sm px-2 py-0.5 text-xs font-medium font-mono tracking-wide ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
