/** TrustExtract wordmark SVG — editorial style with burgundy accent dot */
export function Logo({ size = 32, showTagline = false }: { size?: number; showTagline?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        fill="none"
        aria-label="TrustExtract"
      >
        {/* Document shape */}
        <rect x="6" y="4" width="28" height="36" rx="2" fill="#20201E" />
        <rect x="6" y="4" width="28" height="36" rx="2" fill="#F4F0E6" fillOpacity="0.06" />
        {/* Folded corner */}
        <path d="M28 4 L34 10 L28 10 Z" fill="#842D42" />
        <rect x="10" y="16" width="20" height="2" rx="1" fill="#F4F0E6" fillOpacity="0.5" />
        <rect x="10" y="21" width="16" height="2" rx="1" fill="#F4F0E6" fillOpacity="0.3" />
        <rect x="10" y="26" width="12" height="2" rx="1" fill="#F4F0E6" fillOpacity="0.3" />
        {/* Shield fragment — privacy mark */}
        <circle cx="38" cy="36" r="8" fill="#842D42" />
        <path d="M38 29 C38 29 32 32 32 37 C32 40.3 34.7 43 38 44 C41.3 43 44 40.3 44 37 C44 32 38 29 38 29Z" fill="#F4F0E6" fillOpacity="0.9" />
      </svg>
      <div>
        <p className="font-editorial text-lg font-medium leading-none tracking-tight text-[#20201E]">
          Trust<span className="text-[#842D42]">Extract</span>
        </p>
        {showTagline && (
          <p className="font-mono text-[10px] tracking-widest text-[#66645F] uppercase mt-0.5">
            Protect locally · Extract intelligently
          </p>
        )}
      </div>
    </div>
  );
}
