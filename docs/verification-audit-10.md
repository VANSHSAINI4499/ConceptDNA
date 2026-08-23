# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T13:55:15.172378+00:00

Verification engine version: `integrity-v2`

**This is a read-only audit. No database records were modified — the session ran under a hard Postgres `SET TRANSACTION READ ONLY`. No `is_correct`, `status`, or `verification_status` changed on any question.**

## Progress

| Metric | Count |
| --- | ---: |
| Total eligible | 10 |
| Completed | 10 |
| Quota-deferred (will retry automatically on next run) | 0 |
| Permanently failed (not retried automatically) | 0 |
| Still pending | 0 |
| Batches run so far | 1 |

## Methodology

Every already-answer-keyed `approved` question is independently re-solved from scratch (the existing answer key is never shown to the solver), deterministically symbolic-checked where the options are parseable algebra, and — unless deterministic proof plus high solver confidence already settle it — independently AI-verified by a second, separate model call. The freshly-derived canonical answer is compared against the EXISTING stored `is_correct` option:

- **MATCH** — independently confirmed, agrees with the stored answer.
- **MISMATCH** — independently confirmed, but DISAGREES with the stored answer — never auto-corrected, only reported.
- **NEEDS_REVIEW** — genuine ambiguity or solver/verifier disagreement.
- **UNSOLVABLE** — the independent solver could not solve it, or the verifier judged the question itself broken.
- **QUOTA_DEFERRED** (not a verdict) — Gemini's quota/rate limit was hit before an answer could be determined. Automatically retried on the next run of this same checkpoint.

## Overall Summary (completed questions only)

| Status | Count |
| --- | ---: |
| MATCH | 5 |
| MISMATCH | 3 |
| NEEDS_REVIEW | 2 |
| UNSOLVABLE | 0 |
| **Total completed** | **10** |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 10 | 5 | 3 | 2 | 0 |
| Chemistry | 0 | 0 | 0 | 0 | 0 |
| Botany | 0 | 0 | 0 | 0 | 0 |
| Zoology | 0 | 0 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 4 | 2 | 2 | 0 | 0 |
| medium | 5 | 3 | 1 | 1 | 0 |
| hard | 1 | 0 | 0 | 1 | 0 |

## By Chapter (mismatches and needs-review only)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |
| Electrostatic Potential and Capacitance | 2 | 0 | 1 |
| Ray Optics and Optical Instruments | 1 | 1 | 0 |
| Mechanical Properties of Solids | 1 | 1 | 0 |
| Oscillations | 1 | 1 | 0 |
| Electric Charges and Fields | 1 | 0 | 1 |

## MISMATCH detail (3 total, showing all)

### Question `095f81b1-6b02-4ea1-a5ba-9d3c496a2fdd`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Power of Lenses and Mirrors (difficulty: easy)
- **Stored answer:** 'A-I, B-II, C-III, D-I'
- **Independently derived answer:** 'A-I, B-II, C-III, D-IV' (-> canonical option: 'A-I, B-II, C-III, D-IV')
- Solver confidence: 0.9, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `583a38e3-ab20-4975-a816-c0af1972245a`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Stress-Strain Curve and Young's Modulus (difficulty: medium)
- **Stored answer:** 'Elasticity of wire P is maximum'
- **Independently derived answer:** 'Elasticity of wire R is maximum' (-> canonical option: 'Elasticity of wire R is maximum')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `6690b2ea-9602-451d-8212-942334184d44`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Pendulum (difficulty: easy)
- **Stored answer:** '\\sqrt{\\frac{5}{6}}T'
- **Independently derived answer:** '\\sqrt{\\frac{6}{7}}T' (-> canonical option: '\\sqrt{\\frac{6}{7}}T')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

## Batch history (1 batch(es) run)

| Batch | Questions | Completed | Deferred | Failed | Solver calls | Verifier calls | Elapsed (s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 10 | 0 | 0 | 10 | 8 | 77.8 |
