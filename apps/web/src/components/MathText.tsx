import { Fragment, useMemo } from "react";
import katex from "katex";

interface MathTextProps {
  text: string | null | undefined;
  className?: string;
}

interface Segment {
  type: "text" | "math";
  content: string;
  display: boolean;
}

// Splits on $$...$$ (display math) and $...$ (inline math), leaving
// everything else as plain text. Question/option/explanation content from
// the AI extraction pipeline uses exactly this convention (see
// Architecture.md's option.type: "latex").
const MATH_PATTERN = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g;

function splitSegments(text: string): Segment[] {
  const segments: Segment[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  MATH_PATTERN.lastIndex = 0;
  while ((match = MATH_PATTERN.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: "text", content: text.slice(lastIndex, match.index), display: false });
    }
    const isDisplay = match[1] !== undefined;
    segments.push({ type: "math", content: (isDisplay ? match[1] : match[2]) ?? "", display: isDisplay });
    lastIndex = MATH_PATTERN.lastIndex;
  }
  if (lastIndex < text.length) {
    segments.push({ type: "text", content: text.slice(lastIndex), display: false });
  }
  return segments;
}

// Renders question/option/explanation text that may contain inline ($...$)
// or display ($$...$$) LaTeX — without this, the raw source (e.g.
// "$V = cT^{1/2}$") was shown to students verbatim instead of typeset math.
export default function MathText({ text, className }: MathTextProps) {
  const segments = useMemo(() => (text ? splitSegments(text) : []), [text]);

  if (!text) return null;

  return (
    <span className={className}>
      {segments.map((seg, i) => {
        if (seg.type === "text") {
          return <Fragment key={i}>{seg.content}</Fragment>;
        }
        const html = katex.renderToString(seg.content, {
          throwOnError: false,
          displayMode: seg.display,
          output: "html",
        });
        // eslint-disable-next-line react/no-danger -- katex's own escaped, sanitized output; throwOnError:false prevents script injection via malformed input
        return <span key={i} dangerouslySetInnerHTML={{ __html: html }} />;
      })}
    </span>
  );
}
