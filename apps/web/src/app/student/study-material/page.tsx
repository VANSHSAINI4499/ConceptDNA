import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { BookOpenIcon } from "@/components/Icons";

export default function StudyMaterialPage() {
  return (
    <PageContainer>
      <StudentHeader title="Study Material" subtitle="Notes, formula sheets, and reference material by chapter." />
      <EmptyState
        icon={<BookOpenIcon size={24} />}
        title="Study material library not live yet"
        description="This ships alongside the Recovery Engine — topic-linked notes and formula sheets pulled straight from your weak-topic list, not a generic library."
      />
    </PageContainer>
  );
}
