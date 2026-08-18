import React from "react";
import Badge from "../Badge";

export interface PipelineStatusBadgeProps {
  status: "queued" | "running" | "extracted" | "classified" | "answer_key" | "validated" | "succeeded" | "failed";
}

export const PipelineStatusBadge: React.FC<PipelineStatusBadgeProps> = ({ status }) => {
  const toneMap: Record<string, "helix" | "signal" | "neutral" | "error" | "success"> = {
    queued: "neutral",
    running: "signal",
    extracted: "helix",
    classified: "helix",
    answer_key: "helix",
    validated: "success",
    succeeded: "success",
    failed: "error",
  };

  return (
    <Badge tone={toneMap[status] || "neutral"} dot size="xs" mono>
      {status.toUpperCase().replace("_", " ")}
    </Badge>
  );
};

export interface QuestionStatusBadgeProps {
  status: "pending_review" | "approved" | "rejected";
}

export const QuestionStatusBadge: React.FC<QuestionStatusBadgeProps> = ({ status }) => {
  const toneMap = {
    pending_review: "signal",
    approved: "success",
    rejected: "error",
  } as const;

  const labelMap = {
    pending_review: "Pending Review",
    approved: "Approved",
    rejected: "Rejected",
  };

  return (
    <Badge tone={toneMap[status]} dot size="xs">
      {labelMap[status]}
    </Badge>
  );
};

export interface AttemptStatusBadgeProps {
  status: "in_progress" | "submitted" | "abandoned";
}

export const AttemptStatusBadge: React.FC<AttemptStatusBadgeProps> = ({ status }) => {
  const toneMap = {
    in_progress: "signal",
    submitted: "helix",
    abandoned: "error",
  } as const;

  return (
    <Badge tone={toneMap[status]} dot size="xs">
      {status === "in_progress" ? "In Progress" : status === "submitted" ? "Submitted" : "Abandoned"}
    </Badge>
  );
};

export interface ConfidenceBadgeProps {
  score: number | null;
}

export const ConfidenceBadge: React.FC<ConfidenceBadgeProps> = ({ score }) => {
  if (score === null || score === undefined) {
    return <Badge tone="neutral" size="xs">Unrated</Badge>;
  }

  const tone = score >= 0.85 ? "helix" : score >= 0.6 ? "signal" : "error";
  const label = score >= 0.85 ? "High Conf" : score >= 0.6 ? "Med Conf" : "Low Conf";

  return (
    <Badge tone={tone} size="xs" mono>
      {label} ({(score * 100).toFixed(0)}%)
    </Badge>
  );
};

export interface DifficultyBadgeProps {
  difficulty: "easy" | "medium" | "hard" | string;
}

export const DifficultyBadge: React.FC<DifficultyBadgeProps> = ({ difficulty }) => {
  const diff = difficulty.toLowerCase();
  const tone = diff === "easy" ? "helix" : diff === "medium" ? "neutral" : "signal";

  return (
    <Badge tone={tone} size="xs">
      {diff.toUpperCase()}
    </Badge>
  );
};

export interface SubjectBadgeProps {
  subject: string;
}

export const SubjectBadge: React.FC<SubjectBadgeProps> = ({ subject }) => {
  return (
    <Badge tone="ink" size="xs">
      {subject}
    </Badge>
  );
};

export interface ChapterBadgeProps {
  chapter: string | null;
}

export const ChapterBadge: React.FC<ChapterBadgeProps> = ({ chapter }) => {
  return (
    <Badge tone="neutral" size="xs">
      {chapter || "General"}
    </Badge>
  );
};

export interface TopicBadgeProps {
  topic: string | null;
}

export const TopicBadge: React.FC<TopicBadgeProps> = ({ topic }) => {
  return (
    <Badge tone="helix" size="xs">
      {topic || "All Concepts"}
    </Badge>
  );
};
