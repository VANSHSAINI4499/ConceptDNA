"""Bulk-attest + approve the fully-clean pdf_ingest questions.

The Admin's single confirmation ("I have reviewed these") stands in for a
per-question editor Save. A question is only eligible if it is CURRENTLY
clean on every axis — re-checked here against the live stored content, not
a stale flag:

  * pdf_ingest origin, still pending_review
  * metadata.pdf_ingest.explanation_quality == "clean"   (never "corrupted"/"empty")
  * the stored stem + options pass text_quality.assess (no PUA glyphs, not
    fragmented) — so a question whose text is still garbled is excluded
    even if its explanation is clean
  * exactly one option marked correct, and a non-empty explanation stored

For each eligible question it sets verification_status="verified",
verification_version="manual-v1", extra.verification.method
="manual_admin_bulk_review" (distinct from the editor's
"manual_admin_review" so a batch attestation stays visible in provenance),
then runs the normal approve path. Nothing else — no stem/options/subject/
standard/confidence/explanation is changed.

    python -m scripts.bulk_verify_approve_clean                         # dry run
    python -m scripts.bulk_verify_approve_clean --apply --confirm-reviewed
"""

import argparse
import sys
from datetime import datetime, timezone

import app.questions.ingestion_models  # noqa: F401  (FK registration)
import app.questions.source_document_models  # noqa: F401
from unittest.mock import patch

from app.ai_pipeline.pdf_ingest.text_quality import assess
from app.admin.router import _stored_explanation, approve_question
from app.auth.models import Profile
from app.core.db import SessionLocal
from app.questions.models import Question


def _eligibility(q: Question) -> tuple[bool, str]:
    pi = (q.extra or {}).get("pdf_ingest")
    if pi is None:
        return False, "not pdf_ingest origin"
    if q.status != "pending_review":
        return False, f"status={q.status}"
    eq = pi.get("explanation_quality")
    if eq != "clean":
        return False, f"explanation_quality={eq}"
    opts = sorted(q.options, key=lambda o: o.order_index)
    tq = assess((q.stem_text or "") + " " + " ".join(o.content for o in opts))
    if not tq.trusted:
        return False, "stored text fails text_quality.assess: " + "; ".join(tq.reasons)
    if sum(1 for o in opts if o.is_correct) != 1:
        return False, "not exactly one correct option"
    if not _stored_explanation(q).strip():
        return False, "no explanation stored"
    return True, "clean on every axis"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm-reviewed", action="store_true",
                    help="required with --apply: your attestation that you have reviewed these questions")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        admin = db.query(Profile).filter(Profile.role == "admin").first()
        rows = (
            db.query(Question)
            .filter(Question.extra["pdf_ingest"].isnot(None))
            .order_by(Question.question_number)
            .all()
        )
        eligible, excluded = [], []
        for q in rows:
            ok, why = _eligibility(q)
            (eligible if ok else excluded).append((q, why))

        print(f"pdf_ingest questions:            {len(rows)}")
        print(f"ELIGIBLE (verify + approve):     {len(eligible)}")
        print(f"excluded:                        {len(excluded)}")

        print(f"\n--- ELIGIBLE {[q.question_number for q, _ in eligible]}")
        for q, _ in eligible[:15]:
            print(f"  Q{q.question_number:<4} {q.subject:<10} "
                  f"stem={' '.join((q.stem_text or '').split())[:70]!r}")
        if len(eligible) > 15:
            print(f"  … +{len(eligible) - 15} more")

        print(f"\n--- EXCLUDED (by reason) ---")
        by_reason: dict[str, list[int]] = {}
        for q, why in excluded:
            key = why.split(":")[0]
            by_reason.setdefault(key, []).append(q.question_number)
        for key, nums in sorted(by_reason.items(), key=lambda kv: -len(kv[1])):
            print(f"  {len(nums):>3}  {key}   {nums[:20]}{' …' if len(nums) > 20 else ''}")

        if not args.apply:
            print(f"\nDRY RUN — nothing written. To apply: "
                  f"--apply --confirm-reviewed  ({len(eligible)} questions).")
            return 0
        if not args.confirm_reviewed:
            print("\nREFUSED: --apply requires --confirm-reviewed (your attestation).")
            return 1

        now = datetime.now(timezone.utc)
        approved, failed = [], []
        for q, _ in eligible:
            q.verification_status = "verified"
            q.verification_version = "manual-v1"
            q.verified_at = now
            extra = dict(q.extra or {})
            extra["verification"] = {
                "status": "verified",
                "method": "manual_admin_bulk_review",
                "verified_by": str(admin.id),
                "verified_at": now.isoformat(),
                "reason": "Admin batch-attested review of fully-clean pdf_ingest questions.",
            }
            q.extra = extra
            db.flush()
            try:
                with patch("app.admin.router.storage.presigned_url", return_value="x"):
                    approve_question(question_id=q.id, admin=admin, db=db)
                approved.append(q.question_number)
            except Exception as e:
                failed.append((q.question_number, str(getattr(e, "detail", e))))
        db.commit()

        print(f"\nAPPROVED ({len(approved)}): {approved}")
        if failed:
            print(f"FAILED ({len(failed)}): {failed}")
        total = db.query(Question).filter(Question.status == "approved").count()
        print(f"total approved questions now: {total}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
