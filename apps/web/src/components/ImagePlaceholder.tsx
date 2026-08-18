import React from "react";

export interface ImagePlaceholderProps {
  label: string;
  aspect?: "square" | "video" | "wide" | "portrait";
  rounded?: "md" | "lg" | "xl" | "full";
  className?: string;
}

const ASPECT: Record<NonNullable<ImagePlaceholderProps["aspect"]>, string> = {
  square: "aspect-square",
  video: "aspect-video",
  wide: "aspect-[21/9]",
  portrait: "aspect-[3/4]",
};

const ROUNDED: Record<NonNullable<ImagePlaceholderProps["rounded"]>, string> = {
  md: "rounded-md",
  lg: "rounded-lg",
  xl: "rounded-xl",
  full: "rounded-full",
};

/** Visual stand-in for a real photo/illustration asset — flags exactly what needs to be supplied. */
export const ImagePlaceholder: React.FC<ImagePlaceholderProps> = ({
  label,
  aspect = "video",
  rounded = "lg",
  className = "",
}) => (
  <div
    className={`flex flex-col items-center justify-center gap-2 border-2 border-dashed border-ink-60/25 bg-ink-60/5 text-center p-4 ${ASPECT[aspect]} ${ROUNDED[rounded]} ${className}`}
  >
    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="text-ink-60/50">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <circle cx="9" cy="9" r="2" />
      <path d="m21 15-5-5L5 21" />
    </svg>
    <span className="text-[11px] font-medium text-ink-60/70 leading-snug">{label}</span>
  </div>
);

export default ImagePlaceholder;
