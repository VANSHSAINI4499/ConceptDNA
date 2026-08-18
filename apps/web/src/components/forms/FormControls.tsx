import React from "react";
import { CheckIcon } from "../Icons";

export interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: string;
  description?: string;
}

export const Checkbox: React.FC<CheckboxProps> = ({
  label,
  description,
  checked,
  onChange,
  disabled,
  className = "",
  ...props
}) => (
  <label className={`flex items-start gap-3 cursor-pointer select-none ${disabled ? "opacity-50 cursor-not-allowed" : ""} ${className}`}>
    <div className="relative flex items-center mt-0.5">
      <input
        type="checkbox"
        checked={checked}
        onChange={onChange}
        disabled={disabled}
        className="sr-only"
        {...props}
      />
      <div
        className={`h-4 w-4 rounded border transition-colors flex items-center justify-center ${
          checked ? "bg-helix border-helix text-paper" : "bg-paper-card border-ink-60/30 hover:border-ink-60/60"
        }`}
      >
        {checked && <CheckIcon size={12} />}
      </div>
    </div>
    {(label || description) && (
      <div className="text-xs">
        {label && <span className="font-medium text-ink block">{label}</span>}
        {description && <span className="text-ink-60 block mt-0.5">{description}</span>}
      </div>
    )}
  </label>
);

export interface RadioProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: string;
  description?: string;
}

export const Radio: React.FC<RadioProps> = ({
  label,
  description,
  checked,
  onChange,
  disabled,
  className = "",
  ...props
}) => (
  <label className={`flex items-start gap-3 cursor-pointer select-none ${disabled ? "opacity-50 cursor-not-allowed" : ""} ${className}`}>
    <div className="relative flex items-center mt-0.5">
      <input
        type="radio"
        checked={checked}
        onChange={onChange}
        disabled={disabled}
        className="sr-only"
        {...props}
      />
      <div
        className={`h-4 w-4 rounded-full border transition-colors flex items-center justify-center ${
          checked ? "border-helix bg-paper-card" : "bg-paper-card border-ink-60/30 hover:border-ink-60/60"
        }`}
      >
        {checked && <div className="h-2 w-2 rounded-full bg-helix" />}
      </div>
    </div>
    {(label || description) && (
      <div className="text-xs">
        {label && <span className="font-medium text-ink block">{label}</span>}
        {description && <span className="text-ink-60 block mt-0.5">{description}</span>}
      </div>
    )}
  </label>
);

export interface SwitchProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  disabled?: boolean;
}

export const Switch: React.FC<SwitchProps> = ({ checked, onChange, label, disabled = false }) => (
  <label className={`inline-flex items-center gap-3 cursor-pointer select-none ${disabled ? "opacity-50 cursor-not-allowed" : ""}`}>
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => !disabled && onChange(!checked)}
      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-helix/30 ${
        checked ? "bg-helix" : "bg-ink-60/30"
      }`}
    >
      <span
        className={`pointer-events-none inline-block h-4 w-4 transform rounded-full bg-paper shadow-xs transition duration-200 ease-in-out ${
          checked ? "translate-x-4" : "translate-x-0"
        }`}
      />
    </button>
    {label && <span className="text-xs font-medium text-ink">{label}</span>}
  </label>
);

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  helperText?: string;
  error?: string;
}

export const Textarea: React.FC<TextareaProps> = ({
  label,
  helperText,
  error,
  className = "",
  rows = 3,
  ...props
}) => (
  <div className="space-y-1.5 w-full">
    {label && <label className="block text-xs font-medium text-ink">{label}</label>}
    <textarea
      rows={rows}
      className={`w-full rounded-md border text-sm text-ink bg-paper-card p-3 transition-all focus:outline-none focus:ring-2 focus:ring-offset-1 ${
        error
          ? "border-red-500 focus:ring-red-500/30"
          : "border-ink-60/20 focus:border-helix focus:ring-helix/30 hover:border-ink-60/40"
      } ${className}`}
      {...props}
    />
    {error ? (
      <p className="text-xs text-red-600">{error}</p>
    ) : helperText ? (
      <p className="text-xs text-ink-60">{helperText}</p>
    ) : null}
  </div>
);

export interface FilterChipsProps {
  options: { label: string; value: string }[];
  selected: string;
  onChange: (value: string) => void;
  className?: string;
}

export const FilterChips: React.FC<FilterChipsProps> = ({
  options,
  selected,
  onChange,
  className = "",
}) => (
  <div className={`flex items-center gap-2 flex-wrap ${className}`}>
    {options.map((opt) => {
      const isSelected = selected === opt.value;
      return (
        <button
          key={opt.value}
          type="button"
          onClick={() => onChange(opt.value)}
          className={`px-3 py-1 text-xs font-medium rounded-full transition-all duration-150 border ${
            isSelected
              ? "bg-helix text-paper border-helix shadow-xs"
              : "bg-paper-card text-ink-60 border-ink-60/20 hover:border-ink-60/40 hover:text-ink"
          }`}
        >
          {opt.label}
        </button>
      );
    })}
  </div>
);
