// Regression tests for the student content-formatting pipeline — Phase
// 21/22 of the formatting spec. Pure-logic modules only (no React/katex
// DOM dependency), so this runs on Node's built-in test runner without
// installing a new test framework — compiled with the already-installed
// `typescript` devDependency (no bundler/ts-node needed), then executed
// with plain node. See docs/student-content-formatting-audit.md
// §Verification for the exact invocation used.

import test from "node:test";
import assert from "node:assert/strict";
import { normalizeContent } from "../normalize";
import { splitSegments, type Segment } from "../mathSegments";
import { parseSolution } from "../solutionParser";

function mathContents(segments: Segment[]): string[] {
  return segments.filter((s) => s.type === "math").map((s) => s.content);
}

function textJoined(segments: Segment[]): string {
  return segments
    .filter((s) => s.type === "text")
    .map((s) => s.content)
    .join("");
}

function hasStrayBackslash(segments: Segment[]): boolean {
  // A backslash surviving in a TEXT segment (not inside math, where it's a
  // legitimate LaTeX command character) is exactly the artifact a student
  // must never see.
  return segments.some((s) => s.type === "text" && s.content.includes("\\"));
}

// 1. Plain text option — passes through untouched.
test("plain text option renders as-is", () => {
  const segments = splitSegments("Mitochondria");
  assert.equal(textJoined(segments), "Mitochondria");
  assert.equal(mathContents(segments).length, 0);
});

// 2. Fraction option — Phase 22 Case B: \frac{144}{7R}
test("Case B: bare LaTeX fraction option is detected as math, not shown raw", () => {
  const segments = splitSegments("\\frac{144}{7R}");
  assert.ok(mathContents(segments).some((c) => c.includes("\\frac{144}{7R}")));
  assert.equal(hasStrayBackslash(segments), false);
});

// 3. \text{} option — Phase 22 Case A: 4\text{ cm/s} -> "4 cm/s"
test("Case A: bare \\text{} option is captured as one math segment, not split on its internal space", () => {
  const segments = splitSegments("4\\text{ cm/s}");
  const math = mathContents(segments);
  assert.equal(math.length, 1);
  assert.equal(math[0], "4\\text{ cm/s}");
});

// 4. Mixed text + math
test("mixed text and delimited math splits into alternating segments", () => {
  const segments = splitSegments("The ratio is $A_1/A_2 = 2$ approximately.");
  // Adjacent same-type segments (e.g. a trailing-whitespace slice) are a
  // harmless implementation detail — collapse before asserting shape.
  const collapsedTypes = segments.reduce<string[]>((acc, s) => {
    if (acc[acc.length - 1] !== s.type) acc.push(s.type);
    return acc;
  }, []);
  assert.deepEqual(collapsedTypes, ["text", "math", "text"]);
  assert.ok(mathContents(segments).includes("A_1/A_2 = 2"));
  assert.ok(textJoined(segments).includes("The ratio is"));
  assert.ok(textJoined(segments).includes("approximately."));
});

// 5. Chemistry notation — Phase 22 Case D: -COOH\ -OH\ -CHO must not show backslashes.
test("Case D: chemistry option separator artifact is normalized, no raw backslash reaches the student", () => {
  const raw = "-COOH\\ -OH\\ -CHO";
  const normalized = normalizeContent(raw);
  assert.equal(normalized.includes("\\"), false);
  assert.equal(normalized, "-COOH -OH -CHO");
  const segments = splitSegments(raw);
  assert.equal(hasStrayBackslash(segments), false);
  // Content sequence itself is preserved — not reordered or reinterpreted.
  assert.deepEqual(
    textJoined(segments).split(/\s+/).filter(Boolean),
    ["-COOH", "-OH", "-CHO"],
  );
});

test("a real LaTeX command immediately followed by whitespace is untouched by the backslash-space fix", () => {
  // e.g. "$100\ \Omega$" — legitimate TeX control-space before \Omega.
  // \Omega itself (backslash+letter) must never be stripped.
  const normalized = normalizeContent("100\\ \\Omega");
  assert.ok(normalized.includes("\\Omega"));
});

test("a genuine LaTeX line-break command (\\\\) is not mistaken for the stray-backslash artifact", () => {
  const raw = "a & b \\\\ c & d";
  const normalized = normalizeContent(raw);
  assert.ok(normalized.includes("\\\\"), `expected "\\\\" to survive, got: ${normalized}`);
});

// 6/7. Superscripts / subscripts / Greek symbols
test("superscript, subscript, and Greek-letter tokens are auto-detected as math", () => {
  const segments = splitSegments("v0 vs v_0 vs \\omega and x^2");
  const math = mathContents(segments);
  assert.ok(math.includes("v_0"));
  assert.ok(math.includes("\\omega"));
  assert.ok(math.some((m) => m.includes("x^2")));
});

// 8. Long equation
test("a long delimited equation stays intact as one math segment", () => {
  const eq = "$T^2 = \\left(\\frac{4\\pi^2}{GM}\\right) R^3$";
  const segments = splitSegments(eq);
  assert.equal(segments.length, 1);
  assert.equal(segments[0].type, "math");
});

// 9. Multi-paragraph solution
test("a solution with real paragraph breaks preserves them as separate blocks", () => {
  const parsed = parseSolution("First we find the velocity.\n\nThen we compute the ratio.");
  assert.ok(parsed);
  assert.equal(parsed!.mode, "paragraphs");
  assert.equal(parsed!.blocks.length, 2);
});

// 10. Solution with no detectable structure
test("a single short sentence with no structure falls back to prose, not fabricated sections", () => {
  const parsed = parseSolution("The answer is 2:1.");
  assert.ok(parsed);
  assert.equal(parsed!.mode, "prose");
  assert.equal(parsed!.blocks.length, 1);
});

// 11. Malformed content
test("malformed/unbalanced LaTeX does not throw during segmentation", () => {
  assert.doesNotThrow(() => splitSegments("\\frac{1}{2 unbalanced \\left( brace"));
});

// 12. Empty content
test("empty and null-ish content produce no segments and no parsed solution", () => {
  assert.deepEqual(splitSegments(""), []);
  assert.equal(parseSolution(""), null);
  assert.equal(parseSolution("   "), null);
});

// 13. Existing valid content passes through unchanged (no regression on already-correct data).
test("already-correct plain prose is unchanged by normalization", () => {
  const raw = "Photosynthesis occurs in the chloroplast.";
  assert.equal(normalizeContent(raw), raw);
});

// 14. Escaped content — literal two-character "\n"/"\r" artifacts become real line breaks.
test("literal backslash-n escape artifact becomes a real line break, real \\nu is untouched", () => {
  const normalized = normalizeContent("Line one\\nLine two");
  assert.equal(normalized, "Line one\nLine two");
  const nuPreserved = normalizeContent("frequency \\nu is constant");
  assert.ok(nuPreserved.includes("\\nu"));
});

// Case C — the SHM solution from the spec: a long, unbroken derivation
// paragraph must not render as one wall of text.
test("Case C: a long unbroken SHM-style derivation is split into multiple readable blocks", () => {
  const raw =
    "Maximum velocity in SHM is given by vmax = A * omega. Since the two bodies have equal masses and equal maximum velocities, A1 * omega1 = A2 * omega2. The angular frequency omega = sqrt(k/m). Since mass is equal, A1 * sqrt(k1) = A2 * sqrt(k2). Substituting the spring constants k1 = 100 and k2 = 400 gives A1 / A2 = sqrt(400 / 100) = 2/1, so the ratio is 2:1.";
  const parsed = parseSolution(raw);
  assert.ok(parsed);
  assert.equal(parsed!.mode, "sentences");
  assert.ok(parsed!.blocks.length > 1, `expected multiple blocks, got ${parsed!.blocks.length}`);
});

// Case E — a long multi-line explanation must not collapse into one block.
test("Case E: a long multi-line explanation renders as multiple blocks, not one wall of text", () => {
  const raw = [
    "1. Identify the given quantities.",
    "2. Apply the relevant formula.",
    "3. Substitute known values.",
    "4. Compute the final ratio.",
  ].join("\n");
  const parsed = parseSolution(raw);
  assert.ok(parsed);
  assert.equal(parsed!.mode, "steps");
  assert.equal(parsed!.blocks.length, 4);
});

test("already-structured numbered/bulleted solutions keep their original wording verbatim", () => {
  const raw = "1. Given flux increases linearly.\n2. Induced EMF is 20 V.\n3. Current is 0.2 A.";
  const parsed = parseSolution(raw);
  assert.ok(parsed);
  assert.equal(parsed!.mode, "steps");
  const firstBlock = parsed!.blocks[0];
  assert.equal(firstBlock.kind, "step");
  if (firstBlock.kind === "step") {
    assert.equal(textJoined(firstBlock.segments).trim(), "Given flux increases linearly.");
  }
});

// ---- Phase 4 (extraction quality): environments, unsupported text
// commands, and the readable fallback. Real strings from live explanations
// (String.raw so every LaTeX backslash is literal).

test("a matrix environment stays one math segment instead of being split at '|' and line breaks", () => {
  const raw = String.raw`(2) \text{(a) } \begin{matrix} \text{H} \\ | \\ B^{-} \\ / \quad \backslash \\ \text{H} \quad \text{H} \end{matrix} \quad \text{lp} = 0`;
  const maths = mathContents(splitSegments(raw));
  const withEnv = maths.filter((m) => m.includes(String.raw`\begin{matrix}`));
  assert.equal(withEnv.length, 1);
  assert.ok(withEnv[0].includes(String.raw`\end{matrix}`), "begin and end must land in the same segment");
});

test("a vmatrix (cross-product determinant) is kept whole", () => {
  const raw = String.raw`\vec{\tau} = \begin{vmatrix} \hat{i} & \hat{j} & \hat{k} \\ 50 & 0 & 0 \\ 0.2 & 0.3 & 0 \end{vmatrix}. Then`;
  const maths = mathContents(splitSegments(raw));
  assert.ok(maths.some((m) => m.includes(String.raw`\begin{vmatrix}`) && m.includes(String.raw`\end{vmatrix}`)));
});

test("textgreater / textless (unsupported by KaTeX) become plain comparison signs", () => {
  assert.equal(normalizeContent(String.raw`A \textgreater B \textless C`), "A > B < C");
});

test("readable fallback unwraps commands, keeps content, never shows backslashes", () => {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const { latexToReadable } = require("../latexFallback");
  assert.equal(latexToReadable(String.raw`\text{:\ddot{F}:} \quad \text{:\ddot{Cl}:}`), ":F: :Cl:");
  assert.equal(latexToReadable(String.raw`\frac{h\nu}{\lambda}`), "(hν)/(λ)");
  assert.equal(latexToReadable(String.raw`\sqrt{2gh_1} \times 10^{-3}`), "√(2gh₁) × 10⁻³");
  assert.equal(latexToReadable(String.raw`\text{B}^- \quad \text{H}_2\text{O}`), "B⁻ H₂O");
  assert.equal(latexToReadable("round-yellow(R_Y_)"), "round-yellow(R_Y_)"); // genotype blanks untouched
});

test("every previously-failing live explanation segment now renders, or falls back without raw source", () => {
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const katex = require("katex");
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const { latexToReadable } = require("../latexFallback");
  const live = [
    String.raw`\text{(I) } \text{Cl}-\text{Be}-\text{Cl} \quad \text{(II) } \begin{matrix} \text{Cl} \\ | \\ \text{B} \\ / \quad \backslash \\ \text{Cl} \quad \text{Cl} \end{matrix}`,
    String.raw`\begin{matrix} \text{H} \\ | \\ \text{C} \end{matrix} \textgreater 0`,
    String.raw`\text{(b) } \begin{matrix} \text{:\ddot{F}:} \\ | \\ \text{B}^- \end{matrix}`,
  ];
  let rendered = 0;
  for (const raw of live) {
    for (const seg of splitSegments(raw).filter((s) => s.type === "math")) {
      try {
        katex.renderToString(seg.content, { throwOnError: true });
        rendered++;
      } catch {
        const shown = latexToReadable(seg.content);
        assert.ok(!shown.includes("\\"), shown);
      }
    }
  }
  assert.ok(rendered >= 2, "the two valid live strings must now render as real math");
});
