import React from "react";
import { Card, CardHeader, CardTitle } from "./Card";

export interface ChecklistItem {
  task: string;
  done: boolean;
}

export interface ChecklistCardProps {
  title?: string;
  items: ChecklistItem[];
  className?: string;
}

export const ChecklistCard: React.FC<ChecklistCardProps> = ({ title = "Today's Plan", items, className = "" }) => (
  <Card className={className}>
    <CardHeader>
      <CardTitle as="h3" className="text-base">
        {title}
      </CardTitle>
    </CardHeader>
    {items.length === 0 ? (
      <p className="text-xs text-ink-60">Nothing scheduled yet.</p>
    ) : (
      <ul className="space-y-2.5">
        {items.map((item, i) => (
          <li key={i} className="flex items-center gap-3 text-sm">
            <span
              className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${
                item.done ? "bg-helix border-helix" : "border-ink-60/30"
              }`}
            >
              {item.done && (
                <svg width="9" height="9" viewBox="0 0 10 10" fill="none">
                  <path d="M1 5L4 8L9 2" stroke="#0a0e1f" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
            </span>
            <span className={item.done ? "text-ink-60 line-through" : "text-ink"}>{item.task}</span>
          </li>
        ))}
      </ul>
    )}
  </Card>
);

export default ChecklistCard;
