import Link from "next/link";
import { requireStudent } from "@/lib/require-student";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import Button from "@/components/Button";
import PracticeConfigForm from "./practice-config-form";

export default async function PracticePage() {
  const { accessToken } = await requireStudent();

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader
        title="Practice Mode"
        subtitle="Configure targeted question sets with instant answer evaluation and solutions."
        actions={
          <Link href="/student/tests/new">
            <Button variant="secondary">Full Test Setup →</Button>
          </Link>
        }
      />

      <PracticeConfigForm accessToken={accessToken} />
    </PageContainer>
  );
}
