import Link from "next/link";
import Button from "@/components/Button";
import { SearchIcon } from "@/components/Icons";

export default function NotFound() {
  return (
    <main className="min-h-screen bg-paper flex flex-col items-center justify-center px-4 py-16 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-helix/10 text-helix mb-6">
        <SearchIcon size={28} />
      </div>
      <h1 className="font-serif text-2xl font-semibold text-ink">Page not found</h1>
      <p className="mt-2 max-w-sm text-sm text-ink-60 leading-relaxed">
        There&apos;s nothing at this address. It may have moved, or the link was typed wrong.
      </p>
      <div className="mt-8 flex items-center gap-3">
        <Link href="/">
          <Button size="md">Go to homepage</Button>
        </Link>
        <Link href="/login">
          <Button variant="secondary" size="md">
            Log in
          </Button>
        </Link>
      </div>
    </main>
  );
}
