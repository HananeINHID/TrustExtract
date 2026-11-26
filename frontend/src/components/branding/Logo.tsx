/**
 * TrustExtract brand mark — TE monogram with redaction-boundary motif.
 * The mark shows two letter-forms separated by a horizontal redaction strip —
 * the same visual metaphor as the product: original text bisected by a privacy boundary.
 *
 * variant="light"  → ink text on light/ivory background (landing nav)
 * variant="dark"   → white/ivory text on dark background (workspace nav, footer)
 */
interface LogoProps {
  size?: number;
  showTagline?: boolean;
  variant?: "light" | "dark";
  className?: string;
}

export function Logo({ size = 32, showTagline = false, variant = "light", className = "" }: LogoProps) {
  const textColor = variant === "dark" ? "#F4F0E6" : "#20201E";
  const svgAccentColor = "#842D42";
  const wordmarkAccentColor = variant === "dark" ? "#E58DA1" : "#842D42";
  const monoColor = variant === "dark" ? "#C3C9AA" : "#66645F";

  return (
    <div className={`flex items-center gap-3 ${className}`}>
      {/* Brand mark */}
      <svg
        width={size}
        height={size}
        viewBox="0 0 40 40"
        fill="none"
        aria-hidden="true"
        style={{ flexShrink: 0 }}
      >
        {/* Background document shape */}
        <rect x="2" y="2" width="36" height="36" rx="3" fill={variant === "dark" ? "#F4F0E6" : "#20201E"} />

        {/* T letterform — left stem + crossbar */}
        {/* Stem */}
        <rect x="8" y="12" width="4" height="18" fill={variant === "dark" ? "#20201E" : "#F4F0E6"} />
        {/* Crossbar */}
        <rect x="6" y="12" width="12" height="4" fill={variant === "dark" ? "#20201E" : "#F4F0E6"} />

        {/* E letterform — right side */}
        {/* Spine */}
        <rect x="22" y="12" width="4" height="18" fill={svgAccentColor} />
        {/* Top bar */}
        <rect x="22" y="12" width="12" height="3.5" fill={svgAccentColor} />
        {/* Middle bar */}
        <rect x="22" y="20.25" width="9" height="3" fill={svgAccentColor} />
        {/* Bottom bar */}
        <rect x="22" y="26.5" width="12" height="3.5" fill={svgAccentColor} />

        {/* Redaction strip — the boundary between T and E */}
        <rect x="18" y="2" width="2.5" height="36" fill={svgAccentColor} opacity="0.3" />
        <rect x="18.5" y="2" width="1" height="36" fill={svgAccentColor} opacity="0.6" />
      </svg>

      {/* Wordmark */}
      <div>
        <p
          className="font-editorial font-light leading-none tracking-tight"
          style={{ color: textColor, fontSize: size * 0.56 }}
        >
          Trust<span style={{ color: wordmarkAccentColor }}>Extract</span>
        </p>
        {showTagline && (
          <p
            className="font-mono uppercase mt-0.5"
            style={{ color: monoColor, fontSize: size * 0.22, letterSpacing: "0.18em" }}
          >
            Protect locally · Extract intelligently
          </p>
        )}
      </div>
    </div>
  );
}
