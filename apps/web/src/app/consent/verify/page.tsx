import { ApiError, getConsentInfo } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import { ShieldCheckIcon, AlertTriangleIcon } from "@/components/Icons";
import ConsentVerifyClient from "./consent-verify-client";

export default async function ConsentVerifyPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;

  if (!token) {
    return (
      <ErrorCard
        title="Missing verification link"
        message="This page needs a verification token — open the link exactly as it was sent to you, without editing the URL."
      />
    );
  }

  let info;
  try {
    info = await getConsentInfo(token);
  } catch (err) {
    return (
      <ErrorCard
        title="This link isn't valid"
        message={
          err instanceof ApiError
            ? err.message
            : "This verification link is invalid or has expired. Ask the school to send a new one."
        }
      />
    );
  }

  return (
    <main className="min-h-screen bg-paper flex items-center justify-center px-4 py-16">
      <Card className="max-w-md w-full">
        <CardHeader>
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-helix/10 text-helix mb-2">
            <ShieldCheckIcon size={22} />
          </div>
          <CardTitle>Parental Consent — ConceptDNA</CardTitle>
          <CardDescription>
            India&apos;s Digital Personal Data Protection (DPDP) Act requires verifiable parental consent before we
            can collect performance data from a student under 18.
          </CardDescription>
        </CardHeader>
        <ConsentVerifyClient token={token} studentName={info.student_name} studentEmail={info.student_email} />
      </Card>
    </main>
  );
}

function ErrorCard({ title, message }: { title: string; message: string }) {
  return (
    <main className="min-h-screen bg-paper flex items-center justify-center px-4 py-16">
      <Card className="max-w-md w-full text-center">
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-signal/10 text-signal mb-3 mx-auto">
          <AlertTriangleIcon size={22} />
        </div>
        <h1 className="font-serif text-lg font-semibold text-ink">{title}</h1>
        <p className="mt-2 text-sm text-ink-60 leading-relaxed">{message}</p>
      </Card>
    </main>
  );
}
