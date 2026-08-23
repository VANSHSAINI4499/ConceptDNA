import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { AuthSplitLayout } from "@/components/onboarding/AuthSplitLayout";
import VerifyPhoneClient from "./VerifyPhoneClient";

// Real, wired-up phone verification — the required hard gate before a
// student reaches /student (see student/layout.tsx and dashboard/page.tsx).
// Distinct from the still-decorative /onboarding/otp mockup, which belongs
// to a separate, unrelated marketing-funnel page set.
export default async function VerifyPhonePage() {
  const { profile, accessToken } = await requireStudent();

  if (profile.phone_verified) {
    redirect("/student");
  }

  return (
    <AuthSplitLayout
      eyebrow="One more step"
      title="Verify your phone number"
      description="We use this to secure your account and send important updates about your tests."
    >
      <VerifyPhoneClient accessToken={accessToken} />
    </AuthSplitLayout>
  );
}
