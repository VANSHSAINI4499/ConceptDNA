import React from "react";

export interface PageHeaderProps {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}

/** The title+subtitle+actions row nearly every admin page hand-rolls
 * (see e.g. apps/web/src/app/admin/page.tsx) — extracted so it stays
 * consistent as more pages adopt it (ADMIN_PANEL_BUILD.md Phase 2). */
export default function PageHeader({ title, subtitle, actions }: PageHeaderProps) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div>
        <h1 className="font-serif text-xl text-ink">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-60">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-3">{actions}</div>}
    </div>
  );
}
