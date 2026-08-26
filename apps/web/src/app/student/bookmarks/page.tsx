import { requireStudent } from "@/lib/require-student";
import { getBookmarks } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { BookmarkIcon } from "@/components/Icons";
import BookmarksClient from "./bookmarks-client";
import type { BookmarkListResponse } from "@conceptdna/shared-types";

export default async function BookmarksPage() {
  const { accessToken } = await requireStudent();

  // Real, server-persisted bookmarks (phases_of_question.md Phase 2) —
  // never frontend-only state. A fetch failure falls back to the empty
  // state rather than a broken page; it does not mean the student has no
  // bookmarks, just that this load couldn't confirm it.
  let bookmarks: BookmarkListResponse = { items: [], total: 0 };
  try {
    bookmarks = await getBookmarks(accessToken);
  } catch {
    bookmarks = { items: [], total: 0 };
  }

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader title="Bookmarks" subtitle="Questions you flagged during a test to revisit later." />

      {bookmarks.items.length === 0 ? (
        <EmptyState
          icon={<BookmarkIcon size={22} />}
          title="No bookmarked questions yet"
          description="Flag a question during any test or solutions review and it'll be saved here for quick revisit."
        />
      ) : (
        <BookmarksClient accessToken={accessToken} initialItems={bookmarks.items} />
      )}
    </PageContainer>
  );
}
