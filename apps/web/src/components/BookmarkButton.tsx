"use client";

import { useState } from "react";
import { toggleBookmark } from "@/lib/api";
import { BookmarkIcon } from "@/components/Icons";

interface BookmarkButtonProps {
  accessToken: string;
  questionId: string;
  sourceTestId?: string | null;
  initialBookmarked: boolean;
  size?: "sm" | "md";
}

// Click -> optimistic flip -> API call -> confirmed by the server's own
// response -> rollback on failure. State always starts from whatever the
// backend said on page load (initialBookmarked, passed down from a real
// GET /bookmarks fetch) — never assumed, and it survives refresh/logout
// because it's read from the database, not local/session storage.
export default function BookmarkButton({
  accessToken,
  questionId,
  sourceTestId,
  initialBookmarked,
  size = "md",
}: BookmarkButtonProps) {
  const [isBookmarked, setIsBookmarked] = useState(initialBookmarked);
  const [isSyncing, setIsSyncing] = useState(false);
  const [failed, setFailed] = useState(false);

  async function handleClick() {
    if (isSyncing) return;
    const optimistic = !isBookmarked;
    setIsBookmarked(optimistic);
    setFailed(false);
    setIsSyncing(true);
    try {
      const result = await toggleBookmark(accessToken, {
        question_id: questionId,
        source_test_id: sourceTestId ?? null,
      });
      setIsBookmarked(result.bookmarked);
    } catch {
      setIsBookmarked(!optimistic); // rollback — the optimistic update never happened as far as the backend is concerned
      setFailed(true);
    } finally {
      setIsSyncing(false);
    }
  }

  const dimension = size === "sm" ? "h-7 w-7" : "h-8 w-8";
  const iconSize = size === "sm" ? 14 : 16;

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={isSyncing}
      aria-pressed={isBookmarked}
      aria-label={isBookmarked ? "Remove bookmark" : "Bookmark this question"}
      title={
        failed
          ? "Could not update bookmark — try again"
          : isBookmarked
            ? "Remove bookmark"
            : "Bookmark this question"
      }
      className={`inline-flex shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-50 ${dimension} ${
        isBookmarked
          ? "text-signal bg-signal/10 hover:bg-signal/20"
          : "text-ink-60 hover:text-ink hover:bg-ink-60/10"
      }`}
    >
      <BookmarkIcon size={iconSize} fill={isBookmarked ? "currentColor" : "none"} />
    </button>
  );
}
