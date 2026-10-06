// Canonical text/math segmentation for question/option/explanation content.
// Pure logic, no React/katex-rendering here — apps/web/src/components/content
// /renderSegments.tsx turns the Segment[] this produces into markup, and
// apps/web/src/lib/content/solutionParser.ts groups them into sentences
// without ever splitting inside a math run. Keeping this framework-free
// also makes it directly testable with `node --experimental-strip-types`
// (see apps/web/src/lib/content/__tests__/regression.test.ts).

import { normalizeContent } from "./normalize";

export interface Segment {
  type: "text" | "math";
  content: string;
  display: boolean;
}

// Explicit math delimiters: $$...$$ / \[...\] for display math, $...$ /
// \(...\) for inline math. Question/option/explanation content from the AI
// extraction pipeline mostly uses $...$ (see Architecture.md's
// option.type: "latex"); \(...\) shows up occasionally too.
const DELIM_PATTERN = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\$([^$\n]+?)\$|\\\(([\s\S]+?)\\\)/g;

// A large share of extracted content carries LaTeX commands with NO
// delimiters at all — e.g. an option that's just "4\text{ cm/s}", or a stem
// sentence like "The ratio \frac{v_A}{v_B} is". A token (whitespace-
// separated) is LaTeX rather than English if it contains a backslash
// command, or a bare ^ / brace. A bare underscore only counts if it's a
// single one (a real subscript, e.g. "H_2O") — runs of 2+ underscores are
// fill-in-the-blank placeholders ("____", "__A__") in this data, not LaTeX,
// and aren't valid KaTeX subscript syntax either way.
const AUTO_TRIGGER = /\\[a-zA-Z]|[\^{}]|(?<!_)_(?!_)/;

function splitSegmentsRaw(text: string): Segment[] {
  const segments: Segment[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  DELIM_PATTERN.lastIndex = 0;
  while ((match = DELIM_PATTERN.exec(text)) !== null) {
    if (match.index > lastIndex) {
      segments.push(...splitAutoMath(text.slice(lastIndex, match.index)));
    }
    const isDisplay = match[1] !== undefined || match[2] !== undefined;
    const content = match[1] ?? match[2] ?? match[3] ?? match[4] ?? "";
    segments.push({ type: "math", content, display: isDisplay });
    lastIndex = DELIM_PATTERN.lastIndex;
  }
  if (lastIndex < text.length) {
    segments.push(...splitAutoMath(text.slice(lastIndex)));
  }
  return segments;
}

// \left / \right pair with parens, brackets, etc. — not braces — so their
// nesting has to be tracked separately from { }. Matched with negative
// lookahead so "\rightarrow" / "\leftarrow" (common bare operators in this
// data) don't get mistaken for a \right / \left delimiter.
const LEFT_CMD = /\\left(?![a-zA-Z])/g;
const RIGHT_CMD = /\\right(?![a-zA-Z])/g;
// Same idea for environments: tokens inside "\begin{matrix} ... \end{matrix}"
// such as "|", "/" or "\\" don't look like LaTeX on their own, and ending
// the math run there split the environment into pieces KaTeX can't parse
// (real case: Lewis-structure explanations rendered as red source text).
const BEGIN_ENV = /\\begin\{[^}]*\}/g;
const END_ENV = /\\end\{[^}]*\}/g;

function countMatches(re: RegExp, s: string): number {
  re.lastIndex = 0;
  return (s.match(re) || []).length;
}

// Finds bare (undelimited) LaTeX runs inside otherwise-plain text and pulls
// them out as their own math segments. A token starts, or continues, a math
// run when it's self-triggering, or when a brace/\left..\right group opened
// by an earlier token in the same run hasn't closed yet — that carry-over is
// what keeps "\text{ cm/s}" together across the whitespace *inside* the
// braces instead of splitting on that inner space, and what keeps
// "\left(...\right)" together across any plain-looking tokens in between.
function splitAutoMath(text: string): Segment[] {
  const tokens = [...text.matchAll(/\S+/g)];
  if (tokens.length === 0) {
    return text ? [{ type: "text", content: text, display: false }] : [];
  }

  const isMath: boolean[] = [];
  let braceDepth = 0;
  let leftRightDepth = 0;
  let envDepth = 0;
  for (const tok of tokens) {
    const word = tok[0];
    isMath.push(AUTO_TRIGGER.test(word) || braceDepth > 0 || leftRightDepth > 0 || envDepth > 0);
    for (const ch of word) {
      if (ch === "{") braceDepth++;
      else if (ch === "}") braceDepth = Math.max(0, braceDepth - 1);
    }
    leftRightDepth += countMatches(LEFT_CMD, word) - countMatches(RIGHT_CMD, word);
    if (leftRightDepth < 0) leftRightDepth = 0;
    envDepth += countMatches(BEGIN_ENV, word) - countMatches(END_ENV, word);
    if (envDepth < 0) envDepth = 0;
  }

  const segments: Segment[] = [];
  let cursor = 0;
  let i = 0;
  while (i < tokens.length) {
    const group = isMath[i];
    let j = i + 1;
    while (j < tokens.length && isMath[j] === group) j++;

    const groupStart = tokens[i].index ?? 0;
    const lastTok = tokens[j - 1];
    const groupEnd = (lastTok.index ?? 0) + lastTok[0].length;

    if (groupStart > cursor) {
      segments.push({ type: "text", content: text.slice(cursor, groupStart), display: false });
    }
    segments.push({
      type: group ? "math" : "text",
      content: text.slice(groupStart, groupEnd),
      display: false,
    });
    cursor = groupEnd;
    i = j;
  }
  if (cursor < text.length) {
    segments.push({ type: "text", content: text.slice(cursor), display: false });
  }
  return segments;
}

// Canonical entry point: normalizes raw database content, then splits it
// into text/math segments. Every content-rendering component (MathText,
// SolutionContent's sentence grouping) goes through this — one place fixes
// every surface at once.
export function splitSegments(rawText: string): Segment[] {
  return splitSegmentsRaw(normalizeContent(rawText));
}
