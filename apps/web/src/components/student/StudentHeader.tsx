import * as React from "react";
import Badge from "@/components/Badge";

interface StudentHeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  badge?: {
    tone: "helix" | "signal" | "neutral" | "rank";
    text: string;
  };
}

export default function StudentHeader({
  title,
  subtitle,
  actions,
  badge,
}: StudentHeaderProps) {
  return (
    <header className="border-b border-ink-60/15 bg-paper/70 pb-5 pt-2 mb-8">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-serif text-2xl font-semibold tracking-tight text-ink">
              {title}
            </h1>
            {badge && <Badge tone={badge.tone}>{badge.text}</Badge>}
          </div>
          {subtitle && (
            <p className="mt-1 text-sm text-ink-60">{subtitle}</p>
          )}
        </div>
        {actions && <div className="flex items-center gap-3">{actions}</div>}
      </div>
    </header>
  );
}
