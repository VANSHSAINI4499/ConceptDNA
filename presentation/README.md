# ConceptDNA — presentation

An interactive, step-based walkthrough of how ConceptDNA works — the admin
ingestion pipeline and the student adaptive loop. Built to be presented in
~3.5 minutes after a 1-minute live demo of the product itself.

It deliberately shows **no source code and no database schema**: the story is
the product, the architecture and the flow between the two sides.

Design direction: light editorial. Warm off-white paper, navy ink, a serif for
display type, muted indigo and green accents, real shadows and generous
whitespace. No neon, no dark mode, no glowing borders.

Lives entirely in this folder. It imports nothing from `apps/` and changes
nothing outside `presentation/`.

## Run it

```bash
cd presentation
npm install     # once
npm run dev     # opens http://localhost:5180
```

## Build a standalone copy

```bash
npm run build   # → dist/
npm run preview # serve dist/ locally to check it
```

`dist/` is self-contained. Fonts, the syntax highlighter and every asset are
bundled from `node_modules` at build time, so **it runs with the network
switched off** — nothing is fetched from a CDN. `vite.config.ts` sets a
relative `base`, so you can also open `dist/index.html` through any static
server from a USB stick.

## Driving it

| Key | Does |
|-----|------|
| `→` / `Space` | Next step — reveals the next thing, then moves to the next section |
| `←` | Back one step |
| `P` | Presenter overlay: speaker notes for the current section + 3:30 countdown |
| `F` | Fullscreen |
| Click the progress rail | Jump to the start of any section |

Nothing auto-advances. The countdown in presenter mode only runs once you
press **Start**, and keeps running while the overlay is hidden.

## Editing the content

**Everything you'd want to change lives in `src/content.ts`** — section copy,
speaker notes, code snippets, diagram nodes, the stack cards, your name.

Each section declares `steps`: how many key presses it takes to walk through.
If you add a card or a bullet, bump `steps` to match — then:

```bash
npm run check   # asserts steps match the content they reveal
npm run notes   # regenerates SPEAKER_NOTES.md from content.ts
```

`SPEAKER_NOTES.md` is generated. Edit the notes in `src/content.ts` and
re-run `npm run notes`; don't edit the markdown directly.

## Verifying it still works

```bash
npm run verify
```

Runs three things:

1. `tsc -b` — typecheck.
2. `npm run check` — every section's `steps` matches the content it reveals,
   every record field is reachable, every section has speaker notes, and the
   section budgets fit inside the countdown.
3. `npm run smoke` — server-renders every step and fails if any of them
   throws. This is the one that catches an index running off the end of an
   array at the last step of a section, which would otherwise surface live.

`npm run check` also enforces the data rules: both stacked bars must total
100%, the weakness weights must total 100%, and a pool appearing in both bars
must keep the same colour.

## Layout

```
src/
  content.ts              ← all copy, notes, pipeline stages, chart data
  App.tsx                 ← keyboard handling + section switching
  styles.css              ← the design system: paper, ink, accents, elevation
  lib/
    useDeck.ts            ← flat step model + fullscreen
  components/
    Sections.tsx          ← the nine sections
    ArchDiagram.tsx       ← curved-connector architecture diagram
    Media.tsx             ← photo + browser-frame slots with fallbacks
    StackedBar.tsx        ← the adaptive-split chart
    ProgressRail.tsx      ← progress + click-to-jump
    Presenter.tsx         ← notes overlay + countdown
    Reveal.tsx            ← the one animation primitive
public/
  photos/                 ← drop hero-study.jpg + closing-desk.jpg here
  shots/                  ← drop app captures here
scripts/
  check-content.ts        ← step/content invariants
  smoke.tsx               ← renders every step
  speaker-notes.ts        ← generates SPEAKER_NOTES.md
```

## Why this stack

- **Vite + React + Framer Motion** — the animations are state-driven
  (`step` → `animate`), which is what makes every reveal wait for a key press
  instead of a timer. Framer Motion's spring/easing defaults hold 60fps for
  the transform/opacity work this deck does.
- **`@fontsource` over Google Fonts** — same fonts, installed from npm and
  bundled, so there is no network request at runtime.
- **Lucide for icons** — one tree-shaken dependency, bundled locally, and the
  line weight matches the rest of the design.
- **The chart is hand-built, not a chart library** — it is one 100% stacked
  bar shown twice. Recharts or Chart.js would add ~150KB and its own animation
  loop fighting the step model, to draw four `<div>`s. The *colours* are not
  hand-picked though: they come from a validated categorical palette.

## Imagery

Neither the photographs nor the app captures ship with the repo. Every image
slot renders a designed fallback until you drop a real file in, so the deck
never shows a broken image. See `public/photos/README.md` and
`public/shots/README.md` for the exact filenames.

## The design system

| Token | Hex | Used for |
|---|---|---|
| paper | `#F7F8FA` | page background |
| white | `#FFFFFF` | cards, panels, browser frames |
| blue soft | `#E7EFFB` | tinted panels, scorecard header |
| warm gray | `#E8E9EC` | rules, inactive bars |
| ink | `#172B4D` | headings and primary text |
| indigo | `#607FC4` | primary accent, client layer |
| green | `#5C9B82` | student / API layer |
| clay | `#C08A5E` | admin / processing layer |
| violet | `#8B7BB8` | AI layer |
| steel | `#4E7490` | data layer |

Ink is stepped (`--ink-70`, `--ink-55`, `--ink-40`, `--ink-25`) rather than
faded with opacity, so text keeps its colour over any surface.

## The chart palette

The adaptive-split bars use a categorical palette checked with a validator
rather than chosen by eye: lightness band, chroma floor, colour-vision
separation, and contrast against the paper surface (`#F7F8FA`):

| Pool | Hex |
|------|-----|
| Weak topics | `#2a78d6` |
| Recent mistakes | `#eb6834` |
| New ground | `#1baf7a` |
| Maintenance | `#eda100` |
| Light targeting | `#6250d6` |
| Broad coverage | `#e87ba4` |

Two rules this follows: colour tracks the **entity**, so "New ground" stays
the same aqua in both bars even though its share changes; and the stack
**order** is part of what was validated, because only adjacent segments are
compared. Re-ordering segments or swapping a hex means re-running the
validator.
