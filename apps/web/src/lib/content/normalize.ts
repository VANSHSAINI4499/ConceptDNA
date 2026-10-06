// Safe, deterministic content normalization — see docs/student-content-formatting-audit.md
// §Normalization rules for the evidence behind each transform. Every rule
// here is reversible-in-spirit: it only ever removes a presentation
// artifact, never changes a word, number, or scientific term. When a
// pattern couldn't be normalized safely and deterministically, it was left
// alone rather than guessed at (Rules.md / the formatting spec, Phase 13).
//
// This is the ONE place raw database content gets cleaned before any
// component (MathText, OptionContent, SolutionContent) renders it.

// A handful of rows carry a literal two-character "\n" / "\r" (backslash
// then the letter) instead of an actual line break — an extraction artifact.
// Guarded so it can't eat the start of a real LaTeX command: every real
// KaTeX command starting with "\n" or "\r" (\nu, \neq, \nabla, \rho,
// \right, \rightarrow, ...) continues with a lowercase letter, while every
// observed newline artifact is followed by an uppercase letter, digit,
// punctuation, or nothing.
const LITERAL_NEWLINE = /\\r\\n(?![a-z])|\\n(?![a-z])|\\r(?![a-z])/g;

// The exact artifact from the formatting audit: a lone backslash used as a
// separator between plain tokens (e.g. option content "-COOH\ -OH\ -CHO",
// found in 9 real options) — LaTeX's "\ " control-space command, but
// nothing in this data ever delimits it as math, so it reaches the student
// as a literal backslash. A real LaTeX command is always followed by a
// letter or another escaped symbol (\%, \&, \_, \$, \\ for a line break),
// never directly by whitespace/end-of-string — and never preceded by
// another backslash (which would make it the second half of "\\", a real
// line-break command). Stripping only this exact, narrow shape can't touch
// any real command, so replacing it with a plain space is safe: inside
// delimited math it's visually identical (KaTeX ignores bare whitespace
// between tokens in math mode the same way it renders "\ "), and outside
// math it turns the artifact into the plain-space separator it was always
// meant to read as.
const BARE_BACKSLASH_SPACE = /(?<!\\)\\(?=\s|$)/g;

// 2+ consecutive plain spaces/tabs on one line collapse to one — an
// extraction/OCR spacing artifact (audit: low but real counts across every
// field), and also what the bare-backslash-space fix above can leave
// behind (the backslash is replaced with a space but the literal space
// that already followed it in the source is untouched). Never touches
// newlines, so paragraph breaks are unaffected.
const REPEATED_SPACES = /[ \t]{2,}/g;

// Text-mode LaTeX commands KaTeX doesn't support at all (real case: an
// explanation containing "\textgreater", rendered as red error text). The
// plain characters mean exactly the same in text and in math.
const TEXT_COMPARISON_COMMANDS: [RegExp, string][] = [
  [/\\textgreater(?![a-zA-Z])/g, ">"],
  [/\\textless(?![a-zA-Z])/g, "<"],
];

export function normalizeContent(raw: string): string {
  if (!raw) return raw;
  let text = raw;
  text = text.replace(LITERAL_NEWLINE, "\n");
  for (const [pattern, replacement] of TEXT_COMPARISON_COMMANDS) {
    text = text.replace(pattern, replacement);
  }
  text = text.replace(BARE_BACKSLASH_SPACE, " ");
  text = text.replace(REPEATED_SPACES, " ");
  return text.trim();
}
