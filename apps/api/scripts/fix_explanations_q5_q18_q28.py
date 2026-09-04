"""Q5, Q18, Q28 are approved but their persisted explanations are the
math-corrupted deterministic text (they were fixed for question content
in the editor, not explanation). These three are transcribed here from
the "Hints & Solutions" page of the source PDF (verified by eye against
source_documents/<sol>/pages/page-000{2,3,4}.png).

SCOPE — writes only metadata: extra.answer_key.explanation and
extra.pdf_ingest.explanation_quality (-> "clean"). No status, verification,
options, or anything else is touched. The questions stay approved.

    python -m scripts.fix_explanations_q5_q18_q28            # before/after
    python -m scripts.fix_explanations_q5_q18_q28 --apply
"""

import argparse
import copy
import sys

import app.questions.ingestion_models  # noqa: F401
import app.questions.source_document_models  # noqa: F401
from app.core.db import SessionLocal
from app.questions.models import Question

NEW = {
    5: (
        r"$v = \sqrt{\dfrac{\gamma P}{\rho}}$, so "
        r"$\gamma = \dfrac{V^{2}\rho}{P} = \dfrac{[LT^{-1}]^{2}\,[ML^{-3}]}{[ML^{-1}T^{-2}]}$"
    ),
    18: (
        r"$\tan\theta = \dfrac{1}{\sqrt{5}}$. From the right triangle "
        r"(opposite $=1$, adjacent $=\sqrt{5}$), the hypotenuse is "
        r"$\sqrt{(1)^{2} + (\sqrt{5})^{2}} = \sqrt{6}$. "
        r"$\Rightarrow \cos\theta = \dfrac{\sqrt{5}}{\sqrt{6}}$"
    ),
    28: (
        r"Sum of the measured lengths: $5.181 + 17.81 \approx 22.991\text{ m} \approx 22.99\text{ m}$. "
        r"Uncertainty in the sum is the sum of their absolute uncertainties: "
        r"$(0.3) + (0.6) = 0.9\text{ m}$. Hence the result is $(22.99 \pm 0.9)\text{ m}$."
    ),
}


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
        for n, new_text in NEW.items():
            q = (
                db.query(Question)
                .filter(Question.question_number == n, Question.extra["pdf_ingest"].isnot(None))
                .one()
            )
            old = ((q.extra or {}).get("answer_key") or {}).get("explanation", "")
            eq = (q.extra or {}).get("pdf_ingest", {}).get("explanation_quality")
            print(f"=== Q{n}  (status={q.status})  explanation_quality: {eq} -> clean")
            print(f"  OLD: {' '.join(old.split())[:120]!r}")
            print(f"  NEW: {new_text!r}")
            print()
            if args.apply:
                meta = copy.deepcopy(q.extra or {})
                meta.setdefault("answer_key", {})["explanation"] = new_text
                meta.setdefault("pdf_ingest", {})["explanation_quality"] = "clean"
                q.extra = meta

        if not args.apply:
            print("DRY RUN — re-run with --apply.")
            return 0
        db.commit()
        print("APPLIED — Q5/Q18/Q28 explanations replaced; explanation_quality -> clean. "
              "Status/verification/options untouched.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
