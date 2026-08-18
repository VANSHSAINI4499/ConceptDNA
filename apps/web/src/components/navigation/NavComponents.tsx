import React from "react";
import Link from "next/link";
import { ChevronRightIcon } from "../Icons";

export interface BreadcrumbItem {
  label: string;
  href?: string;
}

export interface BreadcrumbProps {
  items: BreadcrumbItem[];
  className?: string;
}

export const Breadcrumb: React.FC<BreadcrumbProps> = ({ items, className = "" }) => (
  <nav aria-label="Breadcrumb" className={`flex items-center gap-1.5 text-xs text-ink-60 ${className}`}>
    {items.map((item, idx) => {
      const isLast = idx === items.length - 1;

      return (
        <React.Fragment key={idx}>
          {idx > 0 && <ChevronRightIcon size={12} className="text-ink-60/50" />}
          {isLast || !item.href ? (
            <span className="font-medium text-ink truncate max-w-[200px]">{item.label}</span>
          ) : (
            <Link href={item.href} className="hover:text-ink transition-colors truncate max-w-[150px]">
              {item.label}
            </Link>
          )}
        </React.Fragment>
      );
    })}
  </nav>
);

export interface SegmentedControlProps {
  options: { label: string; value: string }[];
  value: string;
  onChange: (value: string) => void;
  size?: "sm" | "md";
  className?: string;
}

export const SegmentedControl: React.FC<SegmentedControlProps> = ({
  options,
  value,
  onChange,
  size = "md",
  className = "",
}) => {
  const sizeClasses = {
    sm: "p-0.5 text-xs",
    md: "p-1 text-xs",
  };

  return (
    <div className={`inline-flex items-center rounded-lg bg-paper-muted border border-ink-60/15 ${sizeClasses[size]} ${className}`}>
      {options.map((opt) => {
        const isSelected = value === opt.value;
        return (
          <button
            key={opt.value}
            type="button"
            onClick={() => onChange(opt.value)}
            className={`px-3 py-1.5 font-medium rounded-md transition-all duration-150 select-none ${
              isSelected
                ? "bg-paper-card text-ink shadow-xs border border-ink-60/10 font-semibold"
                : "text-ink-60 hover:text-ink"
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
};
