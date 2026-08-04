"""Dry-run the ingestion pipeline without OpenAI or R2.

Substitutes local disk for R2 and a fixture for the vision call, so that
rendering, confidence scoring, persistence, job tracking and failure handling
can all be verified before any paid credentials exist.

The fixture mirrors real questions from page 2 of the sample NEET paper,
including its actual defects (Q9's collapsed word spacing, Q8's image options).

    python -m scripts.dryrun_pipeline [--keep]
"""

import argparse
import sys
from pathlib import Path

from app.ai_pipeline import renderer
from app.ai_pipeline.schemas import ExtractedOption, ExtractedQuestion, PageExtraction
from app.core import storage
from app.core.db import SessionLocal
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question

PDF = Path(__file__).resolve().parents[3] / (
    "MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf"
)
LOCAL_STORE = Path(__file__).resolve().parents[1] / ".dryrun_store"


def _fixture(page_number: int) -> PageExtraction:
    """Stands in for the vision model. Content taken from the real page 2."""
    def o(i, text, t="text"):
        return ExtractedOption(order_index=i, label=f"({i + 1})", option_type=t, content=text)

    return PageExtraction(
        questions=[
            ExtractedQuestion(
                source_question_number=1,
                question_type="single_correct",
                stem_text=(
                    "The total distance travelled by an object from initial to "
                    "final position is known as..."
                ),
                options=[o(0, "speed"), o(1, "path length"), o(2, "displacement"), o(3, "velocity")],
                model_confidence=0.98,
            ),
            ExtractedQuestion(
                source_question_number=8,
                question_type="image_dependent",
                stem_text=(
                    "An object is moving in a positive direction with a positive "
                    "acceleration. The velocity-time graph with constant "
                    "acceleration which represents the above situation is:"
                ),
                options=[
                    o(0, "v-t graph rising linearly from origin", "image"),
                    o(1, "v-t graph falling linearly to t-axis", "image"),
                    o(2, "v-t graph starting below axis rising", "image"),
                    o(3, "v-t graph falling steeply through axis", "image"),
                ],
                has_figure=True,
                model_confidence=0.93,
                uncertainty_notes="All four options are graphs; axis labels are small.",
            ),
            ExtractedQuestion(
                source_question_number=9,
                question_type="single_correct",
                stem_text=(
                    "Anopenliftiscomingdownfromthetopofabuildingataconstantspeed "
                    "v=10m/s. A boy standing on the floor of lift throws a stone "
                    "vertically upwards at a speed of 30 m/s w.r.t. himself."
                ),
                options=[o(0, "4 sec"), o(1, "6 sec"), o(2, "8 sec"), o(3, "10 sec")],
                model_confidence=0.88,
                uncertainty_notes="Source text has collapsed word spacing; segmented by inference.",
            ),
        ],
    )


def _placeholder(page_number: int) -> PageExtraction:
    """A minimal single-question stand-in for every page except 2 (detailed
    real fixture) and 1 (the cover page, correctly empty). Needed because
    app/ai_pipeline/extractor.py's ExtractionQualityError now treats a
    genuinely empty result on a non-cover page as a failure worth retrying —
    this dry run simulates every page having *something* on it, matching the
    real paper (every page but the cover has real questions)."""
    return PageExtraction(
        questions=[
            ExtractedQuestion(
                source_question_number=page_number * 100 + 1,
                question_type="single_correct",
                stem_text=f"Placeholder question for page {page_number}.",
                options=[
                    ExtractedOption(order_index=i, label=f"({i + 1})", option_type="text", content=f"option {i + 1}")
                    for i in range(4)
                ],
                model_confidence=0.95,
            )
        ],
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="Don't delete the test records.")
    args = parser.parse_args()

    if not PDF.exists():
        print(f"FAIL: sample PDF not found at {PDF}")
        return 1

    LOCAL_STORE.mkdir(exist_ok=True)
    written: dict[str, int] = {}

    # --- stub the two external services, leave everything else real ---
    def fake_put(key, data, content_type):
        path = LOCAL_STORE / key.replace("/", "_")
        path.write_bytes(data)
        written[key] = len(data)
        return key

    storage.put_bytes = fake_put
    storage.get_bytes = lambda key: PDF.read_bytes()

    import app.ai_pipeline.extractor as extractor_mod
    import workers.tasks as tasks

    tasks.extract_page = lambda png, page_number, topics=None, **kwargs: (
        (
            _fixture(page_number)
            if page_number == 2
            else PageExtraction() if page_number == 1 else _placeholder(page_number)
        ),
        "dryrun-fixture",
    )
    tasks.storage.put_bytes = fake_put
    tasks.storage.get_bytes = lambda key: PDF.read_bytes()

    db = SessionLocal()
    admin_id = None
    upload = job = None
    try:
        from app.auth.models import Profile

        admin = db.query(Profile).filter_by(role="admin").first()
        if admin is None:
            print("FAIL: no admin profile exists. Run scripts/create_admin.py first.")
            return 1
        admin_id = admin.id

        upload = Upload(
            filename="DRYRUN-sample.pdf",
            r2_key="dryrun/source.pdf",
            file_size_bytes=PDF.stat().st_size,
            uploaded_by=admin_id,
            status="uploaded",
        )
        db.add(upload)
        db.flush()
        job = ExtractionJob(upload_id=upload.id, status="queued")
        db.add(job)
        db.commit()

        upload_id, job_id = str(upload.id), str(job.id)
        print(f"upload={upload_id}\njob={job_id}\n")

        class FakeRequest:
            id = "dryrun-task-id"

        # Call the task body directly (no broker needed).
        result = tasks.extract_upload.run.__wrapped__(
            type("S", (), {"request": FakeRequest()})(), upload_id, job_id
        ) if hasattr(tasks.extract_upload.run, "__wrapped__") else None

        if result is None:
            bound = tasks.extract_upload
            bound.request_stack.push(FakeRequest())
            try:
                result = bound.run(upload_id, job_id)
            finally:
                bound.request_stack.pop()

        print(f"task result: {result}\n")

        db.expire_all()
        job = db.get(ExtractionJob, job_id)
        upload = db.get(Upload, upload_id)
        questions = db.query(Question).filter_by(upload_id=upload.id).order_by(
            Question.source_question_number
        ).all()

        print("=== job ===")
        print(f"  status={job.status} pages={job.pages_done}/{job.pages_total} "
              f"questions={job.questions_extracted} err={job.error_message}")
        print(f"  upload.status={upload.status} page_count={upload.page_count}")

        print("\n=== extracted questions ===")
        for q in questions:
            opts = db.query(Option).filter_by(question_id=q.id).order_by(Option.order_index).all()
            meta = q.extra or {}
            print(f"  Q{q.source_question_number:<3} p{q.source_page_number} "
                  f"{q.question_type:<16} conf={q.confidence_score:<6} "
                  f"status={q.status:<14} opts={len(opts)} "
                  f"correct_marked={sum(o.is_correct for o in opts)} "
                  f"priority={meta.get('needs_priority_review')}")
            for reason in meta.get("confidence_reasons", []):
                print(f"        · {reason}")
            print(f"        crop={q.source_page_image_url}")

        print(f"\n=== objects written to storage: {len(written)} ===")
        for k in list(written)[:4]:
            print(f"  {k}  ({written[k]/1024:.0f} KB)")
        if len(written) > 4:
            print(f"  ... and {len(written)-4} more")

        # --- assertions ---
        failures = []
        if job.status != "succeeded":
            failures.append(f"job status {job.status}, expected succeeded")
        if not questions:
            failures.append("no questions persisted")
        if any(q.status != "pending_review" for q in questions):
            failures.append("a question was not left pending_review")
        if any(q.source_page_image_url is None for q in questions):
            failures.append("a question has no source crop")
        all_opts = db.query(Option).join(Question).filter(Question.upload_id == upload.id).all()
        if any(o.is_correct for o in all_opts):
            failures.append("an option was marked correct — no answer key exists in the source")
        if upload.page_count != 18:
            failures.append(f"page_count {upload.page_count}, expected 18")

        print()
        if failures:
            for f in failures:
                print(f"  FAIL: {f}")
            return 1
        print("  PASS: job succeeded, all questions pending_review with crops, "
              "no option falsely marked correct.")
        return 0

    finally:
        if not args.keep and upload is not None:
            db.query(Option).filter(
                Option.question_id.in_(
                    db.query(Question.id).filter_by(upload_id=upload.id)
                )
            ).delete(synchronize_session=False)
            db.query(Question).filter_by(upload_id=upload.id).delete(synchronize_session=False)
            db.query(ExtractionJob).filter_by(upload_id=upload.id).delete(synchronize_session=False)
            db.query(Upload).filter_by(id=upload.id).delete(synchronize_session=False)
            db.commit()
            print("\n(cleaned up test records; pass --keep to retain them)")
        db.close()


if __name__ == "__main__":
    sys.exit(main())
