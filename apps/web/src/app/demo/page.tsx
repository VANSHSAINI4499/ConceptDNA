import DemoTestClient from "./DemoTestClient";

// Public, unauthenticated demo test — questions/timer/scoring are still
// fully static (see src/data/demoQuestions.ts); the only backend calls are
// creating a demo_attempts row (name, tied to this session) on start and
// persisting the result on submit (see app/demo/router.py), so the name
// and result survive a refresh on /demo/result/[id]. Intentionally outside
// proxy.ts's PROTECTED_PREFIXES, so it's reachable with no session.
export const metadata = {
  title: "Try a Demo Test — ConceptDNA",
  description: "Take a 20-question sample NEET test across all four subjects. No signup required.",
};

export default function DemoPage() {
  return <DemoTestClient />;
}
