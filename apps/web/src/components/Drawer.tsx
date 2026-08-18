import React, { useEffect } from "react";
import { XIcon } from "./Icons";

export interface DrawerProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  description?: string;
  position?: "right" | "left" | "bottom";
  children: React.ReactNode;
  footer?: React.ReactNode;
  className?: string;
}

export const Drawer: React.FC<DrawerProps> = ({
  isOpen,
  onClose,
  title,
  description,
  position = "right",
  children,
  footer,
  className = "",
}) => {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    if (isOpen) {
      document.body.style.overflow = "hidden";
      window.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const positionClasses = {
    right: "right-0 top-0 bottom-0 w-full max-w-md animate-slide-right",
    left: "left-0 top-0 bottom-0 w-full max-w-md animate-slide-right",
    bottom: "bottom-0 left-0 right-0 max-h-[85vh] animate-slide-up rounded-t-2xl",
  };

  return (
    <div className="fixed inset-0 z-50 overflow-hidden">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-ink/60 backdrop-blur-xs animate-fade-in transition-opacity"
        onClick={onClose}
      />

      {/* Drawer Container */}
      <div
        className={`fixed bg-paper-card border-ink-60/15 shadow-xl flex flex-col z-50 ${
          position === "right" ? "border-l" : position === "left" ? "border-r" : "border-t"
        } ${positionClasses[position]} ${className}`}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-ink-60/10">
          <div>
            {title && <h3 className="font-serif text-base font-semibold text-ink">{title}</h3>}
            {description && <p className="text-xs text-ink-60 mt-0.5">{description}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full text-ink-60 hover:text-ink hover:bg-ink-60/10 transition-colors"
          >
            <XIcon size={18} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5">{children}</div>

        {/* Footer */}
        {footer && <div className="p-5 border-t border-ink-60/10 bg-paper-muted">{footer}</div>}
      </div>
    </div>
  );
};

export default Drawer;
