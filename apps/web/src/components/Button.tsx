import React from "react";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "signal" | "rank" | "danger";
  size?: "xs" | "sm" | "md" | "lg";
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  isLoading?: boolean;
  loading?: boolean;
  fullWidth?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      children,
      variant = "primary",
      size = "md",
      leftIcon,
      rightIcon,
      isLoading = false,
      loading,
      fullWidth = false,
      className = "",
      disabled,
      ...props
    },
    ref
  ) => {
    const isSpinnerLoading = isLoading || loading || false;
    const baseClasses =
      "inline-flex items-center justify-center font-medium rounded-md transition-all duration-150 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed select-none active:scale-[0.98]";

    const variantClasses = {
      primary:
        "bg-helix text-paper hover:bg-helix/90 focus-visible:ring-helix/50 shadow-xs border border-transparent",
      secondary:
        "bg-paper text-ink border border-ink-60/20 hover:bg-ink-60/10 focus-visible:ring-ink-60/30 shadow-xs",
      outline:
        "bg-transparent text-ink border border-ink-60/30 hover:border-ink-60/60 hover:bg-ink-60/5 focus-visible:ring-ink-60/30",
      ghost:
        "bg-transparent text-ink-60 hover:text-ink hover:bg-ink-60/10 focus-visible:ring-ink-60/20",
      signal:
        "bg-signal text-paper hover:bg-signal/90 focus-visible:ring-signal/50 shadow-xs border border-transparent",
      rank:
        "bg-rank text-paper hover:bg-rank/90 focus-visible:ring-rank/50 shadow-xs border border-transparent",
      danger:
        "bg-red-600 text-white hover:bg-red-700 focus-visible:ring-red-500/50 shadow-xs border border-transparent",
    };

    const sizeClasses = {
      xs: "px-2 py-1 text-xs gap-1.5 min-h-[28px]",
      sm: "px-3 py-1.5 text-xs gap-2 min-h-[32px]",
      md: "px-4 py-2 text-sm gap-2 min-h-[40px]",
      lg: "px-5 py-2.5 text-base gap-2.5 min-h-[48px]",
    };

    const widthClass = fullWidth ? "w-full" : "";

    return (
      <button
        ref={ref}
        disabled={disabled || isSpinnerLoading}
        className={`${baseClasses} ${variantClasses[variant]} ${sizeClasses[size]} ${widthClass} ${className}`}
        {...props}
      >
        {isSpinnerLoading ? (
          <span className="flex items-center gap-2">
            <svg className="animate-spin h-4 w-4 text-current" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
            </svg>
            <span>Processing...</span>
          </span>
        ) : (
          <>
            {leftIcon && <span className="shrink-0">{leftIcon}</span>}
            <span>{children}</span>
            {rightIcon && <span className="shrink-0">{rightIcon}</span>}
          </>
        )}
      </button>
    );
  }
);

Button.displayName = "Button";

export default Button;
