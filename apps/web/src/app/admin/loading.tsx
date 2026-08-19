import { LoadingPage } from "@/components/Loading";

export default function AdminLoading() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-10">
      <LoadingPage message="Loading admin panel…" />
    </main>
  );
}
