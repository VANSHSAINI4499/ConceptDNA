# ConceptDNA — Design System

> **Pivot note (2026-08-18):** the palette, typography, and layout-mode sections below were
> superseded by explicit user direction in favor of `docs/UI-BUILD-PLAN.md`'s dark navy /
> blue-violet system (`--bg #0A0E1F`, `--blue #3B82F6`, `--violet #8B5CF6`, gradient CTAs, Inter +
> JetBrains Mono). This was a deliberate, informed choice — the conflict was surfaced and
> confirmed before implementation — not a silent deviation. The rest of this document (voice,
> the helix-as-signature-visual concept, the quiet/dense mode split) still holds; only the actual
> color values, font families, and the "test-taking stays undecorated Paper" rule changed (test
> screens now use the same dark theme as the rest of the app; see `apps/web/src/app/globals.css`
> for the live token values — `--color-ink`/`--color-paper`/`--color-helix`/etc. slot *names* are
> unchanged from below, only their hex values were repointed, so this file's component-usage
> guidance below is still accurate). Update this file properly (not just this note) the next time
> the design system is revisited.

## Grounding
The subject is a high-stakes, repeat-attempt medical entrance exam. The user is often anxious and time-pressured, and has commonly failed this exact exam before. The design's job is to feel calm and precise — closer to a well-made instrument panel than a gamified consumer app. The brand name is literally "DNA" — that's the one motif actually worth using, not decoration for its own sake.

## Color (named values, not framework defaults)
| Name | Hex | Use |
|---|---|---|
| Ink | `#14182B` | Primary dark surface, nav, headers — a late-night-study navy-black, not pure black |
| Paper | `#F6F3EC` | Primary light surface for test-taking and reading screens — deliberately close to the tone of an actual test booklet, a quiet callback to the physical exam |
| Helix | `#17A398` | Primary accent: correct answers, progress, primary actions, the Learning DNA visualization itself. A controlled teal, not a neon "AI" green |
| Signal | `#E08E45` | Attention / weak-topic flags. Amber, deliberately not red — red reads as failure to students who already carry exam anxiety |
| Rank | `#6B5CA5` | Reserved *only* for AIR Prediction and rank-related numbers, so the number that matters most has one consistent visual language |
| Ink-60 | `#6B6F80` | Secondary text, timestamps, metadata |

## Typography
- **Display/headings:** a restrained text-serif (e.g. Source Serif 4, Lora) — used for section headers and the Learning DNA report, giving it the gravity of an academic document rather than a dashboard widget.
- **Body/UI:** a humanist sans optimized for small sizes (e.g. Inter, IBM Plex Sans) — everything interactive.
- **Data/numeric:** a monospace with tabular figures (e.g. IBM Plex Mono) — every score, timer, and rank number, so digits align and don't jitter as they update.

## The one signature element
The Learning DNA profile renders as an actual helix/braid visualization per subject — not a bar chart, not a radar chart. Two strands (e.g. accuracy vs. speed, or conceptual vs. applied mastery) braided per topic, with width/opacity encoding confidence. This is the one screen where the product's namesake concept becomes literally visible, and it should be the most memorable screen in the product. Spend the design's one real risk here — keep everything else quiet around it.

## Layout — two deliberately different modes
- **Test-taking mode** (Diagnostic / Practice / Mock): maximally quiet. Paper background, no navigation chrome, no color beyond Ink text and a single Helix progress indicator. The reference point is the plainness of a real exam booklet — black-and-white, numbered, no decoration — not a typical app UI.
- **Analytics/Admin mode** (Dashboard, Review Queue, DNA report): can be data-dense — tables, the helix visualization, confidence badges in the review queue. This is where Helix / Signal / Rank do their work.

## Voice
Plain and direct, never falsely encouraging. "3 of 45 Physics questions need review," not "You're almost there, keep it up!" Error and empty states explain what happened and what to do next, in the interface's own voice — no apologizing, no exclamation points, no filler.
