"""Extraction Quality Report — read-only audit of one upload's coverage.

CLI wrapper around app.ai_pipeline.quality_report.build_report (the same
function extract_upload now calls automatically at the end of every job) —
see that module for what's actually computed.

    python -m scripts.extraction_quality_report --upload-id <uuid>
    python -m scripts.extraction_quality_report --upload-id <uuid> --json
"""

import argparse
import json
import sys
import uuid

from app.ai_pipeline.quality_report import LOW_CONFIDENCE_THRESHOLD, build_report
from app.core.db import SessionLocal


def _print_human(report: dict) -> None:
    print(f"=== Extraction Quality Report: {report['filename']} ===\n")
    print(f"Expected question count : {report['expected_question_count']} ({report['expected_count_source']})")
    print(f"Extracted question count: {report['extracted_question_count']}")
    print(f"Coverage                : {report['coverage_pct']}%")
    print()
    if report["missing_ranges"]:
        print(f"Missing question numbers ({len(report['missing_question_numbers'])} total):")
        print("  " + ", ".join(report["missing_ranges"]))
    else:
        print("Missing question numbers: none")
    print()
    print(f"Pages with extraction failures (zero questions, excluding cover page {report['cover_page_excluded']}):")
    print("  " + (", ".join(str(p) for p in report["pages_with_extraction_failures"]) or "none"))
    print()
    print(f"Table (match_following) extraction failures: {len(report['table_extraction_failures'])}")
    for f in report["table_extraction_failures"]:
        print(f"  Q{f['question_number']}: structured_data keys = {f['structured_data_keys']}")
    print()
    print(f"Diagram/crop extraction failures (has_figure, no isolated crop): {len(report['diagram_extraction_failures'])}")
    for f in report["diagram_extraction_failures"]:
        print(f"  Q{f['question_number']}: crop_source={f['crop_source']}")
    print()
    print(f"Low-confidence questions (<{LOW_CONFIDENCE_THRESHOLD}): {len(report['low_confidence_questions'])}")
    for f in report["low_confidence_questions"]:
        print(f"  Q{f['question_number']}: confidence={f['confidence']:.2f} - {'; '.join(f['reasons'])}")
    print()
    print(f"Pages that should be retried: {report['needs_retry_pages'] or 'none'}")
    print()
    print("Question type distribution:")
    for t, c in sorted(report["question_type_distribution"].items(), key=lambda kv: -kv[1]):
        print(f"  {t}: {c}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload-id", required=True)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON instead.")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        report = build_report(db, uuid.UUID(args.upload_id))
    finally:
        db.close()

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_human(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
