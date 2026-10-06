"use client";

import { useState } from "react";
import Image from "next/image";
import type {
  IntegrityReviewResolution,
  OptionUpdate,
  QuestionDetailResponse,
} from "@conceptdna/shared-types";
import {
  ApiError,
  approveQuestion,
  cropOptionImage,
  rejectQuestion,
  resolveIntegrityReview,
  submitQuestionForReview,
  updateQuestion,
} from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";
import SolutionContent from "@/components/content/SolutionContent";
import StructuredQuestionContent from "@/components/content/StructuredQuestionContent";
import OptionImageCropper from "@/components/admin/OptionImageCropper";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const DIFFICULTIES = ["easy", "medium", "hard"];

const inputClass =
  "w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix";

const STATUS_TONE = {
  draft: "neutral",
  extracted: "neutral",
  pending_review: "signal",
  approved: "helix",
  rejected: "neutral",
} as const;

// A step-4 vision-recovery DRAFT, written to metadata.pdf_ingest.vision_draft
// by scripts/write_step4_vision_drafts.py. Never the question's real content:
// a structurally-valid vision transcription can still be factually wrong on
// dense notation (proven non-deterministic on this data), so it is only ever
// a starting point a human verifies against the source image and saves
// through the normal PATCH.
type VisionDraft = {
  status: "suggested" | "flagged" | "unavailable";
  model?: string;
  guard_reason?: string | null;
  stem_text?: string;
  options?: { order_index: number; content: string }[];
};

function readVisionDraft(metadata: Record<string, unknown> | null): VisionDraft | null {
  const pdfIngest = metadata?.["pdf_ingest"];
  if (!pdfIngest || typeof pdfIngest !== "object") return null;
  const draft = (pdfIngest as Record<string, unknown>)["vision_draft"];
  if (!draft || typeof draft !== "object") return null;
  const d = draft as Record<string, unknown>;
  if (d.status !== "suggested" && d.status !== "flagged" && d.status !== "unavailable") return null;
  return d as VisionDraft;
}

// LOCAL_EXTRACTION_PIPELINE.md Phase 11 — app/ai_pipeline/local_extraction/
// persist.py writes this under extra["local_extraction"] for a question the
// local (non-Gemini) OCR/ML pipeline produced. Real, live data — not every
// question has it (extraction_model tells you which pipeline actually ran).
type LocalExtractionMeta = {
  pipeline_version: string;
  needs_review: boolean;
  is_duplicate: boolean;
  errors: { type: string; message: string; severity: string }[];
  confidence_breakdown: Record<string, number>;
  formulas: { latex: string }[];
  tables: { html: string; n_rows: number; n_cols: number }[];
  diagrams: { asset_url: string; ocr_text: string | null }[];
};

function readLocalExtractionMeta(metadata: Record<string, unknown> | null): LocalExtractionMeta | null {
  const meta = metadata?.["local_extraction"];
  if (!meta || typeof meta !== "object") return null;
  return meta as LocalExtractionMeta;
}

export default function QuestionEditor({
  accessToken,
  initial,
}: {
  accessToken: string;
  initial: QuestionDetailResponse;
}) {
  const [question, setQuestion] = useState(initial);
  const [stemText, setStemText] = useState(initial.stem_text ?? "");
  const [subject, setSubject] = useState(initial.subject ?? "");
  const [chapter, setChapter] = useState(initial.chapter ?? "");
  const [topic, setTopic] = useState(initial.topic ?? "");
  const [difficulty, setDifficulty] = useState(initial.difficulty ?? "");
  const [estimatedTime, setEstimatedTime] = useState(initial.estimated_time_seconds ?? 0);
  const [options, setOptions] = useState<OptionUpdate[]>(
    initial.options.map((o) => ({
      option_type: o.option_type,
      content: o.content,
      is_correct: o.is_correct,
      order_index: o.order_index,
      label: o.label,
    })),
  );
  const [explanationText, setExplanationText] = useState(initial.answer_key_notes?.explanation ?? "");
  const visionDraft = readVisionDraft(initial.metadata);
  const localExtraction = readLocalExtractionMeta(initial.metadata);
  const [draftApplied, setDraftApplied] = useState(false);

  function applyVisionDraft() {
    if (!visionDraft || visionDraft.status === "unavailable") return;
    if (typeof visionDraft.stem_text === "string") setStemText(visionDraft.stem_text);
    if (visionDraft.options?.length) {
      const byIndex = new Map(visionDraft.options.map((o) => [o.order_index, o.content]));
      setOptions((prev) => prev.map((o) => ({ ...o, content: byIndex.get(o.order_index) ?? o.content })));
    }
    setDraftApplied(true);
  }
  const [saving, setSaving] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [escalateNotes, setEscalateNotes] = useState("");
  const [croppingIndex, setCroppingIndex] = useState<number | null>(null);
  const [cropSaving, setCropSaving] = useState(false);
  const [cropError, setCropError] = useState<string | null>(null);

  function updateOption(index: number, patch: Partial<OptionUpdate>) {
    setOptions((prev) => prev.map((o, i) => (i === index ? { ...o, ...patch } : o)));
  }

  // question.options carries id/image_url — options (OptionUpdate[]) never
  // does, since it round-trips through the delete-and-recreate save path
  // where ids don't survive (see admin/router.py's update_question). Always
  // reads the live id off `question`, not a value captured at mount.
  async function handleCropConfirm(index: number, rect: { x: number; y: number; width: number; height: number }) {
    const optionId = question.options[index]?.id;
    if (!optionId) return;
    setCropSaving(true);
    setCropError(null);
    try {
      const updatedOption = await cropOptionImage(accessToken, question.id, optionId, rect);
      setQuestion((prev) => ({
        ...prev,
        options: prev.options.map((o) => (o.id === updatedOption.id ? updatedOption : o)),
      }));
      setCroppingIndex(null);
    } catch (err) {
      setCropError(err instanceof ApiError ? err.message : "Could not save this crop.");
    } finally {
      setCropSaving(false);
    }
  }

  function markCorrect(index: number) {
    setOptions((prev) => prev.map((o, i) => ({ ...o, is_correct: i === index })));
  }

  // Shared by handleSave/handleApprove and the integrity-review resolution
  // actions below. Takes an explicit `optionsOverride` rather than always
  // reading the `options` state, so a caller that just computed a new
  // options array (e.g. "correct to match explanation") can save it
  // immediately without waiting on a re-render — setOptions() is async, so
  // reading `options` right after calling it would still see the old value.
  async function saveQuestion(optionsOverride?: OptionUpdate[]) {
    const updated = await updateQuestion(accessToken, question.id, {
      stem_text: stemText,
      subject: subject || undefined,
      chapter: chapter || undefined,
      topic: topic || undefined,
      difficulty: difficulty || undefined,
      estimated_time_seconds: estimatedTime || undefined,
      options: optionsOverride ?? options,
      explanation: explanationText,
    });
    setQuestion(updated);
    return updated;
  }

  async function handleSave() {
    setError(null);
    setFieldError(null);
    setSaving(true);
    try {
      await saveQuestion();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save changes.");
    } finally {
      setSaving(false);
    }
  }

  async function handleApprove() {
    setError(null);
    setFieldError(null);
    setSaving(true);
    try {
      await saveQuestion();
      const approved = await approveQuestion(accessToken, question.id);
      setQuestion(approved);
    } catch (err) {
      if (err instanceof ApiError && err.field) {
        setFieldError(err.message);
      } else {
        setError(err instanceof Error ? err.message : "Could not approve.");
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleReject() {
    setError(null);
    setSaving(true);
    try {
      const rejected = await rejectQuestion(accessToken, question.id, {
        reason: rejectReason || undefined,
      });
      setQuestion(rejected);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reject.");
    } finally {
      setSaving(false);
    }
  }

  // AI Question Studio questions start extracted/draft — approve/reject
  // only make sense once a question is actually in the pending_review
  // queue (see app/admin/router.py's submit_question_for_review).
  const isPreReview = question.status === "extracted" || question.status === "draft";

  async function handleSubmitForReview() {
    setError(null);
    setSaving(true);
    try {
      await saveQuestion();
      const submitted = await submitQuestionForReview(accessToken, question.id);
      setQuestion(submitted);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit for review.");
    } finally {
      setSaving(false);
    }
  }

  // --- Answer-key integrity review resolution (scripts/question_bank_integrity_audit.py) ---
  // Never an automated rewrite: "corrected" reuses the exact same
  // options-update path handleSave uses (markCorrect + saveQuestion) —
  // there is no second way to change which option is correct.

  async function resolveWith(resolution: IntegrityReviewResolution, optionsOverride?: OptionUpdate[]) {
    setError(null);
    setResolving(true);
    try {
      await saveQuestion(optionsOverride);
      const resolved = await resolveIntegrityReview(accessToken, question.id, {
        resolution,
        notes: resolution === "escalated" ? escalateNotes || undefined : undefined,
      });
      setQuestion(resolved);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record this decision.");
    } finally {
      setResolving(false);
    }
  }

  function handleKeepStored() {
    void resolveWith("kept_stored");
  }

  function handleCorrectToExplanation() {
    const targetId = question.integrity_review?.explanation_detected_option_id;
    const targetIndex = initial.options.findIndex((o) => o.id === targetId);
    if (targetIndex === -1) {
      setError("Could not locate the explanation's option among the current options.");
      return;
    }
    const corrected = options.map((o, i) => ({ ...o, is_correct: i === targetIndex }));
    setOptions(corrected);
    void resolveWith("corrected", corrected);
  }

  function handleEscalate() {
    void resolveWith("escalated");
  }

  return (
    <div className="grid gap-8 md:grid-cols-2">
      <div>
        <div className="relative aspect-[3/4] w-full overflow-hidden rounded border border-ink-60/20 bg-ink-60/5">
          <Image src={question.image_url} alt="Question source page" fill className="object-contain" unoptimized />
        </div>
        <p className="mt-1 text-xs text-ink-60">Question source page</p>

        {question.figure_image_url && (
          <>
            <div className="relative mt-4 aspect-[4/3] w-full overflow-hidden rounded border border-ink-60/20 bg-white">
              <Image
                src={question.figure_image_url}
                alt="Question figure"
                fill
                className="object-contain"
                unoptimized
              />
            </div>
            <p className="mt-1 text-xs text-ink-60">
              Figure shown to students — detected automatically; check it matches this question
            </p>
          </>
        )}

        {question.solution_image_url && (
          <>
            <div className="relative mt-4 aspect-[3/4] w-full overflow-hidden rounded border border-ink-60/20 bg-ink-60/5">
              <Image
                src={question.solution_image_url}
                alt="Solution source page"
                fill
                className="object-contain"
                unoptimized
              />
            </div>
            <p className="mt-1 text-xs text-ink-60">
              Solution source page — the reference for a manual explanation fix
            </p>
          </>
        )}

        <div className="mt-4 rounded border border-ink-60/20 p-3 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-serif">Extraction &amp; classification</span>
            <Badge tone={STATUS_TONE[question.status]}>{question.status}</Badge>
          </div>
          <dl className="mt-2 space-y-1 text-ink-60">
            <Row label="Overall confidence" value={question.confidence_score?.toFixed(2) ?? "—"} />
            <Row label="Extraction confidence" value={question.extraction_confidence?.toFixed(2) ?? "—"} />
            <Row
              label="Classification confidence"
              value={question.classification_confidence?.toFixed(2) ?? "—"}
            />
            <Row label="Validation confidence" value={question.validation_confidence?.toFixed(2) ?? "—"} />
            <Row label="Answer key confidence" value={question.answer_key_confidence?.toFixed(2) ?? "—"} />
            <Row label="Priority review" value={question.needs_priority_review ? "yes" : "no"} />
            <Row label="Crop source" value={question.crop_source ?? "—"} />
            <Row label="Extraction model" value={question.extraction_model ?? "—"} />
            <Row label="Classification model" value={question.classification_model ?? "—"} />
            <Row label="Validation model" value={question.validation_model ?? "—"} />
            <Row label="Answer key model" value={question.answer_key_model ?? "—"} />
            {question.confidence_reasons.length > 0 && (
              <div>
                <span className="text-ink">Confidence reasons:</span>
                <ul className="ml-4 list-disc">
                  {question.confidence_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
            {question.uncertainty_notes && <Row label="Extraction notes" value={question.uncertainty_notes} />}
            {question.classification_uncertainty_notes && (
              <Row label="Classification notes" value={question.classification_uncertainty_notes} />
            )}
            {question.validation_notes && (
              <>
                {question.validation_notes.question_notes && (
                  <Row label="Validation: question" value={question.validation_notes.question_notes} />
                )}
                {question.validation_notes.classification_notes && (
                  <Row
                    label="Validation: classification"
                    value={question.validation_notes.classification_notes}
                  />
                )}
                {question.validation_notes.diagram_notes && (
                  <Row label="Validation: diagram" value={question.validation_notes.diagram_notes} />
                )}
              </>
            )}
            {question.answer_key_notes && (
              <div className="mt-2 border-t border-ink-60/20 pt-2">
                <span className="text-ink">
                  AI Answer Key{question.answer_key_notes.is_ambiguous && " — flagged ambiguous"}:
                </span>
                <p className="mt-1">{question.answer_key_notes.explanation}</p>
                {question.answer_key_notes.reasoning && (
                  <p className="mt-1 text-xs">{question.answer_key_notes.reasoning}</p>
                )}
              </div>
            )}
          </dl>
        </div>

        {localExtraction && (
          <div className="mt-4 rounded border border-ink-60/20 p-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-serif">Local extraction (OCR/ML pipeline)</span>
              <div className="flex items-center gap-2">
                {localExtraction.is_duplicate && <Badge tone="signal">duplicate</Badge>}
                <Badge tone={localExtraction.needs_review ? "signal" : "helix"}>
                  {localExtraction.needs_review ? "flagged" : "validated"}
                </Badge>
              </div>
            </div>

            <dl className="mt-2 space-y-1 text-ink-60">
              <Row label="Pipeline version" value={localExtraction.pipeline_version} />
              {Object.entries(localExtraction.confidence_breakdown).map(([key, value]) => (
                <Row key={key} label={`${key} confidence`} value={value.toFixed(2)} />
              ))}
            </dl>

            {localExtraction.errors.length > 0 && (
              <div className="mt-2 border-t border-ink-60/20 pt-2">
                <span className="text-ink">Extraction errors:</span>
                <ul className="ml-4 list-disc">
                  {localExtraction.errors.map((e, i) => (
                    <li key={i} className={e.severity === "error" ? "text-signal" : ""}>
                      {e.message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {localExtraction.formulas.length > 0 && (
              <div className="mt-2 border-t border-ink-60/20 pt-2">
                <span className="text-ink">Formulas detected on this question:</span>
                <ul className="mt-1 space-y-1">
                  {localExtraction.formulas.map((f, i) => (
                    <li key={i}>
                      <QuestionContent text={f.latex} className="text-sm text-ink" />
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {localExtraction.tables.map((t, i) => (
              <div key={i} className="mt-2 border-t border-ink-60/20 pt-2">
                <span className="text-ink">
                  Table ({t.n_rows}×{t.n_cols}):
                </span>
                {/* Server-escaped in table_processor.py before this HTML is
                    ever built — the cell text is real OCR output (untrusted
                    input), never admin-authored markup. */}
                <div
                  className="local-extraction-table mt-1 overflow-x-auto text-xs"
                  dangerouslySetInnerHTML={{ __html: t.html }}
                />
              </div>
            ))}

            {localExtraction.diagrams.map((d, i) => (
              <div key={i} className="mt-2 border-t border-ink-60/20 pt-2">
                <span className="text-ink">Diagram:</span>
                <div className="relative mt-1 h-32 w-full overflow-hidden rounded border border-ink-60/20 bg-paper">
                  <Image src={d.asset_url} alt={d.ocr_text ?? "Extracted diagram"} fill className="object-contain" unoptimized />
                </div>
                {d.ocr_text && <p className="mt-1 text-xs text-ink-60">Text on diagram: {d.ocr_text}</p>}
              </div>
            ))}
          </div>
        )}

        {visionDraft && (
          <div className="mt-4 rounded border border-signal/40 bg-signal/5 p-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-serif">Vision recovery draft</span>
              <Badge tone={visionDraft.status === "suggested" ? "signal" : "neutral"}>
                {visionDraft.status}
              </Badge>
            </div>
            <p className="mt-2 text-xs text-ink-60">
              An automated re-read of this question from the source image. <strong>Unverified.</strong>{" "}
              A transcription can be fluent and structurally valid and still be factually wrong on
              dense notation — check every symbol, exponent and sign against the source image on the
              left before saving.
            </p>
            {visionDraft.guard_reason && (
              <p className="mt-1 text-xs text-signal">Guard flag: {visionDraft.guard_reason}</p>
            )}

            {visionDraft.status === "unavailable" ? (
              <p className="mt-2 text-xs text-ink">
                No draft could be generated — transcribe the question directly from the source image.
              </p>
            ) : (
              <>
                <div className="mt-3 border-t border-ink-60/20 pt-2">
                  <span className="text-xs text-ink-60">Draft stem</span>
                  {visionDraft.stem_text && (
                    <QuestionContent text={visionDraft.stem_text} className="mt-1 block text-sm text-ink" />
                  )}
                </div>
                <ol className="mt-2 space-y-1">
                  {(visionDraft.options ?? []).map((o) => (
                    <li key={o.order_index} className="text-sm text-ink">
                      <span className="text-ink-60">({o.order_index}) </span>
                      <OptionContent text={o.content} />
                    </li>
                  ))}
                </ol>
                <Button
                  variant="secondary"
                  className="mt-3"
                  onClick={applyVisionDraft}
                  disabled={draftApplied}
                >
                  {draftApplied ? "Applied to form — now verify & edit" : "Apply draft to form"}
                </Button>
              </>
            )}
          </div>
        )}

        {question.integrity_review && (
          <div className="mt-4 rounded border border-signal/40 bg-signal/5 p-3 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-serif">Answer-key integrity review</span>
              <div className="flex items-center gap-2">
                <Badge tone={question.integrity_review.severity === "CRITICAL" ? "signal" : "neutral"}>
                  {question.integrity_review.severity}
                </Badge>
                <Badge tone={question.integrity_review.status === "flagged" ? "signal" : "helix"}>
                  {question.integrity_review.status}
                </Badge>
              </div>
            </div>

            <p className="mt-2 text-xs text-ink-60">
              The stored answer key disagrees with the AI-generated explanation. This does not
              say which side is right — read both below and decide.
            </p>

            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div className="rounded border border-ink-60/20 bg-paper p-2">
                <div className="text-[10px] uppercase tracking-wide text-ink-60">Stored answer</div>
                <OptionContent
                  text={question.integrity_review.stored_correct_option_text}
                  className="mt-1 block text-sm text-ink"
                />
              </div>
              <div className="rounded border border-ink-60/20 bg-paper p-2">
                <div className="text-[10px] uppercase tracking-wide text-ink-60">
                  Explanation concludes
                </div>
                {question.integrity_review.explanation_detected_option_text ? (
                  <OptionContent
                    text={question.integrity_review.explanation_detected_option_text}
                    className="mt-1 block text-sm text-ink"
                  />
                ) : (
                  <span className="mt-1 block text-sm text-ink-60">unclear</span>
                )}
              </div>
            </div>

            {question.integrity_review.reason && (
              <p className="mt-2 text-xs text-ink-60">{question.integrity_review.reason}</p>
            )}
            {question.integrity_review.source_paper && (
              <p className="mt-1 text-xs text-ink-60">
                Source: {question.integrity_review.source_paper}
              </p>
            )}

            <label className="mt-3 block text-xs text-ink-60">
              Explanation (student-facing — edit if it needs correcting)
              <textarea
                value={explanationText}
                onChange={(e) => setExplanationText(e.target.value)}
                rows={4}
                className={`${inputClass} mt-1`}
              />
            </label>
            {explanationText && (
              <div className="mt-1.5 rounded border border-ink-60/15 bg-paper px-3 py-2">
                <div className="text-[10px] uppercase tracking-wide text-ink-60">Preview</div>
                <SolutionContent text={explanationText} className="mt-1" />
              </div>
            )}

            {question.integrity_review.status === "flagged" ? (
              <>
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button variant="secondary" size="sm" onClick={handleKeepStored} loading={resolving}>
                    Keep stored answer
                  </Button>
                  <Button variant="primary" size="sm" onClick={handleCorrectToExplanation} loading={resolving}>
                    Correct to match explanation
                  </Button>
                </div>
                <label className="mt-3 block text-xs text-ink-60">
                  Escalation notes (optional)
                  <input
                    value={escalateNotes}
                    onChange={(e) => setEscalateNotes(e.target.value)}
                    className={`${inputClass} mt-1`}
                    placeholder="e.g. neither side looks right, needs a subject-matter review"
                  />
                </label>
                <Button variant="ghost" size="sm" onClick={handleEscalate} loading={resolving} className="mt-2">
                  Escalate
                </Button>
              </>
            ) : (
              <p className="mt-3 text-xs text-ink-60">
                Resolved as <span className="text-ink">{question.integrity_review.resolution}</span> by{" "}
                {question.integrity_review.resolved_by_email} on{" "}
                {question.integrity_review.resolved_at &&
                  new Date(question.integrity_review.resolved_at).toLocaleString("en-US")}
                {question.integrity_review.resolution_notes && (
                  <> — {question.integrity_review.resolution_notes}</>
                )}
              </p>
            )}
          </div>
        )}
      </div>

      <div>
        <label className="block text-sm text-ink-60">Question text</label>
        <textarea
          value={stemText}
          onChange={(e) => setStemText(e.target.value)}
          rows={4}
          className={`${inputClass} mt-1`}
        />
        {stemText && (
          <div className="mt-1.5 rounded border border-ink-60/15 bg-ink-60/5 px-3 py-2">
            <div className="text-[10px] uppercase tracking-wide text-ink-60">Preview</div>
            {/* intro_text (present only alongside structured_content) so the
                content the table/blocks below already show isn't repeated
                here too. Reflects the ORIGINAL stem_text's structure, not
                live edits — a preview convenience, not the editable source
                (the textarea above always binds to the real, full stemText). */}
            <QuestionContent
              text={question.intro_text ?? stemText}
              className="mt-1 block text-sm text-ink"
            />
          </div>
        )}

        {/* Structured-question-content initiative, Phase 4: read-only
            preview of question.structured_content (Phase 2/3's canonical
            column) — editing it isn't built yet, this is visibility only. */}
        <StructuredQuestionContent
          questionType={question.question_type}
          structuredContent={question.structured_content}
          className="mt-1.5"
        />

        <div className="mt-4 grid grid-cols-2 gap-3">
          <label className="block text-sm text-ink-60">
            Subject
            <select value={subject} onChange={(e) => setSubject(e.target.value)} className={`${inputClass} mt-1`}>
              <option value="">—</option>
              {SUBJECTS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm text-ink-60">
            Difficulty
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className={`${inputClass} mt-1`}
            >
              <option value="">—</option>
              {DIFFICULTIES.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm text-ink-60">
            Chapter
            <input value={chapter} onChange={(e) => setChapter(e.target.value)} className={`${inputClass} mt-1`} />
          </label>
          <label className="block text-sm text-ink-60">
            Topic
            <input value={topic} onChange={(e) => setTopic(e.target.value)} className={`${inputClass} mt-1`} />
          </label>
          <label className="block text-sm text-ink-60">
            Estimated time (s)
            <input
              type="number"
              min={1}
              value={estimatedTime}
              onChange={(e) => setEstimatedTime(Number(e.target.value))}
              className={`${inputClass} mt-1`}
            />
          </label>
        </div>

        <div className="mt-6">
          <span className="text-sm text-ink-60">
            Options (select the correct one before approving)
          </span>
          <ul className="mt-2 space-y-2">
            {options.map((opt, i) => (
              <li key={i} className="flex items-start gap-2">
                <input
                  type="radio"
                  name="correct-option"
                  checked={opt.is_correct}
                  onChange={() => markCorrect(i)}
                  className="mt-2"
                />
                <div className="flex-1">
                  {opt.option_type === "image" && (
                    <div className="mb-2 rounded border border-ink-60/15 bg-paper-card p-2">
                      <div className="text-[11px] text-ink-60 mb-1.5">
                        {question.options[i]?.image_url
                          ? "Cropped asset — content below is the AI description, kept as a fallback/alt text."
                          : "Not cropped yet — content below is only an AI-written description, not the real graphic."}
                      </div>
                      {question.options[i]?.image_url && (
                        <div className="relative mb-2 h-32 w-full overflow-hidden rounded border border-ink-60/20 bg-paper">
                          <Image
                            src={question.options[i].image_url as string}
                            alt={`Option ${i + 1} cropped asset`}
                            fill
                            className="object-contain"
                            unoptimized
                          />
                        </div>
                      )}
                      {croppingIndex === i ? (
                        <>
                          <OptionImageCropper
                            sourceImageUrl={question.image_url}
                            confirming={cropSaving}
                            onConfirm={(rect) => void handleCropConfirm(i, rect)}
                            onCancel={() => setCroppingIndex(null)}
                          />
                          {cropError && <p className="mt-1.5 text-xs text-signal">{cropError}</p>}
                        </>
                      ) : (
                        <Button
                          type="button"
                          variant="secondary"
                          size="xs"
                          onClick={() => {
                            setCropError(null);
                            setCroppingIndex(i);
                          }}
                        >
                          {question.options[i]?.image_url ? "Re-crop" : "Crop from source →"}
                        </Button>
                      )}
                    </div>
                  )}
                  <textarea
                    value={opt.content}
                    onChange={(e) => updateOption(i, { content: e.target.value })}
                    rows={opt.option_type === "text" ? 1 : 2}
                    className={inputClass}
                  />
                  {opt.content && (
                    <OptionContent
                      text={opt.content}
                      className="mt-1 block text-sm text-ink-60 italic"
                    />
                  )}
                </div>
              </li>
            ))}
          </ul>
          {fieldError && <p className="mt-2 text-sm text-signal">{fieldError}</p>}
        </div>

        {error && <p className="mt-4 text-sm text-signal">{error}</p>}

        <label className="mt-6 block text-sm text-ink-60">
          Rejection reason (optional, used only if you reject)
          <input
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            className={`${inputClass} mt-1`}
          />
        </label>

        <div className="mt-4 flex gap-3">
          <Button variant="secondary" onClick={handleSave} loading={saving}>
            Save changes
          </Button>
          {isPreReview ? (
            <Button variant="primary" onClick={handleSubmitForReview} loading={saving}>
              Submit for Review
            </Button>
          ) : (
            <>
              <Button variant="primary" onClick={handleApprove} loading={saving}>
                Approve
              </Button>
              <Button variant="danger" onClick={handleReject} loading={saving}>
                Reject
              </Button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <span>{label}</span>
      <span className="text-ink">{value}</span>
    </div>
  );
}
