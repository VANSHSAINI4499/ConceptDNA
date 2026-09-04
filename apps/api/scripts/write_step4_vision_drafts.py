"""Load the step-4 vision output onto each of the 38 question-text-corrupted
rows as an UNVERIFIED DRAFT SUGGESTION for the admin editor — never as the
question's real content.

Reads _step4_plan.json (produced by
scripts.vision_recover_step4_questions --dump). Writes
extra["pdf_ingest"]["vision_draft"] and nothing else. The admin editor
shows this next to the stored source_page_image_url; a human reviews,
edits, and saves through the normal PATCH /admin/questions/{id}. Nothing
here or downstream auto-persists a draft as real content — Q70 proved a
structurally-valid vision transcription can still be factually wrong on
dense notation, non-deterministically, with no automated check able to
catch it.

Draft status:
  suggested   - passed the objective guard; still requires full human
                verification against the source image
  flagged     - a guard check failed (e.g. two identical options); shown
                with the reason, extra scrutiny required
  unavailable - page-level vision returned nothing after retries; the
                editor shows "transcribe from the source image", no
                pre-fill

    python -m scripts.write_step4_vision_drafts                 # dry run
    python -m scripts.write_step4_vision_drafts --apply         # write metadata only
"""

import argparse
import copy
import json
import sys
from datetime import datetime, timezone

from sqlalchemy import update

from app.core.db import SessionLocal
from app.questions.models import Question

PLAN_PATH = "_step4_plan.json"
MODEL = "gemini-3.5-flash-lite"


def _status(entry: dict) -> tuple[str, str]:
    if entry["guard_ok"]:
        return "suggested", ""
    if entry["new_options"]:  # has content but a guard check failed
        return "flagged", entry["guard_reason"]
    return "unavailable", entry["guard_reason"] or "page-level vision extraction returned no content"


def build_draft(entry: dict, *, now_iso: str) -> dict:
    """The exact metadata.pdf_ingest.vision_draft blob for one plan entry.
    Pure — no DB, no clock — so it's directly testable. `unavailable`
    entries deliberately carry NO stem/options (the editor shows
    "transcribe from source image" with no pre-fill)."""
    status, reason = _status(entry)
    draft = {
        "status": status,
        "model": MODEL,
        "generated_at": now_iso,
        "guard_reason": reason or None,
    }
    if status != "unavailable":
        draft["stem_text"] = entry["new_stem"]
        draft["options"] = [
            {"order_index": i + 1, "content": c} for i, c in enumerate(entry["new_options"])
        ]
    return draft


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write (metadata column only); default is a dry run")
    ap.add_argument("--plan", default=PLAN_PATH)
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    with open(args.plan, encoding="utf-8") as fh:
        plan = json.load(fh)
    by_number = {e["question_number"]: e for e in plan}

    db = SessionLocal()
    try:
        rows = (
            db.query(Question)
            .filter(Question.question_number.in_(list(by_number)), Question.extra["pdf_ingest"].isnot(None))
            .all()
        )
        now_iso = datetime.now(timezone.utc).isoformat()
        buckets = {"suggested": 0, "flagged": 0, "unavailable": 0}
        writes = []
        for q in rows:
            draft = build_draft(by_number[q.question_number], now_iso=now_iso)
            buckets[draft["status"]] += 1
            writes.append((q, draft))

        print(f"rows matched: {len(rows)} / {len(by_number)} plan entries")
        print(f"draft status: {buckets}")
        print("\nsample:")
        for q, draft in writes[:6] + writes[-4:]:
            head = draft.get("stem_text", "(no pre-fill — transcribe from source image)")
            head = " ".join(head.split())[:90]
            print(f"  Q{q.question_number:>3} {q.subject:<9} {draft['status']:<12} {head}")

        if not args.apply:
            print("\nDRY RUN — nothing written. --apply writes questions.metadata (Question.extra) only.")
            return 0

        for q, draft in writes:
            new_meta = copy.deepcopy(q.extra or {})
            new_meta.setdefault("pdf_ingest", {})["vision_draft"] = draft
            db.execute(update(Question).where(Question.id == q.id).values(extra=new_meta))
        db.commit()
        print(f"\nAPPLIED — wrote vision_draft into questions.metadata on {len(writes)} row(s). "
              "No stem/option/status/confidence/explanation touched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
