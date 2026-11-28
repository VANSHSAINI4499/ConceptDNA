/**
 * Content/step consistency check.
 *
 * Every section declares how many key presses it takes. If that number drifts
 * out of sync with the content it reveals, the failure shows up live, mid-talk:
 * a card that never appears, or a press that does nothing. This asserts the
 * relationship between the two, so editing content.ts can't silently break
 * navigation.
 *
 * It also enforces the house style rule: no em dashes in anything that ends up
 * on screen or in the speaker notes.
 *
 *   npm run check
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import {
  PRESENTER,
  adaptivePools,
  archCallout,
  archEdges,
  archLayers,
  archNodes,
  baselinePools,
  contributions,
  evidenceGates,
  flowScreens,
  milestonePoints,
  milestoneSubjects,
  pipelineStages,
  problemBeats,
  productPanels,
  recordFields,
  sections,
} from "../src/content.ts";

const failures: string[] = [];

function expect(label: string, actual: number, wanted: number) {
  if (actual !== wanted) failures.push(`${label}: declared ${actual}, content needs ${wanted}`);
}

const bySection = Object.fromEntries(sections.map((s) => [s.id, s]));

// Hero: wordmark, then everything else.
expect("hero.steps", bySection.hero.steps, 2);

// Problem: heading, one step per beat, then the before/after strip lands with
// the last beat.
expect("problem.steps", bySection.problem.steps, problemBeats.length + 1);

// Architecture: must cover the highest step any node, edge or callout uses.
const archMax = Math.max(
  ...archNodes.map((n) => n.step),
  ...archEdges.map((e) => e.step),
  archCallout.step,
);
expect("architecture.steps", bySection.architecture.steps, archMax + 1);

// App flow: an empty track, then one step per screen.
expect("appflow.steps", bySection.appflow.steps, flowScreens.length + 1);

// Pipeline: an empty track, then one step per stage.
expect("pipeline.steps", bySection.pipeline.steps, pipelineStages.length + 1);

// Product: heading, then one step per panel.
expect("product.steps", bySection.product.steps, productPanels.length + 1);
for (const panel of productPanels) {
  if (panel.step < 1) failures.push(`product panel "${panel.id}": step ${panel.step} is never revealed`);
}

// The record fields shown under the pipeline must each name a real source.
for (const field of recordFields) {
  if (!["qpdf", "spdf", "ai"].includes(field.from)) {
    failures.push(`record field "${field.key}": unknown source "${field.from}"`);
  }
}

// Every architecture node must sit in a declared layer, or the legend lies.
const layerIds = new Set(archLayers.map((l) => l.id));
for (const node of archNodes) {
  if (!layerIds.has(node.layer)) failures.push(`arch node "${node.id}": layer "${node.layer}" is not in the legend`);
}

// Adaptive: heading, evidence gates, baseline bar, adaptive bar.
expect("adaptive.steps", bySection.adaptive.steps, 4);
if (evidenceGates.length !== 3) failures.push(`adaptive: expected 3 evidence gates, found ${evidenceGates.length}`);
for (const [name, pools] of [
  ["adaptivePools", adaptivePools],
  ["baselinePools", baselinePools],
] as const) {
  const total = pools.reduce((n, p) => n + p.pct, 0);
  if (total !== 100) failures.push(`${name}: segments total ${total}%, should be 100%`);
  for (const pool of pools) {
    if (!/^#[0-9a-f]{6}$/i.test(pool.color)) {
      failures.push(`${name}: "${pool.id}" has a non-hex colour (${pool.color})`);
    }
  }
}
// Colour follows the entity: a pool in both bars keeps its colour.
for (const a of adaptivePools) {
  const b = baselinePools.find((p) => p.id === a.id);
  if (b && b.color !== a.color) {
    failures.push(`pool "${a.id}" is ${a.color} in one bar and ${b.color} in the other`);
  }
}

// Milestone: heading, scorecard, points, rank band.
expect("milestone.steps", bySection.milestone.steps, 4);
if (milestonePoints.length === 0) failures.push("milestone: no points");
if (milestoneSubjects.length !== 4) {
  failures.push(`milestone: NEET has 4 subjects, found ${milestoneSubjects.length}`);
}

// Closing: contributions, then the thank you.
expect("closing.steps", bySection.closing.steps, 2);
if (contributions.length === 0) failures.push("closing: no contributions listed");

// Every section needs notes, or presenter mode is blank when you need it.
for (const section of sections) {
  if (section.notes.length === 0) failures.push(`section "${section.id}": no speaker notes`);
}

// The pacing budget must actually fit the countdown. Time spent in a live
// demo counts: it is time off the clock whether or not the deck is on screen.
const sectionBudget = sections.reduce((n, s) => n + s.seconds, 0);
const demoBudget = sections.reduce((n, s) => n + (s.demoAfter?.seconds ?? 0), 0);
const budget = sectionBudget + demoBudget;
if (budget > PRESENTER.talkSeconds) {
  failures.push(
    `budget totals ${budget}s (${sectionBudget}s deck + ${demoBudget}s demos), over the ${PRESENTER.talkSeconds}s countdown`,
  );
}
// A demo cue with no steps is a cue you cannot follow on stage.
for (const section of sections) {
  if (section.demoAfter && section.demoAfter.steps.length === 0) {
    failures.push(`section "${section.id}": demo break has no steps`);
  }
}

// House style: no em dashes anywhere in the content file's string literals.
// Checked against the raw source so it catches copy this script doesn't import.
const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(join(here, "..", "src", "content.ts"), "utf8");
source.split("\n").forEach((line, i) => {
  if (line.includes("—")) failures.push(`content.ts line ${i + 1}: em dash in "${line.trim().slice(0, 60)}"`);
});

const totalSteps = sections.reduce((n, s) => n + s.steps, 0);

if (failures.length) {
  console.error("FAILED:");
  for (const failure of failures) console.error(`  - ${failure}`);
  process.exit(1);
}

console.log(
  `OK - ${sections.length} sections, ${totalSteps} steps, ${budget}s of ${PRESENTER.talkSeconds}s ` +
    `(${sectionBudget}s deck + ${demoBudget}s live demos), no em dashes.`,
);
