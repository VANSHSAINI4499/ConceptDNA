import { listPlans } from "@/lib/api";
import ChoosePlanClient from "./ChoosePlanClient";

// Public — pricing is marketing content, viewable before login. Selecting a
// plan and continuing to checkout is what actually requires a session (see
// onboarding/checkout/page.tsx). Prices come from the plans table
// (app/billing/), never hardcoded here — Phase 3's minimum viable version
// of "no hardcoded pricing," ahead of Phase 5's full pricing architecture.
export default async function ChoosePlanPage() {
  const plans = await listPlans();
  return <ChoosePlanClient plans={plans} />;
}
