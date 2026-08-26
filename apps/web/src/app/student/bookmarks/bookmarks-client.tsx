"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { BookmarkItem } from "@conceptdna/shared-types";
import { ApiError, createTest, toggleBookmark } from "@/lib/api";
import { Card } from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import EmptyState from "@/components/EmptyState";
import QuestionContent from "@/components/content/QuestionContent";
import { BookmarkIcon } from "@/components/Icons";
import { formatTestDateTime } from "@/lib/formatDateTime";

const PRACTICE_SIMILAR_COUNT = 5;

interface BookmarksClientProps {
  accessToken: string;
  initialItems: BookmarkItem[];
}

export default function BookmarksClient({ accessToken, initialItems }: BookmarksClientProps) {
  const [items, setItems] = useState(initialItems);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [startingId, setStartingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleRemove(item: BookmarkItem) {
    setError(null);
    setRemovingId(item.id);
    // Optimistic: drop it from the list immediately, restore it if the
    // server call fails — the backend's response is what actually decides
    // whether it's removed, this is just what the UI shows in the meantime.
    const previousItems = items;
    setItems((prev) => prev.filter((i) => i.id !== item.id));
    try {
      const result = await toggleBookmark(accessToken, { question_id: item.question_id });
      if (result.bookmarked) {
        // Toggling should only ever remove here (this list only shows
        // existing bookmarks) — if the server disagreed, put it back.
        setItems(previousItems);
      }
    } catch (err) {
      setItems(previousItems);
      setError(err instanceof ApiError ? err.message : "Could not remove this bookmark. Please try again.");
    } finally {
      setRemovingId(null);
    }
  }

  const router = useRouter();

  async function handlePracticeSimilar(item: BookmarkItem) {
    if (!item.subject) return;
    setError(null);
    setStartingId(item.id);
    try {
      const test = await createTest(accessToken, {
        test_type: "practice",
        config: {
          subject: item.subject,
          topic: item.topic ?? undefined,
          count: PRACTICE_SIMILAR_COUNT,
          difficulty_mix: item.difficulty ? { [item.difficulty]: 1 } : { easy: 0.3, medium: 0.5, hard: 0.2 },
          // The whole point of "Practice Similar" — a related but unseen
          // question, not the same bookmarked one served back.
          exclude_question_ids: [item.question_id],
        },
      });
      router.push(`/student/tests/${test.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not start a similar practice set. There may not be enough approved questions on this topic yet.",
      );
      setStartingId(null);
    }
  }

  if (items.length === 0) {
    return (
      <EmptyState
        icon={<BookmarkIcon size={22} />}
        title="No bookmarked questions yet"
        description="Flag a question during any test or solutions review and it'll be saved here for quick revisit."
      />
    );
  }

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-signal">{error}</p>}
      {items.map((item) => (
        <Card key={item.id} className="p-6">
          <div className="flex items-start justify-between gap-4 flex-wrap mb-3">
            <div className="flex items-center gap-2 flex-wrap">
              {item.subject && <Badge tone="helix">{item.subject}</Badge>}
              {item.chapter && <Badge tone="neutral">{item.chapter}</Badge>}
              {item.topic && <Badge tone="neutral">{item.topic}</Badge>}
              {item.difficulty && <Badge tone="rank" className="capitalize">{item.difficulty}</Badge>}
            </div>
            <span className="text-xs font-mono text-ink-60">
              Bookmarked {formatTestDateTime(item.created_at)}
            </span>
          </div>

          {item.stem_text && (
            <QuestionContent
              text={item.stem_text}
              className="block text-sm text-ink leading-relaxed whitespace-pre-line break-words mb-4"
            />
          )}

          <div className="flex items-center gap-2 flex-wrap pt-3 border-t border-ink-60/10">
            {item.source_test_id && (
              <Link href={`/student/tests/${item.source_test_id}/solutions`}>
                <Button variant="secondary" size="sm">View Question</Button>
              </Link>
            )}
            <Button
              size="sm"
              onClick={() => handlePracticeSimilar(item)}
              loading={startingId === item.id}
              disabled={startingId !== null || !item.subject}
            >
              Practice Similar →
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => handleRemove(item)}
              loading={removingId === item.id}
              disabled={removingId !== null}
              className="ml-auto"
            >
              Remove Bookmark
            </Button>
          </div>
        </Card>
      ))}
    </div>
  );
}
