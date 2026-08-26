import { requireStudent } from "@/lib/require-student";
import { getMilestoneProgress } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TrophyIcon } from "@/components/Icons";
import AchievementsClient from "./achievements-client";
import type { MilestoneProgressResponse } from "@conceptdna/shared-types";

export default async function AchievementsPage() {
  const { accessToken } = await requireStudent();

  // Real, server-computed milestone state (phases_of_question.md Phase 4)
  // — every field here (status, score, completion date) comes straight
  // from GET /milestones, never fabricated or frontend-only.
  let progress: MilestoneProgressResponse = { items: [], current_sequence_order: null };
  try {
    progress = await getMilestoneProgress(accessToken);
  } catch {
    progress = { items: [], current_sequence_order: null };
  }

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader title="Achievements" subtitle="Your milestone journey across NEET preparation." />

      {progress.items.length === 0 ? (
        // Only reachable if the milestone catalog itself is empty (no
        // MilestoneConfig rows) — a real student with configs but zero
        // attempts still gets a full list below (Milestone 1 available,
        // the rest locked), which IS their accurate starting state, not
        // this empty state. Diagnostic is not a prerequisite for
        // Milestone 1 (see app/milestones/service.py), so this doesn't
        // point at one.
        <EmptyState
          icon={<TrophyIcon size={22} />}
          title="Your milestone journey starts here"
          description="Milestones are sequential, full-length checkpoints — clear one to unlock the next. None are configured yet."
        />
      ) : (
        <AchievementsClient accessToken={accessToken} items={progress.items} />
      )}
    </PageContainer>
  );
}
