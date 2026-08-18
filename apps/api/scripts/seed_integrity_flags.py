"""Seeds metadata.integrity_review = {"status": "flagged", ...} onto the
CRITICAL-severity questions found by scripts/question_bank_integrity_audit.py,
so the Admin integrity-review UI (/admin/integrity-review) has something to
show. This is the one deliberate write step in the whole audit->remediation
pipeline — the audit itself is read-only, and this script only ever adds a
new metadata key, never touches stem_text, options, is_correct, or the
existing answer_key sub-object.

Idempotent: skips any question that already has an integrity_review key
(protects an admin's already-recorded decision from being clobbered by a
re-run) and any question_id present in the audit file but no longer found in
the database.

Dry-run by default — pass --apply to actually write.

    python -m scripts.seed_integrity_flags                       # preview
    python -m scripts.seed_integrity_flags --apply                # write
    python -m scripts.seed_integrity_flags --file path/to.json --apply
"""

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.core.db import SessionLocal
from app.questions import ingestion_models  # noqa: F401 - registers Upload for the questions.upload_id FK
from app.questions.models import Question

DEFAULT_FILE = Path(__file__).resolve().parents[3] / "docs" / "question-bank-integrity-audit.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--apply", action="store_true", help="Actually write. Default is a dry-run preview.")
    args = parser.parse_args()

    with open(args.file, encoding="utf-8") as f:
        report = json.load(f)

    critical = [r for r in report["flagged_questions"] if r["severity"] == "CRITICAL"]
    print(f"Loaded {len(report['flagged_questions'])} flagged question(s) from {args.file}")
    print(f"{len(critical)} are CRITICAL severity — only these are seeded (the other "
          f"{len(report['flagged_questions']) - len(critical)} are structural issues, out of scope here).")

    db = SessionLocal()
    written = 0
    skipped_already_flagged = 0
    skipped_not_found = 0
    now = datetime.now(timezone.utc).isoformat()

    try:
        for row in critical:
            question = db.get(Question, uuid.UUID(row["question_id"]))
            if question is None:
                print(f"  SKIP (not found): {row['question_id']}")
                skipped_not_found += 1
                continue

            extra = dict(question.extra or {})
            if extra.get("integrity_review"):
                skipped_already_flagged += 1
                continue

            extra["integrity_review"] = {
                "status": "flagged",
                "resolution": None,
                "resolution_notes": None,
                "severity": row["severity"],
                "confidence": row.get("confidence"),
                "stored_correct_option_id": row["stored_correct_option_id"],
                "stored_correct_option_text": row["stored_correct_option_text"],
                "explanation_detected_option_id": row.get("explanation_detected_option_id"),
                "explanation_detected_option_text": row.get("explanation_detected_option_text"),
                "reason": row.get("reason"),
                "source_paper": row.get("source_paper"),
                "issue_codes": row.get("issue_codes", []),
                "flagged_at": now,
                "resolved_at": None,
                "resolved_by_id": None,
                "resolved_by_email": None,
            }

            if args.apply:
                question.extra = extra
            written += 1

        print(f"\n{'WROTE' if args.apply else 'WOULD WRITE'}: {written}")
        print(f"Skipped (already had integrity_review): {skipped_already_flagged}")
        print(f"Skipped (question_id not found): {skipped_not_found}")

        if args.apply:
            db.commit()
            print("\nCommitted.")
        else:
            print("\nDry run — no changes written. Re-run with --apply to write.")
    finally:
        db.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
