// Readable plain text for a math segment KaTeX can't render. Without this,
// KaTeX (throwOnError: false) prints the raw LaTeX source in red — what
// students saw in solutions ("\text{(a) } \begin{matrix} ..."). The
// fallback keeps the content and drops the markup: it never adds or invents
// anything, it only unwraps commands and maps common symbols to characters.

const SYMBOLS: Record<string, string> = {
  times: "×", pm: "±", mp: "∓", cdot: "·", div: "÷",
  rightarrow: "→", to: "→", longrightarrow: "→", leftarrow: "←", leftrightarrow: "↔",
  Rightarrow: "⇒", rightleftharpoons: "⇌", uparrow: "↑", downarrow: "↓",
  le: "≤", leq: "≤", ge: "≥", geq: "≥", neq: "≠", ne: "≠", approx: "≈", equiv: "≡",
  propto: "∝", infty: "∞", circ: "°", degree: "°", partial: "∂", nabla: "∇",
  angle: "∠", perp: "⊥", parallel: "∥", ldots: "…", cdots: "⋯", dots: "…",
  alpha: "α", beta: "β", gamma: "γ", Gamma: "Γ", delta: "δ", Delta: "Δ",
  epsilon: "ε", varepsilon: "ε", zeta: "ζ", eta: "η", theta: "θ", Theta: "Θ",
  lambda: "λ", Lambda: "Λ", mu: "μ", nu: "ν", xi: "ξ", pi: "π", Pi: "Π",
  rho: "ρ", sigma: "σ", Sigma: "Σ", tau: "τ", phi: "φ", Phi: "Φ", chi: "χ",
  psi: "ψ", Psi: "Ψ", omega: "ω", Omega: "Ω",
  quad: " ", qquad: " ", backslash: "\\",
};

const SUPERSCRIPT: Record<string, string> = {
  "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "+": "⁺", "-": "⁻",
};
const SUBSCRIPT: Record<string, string> = {
  "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄", "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
};
const toScript = (chars: string, table: Record<string, string>) => [...chars].map((c) => table[c]).join("");

// Commands whose argument IS the content: unwrap them, keep the argument.
const UNWRAP = /\\(?:text|mathrm|mathbf|mathit|textbf|textit|textrm|operatorname|ddot|dot|hat|vec|bar|overline|underline|tilde|boxed)\s*\{([^{}]*)\}/g;
const FRAC = /\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}/g;
const SQRT = /\\sqrt\s*\{([^{}]*)\}/g;

export function latexToReadable(source: string): string {
  let s = source;
  s = s.replace(/\\(?:begin|end)\{[^}]*\}/g, " ");
  // Innermost-first, until nothing nested is left.
  for (let i = 0; i < 10; i++) {
    const before = s;
    s = s.replace(UNWRAP, "$1").replace(FRAC, "($1)/($2)").replace(SQRT, "√($1)");
    if (s === before) break;
  }
  s = s.replace(/\\\\/g, " ");
  s = s.replace(/&/g, " ");
  s = s.replace(/\\([a-zA-Z]+)/g, (_match, name: string) => SYMBOLS[name] ?? "");
  // Only digits and signs become real super/subscript characters; anything
  // else (e.g. genotype blanks "R_Y_") is left exactly as written.
  s = s.replace(/\^\{?([0-9+\-]+)\}?/g, (_m, chars: string) => toScript(chars, SUPERSCRIPT));
  s = s.replace(/_\{?([0-9]+)\}?/g, (_m, chars: string) => toScript(chars, SUBSCRIPT));
  s = s.replace(/\\(.)/g, "$1");
  s = s.replace(/[{}]/g, "");
  return s.replace(/\s+/g, " ").trim();
}
