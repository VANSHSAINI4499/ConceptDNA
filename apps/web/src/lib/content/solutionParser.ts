// Conservative, deterministic structuring for AI-generated explanation
// text — Phase 5/6 of the formatting spec. This NEVER invents Given/
// Formula/Calculation section labels that aren't already present in the
// source; it only ever (a) recognizes structure the source already has
// (numbered/bulleted lines) or (b) improves readability of unstructured
// prose by breaking it at sentence boundaries, without touching a single
// word, number, or symbol. If neither applies safely, the original text is
// returned as one prose block — never left less complete than it started.
//
// Audit evidence (docs/student-content-formatting-audit.md): of 1682
// approved questions' student-facing `explanation` text, 254 are a single
// unbroken paragraph over 400 characters — this is the case "sentences"
// mode exists for. A smaller set already carries real "1. ... \n2. ..." or
// "- ..." line structure — "steps" mode preserves that as-is instead of
// re-flattening it.

import { normalizeContent } from "./normalize";
import { splitSegments, type Segment } from "./mathSegments";

export type SolutionBlock =
  | { kind: "step"; label: string | null; segments: Segment[] }
  | { kind: "paragraph"; segments: Segment[] };

export interface ParsedSolution {
  mode: "steps" | "paragraphs" | "sentences" | "prose";
  blocks: SolutionBlock[];
}

const NUMBERED_LINE = /^(\d+)[.)]\s+(.*)$/;
const BULLET_LINE = /^[-•]\s+(.*)$/;
const BOLD_MARKDOWN = /\*\*([^*\n]+)\*\*/g;

// Strip markdown bold wrapping to plain text before segmenting — the
// **word** asterisks are a presentation artifact (Phase 13), not content;
// emphasis is applied visually by SolutionStep/SolutionSection instead of
// carried as literal asterisk characters. Deterministic and lossless: the
// wrapped text itself is preserved untouched, only the "**" markers go.
function stripMarkdownBold(text: string): string {
  return text.replace(BOLD_MARKDOWN, "$1");
}

function segmentsFor(raw: string): Segment[] {
  return splitSegments(stripMarkdownBold(raw));
}

// Splits a run of segments into sentence-sized groups without ever cutting
// inside a math segment. A boundary can only occur inside a "text" segment,
// at [.!?] followed by whitespace and an uppercase letter or "$" (the start
// of the next math segment) — deliberately conservative: mid-sentence
// abbreviations or decimals ("3.14", "e.g.") have no following capital
// letter + whitespace pattern in practice here, so they're not split.
function groupIntoSentences(segments: Segment[]): Segment[][] {
  const groups: Segment[][] = [];
  let current: Segment[] = [];

  for (const seg of segments) {
    if (seg.type === "math") {
      current.push(seg);
      continue;
    }
    const parts = seg.content.split(/(?<=[.!?])\s+(?=[A-Z$(])/);
    parts.forEach((part, idx) => {
      if (idx > 0 && current.length > 0) {
        groups.push(current);
        current = [];
      }
      if (part.length > 0) {
        current.push({ type: "text", content: part, display: false });
      }
    });
  }
  if (current.length > 0) groups.push(current);

  return groups.filter((g) => g.some((s) => s.content.trim().length > 0));
}

export function parseSolution(raw: string | null | undefined): ParsedSolution | null {
  if (!raw || !raw.trim()) return null;

  const normalized = normalizeContent(raw);
  const lines = normalized.split("\n").map((l) => l.trim()).filter((l) => l.length > 0);

  if (lines.length >= 2) {
    const structuredLines = lines.filter((l) => NUMBERED_LINE.test(l) || BULLET_LINE.test(l));
    // Only treat as an explicit step list when the source itself clearly
    // committed to that structure on most lines — a stray "- " inside one
    // sentence of otherwise-flowing prose shouldn't be mistaken for a list.
    if (structuredLines.length >= Math.ceil(lines.length * 0.6)) {
      const blocks: SolutionBlock[] = lines.map((line) => {
        const num = NUMBERED_LINE.exec(line);
        const bul = BULLET_LINE.exec(line);
        const body = num ? num[2] : bul ? bul[1] : line;
        return { kind: "step", label: num ? num[1] : null, segments: segmentsFor(body) };
      });
      return { mode: "steps", blocks };
    }

    // Real paragraph breaks already present in the source — preserve them,
    // just render each cleanly instead of as one run-on block.
    return {
      mode: "paragraphs",
      blocks: lines.map((line) => ({ kind: "paragraph", segments: segmentsFor(line) })),
    };
  }

  // One unbroken block. Try sentence-level chunking for readability; if it
  // doesn't actually produce more than one chunk (e.g. a single short
  // sentence), fall back to rendering it as-is rather than pretending it's
  // "sentences" mode for a single block.
  const segments = segmentsFor(normalized);
  const groups = groupIntoSentences(segments);
  if (groups.length <= 1) {
    return { mode: "prose", blocks: [{ kind: "paragraph", segments }] };
  }
  return {
    mode: "sentences",
    blocks: groups.map((g) => ({ kind: "paragraph", segments: g })),
  };
}
