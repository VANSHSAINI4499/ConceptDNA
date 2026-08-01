import { requireStudent } from "@/lib/require-student";
import TestSetup from "./test-setup";

export default async function NewTestPage() {
  const { accessToken } = await requireStudent();
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl">Start a test</h1>
      <div className="mt-8">
        <TestSetup accessToken={accessToken} />
      </div>
    </main>
  );
}
