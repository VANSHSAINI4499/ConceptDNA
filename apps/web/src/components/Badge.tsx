import React from "react";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: "helix" | "signal" | "rank" | "neutral" | "ink" | "error" | "success";
  size?: "xs" | "sm" | "md";
  dot?: boolean;
  mono?: boolean;
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  tone = "neutral",
  size = "sm",
  dot = false,
  mono = false,
  className = "",
  ...props
}) => {
  const baseClasses = "inline-flex items-center font-medium rounded-full border transition-colors";

  const toneClasses = {
    helix: "bg-helix/10 text-helix border-helix/30",
    signal: "bg-signal/10 text-signal border-signal/30",
    rank: "bg-rank/10 text-rank border-rank/30",
    neutral: "bg-ink-60/10 text-ink-60 border-ink-60/20",
    ink: "bg-ink text-paper border-ink",
    error: "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/30",
    success: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  };

  const dotClasses = {
    helix: "bg-helix",
    signal: "bg-signal",
    rank: "bg-rank",
    neutral: "bg-ink-60",
    ink: "bg-paper",
    error: "bg-red-500",
    success: "bg-emerald-500",
  };

  const sizeClasses = {
    xs: "px-2 py-0.5 text-[10px] gap-1",
    sm: "px-2.5 py-0.5 text-xs gap-1.5",
    md: "px-3 py-1 text-xs gap-2",
  };

  const fontClass = mono ? "font-mono tabular-nums" : "";

  return (
    <span
      className={`${baseClasses} ${toneClasses[tone]} ${sizeClasses[size]} ${fontClass} ${className}`}
      {...props}
    >
      {dot && <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${dotClasses[tone]}`} />}
      <span>{children}</span>
    </span>
  );
};

export default Badge;
