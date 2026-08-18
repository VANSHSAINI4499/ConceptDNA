import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { XCircleIcon } from "@/components/Icons";

export default function MistakeBookPage() {
  return (
    <PageContainer>
      <StudentHeader title="Mistake Book" subtitle="Every question you got wrong, collected in one place for review." />
      <EmptyState
        icon={<XCircleIcon size={22} />}
        title="No mistakes logged yet"
        description="Complete a test and any incorrect answers will be collected here automatically, grouped by mistake type."
        actionLabel="Take a Test"
        actionHref="/student/tests"
      />
    </PageContainer>
  );
}
