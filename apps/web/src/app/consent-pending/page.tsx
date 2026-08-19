import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import { ShieldCheckIcon, XCircleIcon } from "@/components/Icons";
import ParentEmailForm from "./parent-email-form";

export default async function ConsentPendingPage() {
  const { profile, accessToken } = await requireStudent();

  if (!profile.is_minor || profile.consent_status === "verified") {
    redirect("/student");
  }

  return (
    <main className="min-h-screen bg-paper flex items-center justify-center px-4 py-16">
      <Card className="max-w-md w-full">
        {profile.consent_status === "rejected" ? (
          <>
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-signal/10 text-signal mb-3">
              <XCircleIcon size={22} />
            </div>
            <CardTitle>Parental consent was declined</CardTitle>
            <CardDescription className="mt-2">
              Your parent or guardian didn&apos;t confirm consent, so this account can&apos;t access ConceptDNA.
              Contact support if you believe this is a mistake.
            </CardDescription>
          </>
        ) : (
          <>
            <CardHeader>
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-helix/10 text-helix mb-2">
                <ShieldCheckIcon size={22} />
              </div>
              <CardTitle>Waiting on parental consent</CardTitle>
              <CardDescription>
                Since your account is registered as under 18, India&apos;s DPDP Act requires a parent or guardian to
                verify consent before you can use ConceptDNA. This blocks your account until that&apos;s done — it
                isn&apos;t optional.
              </CardDescription>
            </CardHeader>

            {profile.consent_parent_email ? (
              <p className="text-sm text-ink-60 leading-relaxed">
                We have <span className="font-medium text-ink">{profile.consent_parent_email}</span>{" "}
                on file as your parent/guardian&apos;s email. An admin will reach out to them directly — check back
                here once that&apos;s done and log in again.
              </p>
            ) : (
              <ParentEmailForm accessToken={accessToken} />
            )}
          </>
        )}
      </Card>
    </main>
  );
}
