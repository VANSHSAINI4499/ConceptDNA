import * as React from "react";

interface PageContainerProps {
  children: React.ReactNode;
  className?: string;
  maxWidth?: "sm" | "md" | "lg" | "xl" | "full";
}

const MAX_WIDTHS = {
  sm: "max-w-2xl",
  md: "max-w-4xl",
  lg: "max-w-6xl",
  xl: "max-w-7xl",
  full: "max-w-full",
};

export default function PageContainer({
  children,
  className = "",
  maxWidth = "xl",
}: PageContainerProps) {
  return (
    <main className={`w-full mx-auto px-8 py-8 ${MAX_WIDTHS[maxWidth]} ${className}`}>
      {children}
    </main>
  );
}
