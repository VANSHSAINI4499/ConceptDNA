import DemoTestClient from "./DemoTestClient";

// Public, unauthenticated demo test — fully static (see
// src/data/demoQuestions.ts), no database or backend calls at any point.
// Intentionally outside proxy.ts's PROTECTED_PREFIXES, so it's reachable
// with no session.
export const metadata = {
  title: "Try a Demo Test — ConceptDNA",
  description: "Take a 20-question sample NEET test across all four subjects. No signup required.",
};

export default function DemoPage() {
  return <DemoTestClient />;
}
