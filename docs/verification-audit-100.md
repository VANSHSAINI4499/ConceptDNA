# ConceptDNA — Independent Verification Audit

Generated: 2026-08-23T13:31:57.301720+00:00

Verification engine version: `integrity-v2`

**This is a read-only audit. No database records were modified — the session ran under a hard Postgres `SET TRANSACTION READ ONLY`. No `is_correct`, `status`, or `verification_status` changed on any question.**

## Progress

| Metric | Count |
| --- | ---: |
| Total eligible | 100 |
| Completed | 100 |
| Quota-deferred (will retry automatically on next run) | 0 |
| Permanently failed (not retried automatically) | 0 |
| Still pending | 0 |
| Batches run so far | 2 |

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
| MATCH | 69 |
| MISMATCH | 21 |
| NEEDS_REVIEW | 9 |
| UNSOLVABLE | 1 |
| **Total completed** | **100** |

## By Subject

| Subject | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| Physics | 100 | 69 | 21 | 9 | 1 |
| Chemistry | 0 | 0 | 0 | 0 | 0 |
| Botany | 0 | 0 | 0 | 0 | 0 |
| Zoology | 0 | 0 | 0 | 0 | 0 |

## By Difficulty

| Difficulty | Total | MATCH | MISMATCH | NEEDS_REVIEW | UNSOLVABLE |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 40 | 33 | 7 | 0 | 0 |
| medium | 57 | 33 | 14 | 9 | 1 |
| hard | 3 | 3 | 0 | 0 | 0 |

## By Chapter (mismatches and needs-review only)

| Chapter | Total | MISMATCH | NEEDS_REVIEW |
| --- | ---: | ---: | ---: |
| Magnetism and Matter | 10 | 3 | 1 |
| Electrostatic Potential and Capacitance | 5 | 1 | 2 |
| Ray Optics and Optical Instruments | 13 | 3 | 0 |
| Mechanical Properties of Solids | 4 | 3 | 0 |
| Oscillations | 4 | 2 | 0 |
| Atoms | 2 | 1 | 1 |
| Current Electricity | 3 | 1 | 0 |
| Electric Charges and Fields | 4 | 1 | 0 |
| Dual Nature of Radiation and Matter | 4 | 1 | 0 |
| Electromagnetic Induction | 5 | 0 | 1 |
| Thermodynamics | 2 | 0 | 1 |
| Nuclei | 2 | 0 | 1 |
| Wave Optics | 3 | 1 | 0 |
| System of Particles and Rotational Motion | 3 | 0 | 1 |
| Kinetic Theory of Gases | 2 | 0 | 1 |
| Semiconductor Electronics | 1 | 1 | 0 |
| Work, Energy and Power | 1 | 1 | 0 |
| Motion in a Straight Line | 9 | 1 | 0 |
| Kinetic Theory | 1 | 1 | 0 |

## MISMATCH detail (21 total, showing all)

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

### Question `f2157cfa-acfa-4691-8bcf-d98605cb9884`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electric Charges and Fields (difficulty: medium)
- **Stored answer:** '0.9 N'
- **Independently derived answer:** '9 N' (-> canonical option: '9 N')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `2ec23cce-9c69-4ab1-a7a9-b358447d7a42`

- Subject/Chapter/Topic: Physics / Current Electricity / Measuring Instruments and Circuits (difficulty: medium)
- **Stored answer:** '30\\text{ V}'
- **Independently derived answer:** '40\\text{ V}' (-> canonical option: '40\\text{ V}')
- Solver confidence: 0.99, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `5ac0ffe5-892d-437c-912a-38a1330a32b0`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Stress and Strain (difficulty: medium)
- **Stored answer:** '3.67 m'
- **Independently derived answer:** '4.67 m' (-> canonical option: '4.67 m')
- Solver confidence: 0.9, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `54e48736-268a-45f2-a2c9-a50d342687e5`

- Subject/Chapter/Topic: Physics / Magnetism and Matter / Torque on a Magnetic Dipole in a Uniform Magnetic Field (difficulty: easy)
- **Stored answer:** '0.40\\text{ J/T}'
- **Independently derived answer:** '0.80\\text{ J/T}' (-> canonical option: '0.80\\text{ J/T}')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `5bb74669-d50a-49f7-a625-ab971b503fed`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Hooke's Law and Modulus of Elasticity (difficulty: medium)
- **Stored answer:** '\\Delta l \\text{ versus } \\ell^3'
- **Independently derived answer:** '\\Delta l \\text{ versus } \\ell^2' (-> canonical option: '\\Delta l \\text{ versus } \\ell^2')
- Solver confidence: 1.0, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `628509e2-2a8e-4f34-8b74-b2dc6704797a`

- Subject/Chapter/Topic: Physics / Atoms / Bohr's model of Hydrogen atom (difficulty: medium)
- **Stored answer:** '(A), (D) only'
- **Independently derived answer:** '(B), (D) only' (-> canonical option: '(B), (D) only')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `e70d90e8-9311-484d-89f9-c5f3d0312018`

- Subject/Chapter/Topic: Physics / Dual Nature of Radiation and Matter / Einstein's Photoelectric Equation (difficulty: medium)
- **Stored answer:** '\\frac{10hc}{3\\lambda}'
- **Independently derived answer:** '\\frac{hc}{3\\lambda}' (-> canonical option: '\\frac{hc}{3\\lambda}')
- Solver confidence: 0.99, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `0ea3cc57-871f-44e2-b8aa-71b2c2534a11`

- Subject/Chapter/Topic: Physics / Wave Optics / Diffraction (difficulty: medium)
- **Stored answer:** '0.36^{\\circ}'
- **Independently derived answer:** '0.18^{\\circ}' (-> canonical option: '0.18^{\\circ}')
- Solver confidence: 0.99, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `6b12de75-bd69-4c43-b24f-9d4d3dd23969`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Optical Instruments (Compound Microscope) (difficulty: easy)
- **Stored answer:** '5'
- **Independently derived answer:** '6' (-> canonical option: '6')
- Solver confidence: 0.95, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `7648c20c-5d3b-4f25-b1c5-052b14f5485d`

- Subject/Chapter/Topic: Physics / Magnetism and Matter / Bar Magnet and Cutting of Magnet (difficulty: easy)
- **Stored answer:** 'm/2'
- **Independently derived answer:** 'm/4' (-> canonical option: 'm/4')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `45cd83bc-fb47-448a-b794-bda315c2a254`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Refraction at Spherical Surfaces and Lenses (difficulty: easy)
- **Stored answer:** '\\frac{1}{2} \\text{ times}'
- **Independently derived answer:** 'remains same' (-> canonical option: 'remains same')
- Solver confidence: 0.9, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 1) — flagged for Admin, not auto-applied.

### Question `c7464d24-b811-40f3-bfae-4ef2b46d7677`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Harmonic Motion (difficulty: medium)
- **Stored answer:** '4 s'
- **Independently derived answer:** '1 s' (-> canonical option: '1 s')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `b2d9e81e-2c6e-47a6-bbd6-b51cb7b543fc`

- Subject/Chapter/Topic: Physics / Electric Charges and Fields / Electric Field due to Continuous Charge Distributions (difficulty: medium)
- **Stored answer:** 'OC'
- **Independently derived answer:** 'OD' (-> canonical option: 'OD')
- Solver confidence: 0.85, deterministic checked: True, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 3) differs from the stored answer (option index 2) — flagged for Admin, not auto-applied.

### Question `df2a8f58-57dc-4969-9c87-802f00d59af6`

- Subject/Chapter/Topic: Physics / Semiconductor Electronics / Logic Gates (difficulty: medium)
- **Stored answer:** 'AND'
- **Independently derived answer:** 'OR' (-> canonical option: 'OR')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `1402ce86-cfc0-4213-adf0-1e79549bbc58`

- Subject/Chapter/Topic: Physics / Work, Energy and Power / Power (difficulty: medium)
- **Stored answer:** '8 m'
- **Independently derived answer:** '12 m' (-> canonical option: '12 m')
- Solver confidence: 0.99, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 1) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `b6b4f57e-c9fb-4dc3-969a-00ec629f09a8`

- Subject/Chapter/Topic: Physics / Magnetism and Matter / Magnetic Field Lines (difficulty: medium)
- **Stored answer:** 'All of these'
- **Independently derived answer:** 'Total magnetic flux linked with a closed surface is always zero' (-> canonical option: 'Total magnetic flux linked with a closed surface is always zero')
- Solver confidence: 0.95, deterministic checked: False, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 0) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

### Question `bedaad52-5642-4b17-a9a2-4d9595c81349`

- Subject/Chapter/Topic: Physics / Motion in a Straight Line / Acceleration (difficulty: easy)
- **Stored answer:** '2\\text{ m s}^{-2}'
- **Independently derived answer:** '1\\text{ m s}^{-2}' (-> canonical option: '1\\text{ m s}^{-2}')
- Solver confidence: 1.0, deterministic checked: True, verifier ran: False (verdict: None)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 0) — flagged for Admin, not auto-applied.

### Question `57c9f1c9-d86c-4620-b032-a35852b2660e`

- Subject/Chapter/Topic: Physics / Kinetic Theory / Law of Equipartition of Energy and Internal Energy (difficulty: medium)
- **Stored answer:** '16RT'
- **Independently derived answer:** '10RT' (-> canonical option: '10RT')
- Solver confidence: 0.8, deterministic checked: True, verifier ran: True (verdict: VERIFIED)
- Reason: Independently verified answer (option index 2) differs from the stored answer (option index 3) — flagged for Admin, not auto-applied.

## Batch history (2 batch(es) run)

| Batch | Questions | Completed | Deferred | Failed | Solver calls | Verifier calls | Elapsed (s) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 50 | 50 | 0 | 0 | 50 | 31 | 1178.9 |
| 2 | 50 | 50 | 0 | 0 | 50 | 34 | 1310.8 |
