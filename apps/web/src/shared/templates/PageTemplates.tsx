import React from "react";

export interface TemplateProps {
  header?: React.ReactNode;
  children: React.ReactNode;
  sidebar?: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
}

export const DashboardTemplate: React.FC<TemplateProps> = ({ header, children, sidebar, className = "" }) => (
  <div className={`min-h-screen bg-paper text-ink flex flex-col md:flex-row ${className}`}>
    {sidebar && <aside className="w-64 shrink-0 border-r border-ink-60/15 bg-ink text-paper hidden md:block">{sidebar}</aside>}
    <div className="flex-1 flex flex-col min-w-0">
      {header}
      <main className="flex-1 overflow-y-auto">{children}</main>
    </div>
  </div>
);

export const AdminTemplate: React.FC<TemplateProps> = ({ header, children, className = "" }) => (
  <div className={`min-h-screen bg-paper-muted text-ink flex flex-col ${className}`}>
    {header}
    <main className="flex-1 overflow-y-auto">{children}</main>
  </div>
);

export const ExamTemplate: React.FC<TemplateProps> = ({ children, className = "" }) => (
  <div className={`min-h-screen bg-paper text-ink flex flex-col select-none ${className}`}>
    <main className="flex-1 overflow-y-auto">{children}</main>
  </div>
);

export const PracticeTemplate: React.FC<TemplateProps> = ({ header, children, className = "" }) => (
  <div className={`min-h-screen bg-paper text-ink flex flex-col ${className}`}>
    {header}
    <main className="flex-1 overflow-y-auto">{children}</main>
  </div>
);

export const AnalyticsTemplate: React.FC<TemplateProps> = ({ header, children, className = "" }) => (
  <div className={`min-h-screen bg-paper text-ink flex flex-col ${className}`}>
    {header}
    <main className="flex-1 overflow-y-auto">{children}</main>
  </div>
);

export const ProfileTemplate: React.FC<TemplateProps> = ({ header, children, className = "" }) => (
  <div className={`min-h-screen bg-paper text-ink flex flex-col ${className}`}>
    {header}
    <main className="flex-1 overflow-y-auto">{children}</main>
  </div>
);
