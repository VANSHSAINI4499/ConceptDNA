import * as React from "react";

export interface Option {
  value: string;
  label: string;
  disabled?: boolean;
}

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  helperText?: string;
  error?: string;
  options: Option[];
}

export default function Select({
  label,
  helperText,
  error,
  options,
  className = "",
  id,
  ...props
}: SelectProps) {
  const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, "-") : undefined);

  return (
    <div className="w-full">
      {label && (
        <label htmlFor={selectId} className="block text-xs font-medium text-ink-60 mb-1">
          {label}
        </label>
      )}
      <div className="relative">
        <select
          id={selectId}
          className={`w-full rounded border bg-paper px-3 py-2 text-sm text-ink outline-none transition-colors appearance-none pr-8 ${
            error
              ? "border-signal focus:border-signal"
              : "border-ink-60/30 focus:border-helix"
          } ${className}`}
          {...props}
        >
          {options.map((opt) => (
            <option key={opt.value} value={opt.value} disabled={opt.disabled}>
              {opt.label}
            </option>
          ))}
        </select>
        <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2 text-ink-60 text-xs">
          ▼
        </div>
      </div>
      {error ? (
        <p className="mt-1 text-xs text-signal">{error}</p>
      ) : helperText ? (
        <p className="mt-1 text-xs text-ink-60">{helperText}</p>
      ) : null}
    </div>
  );
}
