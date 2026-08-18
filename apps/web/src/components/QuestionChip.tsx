import React from "react";

export type QuestionChipStatus = "answered" | "unanswered" | "marked" | "correct" | "incorrect";

export interface QuestionChipProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  index: number;
  status?: QuestionChipStatus;
  isCurrent?: boolean;
  size?: "sm" | "md" | "lg";
}

export const QuestionChip: React.FC<QuestionChipProps> = ({
  index,
  status = "unanswered",
  isCurrent = false,
  size = "md",
  className = "",
  onClick,
  ...props
}) => {
  const baseClasses =
    "inline-flex items-center justify-center font-mono font-medium rounded transition-all duration-150 active:scale-95 cursor-pointer select-none border";

  const statusClasses: Record<QuestionChipStatus, string> = {
    answered: "bg-helix text-paper border-helix shadow-xs",
    unanswered: "bg-paper text-ink-60 border-ink-60/30 hover:border-ink-60/60 hover:text-ink",
    marked: "bg-signal text-paper border-signal shadow-xs",
    correct: "bg-helix/20 text-helix border-helix font-bold",
    incorrect: "bg-red-500/20 text-red-600 dark:text-red-400 border-red-500/40 font-bold",
  };

  const currentClass = isCurrent ? "ring-2 ring-helix ring-offset-2 scale-105 z-10 font-bold" : "";

  const sizeClasses = {
    sm: "w-7 h-7 text-xs",
    md: "w-9 h-9 text-sm",
    lg: "w-11 h-11 text-base",
  };

  return (
    <button
      type="button"
      onClick={onClick}
      className={`${baseClasses} ${statusClasses[status]} ${sizeClasses[size]} ${currentClass} ${className}`}
      title={`Question ${index + 1} (${status}${isCurrent ? ", Current" : ""})`}
      {...props}
    >
      {index + 1}
    </button>
  );
};

export default QuestionChip;
