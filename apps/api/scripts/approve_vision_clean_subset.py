"""Apply the vision-recovery draft, mark manually verified, and approve —
for the ONLY step-4 questions where both the question text AND the
explanation are clean: Q64, Q83 (draft applied here) and Q70 (already
fixed by the Admin in the editor, just approved here).

Nothing else is touched. Every other step-4 question still has a corrupted
explanation (4b-ii, not done) or no draft (page 4) and stays pending.

    python -m scripts.approve_vision_clean_subset             # dry run: show current vs draft
    python -m scripts.approve_vision_clean_subset --apply      # apply + verify + approve the 3
"""

import argparse
import sys
from datetime import datetime, timezone

import app.questions.ingestion_models  # noqa: F401  (FK registration)
import app.questions.source_document_models  # noqa: F401
from unittest.mock import patch

from app.admin.router import _stored_explanation, approve_question
from app.auth.models import Profile
from app.core.db import SessionLocal
from app.questions.models import Question

TARGETS = [64, 83, 70]


def _preview(s: str, n: int = 120) -> str:
    return " ".join((s or "").split())[:n]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    db = SessionLocal()
    try:
        admin = db.query(Profile).filter(Profile.role == "admin").first()
        plan = []
        for n in TARGETS:
            q = (
                db.query(Question)
                .filter(Question.question_number == n, Question.extra["pdf_ingest"].isnot(None))
                .one()
            )
            pi = (q.extra or {}).get("pdf_ingest", {})
            eq = pi.get("explanation_quality")
            vd = pi.get("vision_draft", {}) or {}
            already_manual = q.verification_version == "manual-v1"

            print(f"\n=== Q{n}  status={q.status}  verification={q.verification_status}"
                  f"  explanation_quality={eq}  draft={vd.get('status')}  already_fixed={already_manual}")
            if eq != "clean":
                print("  SKIP — explanation not clean, not part of this subset")
                continue
            if q.status != "pending_review":
                print("  SKIP — not pending_review")
                continue

            if already_manual:
                print("  -> approve only (Admin already applied + verified this in the editor)")
                plan.append((q, None))
            elif vd.get("status") == "suggested" and vd.get("stem_text"):
                print(f"  STEM  now : {_preview(q.stem_text)}")
                print(f"  STEM  draft: {_preview(vd['stem_text'])}")
                cur = sorted(q.options, key=lambda o: o.order_index)
                dr = {o["order_index"]: o["content"] for o in vd.get("options", [])}
                for o in cur:
                    print(f"  opt{o.order_index}{'*' if o.is_correct else ' '} now : {_preview(o.content, 70)}")
                    print(f"  opt{o.order_index}  draft: {_preview(dr.get(o.order_index, '∅'), 70)}")
                plan.append((q, vd))
            else:
                print("  SKIP — no usable suggested draft")

        if not args.apply:
            print(f"\nDRY RUN — {len(plan)} question(s) would be applied/verified/approved. "
                  "Re-run with --apply.")
            return 0

        done = []
        for q, vd in plan:
            if vd is not None:
                q.stem_text = vd["stem_text"]
                dr = {o["order_index"]: o["content"] for o in vd.get("options", [])}
                for o in q.options:
                    if o.order_index in dr:
                        o.content = dr[o.order_index]
                q.verification_status = "verified"
                q.verification_version = "manual-v1"
                q.verified_at = datetime.now(timezone.utc)
                extra = dict(q.extra or {})
                extra["verification"] = {
                    "status": "verified",
                    "method": "vision_draft_applied",
                    "verified_by": str(admin.id),
                    "verified_at": datetime.now(timezone.utc).isoformat(),
                    "reason": "Vision recovery draft applied; question text and explanation both clean.",
                }
                q.extra = extra
                db.flush()
            if not _stored_explanation(q).strip():
                print(f"Q{q.question_number}: BLOCKED — no explanation stored")
                continue
            with patch("app.admin.router.storage.presigned_url", return_value="x"):
                approve_question(question_id=q.id, admin=admin, db=db)
            done.append(q.question_number)
        db.commit()
        print(f"\nAPPROVED: {done}")
        total = db.query(Question).filter(Question.status == "approved").count()
        print(f"total approved questions now: {total}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
