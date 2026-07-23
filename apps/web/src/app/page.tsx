export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center px-4 text-center">
      <h1 className="font-serif text-2xl">ConceptDNA</h1>
      <p className="mt-2 max-w-md text-sm text-ink-60">
        AI-powered performance intelligence for NEET aspirants.
      </p>
      <div className="mt-8 flex gap-4">
        <a href="/login" className="rounded bg-helix px-4 py-2 text-sm font-medium text-paper">
          Log in
        </a>
        <a
          href="/signup"
          className="rounded border border-ink-60/30 px-4 py-2 text-sm font-medium text-ink"
        >
          Sign up
        </a>
      </div>
    </main>
  );
}
