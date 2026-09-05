import Link from "next/link";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/require-admin";
import {
  ApiError,
  getUpload,
  listAnswerKeyJobs,
  listClassificationJobs,
  listUnifiedJobs,
  listValidationJobs,
} from "@/lib/api";
import Badge from "@/components/Badge";
import QuestionsTable from "@/components/QuestionsTable";
import AnswerKeyPanel from "./answer-key-panel";
import ClassificationPanel from "./classification-panel";
import UnifiedPanel from "./unified-panel";
import ValidationPanel from "./validation-panel";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

const JOB_STATUS_TONE = {
  queued: "neutral",
  running: "signal",
  paused: "signal",
  succeeded: "helix",
  failed: "signal",
  cancelled: "neutral",
} as const;

export default async function UploadDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { accessToken } = await requireAdmin();

  let upload;
  try {
    upload = await getUpload(accessToken, id);
  } catch (err) {
    if (err instanceof ApiError) notFound();
    throw err;
  }

  const classificationJobs = await listClassificationJobs(accessToken, id);
  const answerKeyJobs = await listAnswerKeyJobs(accessToken, id);
  const validationJobs = await listValidationJobs(accessToken, id);
  const unifiedJobs = await listUnifiedJobs(accessToken, id);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <Link href="/admin/uploads" className="text-sm text-helix underline">
        ← Uploads
      </Link>

      <div className="mt-4 flex items-center justify-between">
        <h1 className="font-serif text-xl">{upload.filename}</h1>
        <Badge tone={STATUS_TONE[upload.status]}>{upload.status}</Badge>
      </div>
      <p className="mt-1 text-sm text-ink-60">
        {upload.page_count ?? "?"} pages · uploaded {new Date(upload.created_at).toLocaleString("en-US")}
      </p>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Extraction</h2>
        {upload.jobs.length === 0 && <p className="mt-2 text-sm text-ink-60">No extraction jobs.</p>}
        <ul className="mt-3 space-y-2 text-sm">
          {upload.jobs.map((j) => (
            <li key={j.id} className="rounded border border-ink-60/20 px-3 py-2">
              <div className="flex items-center justify-between">
                <Badge tone={JOB_STATUS_TONE[j.status]}>{j.status}</Badge>
                <span className="font-mono text-ink-60">
                  {j.pages_done}/{j.pages_total ?? "?"} pages
                </span>
              </div>
              <div className="mt-1 text-ink-60">
                {j.questions_extracted} question(s) extracted
                {j.pages_failed > 0 && ` · ${j.pages_failed} page(s) failed`}
              </div>
              {j.error_message && <div className="mt-1 text-signal">{j.error_message}</div>}
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Unified AI Processing</h2>
        <p className="mt-1 text-sm text-ink-60">
          Classifies, answers, and self-validates each question in one call — replaces the three
          sections below for questions it processes. Currently running side by side with the
          legacy pipeline for verification.
        </p>
        <div className="mt-3">
          <UnifiedPanel accessToken={accessToken} uploadId={id} initialJobs={unifiedJobs} />
        </div>
      </section>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Classification</h2>
        <div className="mt-3">
          <ClassificationPanel accessToken={accessToken} uploadId={id} initialJobs={classificationJobs} />
        </div>
      </section>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Answer Key Generation</h2>
        <div className="mt-3">
          <AnswerKeyPanel accessToken={accessToken} uploadId={id} initialJobs={answerKeyJobs} />
        </div>
      </section>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Validation</h2>
        <div className="mt-3">
          <ValidationPanel accessToken={accessToken} uploadId={id} initialJobs={validationJobs} />
        </div>
      </section>

      <section className="mt-8">
        <h2 className="font-serif text-lg">Questions</h2>
        <div className="mt-3">
          <QuestionsTable accessToken={accessToken} filters={{ upload_id: id }} />
        </div>
      </section>
    </main>
  );
}
