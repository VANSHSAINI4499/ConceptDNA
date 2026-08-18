import React from "react";

export interface PageContainerProps extends React.HTMLAttributes<HTMLDivElement> {
  maxWidth?: "sm" | "md" | "lg" | "xl" | "full";
}

export const PageContainer: React.FC<PageContainerProps> = ({
  children,
  maxWidth = "xl",
  className = "",
  ...props
}) => {
  const maxWidthClasses = {
    sm: "max-w-3xl",
    md: "max-w-5xl",
    lg: "max-w-6xl",
    xl: "max-w-7xl",
    full: "max-w-full",
  };

  return (
    <div
      className={`mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 animate-fade-in ${maxWidthClasses[maxWidth]} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};

export interface SectionProps extends React.HTMLAttributes<HTMLDivElement> {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}

export const Section: React.FC<SectionProps> = ({
  children,
  title,
  subtitle,
  action,
  className = "",
  ...props
}) => (
  <section className={`mb-10 ${className}`} {...props}>
    {(title || subtitle || action) && (
      <div className="flex items-center justify-between mb-4">
        <div>
          {title && <h2 className="font-serif text-lg font-semibold text-ink">{title}</h2>}
          {subtitle && <p className="text-xs text-ink-60 mt-0.5">{subtitle}</p>}
        </div>
        {action && <div>{action}</div>}
      </div>
    )}
    {children}
  </section>
);

export interface GridProps extends React.HTMLAttributes<HTMLDivElement> {
  cols?: 1 | 2 | 3 | 4 | 6 | 12;
  gap?: "sm" | "md" | "lg";
}

export const Grid: React.FC<GridProps> = ({
  children,
  cols = 3,
  gap = "md",
  className = "",
  ...props
}) => {
  const colsClasses = {
    1: "grid-cols-1",
    2: "grid-cols-1 md:grid-cols-2",
    3: "grid-cols-1 md:grid-cols-3",
    4: "grid-cols-1 md:grid-cols-2 lg:grid-cols-4",
    6: "grid-cols-2 md:grid-cols-3 lg:grid-cols-6",
    12: "grid-cols-12",
  };

  const gapClasses = {
    sm: "gap-3",
    md: "gap-5",
    lg: "gap-8",
  };

  return (
    <div className={`grid ${colsClasses[cols]} ${gapClasses[gap]} ${className}`} {...props}>
      {children}
    </div>
  );
};

export interface StackProps extends React.HTMLAttributes<HTMLDivElement> {
  direction?: "row" | "column";
  gap?: "xs" | "sm" | "md" | "lg";
  align?: "start" | "center" | "end" | "stretch";
  justify?: "start" | "center" | "between" | "around" | "end";
}

export const Stack: React.FC<StackProps> = ({
  children,
  direction = "column",
  gap = "md",
  align = "stretch",
  justify = "start",
  className = "",
  ...props
}) => {
  const gapClasses = {
    xs: "gap-1.5",
    sm: "gap-3",
    md: "gap-5",
    lg: "gap-8",
  };

  const alignClasses = {
    start: "items-start",
    center: "items-center",
    end: "items-end",
    stretch: "items-stretch",
  };

  const justifyClasses = {
    start: "justify-start",
    center: "justify-center",
    between: "justify-between",
    around: "justify-around",
    end: "justify-end",
  };

  const dirClass = direction === "row" ? "flex-row flex-wrap" : "flex-col";

  return (
    <div
      className={`flex ${dirClass} ${gapClasses[gap]} ${alignClasses[align]} ${justifyClasses[justify]} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};

export interface SplitLayoutProps extends React.HTMLAttributes<HTMLDivElement> {
  left: React.ReactNode;
  right: React.ReactNode;
  ratio?: "50/50" | "60/40" | "70/30" | "30/70";
}

export const SplitLayout: React.FC<SplitLayoutProps> = ({
  left,
  right,
  ratio = "60/40",
  className = "",
  ...props
}) => {
  const ratioClasses = {
    "50/50": "grid-cols-1 lg:grid-cols-2",
    "60/40": "grid-cols-1 lg:grid-cols-[1.5fr_1fr]",
    "70/30": "grid-cols-1 lg:grid-cols-[2fr_1fr]",
    "30/70": "grid-cols-1 lg:grid-cols-[1fr_2fr]",
  };

  return (
    <div className={`grid gap-6 ${ratioClasses[ratio]} ${className}`} {...props}>
      <div className="w-full">{left}</div>
      <div className="w-full">{right}</div>
    </div>
  );
};

export const CenterLayout: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  children,
  className = "",
  ...props
}) => (
  <div className={`min-h-[70vh] flex flex-col items-center justify-center p-6 text-center ${className}`} {...props}>
    {children}
  </div>
);

export const ScrollableContainer: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  children,
  className = "",
  ...props
}) => (
  <div className={`overflow-y-auto max-h-full pr-1 ${className}`} {...props}>
    {children}
  </div>
);

export const StickyHeader: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  children,
  className = "",
  ...props
}) => (
  <header className={`sticky top-0 z-30 bg-paper/90 backdrop-blur-md border-b border-ink-60/15 ${className}`} {...props}>
    {children}
  </header>
);

export const StickyFooter: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  children,
  className = "",
  ...props
}) => (
  <footer className={`sticky bottom-0 z-30 bg-paper/90 backdrop-blur-md border-t border-ink-60/15 ${className}`} {...props}>
    {children}
  </footer>
);

export const DashboardLayout: React.FC<{ sidebar: React.ReactNode; children: React.ReactNode }> = ({
  sidebar,
  children,
}) => (
  <div className="min-h-screen flex bg-paper text-ink">
    <aside className="w-64 shrink-0 border-r border-ink-60/15 bg-ink text-paper hidden md:block">
      {sidebar}
    </aside>
    <main className="flex-1 flex flex-col min-w-0 overflow-y-auto">{children}</main>
  </div>
);

export const ExamLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="min-h-screen bg-paper text-ink flex flex-col">{children}</div>
);

export const AdminLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="min-h-screen bg-paper-muted text-ink flex flex-col">{children}</div>
);
