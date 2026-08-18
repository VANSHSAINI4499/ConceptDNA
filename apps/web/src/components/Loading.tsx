import React from "react";

export interface LoadingProps {
  message?: string;
  size?: "sm" | "md" | "lg";
  fullScreen?: boolean;
  className?: string;
}

export const Loading: React.FC<LoadingProps> = ({
  message = "Loading...",
  size = "md",
  fullScreen = false,
  className = "",
}) => {
  const sizeClasses = {
    sm: "h-4 w-4 border-2",
    md: "h-8 w-8 border-3",
    lg: "h-12 w-12 border-4",
  };

  const spinner = (
    <div className={`flex flex-col items-center justify-center gap-3 ${className}`}>
      <div
        className={`animate-spin rounded-full border-helix/30 border-t-helix ${sizeClasses[size]}`}
      />
      {message && <p className="text-xs text-ink-60 font-medium font-mono">{message}</p>}
    </div>
  );

  if (fullScreen) {
    return (
      <div className="fixed inset-0 z-50 bg-paper/80 backdrop-blur-xs flex items-center justify-center">
        {spinner}
      </div>
    );
  }

  return <div className="py-12 flex items-center justify-center">{spinner}</div>;
};

export const LoadingPage: React.FC<{ message?: string }> = ({ message }) => (
  <Loading fullScreen message={message} />
);

export default Loading;
