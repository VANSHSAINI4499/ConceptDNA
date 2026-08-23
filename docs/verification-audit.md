# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T10:56:47.216550+00:00

Verification engine version: `integrity-v1`

**This is a read-only audit. No database records were modified — the session ran under a hard Postgres `SET TRANSACTION READ ONLY`, same guarantee as the earlier text-matching integrity audit. No `is_correct`, `status`, or `verification_status` changed on any question.**

## Methodology

Every already-answer-keyed `approved` question was independently re-solved from scratch (the existing answer key was never shown to the solver), deterministically symbolic-checked where the options are parseable algebra, and — unless deterministic proof plus high solver confidence already settled it — independently AI-verified by a second, separate model call. The freshly-derived canonical answer is compared against the EXISTING stored `is_correct` option:

- **MATCH** — independently confirmed, agrees with the stored answer.
- **MISMATCH** — independently confirmed, but DISAGREES with the stored answer. This is the exact shape of the real bug that motivated this architecture (a stored answer whose own solution actually derives a different value) — never auto-corrected here, only reported.
- **NEEDS_REVIEW** — genuine ambiguity or solver/verifier disagreement; no confident canonical answer was reached.
- **UNSOLVABLE** — the independent solver itself could not solve the question, or the verifier judged the question itself broken.

## Overall Summary

| Status | Count |
| --- | ---: |
| MATCH | 3 |
| MISMATCH | 0 |
| NEEDS_REVIEW | 0 |
| UNSOLVABLE | 0 |
| **Total audited** | **3** |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 1 | 1 | 0 | 0 | 0 |
| Chemistry | 2 | 2 | 0 | 0 | 0 |
| Botany | 0 | 0 | 0 | 0 | 0 |
| Zoology | 0 | 0 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 1 | 1 | 0 | 0 | 0 |
| medium | 2 | 2 | 0 | 0 | 0 |
| hard | 0 | 0 | 0 | 0 | 0 |

## By Chapter (mismatches and needs-review only, chapters with zero of either omitted)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |

## MISMATCH detail (0 total, showing all)

_No mismatches found in this run._
