interface SeparatorProps {
  label?: string;
  className?: string;
}

export function Separator({ label, className = "" }: SeparatorProps) {
  if (label) {
    return (
      <div className={`flex items-center gap-4 ${className}`}>
        <div className="flex-1 border-t border-[#E2DDD4]" />
        <span className="font-mono text-xs tracking-widest text-[#66645F] uppercase">{label}</span>
        <div className="flex-1 border-t border-[#E2DDD4]" />
      </div>
    );
  }
  return <hr className={`border-t border-[#E2DDD4] ${className}`} />;
}
