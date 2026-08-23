# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T12:02:06.576015+00:00

Verification engine version: `integrity-v2`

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
| MATCH | 30 |
| MISMATCH | 8 |
| NEEDS_REVIEW | 2 |
| UNSOLVABLE | 2 |
| **Total audited** | **42** |
| &nbsp;&nbsp;— freshly (re-)verified this run | 0 |
| &nbsp;&nbsp;— reused from a previous report (no new AI calls) | 42 |

## Telemetry (cost/performance measurement for a full-bank run)

| Metric | Value |
| --- | ---: |
| Solver calls | 0 |
| Verifier calls (actually invoked) | 0 |
| Verifier calls skipped (deterministic proof + high confidence) | 0 |
| Deterministic checks performed | 0 |
| Deterministic checks that succeeded (`checked=True`) | 0 |
| Verifier-only retry attempts (solver NOT recomputed) | 0 |
| Outer whole-item retry attempts (last-resort fallback) | 0 |
| Total item wall-clock time (sum, seconds) | None |
| Avg item wall-clock time (seconds) | None |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 12 | 6 | 4 | 2 | 0 |
| Chemistry | 13 | 9 | 2 | 0 | 2 |
| Botany | 10 | 8 | 2 | 0 | 0 |
| Zoology | 7 | 7 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 16 | 16 | 0 | 0 | 0 |
| medium | 21 | 11 | 6 | 2 | 2 |
| hard | 5 | 3 | 2 | 0 | 0 |

## By Chapter (mismatches and needs-review only, chapters with zero of either omitted)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |
| Electrostatic Potential and Capacitance | 3 | 2 | 0 |
| Mechanical Properties of Fluids | 1 | 1 | 0 |
| Redox Reactions | 2 | 1 | 0 |
| Gravitation | 1 | 0 | 1 |
| Biotechnology and its Applications | 2 | 1 | 0 |
| Ray Optics and Optical Instruments | 2 | 0 | 1 |
| Atoms | 1 | 1 | 0 |
| Organic Chemistry - Some Basic Principles and Techniques | 1 | 1 | 0 |
| Photosynthesis in Higher Plants | 1 | 1 | 0 |

## MISMATCH detail (8 total, showing all)

### Question `1b22b04d-9d63-4891-91ba-5d5efa02a12e`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Fluids / Bernoulli's Principle (difficulty: hard)
- **Stored answer:** 'Graph of p vs x showing a curve increasing with increasing slope.'
- **Independently derived answer:** 'Graph of p vs x showing a curve increasing with decreasing slope.' (-> canonical option: 'Graph of p vs x showing a curve increasing with decreasing slope.')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `44a686ad-6f4c-4a4b-bdbf-6e83cc998d5c`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electrostatic Potential Energy (difficulty: medium)
- **Stored answer:** '4.50\\text{ J}'
- **Independently derived answer:** '2.25\\text{ J}' (-> canonical option: '2.25\\text{ J}')
- Solver confidence: 0.95, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `6a6eaf42-04b4-4228-8319-bb4f80028696`

- Subject/Chapter/Topic: Chemistry / Redox Reactions / Oxidation Numbers and Balancing (difficulty: hard)
- **Stored answer:** 'A, B & D only'
- **Independently derived answer:** 'A, C & D only' (-> canonical option: 'A, C & D only')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `95bfb426-bf4b-43fd-b51f-31a91e45a464`

- Subject/Chapter/Topic: Botany / Biotechnology and its Applications / Transgenic Organisms and Applications (difficulty: medium)
- **Stored answer:** 'A-II, B-III, C-I, D-IV'
- **Independently derived answer:** 'A-II, B-III, C-IV, D-I' (-> canonical option: 'A-II, B-III, C-IV, D-I')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `c26f592e-b4f9-4d25-989a-5d9697ad3dfe`

- Subject/Chapter/Topic: Physics / Atoms / Bohr Model of Hydrogen Atom (difficulty: medium)
- **Stored answer:** 'f decreases, L increases'
- **Independently derived answer:** 'Both f and L increase' (-> canonical option: 'Both f and L increase')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `e6122e0a-8e7f-4333-bc8b-2a698446aa0e`

- Subject/Chapter/Topic: Chemistry / Organic Chemistry - Some Basic Principles and Techniques / Nomenclature of Organic Compounds (difficulty: medium)
- **Stored answer:** '3-Ethyl-4-methylhex-1-en-5-yne'
- **Independently derived answer:** '4-Ethyl-3-methylhex-1-en-5-yne' (-> canonical option: '4-Ethyl-3-methylhex-5-en-1-yne')
- Solver confidence: 0.95, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `ea34eb73-c16f-4010-9f58-74decd4ce1c0`

- Subject/Chapter/Topic: Botany / Photosynthesis in Higher Plants / C4 Pathway (Hatch and Slack pathway) (difficulty: medium)
- **Stored answer:** 'Formation of ATP'
- **Independently derived answer:** '(3) Formation of glucose' (-> canonical option: 'Formation of glucose')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `f2157cfa-acfa-4691-8bcf-d98605cb9884`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electric Charges and Fields (difficulty: medium)
- **Stored answer:** '0.9 N'
- **Independently derived answer:** '9 N' (-> canonical option: '9 N')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.
