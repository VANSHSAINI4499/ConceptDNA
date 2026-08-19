import React from "react";
import EmptyState from "@/components/EmptyState";

export interface AdminStubPageProps {
  title: string;
  subtitle: string;
  icon: React.ReactNode;
  description: string;
  actionLabel?: string;
  actionHref?: string;
}

/** Honest "not built yet" page for admin nav items with no real feature behind them —
 * same convention as the student sidebar's stub pages. Not a mock dashboard. */
export default function AdminStubPage({
  title,
  subtitle,
  icon,
  description,
  actionLabel,
  actionHref,
}: AdminStubPageProps) {
  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">{title}</h1>
      <p className="mt-1 text-sm text-ink-60">{subtitle}</p>
      <div className="mt-8">
        <EmptyState
          icon={icon}
          title="Not live yet"
          description={description}
          actionLabel={actionLabel}
          actionHref={actionHref}
        />
      </div>
    </main>
  );
}
