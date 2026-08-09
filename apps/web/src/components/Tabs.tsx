"use client";

import * as React from "react";

export interface TabItem {
  id: string;
  label: string;
  count?: number;
}

interface TabsProps {
  tabs: TabItem[];
  activeTab: string;
  onChange: (tabId: string) => void;
  className?: string;
}

export default function Tabs({ tabs, activeTab, onChange, className = "" }: TabsProps) {
  return (
    <div className={`flex border-b border-ink-60/20 ${className}`}>
      {tabs.map((tab) => {
        const isActive = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            className={`group relative flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-colors ${
              isActive
                ? "text-helix border-b-2 border-helix -mb-px"
                : "text-ink-60 hover:text-ink"
            }`}
          >
            <span>{tab.label}</span>
            {tab.count !== undefined && (
              <span
                className={`rounded-full px-2 py-0.2 text-xs font-mono tabular-nums ${
                  isActive
                    ? "bg-helix/10 text-helix"
                    : "bg-ink-60/10 text-ink-60 group-hover:bg-ink-60/20"
                }`}
              >
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
