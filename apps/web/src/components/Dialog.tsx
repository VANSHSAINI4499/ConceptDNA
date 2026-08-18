import React, { useEffect } from "react";
import { XIcon } from "./Icons";

export interface DialogAction {
  label: string;
  onClick: () => void;
  variant?: "primary" | "secondary" | "danger" | "outline";
  loading?: boolean;
  disabled?: boolean;
}

export interface DialogProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  description?: string;
  size?: "sm" | "md" | "lg" | "xl";
  children: React.ReactNode;
  footer?: React.ReactNode;
  primaryAction?: DialogAction;
  secondaryAction?: DialogAction;
  className?: string;
}

export const Dialog: React.FC<DialogProps> = ({
  isOpen,
  onClose,
  title,
  description,
  size = "md",
  children,
  footer,
  primaryAction,
  secondaryAction,
  className = "",
}) => {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    if (isOpen) {
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const sizeClasses = {
    sm: "max-w-sm",
    md: "max-w-md",
    lg: "max-w-lg",
    xl: "max-w-2xl",
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-ink/60 backdrop-blur-xs animate-fade-in transition-opacity"
        onClick={onClose}
      />

      {/* Modal Window */}
      <div
        className={`relative w-full bg-paper-card border border-ink-60/15 rounded-xl shadow-xl z-50 overflow-hidden animate-scale-up ${sizeClasses[size]} ${className}`}
      >
        {/* Header */}
        <div className="flex items-start justify-between p-6 pb-4 border-b border-ink-60/10">
          <div>
            {title && <h3 className="font-serif text-lg font-semibold text-ink">{title}</h3>}
            {description && <p className="text-xs text-ink-60 mt-1">{description}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full text-ink-60 hover:text-ink hover:bg-ink-60/10 transition-colors"
          >
            <XIcon size={18} />
          </button>
        </div>

        {/* Content */}
        <div className="p-6">{children}</div>

        {/* Footer */}
        {(footer || primaryAction || secondaryAction) && (
          <div className="p-4 px-6 border-t border-ink-60/10 bg-paper-muted flex items-center justify-end gap-3">
            {footer ? (
              footer
            ) : (
              <>
                {secondaryAction && (
                  <button
                    type="button"
                    onClick={secondaryAction.onClick}
                    disabled={secondaryAction.disabled || secondaryAction.loading}
                    className="px-4 py-2 text-sm font-medium rounded-md border border-ink-60/20 bg-paper text-ink hover:bg-ink-60/10 transition-colors"
                  >
                    {secondaryAction.label}
                  </button>
                )}
                {primaryAction && (
                  <button
                    type="button"
                    onClick={primaryAction.onClick}
                    disabled={primaryAction.disabled || primaryAction.loading}
                    className="px-4 py-2 text-sm font-medium rounded-md bg-helix text-paper hover:bg-helix/90 transition-colors shadow-xs"
                  >
                    {primaryAction.loading ? "Processing..." : primaryAction.label}
                  </button>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default Dialog;
