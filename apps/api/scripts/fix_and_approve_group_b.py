"""Group B — the 32 pending step-4 questions whose STEM/options are
math-corrupted. Content taken from the source question pages
(source_documents/<q>/pages/page-000{2..8}.png), verified by eye:

  * 21 "suggested" vision drafts matched the printed question exactly ->
    applied as-is.
  * Q68: the draft replaced the printed "h" with "\hbar" (wrong) -> fixed.
  * 10 "unavailable" page-4 questions (no draft) -> transcribed fresh.

SCOPE — writes: questions.stem_text, options.content (by order_index,
is_correct preserved), questions.confidence_score /
answer_mapping_confidence (recomputed to 1.0 — text now clean),
questions.verification_status / verification_version / verified_at, and
extra.verification. Then approves. No is_correct, subject, standard,
explanation touched.

    python -m scripts.fix_and_approve_group_b            # full current->new diff
    python -m scripts.fix_and_approve_group_b --apply
"""

import argparse
import sys
from datetime import datetime, timezone

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from unittest.mock import patch

from app.admin.router import _stored_explanation, approve_question
from app.auth.models import Profile
from app.core.db import SessionLocal
from app.questions.models import Question

# Explicit content for the questions where the stored vision_draft is wrong
# or absent. Everything else uses extra.pdf_ingest.vision_draft as-is.
OVERRIDE: dict[int, dict] = {
    68: {  # draft used \hbar; printed question uses h
        "stem": "What is the orbital angular momentum of an electron in f-orbital?",
        "opts": [r"\dfrac{1.5h}{\pi}", r"\dfrac{\sqrt{6}\,h}{\pi}", r"\dfrac{\sqrt{2}\,h}{\pi}", r"\sqrt{3}\,\dfrac{h}{\pi}"],
    },
    31: {"stem": r"Find the value of $\displaystyle\int_{x=-1}^{x=1}(ax^2 + b)\,dx$.",
         "opts": ["$2a + 2b$", "$2a + b$", r"$\dfrac{2a}{3} + 2b$", r"$2a + \dfrac{2b}{3}$"]},
    35: {"stem": r"$\displaystyle\int_{-1}^{1} e^x\,dx = \ ?$",
         "opts": [r"$\dfrac{e^2 + 1}{e}$", r"$\dfrac{e^2 - 1}{e}$", r"$\dfrac{e - 1}{e}$", r"$\dfrac{e + 1}{e}$"]},
    36: {"stem": r"$\sqrt{1 + \sin\theta}$ is equal to:",
         "opts": [r"$(\sin\theta + \cos\theta)$", r"$(\sin\theta - \cos\theta)$",
                  r"$\left(\sin\dfrac{\theta}{2} + \cos\dfrac{\theta}{2}\right)$",
                  r"$\left(\sin\dfrac{\theta}{2} - \cos\dfrac{\theta}{2}\right)$"]},
    37: {"stem": r"Find the approximate value of $(4.04)^3$.",
         "opts": ["$60.05$", "$75.63$", "$65.92$", "$55.72$"]},
    38: {"stem": r"It takes 8 minutes for light to reach from the sun to the earth. The order of magnitude of the distance of the sun from the earth in km is: (Take speed of light as $3\times 10^8$ m/s)",
         "opts": ["$11$", "$8$", "$6$", "$3$"]},
    39: {"stem": r"The value of $\displaystyle\int(\cos x + x)\,dx$ is; (In the options, $c$ is the constant of integration)",
         "opts": [r"$\sin x + \dfrac{x^2}{2} + c$", "$\sin x + x^2 + c$",
                  r"$-\sin x + \dfrac{x^2}{2} + c$", "$-\sin x + x^2 + c$"]},
    41: {"stem": r"The velocity ($v$) of a particle depends upon time ($t$) according to the equation $v = \sqrt{ab} + bt + \dfrac{c}{d+t}$. The physical quantities represented by $a, b, c, d$ are, in order:",
         "opts": ["distance, distance, acceleration, time", "distance, acceleration, distance, time",
                  "acceleration, distance, distance, time", "acceleration, acceleration, distance, time"]},
    42: {"stem": r"The value of $\sin(-150^\circ)$ is:",
         "opts": [r"$\dfrac{\sqrt{3}}{2}$", r"$-\dfrac{\sqrt{3}}{2}$", r"$\dfrac{1}{2}$", r"$-\dfrac{1}{2}$"]},
    43: {"stem": r"If $y = \sin x + \cos x$ then $\dfrac{d^2 y}{dx^2}$ is;",
         "opts": [r"$\sin x - \cos x$", r"$\cos x - \sin x$", r"$-(\sin x + \cos x)$", r"$\sin x + \cos x$"]},
    44: {"stem": r"Find $1 + \dfrac{1}{2} + \dfrac{1}{4} + \dfrac{1}{8} + \dots$ upto $\infty$.",
         "opts": [r"$\infty$", "$1$", "$2$", "$1.925$"]},
}

GROUP_B = [2, 6, 7, 10, 13, 16, 17, 19, 20, 22, 23, 25, 26, 30, 31, 35, 36, 37, 38, 39,
           41, 42, 43, 44, 52, 56, 60, 61, 68, 71, 80, 86]


def _target(q: Question) -> tuple[str, list[str], str]:
    n = q.question_number
    if n in OVERRIDE:
        o = OVERRIDE[n]
        return o["stem"], o["opts"], ("manual_transcription" if n != 68 else "vision_draft_corrected")
    vd = (q.extra or {}).get("pdf_ingest", {}).get("vision_draft", {}) or {}
    opts = [x["content"] for x in sorted(vd.get("options", []), key=lambda x: x["order_index"])]
    return vd.get("stem_text", ""), opts, "vision_draft_verified"


def _p(s: str, n: int = 78) -> str:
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
        now = datetime.now(timezone.utc)
        approved, skipped = [], []
        for n in GROUP_B:
            q = db.query(Question).filter(Question.question_number == n,
                                          Question.extra["pdf_ingest"].isnot(None)).one()
            if q.status != "pending_review":
                skipped.append((n, f"status={q.status}"))
                continue
            new_stem, new_opts, method = _target(q)
            cur = sorted(q.options, key=lambda o: o.order_index)
            cpos = next((o.order_index for o in cur if o.is_correct), None)
            if len(new_opts) != 4 or not new_stem.strip() or any(not x.strip() for x in new_opts):
                skipped.append((n, f"bad target (opts={len(new_opts)})"))
                continue

            print(f"\n=== Q{n}  [{method}]  correct=opt{cpos}")
            print(f"  STEM old: {_p(q.stem_text)}")
            print(f"  STEM new: {_p(new_stem)}")
            for i, o in enumerate(cur):
                print(f"  opt{o.order_index}{'*' if o.is_correct else ' '} old: {_p(o.content, 60)}")
                print(f"  opt{o.order_index}{'*' if o.is_correct else ' '} new: {_p(new_opts[i], 60)}")

            if args.apply:
                q.stem_text = new_stem
                for i, o in enumerate(cur):
                    o.content = new_opts[i]
                q.confidence_score = 1.0
                q.answer_mapping_confidence = 1.0
                q.verification_status = "verified"
                q.verification_version = "manual-v1"
                q.verified_at = now
                extra = dict(q.extra or {})
                pi = dict(extra.get("pdf_ingest") or {})
                pi["mapping_review_reasons"] = [
                    r for r in (pi.get("mapping_review_reasons") or []) if not r.startswith("[extraction]")
                ]
                extra["pdf_ingest"] = pi
                extra["verification"] = {
                    "status": "verified", "method": method, "verified_by": str(admin.id),
                    "verified_at": now.isoformat(),
                    "reason": "Step-4 question text corrected from the source page (Admin-verified) and approved.",
                }
                q.extra = extra
                db.flush()
                if not _stored_explanation(q).strip():
                    skipped.append((n, "no explanation"))
                    continue
                with patch("app.admin.router.storage.presigned_url", return_value="x"):
                    approve_question(question_id=q.id, admin=admin, db=db)
                approved.append(n)

        if not args.apply:
            print(f"\nDRY RUN — {len(GROUP_B) - len(skipped)} would be corrected + approved. skipped={skipped}")
            return 0
        db.commit()
        print(f"\nAPPROVED ({len(approved)}): {approved}")
        if skipped:
            print(f"SKIPPED: {skipped}")
        total = db.query(Question).filter(Question.status == "approved").count()
        print(f"total approved questions now: {total}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
