import Image from "next/image";
import MathText from "@/components/MathText";

interface OptionContentProps {
  text: string | null | undefined;
  // A real, admin-cropped asset (see admin/router.py's crop-image
  // endpoint). When set, this renders instead of `text` — `text` for an
  // image-type option is only ever an AI-written description (see
  // app/ai_pipeline/prompts.py), a fallback for the window before an
  // admin has cropped the real graphic, not the option's actual content.
  imageUrl?: string | null;
  className?: string;
}

// Renders option content (option_type "text" | "latex" | "image") through
// the same canonical pipeline as question stems and solutions. This is the
// fix for the reported "-COOH\ -OH\ -CHO" artifact — a bare backslash-space
// separator normalized once in lib/content/normalize.ts, not patched here
// or on any other single surface.
export default function OptionContent({ text, imageUrl, className }: OptionContentProps) {
  if (imageUrl) {
    return (
      <div className={className}>
        <div className="relative aspect-[4/3] max-h-[220px] w-full max-w-sm overflow-hidden rounded border border-ink-60/20 bg-paper/60">
          <Image src={imageUrl} alt="Answer option diagram" fill className="object-contain" unoptimized />
        </div>
      </div>
    );
  }
  return <MathText text={text} className={className} />;
}
