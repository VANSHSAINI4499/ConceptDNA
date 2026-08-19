import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listFailedJobs, listUploads } from "@/lib/api";
import Badge from "@/components/Badge";
import { Card } from "@/components/Card";
import { AlertTriangleIcon } from "@/components/Icons";

export default async function FailedJobsPage() {
  const { accessToken } = await requireAdmin();

  const [jobs, uploads] = await Promise.all([
    listFailedJobs(accessToken),
    listUploads(accessToken),
  ]);
  const filenameByUploadId = new Map(uploads.map((u) => [u.id, u.filename]));

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
      <div className="flex items-center gap-3 mb-1">
        <AlertTriangleIcon size={20} className="text-signal" />
        <h1 className="font-serif text-xl text-ink">Failed Extraction Jobs</h1>
      </div>
      <p className="text-sm text-ink-60">
        Every extraction job that ended in <code className="font-mono text-xs">failed</code>, most recent first.
        Required visibility per Rules.md — Celery failures must surface here, not just sit in a log.
      </p>

      <div className="mt-8 space-y-4">
        {jobs.length === 0 && (
          <Card>
            <p className="text-sm text-ink-60">No failed extraction jobs right now.</p>
          </Card>
        )}

        {jobs.map((job) => (
          <Card key={job.id}>
            <div className="flex items-start justify-between gap-4 flex-wrap">
              <div className="min-w-0">
                <Link
                  href={`/admin/uploads/${job.upload_id}`}
                  className="text-sm font-medium text-helix underline truncate"
                >
                  {filenameByUploadId.get(job.upload_id) ?? job.upload_id}
                </Link>
                <div className="mt-1 flex items-center gap-3 text-xs text-ink-60 font-mono">
                  <Badge tone="signal">failed</Badge>
                  <span>
                    {job.pages_done}/{job.pages_total ?? "?"} pages done
                  </span>
                  <span>{job.pages_failed} page(s) failed</span>
                  <span>{job.questions_extracted} question(s) extracted</span>
                </div>
              </div>
              <span className="text-xs text-ink-60 font-mono shrink-0">
                {job.finished_at ? new Date(job.finished_at).toLocaleString("en-US") : "—"}
              </span>
            </div>

            {job.error_message && (
              <p className="mt-3 text-sm text-signal font-mono break-words">{job.error_message}</p>
            )}

            {job.failed_pages.length > 0 && (
              <div className="mt-3 border-t border-ink-60/10 pt-3">
                <p className="text-xs font-medium text-ink-60 mb-2">Failed pages</p>
                <ul className="space-y-1">
                  {job.failed_pages.map((p) => (
                    <li key={p.page_number} className="text-xs text-ink-60 font-mono">
                      p.{p.page_number} · {p.attempts} attempt(s) · {p.error}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Card>
        ))}
      </div>
    </main>
  );
}
