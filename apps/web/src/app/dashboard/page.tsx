import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { getMe } from "@/lib/api";
import SignOutButton from "./sign-out-button";

export default async function DashboardPage() {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    redirect("/login");
  }

  const profile = await getMe(session.access_token);

  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between">
        <h1 className="font-serif text-xl">ConceptDNA</h1>
        <SignOutButton />
      </div>

      <p className="mt-6 text-sm text-ink-60">
        Signed in as <span className="text-ink">{profile.full_name}</span> —{" "}
        {profile.role === "admin" ? "Admin" : "Student"}.
      </p>

      {profile.role === "student" && profile.is_minor && profile.consent_status !== "verified" && (
        <div className="mt-6 rounded border border-signal/40 bg-signal/10 px-4 py-3 text-sm">
          Parental consent verification is pending. Further data collection beyond
          this signup form is on hold until it clears.
        </div>
      )}

      {profile.role === "admin" ? (
        <p className="mt-6 text-sm text-ink-60">
          No question bank uploads yet — the ingestion pipeline is Phase 2.
        </p>
      ) : (
        <p className="mt-6 text-sm text-ink-60">
          The question bank is empty — there is nothing to practice yet.
        </p>
      )}
    </main>
  );
}
