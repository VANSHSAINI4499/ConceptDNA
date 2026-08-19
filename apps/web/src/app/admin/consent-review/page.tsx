import { requireAdmin } from "@/lib/require-admin";
import { listPendingConsent } from "@/lib/api";
import { ShieldCheckIcon } from "@/components/Icons";
import ConsentReviewTable from "./consent-review-table";

export default async function ConsentReviewPage() {
  const { accessToken } = await requireAdmin();
  const items = await listPendingConsent(accessToken);

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
      <div className="flex items-center gap-3 mb-1">
        <ShieldCheckIcon size={20} className="text-helix" />
        <h1 className="font-serif text-xl text-ink">Parental Consent Review</h1>
      </div>
      <p className="text-sm text-ink-60 max-w-2xl">
        Every account declared under 18, required by Rules.md before any data beyond the signup form is collected.
        No email provider is wired up yet — generate a link below and relay it to the parent yourself (call,
        WhatsApp, email).
      </p>

      <div className="mt-8">
        <ConsentReviewTable accessToken={accessToken} initialItems={items} />
      </div>
    </main>
  );
}
