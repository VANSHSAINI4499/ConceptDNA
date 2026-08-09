import * as React from "react";
import Button from "./Button";

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  className?: string;
}

export default function ErrorState({
  title = "Unable to load data",
  message,
  onRetry,
  className = "",
}: ErrorStateProps) {
  return (
    <div
      className={`rounded-lg border border-signal/40 bg-signal/10 p-5 text-ink ${className}`}
    >
      <div className="flex items-start justify-between">
        <div>
          <h3 className="font-serif text-sm font-semibold text-signal">{title}</h3>
          <p className="mt-1 text-sm text-ink-60">{message}</p>
        </div>
        {onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry} className="ml-4 shrink-0">
            Retry
          </Button>
        )}
      </div>
    </div>
  );
}
