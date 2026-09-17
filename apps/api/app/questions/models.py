import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

# Polymorphic question schema — see Architecture.md "Question / option schema".
QUESTION_TYPES = (
    "single_correct",
    "assertion_reason",
    "statement_pair",
    "match_following",
    "multi_statement_count",
    "multi_part_numerical",
    "image_dependent",
)
OPTION_TYPES = ("text", "image", "latex")
# Never auto-published — see Rules.md. Students may only ever be served
# "approved" — that gate is unchanged by adding "extracted"/"draft" below
# (ADMIN_PANEL_BUILD.md Phase 5, admin-decided scoping: these are new
# PRE-review states for AI Question Studio only, ahead of pending_review;
# nothing about the approve/reject/bulk-approve pipeline changes).
QUESTION_STATUSES = ("draft", "extracted", "pending_review", "approved", "rejected")
# "Not flagged" must never mean "verified" (see the integrity-architecture
# audit in Memory.md) — every question starts unverified and stays that way
# until an independent solver + deterministic/AI verifier positively confirm
# it. needs_review/failed are terminal states requiring a human, not silent
# fall-through states.
VERIFICATION_STATUSES = ("unverified", "verifying", "verified", "needs_review", "failed")
# Product-facing classification only — never a source-organization concept
# like milestone/phase (see QUESTION-BANK-PIPELINE-PLAN.md §0). Postgres enum
# type name is "academic_standard", deliberately not "standard", to avoid
# reading like the unrelated pre-existing "standard" value on
# profiles.theme_preference — same column name the plan specifies, less
# ambiguous type name.
STANDARDS = ("11th", "12th", "dropper")


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_type: Mapped[str] = mapped_column(Enum(*QUESTION_TYPES, name="question_type"), nullable=False)
    subject: Mapped[str | None] = mapped_column(String, nullable=True)
    chapter: Mapped[str | None] = mapped_column(String, nullable=True)
    topic: Mapped[str | None] = mapped_column(String, nullable=True)
    difficulty: Mapped[str | None] = mapped_column(String, nullable=True)
    estimated_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stem_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Source page-image crop — always persisted, per Architecture.md. Not
    # nullable: vision-first extraction has no path that produces a question
    # without one.
    source_page_image_url: Mapped[str] = mapped_column(String, nullable=False)
    # The overall confidence — min() of whichever of the three below exist so
    # far (app/ai_pipeline/confidence.py's compute_overall_confidence). Kept
    # as the one field the review queue sorts/gates on (existing index,
    # existing threshold) even though it's now a composite, not a single
    # score — see Memory.md for why this wasn't renamed.
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    extraction_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    classification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_key_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*QUESTION_STATUSES, name="question_status"), nullable=False, default="pending_review"
    )
    # Independent answer-key verification (solver + deterministic + AI
    # verifier — app/ai_pipeline/verification_service.py). Deliberately
    # separate from `status`: approval is an Admin content-quality signoff,
    # verification is an automated correctness signoff — a question needs
    # BOTH, and this column is what makes "not yet checked" visibly distinct
    # from "checked and fine" instead of collapsing into one implicit PASS.
    verification_status: Mapped[str] = mapped_column(
        Enum(*VERIFICATION_STATUSES, name="verification_status"), nullable=False, default="unverified"
    )
    verification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # e.g. "integrity-v1" — lets a future engine change ("integrity-v2")
    # selectively reprocess only questions verified by an older version,
    # without touching this JSON-buried in `extra`.
    verification_version: Mapped[str | None] = mapped_column(String, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Reserved for future use (see Architecture.md) — nullable now, populated
    # by a later phase's classification pass.
    bloom_taxonomy: Mapped[str | None] = mapped_column(String, nullable=True)
    ncert_mapping: Mapped[str | None] = mapped_column(String, nullable=True)
    # --- Provenance (Phase 2) ---
    # Nullable because a question may be authored manually rather than
    # extracted from a PDF.
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="CASCADE"), nullable=True
    )
    source_page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Question number as printed on the paper (1..180) — distinct from any
    # internal ordering, and a high-confidence anchor per Architecture.md.
    source_question_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Which model produced this extraction. Recorded because the model tier
    # will change over time and re-review needs to know what produced it.
    extraction_model: Mapped[str | None] = mapped_column(String, nullable=True)
    # Type-specific structured data that doesn't fit the common columns above
    # (e.g. match_following's List-I/List-II pairs, assertion/reason parts).
    extra: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    # Structured-question-content initiative, Phase 1 (migration 0049).
    # Distinct from `extra` above: `extra` is pipeline/admin bookkeeping
    # (confidence breakdowns, review reasons, provenance); this is
    # *student-facing content* for a question whose type needs more than
    # stem_text + options — e.g. match_following's {"list_i": {...},
    # "list_ii": {...}}. NULL for every question until Phase 3 backfills it;
    # nothing reads or writes it yet.
    structured_content: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # --- New question-bank pipeline (QUESTION-BANK-PIPELINE-PLAN.md) ---
    # Nullable at the DB level deliberately: the existing 1,811 questions have
    # no standard and backfilling one would be fabricating data the plan's
    # own §0 forbids ("never a silent guess"). The new ingestion pipeline
    # enforces this as required before persisting a question it produces
    # (§5 check 5) — same nullable-now/admin-backfillable pattern already
    # applied to Profile.standard below, deliberately kept consistent.
    standard: Mapped[str | None] = mapped_column(
        Enum(*STANDARDS, name="academic_standard"), nullable=True
    )
    # As printed on the source paper (1..180 typically) — not globally
    # unique, only unique within source_document_id. The deterministic
    # question<->answer<->explanation mapping key per the plan; distinct from
    # source_question_number above, which is the old vision-pipeline's own
    # provenance field and is left untouched.
    question_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Hash of normalized (question_text + options), for content-level
    # duplicate detection (plan §6). Plain index only for now — whether a
    # match should be globally unique or scoped is a Phase 6 validation
    # decision, not a schema one.
    fingerprint: Mapped[str | None] = mapped_column(String, nullable=True)
    # New-pipeline provenance, parallel to (not replacing) upload_id above.
    # SET NULL, not CASCADE like upload_id: an audit-trail row being removed
    # must never take a real, possibly-approved question with it.
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    answer_mapping_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # --- Question Bank (ADMIN_PANEL_BUILD.md Phase 6) ---
    # Soft-retirement only — never DELETE (Rules.md). Excluded from *new*
    # test generation (Phase 7); a test that already references a retired
    # question is untouched. The old ~1,814-question bank was previously
    # only implicitly distinguishable via standard IS NULL; this is the
    # explicit flag CLAUDE.md's project facts describe.
    is_retired: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    options: Mapped[list["Option"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="Option.order_index"
    )


class Option(Base):
    __tablename__ = "options"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    option_type: Mapped[str] = mapped_column(Enum(*OPTION_TYPES, name="option_type"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Storage key for a real, admin-cropped image asset — set via the
    # crop-image endpoint (app/admin/router.py), never auto-generated.
    # `content` stays whatever the extraction pipeline wrote (an AI
    # description for option_type="image") even after this is set — it
    # remains useful as alt text / a fallback while a question is still
    # awaiting a crop. Only nullable option column: text/latex options
    # never populate it.
    image_url: Mapped[str | None] = mapped_column(String, nullable=True)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str | None] = mapped_column(String, nullable=True)

    question: Mapped["Question"] = relationship(back_populates="options")
