import Link from "next/link";
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { completeSignup, getMeOrNull } from "@/lib/api";
import SignOutButton from "./sign-out-button";

export default async function DashboardPage() {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session) {
    redirect("/login");
  }

  let profile = await getMeOrNull(session.access_token);

  if (!profile) {
    // First login after email confirmation happened out-of-band — the
    // profile was never created at signup time (no session existed then).
    // Finish it now from the user_metadata captured at signup.
    const {
      data: { user },
    } = await supabase.auth.getUser();
    const metadata = (user?.user_metadata ?? {}) as {
      full_name?: string;
      date_of_birth?: string;
    };
    profile = await completeSignup(session.access_token, {
      full_name: metadata.full_name ?? "",
      date_of_birth: metadata.date_of_birth ?? "",
    });
  }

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
          <a href="/admin" className="text-helix underline">
            Go to Admin →
          </a>
        </p>
      ) : (
        <p className="mt-6 text-sm text-ink-60">
          <Link href="/student" className="text-helix underline">
            Go to Student Portal →
          </Link>
        </p>
      )}
    </main>
  );
}
