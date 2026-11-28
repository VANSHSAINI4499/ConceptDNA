/**
 * Renders every step of every section once.
 *
 * The failure mode this exists for is an index running off the end of an
 * array — a snippet, module or flow stop that doesn't exist at the last step.
 * That throws, and it would throw live, on stage. Rendering every state
 * here turns that into a build-time failure instead.
 *
 *   npx vite build --ssr scripts/smoke.tsx --outDir .smoke && node .smoke/smoke.js
 */
import { renderToString } from "react-dom/server";
import { sections } from "../src/content";
import {
  AdaptiveSection,
  AppFlowSection,
  ArchitectureSection,
  ClosingSection,
  HeroSection,
  MilestoneSection,
  PipelineSection,
  ProblemSection,
  ProductSection,
} from "../src/components/Sections";

const render: Record<string, (step: number) => JSX.Element> = {
  hero: (step) => <HeroSection step={step} />,
  problem: (step) => <ProblemSection step={step} />,
  product: (step) => <ProductSection step={step} />,
  architecture: (step) => <ArchitectureSection step={step} />,
  appflow: (step) => <AppFlowSection step={step} />,
  pipeline: (step) => <PipelineSection step={step} />,
  adaptive: (step) => <AdaptiveSection step={step} />,
  milestone: (step) => <MilestoneSection step={step} />,
  closing: (step) => <ClosingSection step={step} />,
};

let rendered = 0;
const failures: string[] = [];

for (const section of sections) {
  for (let step = 0; step < section.steps; step++) {
    try {
      const html = renderToString(render[section.kind](step));
      if (!html || html.length < 40) {
        failures.push(`${section.id} step ${step}: rendered almost nothing (${html.length} chars)`);
      }
      rendered++;
    } catch (error) {
      failures.push(`${section.id} step ${step}: ${(error as Error).message}`);
    }
  }
}

// One step past the last of each section must never be reachable, but if a
// step count is ever raised without adding content, this is where it surfaces.
for (const section of sections) {
  try {
    renderToString(render[section.kind](section.steps));
  } catch (error) {
    failures.push(`${section.id} would crash at step ${section.steps}: ${(error as Error).message}`);
  }
}

if (failures.length) {
  console.error("SMOKE FAILED:");
  for (const failure of failures) console.error(`  - ${failure}`);
  process.exit(1);
}

console.log(`OK - rendered ${rendered} steps across ${sections.length} sections, no crashes.`);
