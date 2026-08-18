import React from "react";
import Link from "next/link";
import Button from "./Button";
import { BookOpenIcon } from "./Icons";

export interface EmptyStateProps {
  title: string;
  description: string;
  icon?: React.ReactNode;
  actionLabel?: string;
  actionHref?: string;
  onAction?: () => void;
  secondaryActionLabel?: string;
  secondaryActionHref?: string;
  onSecondaryAction?: () => void;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  icon,
  actionLabel,
  actionHref,
  onAction,
  secondaryActionLabel,
  secondaryActionHref,
  onSecondaryAction,
  className = "",
}) => {
  return (
    <div
      className={`p-10 text-center rounded-xl border border-dashed border-ink-60/25 bg-paper-card/60 flex flex-col items-center justify-center ${className}`}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-helix/10 text-helix mb-4 shrink-0">
        {icon || <BookOpenIcon size={24} />}
      </div>

      <h3 className="font-serif text-lg font-semibold text-ink mb-1.5">{title}</h3>
      <p className="text-xs text-ink-60 max-w-sm mx-auto mb-6 leading-relaxed">
        {description}
      </p>

      <div className="flex items-center gap-3">
        {actionLabel && actionHref && (
          <Link href={actionHref}>
            <Button size="sm">{actionLabel}</Button>
          </Link>
        )}
        {actionLabel && !actionHref && onAction && (
          <Button size="sm" onClick={onAction}>
            {actionLabel}
          </Button>
        )}

        {secondaryActionLabel && secondaryActionHref && (
          <Link href={secondaryActionHref}>
            <Button variant="secondary" size="sm">
              {secondaryActionLabel}
            </Button>
          </Link>
        )}
        {secondaryActionLabel && !secondaryActionHref && onSecondaryAction && (
          <Button variant="secondary" size="sm" onClick={onSecondaryAction}>
            {secondaryActionLabel}
          </Button>
        )}
      </div>
    </div>
  );
};

export default EmptyState;
