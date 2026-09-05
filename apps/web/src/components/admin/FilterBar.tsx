import React from "react";

/** Generic layout wrapper for a row of filter controls (selects, search
 * inputs, sort toggles) — same "flex flex-wrap gap-3" convention every
 * domain-specific filter bar already hand-rolls (see e.g.
 * apps/web/src/app/admin/questions/filter-bar.tsx). Domain-specific filter
 * fields are passed as children; this owns only the layout. */
export default function FilterBar({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`flex flex-wrap items-center gap-3 ${className}`}>{children}</div>;
}

export const filterFieldClass =
  "rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix";
