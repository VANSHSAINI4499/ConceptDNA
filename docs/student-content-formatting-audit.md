# Student Content Formatting — Audit, Normalization, and Canonical Renderer

Read-only audit → canonical content-rendering pipeline → wired into every
surface that shows question/option/explanation content. Scope, per the
originating request: presentation only. No answer keys, correct-option
data, or scientific meaning were touched anywhere in this pass.

This builds directly on the prior session's math-rendering fix (commit
`38ad4b7`, "render bare/undelimited LaTeX in question content correctly"),
which already solved delimited/undelimited LaTeX detection in `MathText`.
This pass audited what remained — raw separator artifacts in options and
unstructured wall-of-text explanations — and closed those gaps with one
shared pipeline instead of per-page patches.

## 1. Root causes discovered

1. **A narrow, real gap in the existing bare-LaTeX auto-detector.** `MathText`'s
   token classifier already recognized `\command`, `^`, `{}`, and a single
   `_` as math triggers, but not a lone backslash immediately before
   whitespace — LaTeX's `\ ` (control-space) command. Content that used it
   as a plain separator between un-delimited fragments (e.g. an option
   listing several functional groups) reached the student with the literal
   backslash visible: `-COOH\ -OH\ -CHO`.
2. **`explanation` text is AI-generated free prose, not authored for
   on-screen structure.** The generation prompt (`app/ai_pipeline/prompts.py`)
   already asks for a "short, student-facing" explanation, but in practice
   the model routinely produces a full single-paragraph derivation with no
   line breaks — confirmed directly against real data (§2 below), not
   assumed from the two hand-picked examples in the original report.
3. **No shared solution-rendering component existed.** Every page that
   showed `explanation` rendered it as one `<MathText>` span with
   `whitespace-pre-line` — correct math typesetting, zero paragraph/step
   structure, by construction.

## 2. Current content formats — real audit results

Read-only script: `apps/api/scripts/content_formatting_audit.py` (mirrors
`question_bank_integrity_audit.py`'s hard-read-only-transaction pattern —
`SET TRANSACTION READ ONLY` before any query; only ever `SELECT`s). Run
against the live database, **approved questions only** (what a Student can
actually see):

| | Count |
|---|---|
| Approved questions audited | **1,682** |
| Options audited | **6,731** |
| Questions with a student-facing `explanation` | 1,682 |
| Questions with an admin-facing `reasoning` (not currently shown to students) | 1,675 |
| Question bank total (all statuses) | 1,682 approved + 132 pending_review |

Full machine-readable output: `docs/content-formatting-audit.json`.

Pattern counts (raw regex hits per field, before any fix — see the script
for exact patterns):

| Pattern | stem_text | option.content | explanation |
|---|---:|---:|---:|
| Bare LaTeX command (`\frac`, `\sqrt`, `\text`, …) | 267 | 997 | 150 |
| **Bare `\ ` separator (the reported chemistry-option bug)** | 9 | **9** | 2 |
| `$...$` / `$$...$$` / `\(...\)` delimited math | 340 / 2 / 7 | 272 / 0 / 0 | 156 / 0 / 3 |
| Literal two-character `\n`/`\r` artifact | 42 | 87 | 16 |
| Markdown `**bold**` | 0 | 0 | 2 |
| Markdown bullet line (`- `, numbered) | — | — | 5 |
| 2+ consecutive spaces | 3 | 2 | 14 |
| **Unbroken paragraph, no line break, >400 chars** | 30 | — | **254 (15.1%)** |

`reasoning` (not currently exposed to students, audited for completeness
since it's the fuller derivation): 475/1675 (28.4%) is a single unbroken
paragraph over 400 characters — worse than `explanation`, consistent with
it being the longer, more derivation-heavy field.

**Two patterns turned out to be false positives on inspection, and were
deliberately not "fixed":**
- `markdown_italic_underscore` (126–228 hits/field) — almost entirely
  coincidental pairs of real subscripts, e.g. `(x_1 + x_2)` matching a
  naive `_..._` regex. No real markdown italics found in a manual sample
  of the flagged rows. Left untouched — "fixing" this would have broken
  real subscript syntax.
- `caret_or_brace` (261–993 hits/field) — overwhelmingly `^`/`{}`/`_`
  already inside `$...$` delimited math (correctly rendered) or already
  caught by the existing bare-LaTeX auto-detector. The remainder is a
  handful of already-known, already-documented malformed-source-LaTeX rows
  from the prior session's fix (24 KaTeX render errors, root-caused there
  to a backend extraction bug and genuinely truncated source LaTeX — not
  re-litigated here, since Phase 13's own rule is: don't guess at
  scientifically ambiguous content, flag it).
- `literal_escaped_quote` (`\"`, possible JSON-escaping leakage): **0 hits
  in any field.** No evidence this artifact exists in real data — no
  normalization rule was built for it.

## 3. Normalization rules (deterministic, safe — `apps/web/src/lib/content/normalize.ts`)

Every rule below only ever removes a presentation artifact — never changes
a word, number, symbol, or scientific term, per Rules.md and the spec's
Phase 13 constraint.

1. **Literal `\n` / `\r` / `\r\n` → real line break**, guarded so it can't
   eat the start of a real command (`\nu`, `\neq`, `\nabla`, `\rho`,
   `\right`, …): only converts when NOT followed by a lowercase letter.
2. **A lone `\` immediately before whitespace/end-of-string → a plain
   space** — the exact fix for the reported chemistry-option bug. Guarded
   two ways: `(?<!\\)` so it never touches the second half of a real `\\`
   line-break command, and the lookahead requires whitespace/end so it
   never touches `\%`, `\&`, `\_`, or any real letter-command.
3. **2+ consecutive spaces/tabs → one space** (never touches newlines).

All three are applied once, centrally, before segmentation — every
component funnels through this, so a fix here fixes every surface.

## 4. Components created

Pure logic (framework-free, independently testable):
- `apps/web/src/lib/content/normalize.ts` — §3 above.
- `apps/web/src/lib/content/mathSegments.ts` — canonical text/math
  segmentation (delimited + bare-LaTeX auto-detection), extracted from the
  prior `MathText.tsx` so it's shared, not duplicated.
- `apps/web/src/lib/content/solutionParser.ts` — conservative explanation
  structuring (§5).

React (rendering layer, same design tokens as the rest of the app — Card/
Badge/Ink/Helix/Paper, no second design system):
- `apps/web/src/components/content/renderSegments.tsx` — shared
  segment→KaTeX/text rendering, used by both `MathText` and `SolutionContent`.
- `apps/web/src/components/MathText.tsx` — now a thin wrapper (unchanged
  public API/behavior for existing callers).
- `apps/web/src/components/content/QuestionContent.tsx` — stem renderer.
- `apps/web/src/components/content/OptionContent.tsx` — option renderer.
- `apps/web/src/components/content/SolutionContent.tsx` — structured
  solution renderer (internal `SolutionStep`/`FormulaBlock`/paragraph
  building blocks).
- `apps/web/src/components/content/FinalAnswer.tsx` — presents the
  already-verified correct option (never derives one).

## 5. Solution structuring — what it does and doesn't do

`parseSolution()` picks one of four modes, in order, per explanation:

1. **`steps`** — the source already commits to numbered/bulleted lines
   (≥60% of its non-empty lines match `\d+[.)]` or `-`/`•`). Preserved
   verbatim, one `SolutionStep` per line, markdown `**bold**` stripped to
   real emphasis.
2. **`paragraphs`** — the source already has real paragraph breaks, just
   rendered cleanly instead of as one run-on block.
3. **`sentences`** — the majority case (§2: 254/1,682 explanations). One
   unbroken paragraph is split at real sentence boundaries (`[.!?]` +
   whitespace + capital letter), computed on top of the existing math
   segmentation so a split can never land inside a `$...$` expression or a
   `\frac{...}` command. **This never fabricates "Given"/"Formula"/
   "Calculation" section labels** — Phase 5/6 of the request is explicit
   that structure must come from the source, and this data mostly doesn't
   have it. What it gets instead is genuinely closer to Phase 22 Case C
   and Case E's spirit (a long derivation becomes readable, separate
   lines) without inventing content the model never said.
4. **`prose`** — single short sentence, nothing to split; returned as-is.

A block whose content is *entirely* one equation (no other real text) is
rendered as a centered `FormulaBlock` instead of inline text — Phase 8's
"only mathematical expressions get formula presentation, not every
sentence."

**A field that exists but was deliberately not surfaced**: `reasoning` (the
fuller, admin-facing derivation) is not shown to students today, and this
pass did not start exposing it. `explanation` is already the field Rules.md's
"never auto-publish an AI-generated explanation without human verification"
concern applies to, and it's already live on the Solutions page from a
prior session — expanding that surface with a second, previously-unexposed
AI field felt like scope creep on a presentation-only pass, not a
formatting fix. Flagged here as a real, separate follow-up worth a
deliberate decision, not silently done.

## 6. Pages updated (one canonical pipeline, not one per page)

- `apps/web/src/app/student/tests/[id]/solutions/solutions-viewer.tsx` —
  stem → `QuestionContent`, options → `OptionContent`, explanation →
  `SolutionContent`, added `FinalAnswer` showing the verified correct
  option.
- `apps/web/src/app/student/tests/[id]/test-player.tsx` — stem/options.
- `apps/web/src/app/tests/[id]/test-taking.tsx` (legacy player) — stem/options.
- `apps/web/src/app/admin/questions/[id]/question-editor.tsx` — stem
  preview, option previews, integrity-review option comparisons, and the
  explanation-edit preview (now `SolutionContent`, so an Admin previews
  exactly what a Student will see).
- `QuestionsTable`/`QuestionChip` checked — neither renders raw question
  content (numbers/status badges only), so nothing to change there.

## 7. Regression tests (Phase 21/22)

`apps/web/src/lib/content/__tests__/regression.test.ts` — 18 cases, run via
`npm test` (compiles the pure logic modules with the already-installed
`typescript` devDependency to plain CommonJS, then runs on Node's built-in
`node:test` — no new test framework installed, per the request). Covers,
by name: plain text, fraction option (Case B), `\text{}` option (Case A),
mixed text+math, chemistry-notation separator (Case D), a real LaTeX
command before whitespace (proves the fix doesn't overreach), a genuine
`\\` line-break command (same), superscripts/subscripts/Greek symbols, a
long equation, multi-paragraph solution, no-detectable-structure fallback,
malformed/unbalanced LaTeX (must not throw), empty/null content,
already-correct content (no-op), the literal-`\n` artifact, the SHM
long-solution case (Case C), a long multi-line explanation (Case E), and
already-structured numbered solutions (verbatim wording preserved).

**Result: 18/18 pass.**

Additionally spot-checked against real flagged rows pulled directly from
the audit output (not synthetic) — including the actual `"-COOH\\ -OH\\
-CHO"` / `"-CHO\\ -COOH\\ OH"` options and two real long explanations —
confirmed zero stray backslashes reach the text layer and zero KaTeX
render errors on any of them.

## 8. Verification

- **TypeScript** (`tsc --noEmit`): clean, no errors.
- **ESLint** (`npm run lint`): clean, no errors or warnings.
- **Build** (`npm run build`, Next.js 16 / Turbopack): succeeds, all 24
  routes compile.
- **Tests** (`npm test`): 18/18 pass.

## 9. Remaining issues / explicitly out of scope

- **Malformed source LaTeX** (the ~24-error remainder from the prior
  session's fix, e.g. control characters eating command prefixes in some
  AI-generated explanations): unchanged. Per Phase 13/23, this pass fixes
  presentation, not source data quality, and doesn't guess at ambiguous
  scientific content.
- **`reasoning` field exposure**: flagged in §5, not acted on.
- **Responsive/accessibility manual sweep** (Phase 18/19 — 7 breakpoints,
  screen-reader labels, focus states): not run this pass. The new
  components reuse the same Tailwind tokens and layout patterns already
  verified elsewhere in the app (Card, Badge, existing flex/grid
  containers) rather than introducing new layout primitives, but a real
  in-browser sweep across breakpoints wasn't performed — stated as a scope
  cut, not a silent gap.
- **Live in-browser click-through**: not performed this pass (would need
  a Student test-account login; credentials aren't recorded per
  `Memory.md`). Verification instead relied on: build success across all
  routes that render this content, the regression suite, and a direct
  smoke check of the actual KaTeX renderer against real flagged database
  rows (§7). Worth a real click-through next time these pages are touched.
- Question bank total grew to 1,682 approved questions since the last
  `Memory.md` entry (148/180) — multiple additional real papers have
  clearly been ingested and approved since; not investigated further here,
  out of scope for a presentation-only pass.
