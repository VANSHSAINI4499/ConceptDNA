import React from "react";

export interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  className?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({ className = "", ...props }) => (
  <div
    className={`bg-ink-60/15 animate-pulse rounded ${className}`}
    {...props}
  />
);

export const SkeletonText: React.FC<{ lines?: number; className?: string }> = ({
  lines = 3,
  className = "",
}) => (
  <div className={`space-y-2.5 ${className}`}>
    {Array.from({ length: lines }).map((_, i) => (
      <Skeleton
        key={i}
        className={`h-3.5 ${i === lines - 1 ? "w-3/4" : "w-full"}`}
      />
    ))}
  </div>
);

export const SkeletonCircle: React.FC<{ size?: number; className?: string }> = ({
  size = 40,
  className = "",
}) => (
  <Skeleton
    className={`rounded-full shrink-0 ${className}`}
    style={{ width: `${size}px`, height: `${size}px` }}
  />
);

export const SkeletonRect: React.FC<{ width?: string; height?: string; className?: string }> = ({
  width = "100%",
  height = "120px",
  className = "",
}) => (
  <Skeleton
    className={`rounded-lg ${className}`}
    style={{ width, height }}
  />
);

export const SkeletonCard: React.FC<{ className?: string }> = ({ className = "" }) => (
  <div className={`p-6 rounded-xl border border-ink-60/15 bg-paper-card space-y-4 ${className}`}>
    <div className="flex items-center justify-between">
      <Skeleton className="h-5 w-1/3" />
      <Skeleton className="h-4 w-12 rounded-full" />
    </div>
    <SkeletonText lines={2} />
    <div className="pt-2 flex justify-between items-center">
      <Skeleton className="h-4 w-20" />
      <Skeleton className="h-8 w-24 rounded-md" />
    </div>
  </div>
);

export default Skeleton;
