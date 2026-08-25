import Link from "next/link";
import type { TestResponse } from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import Button from "@/components/Button";
import HistoryClient from "../history/history-client";

export default async function TestsOverviewPage() {
  const { accessToken } = await requireStudent();

  let tests: TestResponse[] = [];
  try {
    tests = await listTests(accessToken);
  } catch {
    tests = [];
  }

  return (
    <PageContainer>
      <StudentHeader
        title="Tests & Examinations"
        subtitle="Manage and review diagnostic, practice, and full-length NEET mock tests."
        actions={
          <Link href="/student/tests/new">
            <Button size="sm">Start New Test →</Button>
          </Link>
        }
      />

      <HistoryClient initialTests={tests} accessToken={accessToken} />
    </PageContainer>
  );
}
