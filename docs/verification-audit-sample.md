# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T11:15:50.827510+00:00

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
| MATCH | 32 |
| MISMATCH | 9 |
| NEEDS_REVIEW | 0 |
| UNSOLVABLE | 0 |
| **Total audited** | **41** |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 11 | 7 | 4 | 0 | 0 |
| Chemistry | 13 | 10 | 3 | 0 | 0 |
| Botany | 10 | 8 | 2 | 0 | 0 |
| Zoology | 7 | 7 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 16 | 15 | 1 | 0 | 0 |
| medium | 21 | 15 | 6 | 0 | 0 |
| hard | 4 | 2 | 2 | 0 | 0 |

## By Chapter (mismatches and needs-review only, chapters with zero of either omitted)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |
| Electrostatic Potential and Capacitance | 3 | 1 | 0 |
| Mechanical Properties of Fluids | 1 | 1 | 0 |
| General Organic Chemistry | 1 | 1 | 0 |
| Thermodynamics | 1 | 1 | 0 |
| Gravitation | 1 | 1 | 0 |
| Biotechnology and its Applications | 2 | 1 | 0 |
| Haloalkanes and Haloarenes | 1 | 1 | 0 |
| Oscillations | 1 | 1 | 0 |
| Photosynthesis in Higher Plants | 1 | 1 | 0 |

## MISMATCH detail (9 total, showing all)

### Question `1b22b04d-9d63-4891-91ba-5d5efa02a12e`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Fluids / Bernoulli's Principle (difficulty: hard)
- **Stored answer:** 'Graph of p vs x showing a curve increasing with increasing slope.'
- **Independently derived answer:** 'Graph of p vs x showing a curve increasing with decreasing slope.' (-> canonical option: 'Graph of p vs x showing a curve increasing with decreasing slope.')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `2a34a3e6-a068-496e-bedd-8efdd403af1c`

- Subject/Chapter/Topic: Chemistry / General Organic Chemistry / Resonance and Stability (difficulty: medium)
- **Stored answer:** 'CH_3-CH_2-CH=OCH_3 < -CH_2-CH=OCH_3'
- **Independently derived answer:** 'CH_2+-CH=CH-O^- < CH_2=CH-CH=O^+' (-> canonical option: 'CH_2+-CH=CH-O^- < CH_2=CH-CH=O^+')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `3e63a3d8-61ab-4292-9816-0208bc5f7e67`

- Subject/Chapter/Topic: Chemistry / Thermodynamics / Enthalpy of Combustion (difficulty: easy)
- **Stored answer:** '0.1 \\times a\\text{ kJ}'
- **Independently derived answer:** '100 \\times a\\text{ J}' (-> canonical option: '100 \\times a\\text{ kJ}')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `75ee1b9d-611f-462d-8bda-588b81cf5759`

- Subject/Chapter/Topic: Physics / Gravitation / Gravitational field and Shell theorem (difficulty: medium)
- **Stored answer:** 'no force'
- **Independently derived answer:** 'a force towards the centre of the solid sphere' (-> canonical option: 'a force towards the centre of the solid sphere')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `95bfb426-bf4b-43fd-b51f-31a91e45a464`

- Subject/Chapter/Topic: Botany / Biotechnology and its Applications / Transgenic Organisms and Applications (difficulty: medium)
- **Stored answer:** 'A-II, B-III, C-I, D-IV'
- **Independently derived answer:** '(A)-(II), (B)-(III), (C)-(IV), (D)-(I)' (-> canonical option: 'A-II, B-III, C-IV, D-I')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `7e2e517e-a291-47fe-a2cf-0fd2ba0e0e10`

- Subject/Chapter/Topic: Chemistry / Haloalkanes and Haloarenes / Preparation of Haloarenes (difficulty: hard)
- **Stored answer:** '\\text{Nitrobenzene} \\xrightarrow{\\text{CH}_3\\text{Cl}/\\text{AlCl}_3} A \\xrightarrow{\\text{Sn/HCl}} B \\xrightarrow{\\text{HNO}_2/0^\\circ\\text{C}} C \\xrightarrow{\\text{CuCl/HCl}}'
- **Independently derived answer:** 'Toluene ->(Cl excess / sunlight) A -> (Cl2 / AlCl3) B -> (Zn, HCl)' (-> canonical option: 'Toluene ->(Cl excess / sunlight) A -> (Cl2 / AlCl3) B -> (Zn, HCl)')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `b6c2939e-6034-43f0-a74d-4f390149fb80`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Harmonic Motion and Potential Energy (difficulty: medium)
- **Stored answer:** '\\frac{2\\pi}{\\sqrt{5}}\\text{ s}'
- **Independently derived answer:** '\\frac{\\pi}{\\sqrt{5}}\\text{ s}' (-> canonical option: '\\frac{\\pi}{\\sqrt{5}}\\text{s}')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `ea34eb73-c16f-4010-9f58-74decd4ce1c0`

- Subject/Chapter/Topic: Botany / Photosynthesis in Higher Plants / C4 Pathway (Hatch and Slack pathway) (difficulty: medium)
- **Stored answer:** 'Formation of ATP'
- **Independently derived answer:** 'Formation of glucose' (-> canonical option: 'Formation of glucose')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `f2157cfa-acfa-4691-8bcf-d98605cb9884`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electric Charges and Fields (difficulty: medium)
- **Stored answer:** '0.9 N'
- **Independently derived answer:** '0 N' (-> canonical option: '0 N')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.
