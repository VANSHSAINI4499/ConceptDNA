"use client";

import * as React from "react";
import Button from "./Button";

interface DialogProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children?: React.ReactNode;
  primaryAction?: {
    label: string;
    onClick: () => void;
    loading?: boolean;
    variant?: "primary" | "danger";
  };
  secondaryAction?: {
    label: string;
    onClick?: () => void;
  };
}

export default function Dialog({
  isOpen,
  onClose,
  title,
  description,
  children,
  primaryAction,
  secondaryAction,
}: DialogProps) {
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-ink/60 transition-opacity backdrop-blur-xs"
        onClick={onClose}
      />

      {/* Dialog box */}
      <div className="relative z-10 w-full max-w-lg rounded-lg border border-ink-60/20 bg-paper p-6 shadow-xl">
        <div className="flex items-start justify-between">
          <div>
            <h3 className="font-serif text-lg font-semibold text-ink">{title}</h3>
            {description && <p className="mt-1 text-sm text-ink-60">{description}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-ink-60 hover:text-ink text-sm font-mono p-1"
            aria-label="Close"
          >
            ✕
          </button>
        </div>

        {children && <div className="mt-4 text-sm">{children}</div>}

        <div className="mt-6 flex justify-end gap-3 border-t border-ink-60/10 pt-4">
          <Button
            variant="secondary"
            size="sm"
            onClick={secondaryAction?.onClick ?? onClose}
          >
            {secondaryAction?.label ?? "Cancel"}
          </Button>
          {primaryAction && (
            <Button
              variant={primaryAction.variant ?? "primary"}
              size="sm"
              loading={primaryAction.loading}
              onClick={primaryAction.onClick}
            >
              {primaryAction.label}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
