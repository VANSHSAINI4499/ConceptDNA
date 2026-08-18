import React from "react";
import { AlertTriangleIcon, CheckIcon, SparklesIcon, XIcon } from "../Icons";

export interface InlineAlertProps {
  type?: "info" | "success" | "warning" | "error";
  title?: string;
  children: React.ReactNode;
  onClose?: () => void;
  className?: string;
}

export const InlineAlert: React.FC<InlineAlertProps> = ({
  type = "info",
  title,
  children,
  onClose,
  className = "",
}) => {
  const typeClasses = {
    info: "bg-blue-500/10 border-blue-500/30 text-blue-700 dark:text-blue-300",
    success: "bg-helix/10 border-helix/30 text-helix",
    warning: "bg-signal/10 border-signal/30 text-signal",
    error: "bg-red-500/10 border-red-500/30 text-red-700 dark:text-red-300",
  };

  return (
    <div className={`p-4 rounded-lg border flex items-start gap-3 text-xs leading-relaxed animate-fade-in ${typeClasses[type]} ${className}`}>
      <div className="shrink-0 mt-0.5">
        {type === "warning" || type === "error" ? <AlertTriangleIcon size={16} /> : <CheckIcon size={16} />}
      </div>
      <div className="flex-1">
        {title && <h4 className="font-semibold text-sm mb-0.5">{title}</h4>}
        <div>{children}</div>
      </div>
      {onClose && (
        <button onClick={onClose} className="shrink-0 opacity-70 hover:opacity-100">
          <XIcon size={14} />
        </button>
      )}
    </div>
  );
};

export interface CalloutProps {
  title: string;
  children: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}

export const Callout: React.FC<CalloutProps> = ({ title, children, icon, className = "" }) => (
  <div className={`p-4 rounded-xl border border-helix/30 bg-helix/5 flex items-start gap-3 text-xs ${className}`}>
    <div className="text-helix shrink-0 mt-0.5">{icon || <SparklesIcon size={18} />}</div>
    <div>
      <h4 className="font-serif font-semibold text-ink text-sm mb-1">{title}</h4>
      <div className="text-ink-60 leading-relaxed">{children}</div>
    </div>
  </div>
);

export interface ToastProps {
  message: string;
  type?: "success" | "error" | "info";
  isOpen: boolean;
  onClose: () => void;
}

export const Toast: React.FC<ToastProps> = ({ message, type = "info", isOpen, onClose }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 animate-slide-up">
      <div className="px-4 py-3 rounded-lg shadow-lg bg-ink text-paper flex items-center gap-3 text-xs border border-ink-60/30">
        <span className={type === "success" ? "text-helix" : type === "error" ? "text-red-400" : "text-signal"}>
          ●
        </span>
        <span>{message}</span>
        <button onClick={onClose} className="ml-2 text-paper/70 hover:text-paper">
          <XIcon size={14} />
        </button>
      </div>
    </div>
  );
};
