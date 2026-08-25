import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { listPlans } from "@/lib/api";
import CheckoutClient from "./CheckoutClient";

// Requires login — a payment has to be tied to a specific student_id, so
// unlike /onboarding/plans (pure marketing content) this step needs a real
// session. requireStudent() redirects to /login (then back here in
// principle, though return-to isn't wired — out of Phase 3's scope) if
// there isn't one.
export default async function CheckoutPage({
  searchParams,
}: {
  searchParams: Promise<{ plan?: string }>;
}) {
  const { plan: planCode } = await searchParams;
  const { accessToken } = await requireStudent();

  const plans = await listPlans();
  const plan = planCode ? plans.find((p) => p.code === planCode) : undefined;

  if (!plan) {
    redirect("/onboarding/plans");
  }

  return <CheckoutClient plan={plan} accessToken={accessToken} />;
}
