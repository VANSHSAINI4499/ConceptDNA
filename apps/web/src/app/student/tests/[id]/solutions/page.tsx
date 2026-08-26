import Link from "next/link";
import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getAttempt, getBookmarks, getTest } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import Button from "@/components/Button";
import SolutionsViewer from "./solutions-viewer";

export default async function StudentTestSolutionsPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const { accessToken } = await requireStudent();

  const test = await getTest(accessToken, id);

  if (test.status !== "submitted" || !test.latest_attempt_id) {
    redirect(`/student/tests/${id}`);
  }

  const attempt = await getAttempt(accessToken, test.latest_attempt_id);

  let bookmarkedQuestionIds: string[] = [];
  try {
    const bookmarks = await getBookmarks(accessToken);
    bookmarkedQuestionIds = bookmarks.items.map((b) => b.question_id);
  } catch {
    bookmarkedQuestionIds = [];
  }

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader
        title="Solutions & Review"
        subtitle={`Reviewing answers for ${test.test_type} test (ID: ${id})`}
        actions={
          <div className="flex gap-2">
            <Link href={`/student/tests/${id}/result`}>
              <Button variant="secondary" size="sm">← Back to Score</Button>
            </Link>
            <Link href="/student/practice">
              <Button size="sm">Practice Again</Button>
            </Link>
          </div>
        }
      />

      <SolutionsViewer
        accessToken={accessToken}
        test={test}
        attempt={attempt}
        bookmarkedQuestionIds={bookmarkedQuestionIds}
      />
    </PageContainer>
  );
}
