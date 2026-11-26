import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";

const variantClasses: Record<Variant, string> = {
  primary:   "bg-[#842D42] text-[#FFFEF8] hover:bg-[#6E2537] border border-[#842D42]",
  secondary: "bg-[#F4F0E6] text-[#20201E] hover:bg-[#E8E3D6] border border-[#D8CDBD]",
  ghost:     "bg-transparent text-[#66645F] hover:bg-[#F4F0E6] border border-transparent",
  danger:    "bg-transparent text-red-700 hover:bg-red-50 border border-red-200",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: "sm" | "md" | "lg";
  children: ReactNode;
  loading?: boolean;
}

const sizeClasses = { sm: "px-3 py-1.5 text-sm", md: "px-4 py-2 text-sm", lg: "px-6 py-3 text-base" };

export function Button({ variant = "primary", size = "md", children, loading = false, disabled, className = "", ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      disabled={Boolean(disabled) || loading}
      className={`inline-flex items-center gap-2 rounded font-interface font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
    >
      {loading && (
        <span className="inline-block h-3.5 w-3.5 rounded-full border-2 border-current border-t-transparent animate-spin" />
      )}
      {children}
    </button>
  );
}
