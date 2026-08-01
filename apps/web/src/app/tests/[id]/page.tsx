import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getTest, startAttempt } from "@/lib/api";
import TestTaking from "./test-taking";

export default async function TestTakingPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { accessToken } = await requireStudent();
  const test = await getTest(accessToken, id);

  if (test.status === "submitted") {
    redirect(`/tests/${id}/result`);
  }

  const attempt = await startAttempt(accessToken, id);

  return <TestTaking accessToken={accessToken} test={test} attemptId={attempt.id} />;
}
