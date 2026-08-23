# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T14:35:45.722915+00:00

Verification engine version: `integrity-v2`

**This is a read-only audit. No database records were modified — the session ran under a hard Postgres `SET TRANSACTION READ ONLY`. No `is_correct`, `status`, or `verification_status` changed on any question.**

## Progress

| Metric | Count |
| --- | ---: |
| Total eligible | 100 |
| Completed | 45 |
| Quota-deferred (will retry automatically on next run) | 0 |
| Permanently failed (not retried automatically) | 5 |
| Still pending | 50 |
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
| MATCH | 30 |
| MISMATCH | 12 |
| NEEDS_REVIEW | 3 |
| UNSOLVABLE | 0 |
| **Total completed** | **45** |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 45 | 30 | 12 | 3 | 0 |
| Chemistry | 0 | 0 | 0 | 0 | 0 |
| Botany | 0 | 0 | 0 | 0 | 0 |
| Zoology | 0 | 0 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 18 | 15 | 3 | 0 | 0 |
| medium | 24 | 13 | 9 | 2 | 0 |
| hard | 3 | 2 | 0 | 1 | 0 |

## By Chapter (mismatches and needs-review only)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |
| Mechanical Properties of Solids | 4 | 3 | 0 |
| Electrostatic Potential and Capacitance | 3 | 1 | 1 |
| Ray Optics and Optical Instruments | 8 | 1 | 0 |
| Current Electricity | 2 | 1 | 0 |
| Oscillations | 1 | 1 | 0 |
| Magnetism and Matter | 5 | 1 | 0 |
| Electric Charges and Fields | 2 | 0 | 1 |
| Mathematical Tools | 2 | 1 | 0 |
| Waves | 2 | 0 | 1 |
| Electromagnetic Induction | 2 | 1 | 0 |
| Thermodynamics | 1 | 1 | 0 |
| Nuclei | 1 | 1 | 0 |

## MISMATCH detail (12 total, showing all)

### Question `583a38e3-ab20-4975-a816-c0af1972245a`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Stress-Strain Curve and Young's Modulus (difficulty: medium)
- **Stored answer:** 'Elasticity of wire P is maximum'
- **Independently derived answer:** 'Elasticity of wire R is maximum' (-> canonical option: 'Elasticity of wire R is maximum')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `095f81b1-6b02-4ea1-a5ba-9d3c496a2fdd`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Power of Lenses and Mirrors (difficulty: easy)
- **Stored answer:** 'A-I, B-II, C-III, D-I'
- **Independently derived answer:** 'A-I, B-II, C-III, D-IV' (-> canonical option: 'A-I, B-II, C-III, D-IV')
- Solver confidence: 0.9, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `6690b2ea-9602-451d-8212-942334184d44`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Pendulum (difficulty: easy)
- **Stored answer:** '\\sqrt{\\frac{5}{6}}T'
- **Independently derived answer:** '\\sqrt{\\frac{6}{7}}T' (-> canonical option: '\\sqrt{\\frac{6}{7}}T')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `47e8878d-69fe-4754-bbac-0ee51d4a504d`

- Subject/Chapter/Topic: Physics / Mathematical Tools / Trigonometric Ratios (difficulty: easy)
- **Stored answer:** '\\frac{9}{25}'
- **Independently derived answer:** '16/25' (-> canonical option: '\\frac{16}{25}')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `f2157cfa-acfa-4691-8bcf-d98605cb9884`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electric Charges and Fields (difficulty: medium)
- **Stored answer:** '0.9 N'
- **Independently derived answer:** '0.09 N' (-> canonical option: '0.09 N')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `7f39ae10-2b39-4364-a587-eb28a62639bc`

- Subject/Chapter/Topic: Physics / Magnetism and Matter / Magnetic properties of materials (difficulty: medium)
- **Stored answer:** '6'
- **Independently derived answer:** '4' (-> canonical option: '4')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `d2d4db67-f6b5-4d46-8c93-cd85d42a8c72`

- Subject/Chapter/Topic: Physics / Thermodynamics / Work done in Thermodynamic Processes (difficulty: medium)
- **Stored answer:** '4RT_0'
- **Independently derived answer:** '8RT_0\\ln(2)' (-> canonical option: '8RT_0\\ln(2)')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `2ec23cce-9c69-4ab1-a7a9-b358447d7a42`

- Subject/Chapter/Topic: Physics / Current Electricity / Measuring Instruments and Circuits (difficulty: medium)
- **Stored answer:** '30\\text{ V}'
- **Independently derived answer:** '40\\text{ V}' (-> canonical option: '40\\text{ V}')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `3c97ce9c-010f-4dfc-9d54-897bcea1bf87`

- Subject/Chapter/Topic: Physics / Nuclei / Mass defect and binding energy (difficulty: medium)
- **Stored answer:** '0.2 g'
- **Independently derived answer:** '2 g' (-> canonical option: '2 g')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `5ac0ffe5-892d-437c-912a-38a1330a32b0`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Stress and Strain (difficulty: medium)
- **Stored answer:** '3.67 m'
- **Independently derived answer:** '8.33 m' (-> canonical option: '8.33 m')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `bcd37528-40a2-484e-a61c-785fb7ec33b4`

- Subject/Chapter/Topic: Physics / Electromagnetic Induction / Lenz's Law and Induced EMF (difficulty: medium)
- **Stored answer:** 'Graph showing induced emf $e$ vs time $t$ with square wave pulses.'
- **Independently derived answer:** 'Graph showing induced emf $e$ vs time $t$ with alternating step pulses.' (-> canonical option: 'Graph showing induced emf $e$ vs time $t$ with alternating step pulses.')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `5bb74669-d50a-49f7-a625-ab971b503fed`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Hooke's Law and Modulus of Elasticity (difficulty: medium)
- **Stored answer:** '\\Delta l \\text{ versus } \\ell^3'
- **Independently derived answer:** '\\Delta l \\text{ versus } \\ell^2' (-> canonical option: '\\Delta l \\text{ versus } \\ell^2')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

## Batch history (1 batch(es) run)

| Batch | Questions | Completed | Deferred | Failed | Solver calls | Verifier calls | Elapsed (s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 50 | 45 | 0 | 5 | 45 | 29 | 1551.1 |
