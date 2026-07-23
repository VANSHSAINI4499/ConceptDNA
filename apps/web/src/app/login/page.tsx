"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase/client";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    const supabase = createClient();
    const { error: signInError } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (signInError) {
      setError(signInError.message);
      setSubmitting(false);
      return;
    }

    router.push("/dashboard");
    router.refresh();
  }

  return (
    <main className="flex flex-1 items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        <h1 className="font-serif text-xl">Log in</h1>
        <p className="mt-1 text-sm text-ink-60">Student and Admin use the same login.</p>

        <form onSubmit={handleSubmit} className="mt-8 space-y-4">
          <label className="block">
            <span className="text-sm text-ink-60">Email</span>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            />
          </label>

          <label className="block">
            <span className="text-sm text-ink-60">Password</span>
            <input
              required
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            />
          </label>

          {error && <p className="text-sm text-signal">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded bg-helix py-2 text-sm font-medium text-paper disabled:opacity-60"
          >
            {submitting ? "Logging in…" : "Log in"}
          </button>
        </form>

        <p className="mt-6 text-sm text-ink-60">
          Need an account?{" "}
          <a href="/signup" className="text-helix underline">
            Sign up
          </a>
        </p>
      </div>
    </main>
  );
}
