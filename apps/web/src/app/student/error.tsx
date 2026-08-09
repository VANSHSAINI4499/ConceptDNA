"use client";

import ErrorState from "@/components/ErrorState";
import PageContainer from "@/components/student/PageContainer";

export default function StudentError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <PageContainer>
      <div className="py-12">
        <ErrorState
          title="Unable to load student workspace"
          message={error.message || "An unexpected error occurred while loading this page."}
          onRetry={() => reset()}
        />
      </div>
    </PageContainer>
  );
}
