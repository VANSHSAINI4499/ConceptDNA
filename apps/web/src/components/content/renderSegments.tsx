import { Fragment, type ReactNode } from "react";
import katex from "katex";
import type { Segment } from "@/lib/content/mathSegments";

// Shared segment→markup step used by MathText and SolutionContent, so a
// math-rendering fix in one place fixes every surface (Phase 17 of the
// formatting spec: one canonical renderer, not one per page).
export function renderSegmentNodes(segments: Segment[], keyPrefix = ""): ReactNode[] {
  return segments.map((seg, i) => {
    const key = `${keyPrefix}${i}`;
    if (seg.type === "text") {
      return <Fragment key={key}>{seg.content}</Fragment>;
    }
    const html = katex.renderToString(seg.content, {
      throwOnError: false,
      displayMode: seg.display,
      output: "html",
    });
    // katex's own escaped, sanitized output; throwOnError:false prevents script injection via malformed input
    return <span key={key} dangerouslySetInnerHTML={{ __html: html }} />;
  });
}
