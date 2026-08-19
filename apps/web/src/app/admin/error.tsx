"use client";

import ErrorState from "@/components/ErrorState";

export default function AdminError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-12">
      <ErrorState
        title="Unable to load admin panel"
        message={error.message || "An unexpected error occurred while loading this page."}
        onRetry={() => reset()}
      />
    </main>
  );
}
