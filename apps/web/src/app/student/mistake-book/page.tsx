import { requireStudent } from "@/lib/require-student";
import { getMistakeBook } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { XCircleIcon } from "@/components/Icons";
import MistakeBookClient from "./mistake-book-client";

export default async function MistakeBookPage() {
  const { accessToken } = await requireStudent();

  // Aggregated across every submitted attempt the student has ever made
  // (app/tests/service.py's list_student_mistakes) — a read view over the
  // same AttemptAnswer rows the Test Performance Report is built from,
  // never a separate mistake-tracking table and never test-result data
  // passed straight through from the browser.
  let mistakeBook = { items: [], total: 0 } as Awaited<ReturnType<typeof getMistakeBook>>;
  try {
    mistakeBook = await getMistakeBook(accessToken);
  } catch {
    mistakeBook = { items: [], total: 0 };
  }

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader
        title="Mistake Book"
        subtitle="Every question you got wrong, collected in one place for review."
      />

      {mistakeBook.items.length === 0 ? (
        <EmptyState
          icon={<XCircleIcon size={22} />}
          title="No mistakes logged yet"
          description="Complete a test and any incorrect answers will be collected here automatically, grouped by subject."
          actionLabel="Take a Test"
          actionHref="/student/tests"
        />
      ) : (
        <MistakeBookClient items={mistakeBook.items} />
      )}
    </PageContainer>
  );
}
