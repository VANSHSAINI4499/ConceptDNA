import Link from "next/link";
import { requireStudent } from "@/lib/require-student";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import Button from "@/components/Button";
import NewTestForm from "./new-test-form";

export default async function NewTestSetupPage() {
  const { accessToken } = await requireStudent();

  return (
    <PageContainer maxWidth="md">
      <StudentHeader
        title="Start a Test"
        subtitle="Generate a new assessment or practice session from the approved question bank."
        actions={
          <Link href="/student/tests">
            <Button variant="ghost" size="sm">← Back to Tests</Button>
          </Link>
        }
      />

      <NewTestForm accessToken={accessToken} />
    </PageContainer>
  );
}
