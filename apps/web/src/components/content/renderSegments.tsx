import { Fragment, type ReactNode } from "react";
import katex from "katex";
import type { Segment } from "@/lib/content/mathSegments";
import { latexToReadable } from "@/lib/content/latexFallback";

// Shared segment→markup step used by MathText and SolutionContent, so a
// math-rendering fix in one place fixes every surface (Phase 17 of the
// formatting spec: one canonical renderer, not one per page).
export function renderSegmentNodes(segments: Segment[], keyPrefix = ""): ReactNode[] {
  return segments.map((seg, i) => {
    const key = `${keyPrefix}${i}`;
    if (seg.type === "text") {
      return <Fragment key={key}>{seg.content}</Fragment>;
    }
    let html: string;
    try {
      html = katex.renderToString(seg.content, {
        throwOnError: true,
        displayMode: seg.display,
        output: "html",
      });
    } catch {
      // Invalid LaTeX in the source data: show its readable text, never the
      // raw source in red. The class/title let an admin spot it for a fix.
      return (
        <span key={key} className="math-fallback" title="This expression could not be formatted">
          {latexToReadable(seg.content)}
        </span>
      );
    }
    // katex's own escaped, sanitized output; with throwOnError:true malformed input throws above instead of reaching here
    return <span key={key} dangerouslySetInnerHTML={{ __html: html }} />;
  });
}
