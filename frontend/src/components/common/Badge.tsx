type BadgeProps = {
  children: string;
  tone: "local" | "cloud" | "neutral";
};

export function Badge({ children, tone }: BadgeProps) {
  const className =
    tone === "local"
      ? "inference-local"
      : tone === "cloud"
        ? "inference-cloud"
        : "border-slateish/30 bg-white";
  return (
    <span className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold ${className}`}>
      {children}
    </span>
  );
}
