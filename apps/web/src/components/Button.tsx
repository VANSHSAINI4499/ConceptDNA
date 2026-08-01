"use client";

type Variant = "primary" | "secondary" | "danger";

const VARIANT_CLASSES: Record<Variant, string> = {
  primary: "bg-helix text-paper hover:bg-helix/90",
  secondary: "border border-ink-60/40 text-ink hover:bg-ink-60/10",
  // Still amber (Signal), not red — Design.md: red reads as failure. This is
  // for "Reject," a normal editorial action, not an error state.
  danger: "border border-signal/40 text-signal hover:bg-signal/10",
};

export default function Button({
  variant = "primary",
  loading = false,
  disabled = false,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button
      {...props}
      disabled={disabled || loading}
      className={`rounded px-3 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${props.className ?? ""}`}
    >
      {loading ? "Working…" : children}
    </button>
  );
}
