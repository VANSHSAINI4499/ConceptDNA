import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { BookmarkIcon } from "@/components/Icons";

export default function BookmarksPage() {
  return (
    <PageContainer>
      <StudentHeader title="Bookmarks" subtitle="Questions you flagged during a test to revisit later." />
      <EmptyState
        icon={<BookmarkIcon size={22} />}
        title="No bookmarked questions yet"
        description="Flag a question during any test or solutions review and it'll be saved here for quick revisit."
      />
    </PageContainer>
  );
}
