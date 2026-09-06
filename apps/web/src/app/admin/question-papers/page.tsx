import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listQuestionPaperIngestionJobs } from "@/lib/api";
import QuestionPaperUploadForm from "./question-paper-upload-form";
import JobHistory from "./job-history";

export default async function QuestionPapersPage() {
  const { accessToken } = await requireAdmin();
  const jobs = await listQuestionPaperIngestionJobs(accessToken);

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <Link href="/admin" className="text-sm text-helix underline">
        ← Admin
      </Link>

      <h1 className="mt-4 font-serif text-xl">Upload question paper + answer key</h1>
      <p className="mt-1 text-sm text-ink-60">
        Upload a question-paper PDF together with its matching answer-key/solutions PDF. The two
        are cross-checked and paired automatically for accurate answer mapping, then run through
        extraction, mapping, classification, and validation — no further clicks needed.
      </p>

      <div className="mt-8">
        <QuestionPaperUploadForm accessToken={accessToken} />
      </div>

      <div className="mt-10">
        <JobHistory initialJobs={jobs} accessToken={accessToken} />
      </div>
    </main>
  );
}
