"use client";

type Variant = "primary" | "secondary" | "danger" | "ghost";
type Size = "sm" | "md" | "lg";

const VARIANT_CLASSES: Record<Variant, string> = {
  primary: "bg-helix text-paper hover:bg-helix/90",
  secondary: "border border-ink-60/40 text-ink hover:bg-ink-60/10",
  // Still amber (Signal), not red — Design.md: red reads as failure. This is
  // for "Reject," a normal editorial action, not an error state.
  danger: "border border-signal/40 text-signal hover:bg-signal/10",
  ghost: "text-ink-60 hover:text-ink hover:bg-ink-60/10",
};

const SIZE_CLASSES: Record<Size, string> = {
  sm: "px-2.5 py-1 text-xs",
  md: "px-3 py-1.5 text-sm",
  lg: "px-4 py-2 text-base",
};

export default function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}) {
  return (
    <button
      {...props}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center font-medium rounded transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${props.className ?? ""}`}
    >
      {loading ? "Working…" : children}
    </button>
  );
}
