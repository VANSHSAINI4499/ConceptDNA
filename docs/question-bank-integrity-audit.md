# ConceptDNA — Question Bank Integrity Audit

Generated: 2026-08-12T15:35:10.069357+00:00

**This is a read-only audit. No database records were modified — see §Verification at the end.**

## Methodology

For every question with `status = 'approved'`, the stored correct answer (`options.is_correct`) is compared against the apparent final answer the AI-generated `metadata->answer_key->explanation` concludes. Three detection strategies run in order, each used only when it produces a single, unambiguous candidate — the audit never guesses:

1. **Explicit option reference** — an unambiguous positive phrase like "option 3 is correct", "the correct answer is option (B)", or "this corresponds to option 4", mapped to an option by its `label` (falling back to 1-based position). A bare "option N" mention with no positive-conclusion phrasing around it does **not** count — explanations routinely say things like "option 3 is incorrect because..." while ruling other options out, and an earlier version of this audit was caught (via the manual verification pass, §Verification) mistaking exactly that kind of mention for the conclusion.
2. **Trailing numeric conclusion** — only runs when *every* option in the question is a bare numeric value (e.g. the "4 / 12 / 14 / 26 cm/s" shape) — not just one of them, which an earlier version also got wrong (a chemistry-sample option like "1 g of LiF (s)" or a conceptual option mentioning "...5f-electrons" can coincidentally reduce to a single number without the question actually being a numeric-answer question). The *last* number stated anywhere in the explanation is compared (after stripping LaTeX and normalizing scientific notation) against every option's value; only trusted if it uniquely matches exactly one option, and skipped if it falls inside a contrast/rejection clause ("...70% are animals, **while** plants account for 22%" — 22% is not the answer).
3. **Text conclusion cue** — for conceptual (non-numeric) options, whether the text following a conclusion cue word ("therefore", "hence", "thus", "correct answer", "correct option") contains exactly one option's full text, again skipped inside a contrast/rejection clause.

If none of the three yields a unique match, the question is marked **UNCLEAR** — never forced into MATCH or MISMATCH. A question whose explanation field is empty is marked **NO_EXPLANATION**.

LaTeX normalization (for matching only, never for display) flattens `\text{}`, `\frac{}`, `\sqrt{}`, Greek letters, and common operators to plain text so e.g. `4\text{ cm/s}` and `4 cm/s` compare equal, while genuinely different values (`14 cm/s` vs `26 cm/s`) never do.

Near-duplicate questions are detected via `difflib.SequenceMatcher.ratio()` on normalized stem text, within each subject, at a **0.85** similarity threshold.

### Known limitations of automated detection

This heuristic was iteratively tightened against real false positives found during manual verification (§Verification), but it is still pattern-matching, not language understanding. Known gaps, left as UNCLEAR/imprecise rather than papered over:

- **Short correct-answer text** (under 6 characters, e.g. "HCHO") is excluded from the text-conclusion-cue strategy to avoid trivial substring collisions — which can bias a question with a short correct option and a longer wrong option mentioned nearby toward UNCLEAR or a false MISMATCH.
- **Surface-form / hyphenation differences** between an option's exact text and how the explanation phrases the same concept (e.g. option "Deoxyribose" vs explanation prose "2-deoxy-D-ribose") are not normalized, and can suppress a genuine MATCH.
- **Fraction-notation options** (e.g. "1/5 A") are not parsed as a single numeric value, so a question mixing fraction- and whole-number-style options is excluded from the numeric strategy entirely.
- **Self-contradicting explanations** — where the model visibly second-guesses itself mid-derivation — are scored on whatever clear conclusion (if any) the detection strategies find, which may not be the model's final intended answer if the stored explanation text is itself incoherent or cut off. These are still real content-quality problems worth flagging, just not always ones where "MISMATCH" cleanly means "the stored key is wrong."

Every flagged question in this report includes the full stored answer and full explanation text specifically so a human reviewer can catch cases like these — this audit reports disagreement, it does not decide which side is right (see instructions).

## Overall Summary

| Metric | Count |
| --- | ---: |
| Total questions (all statuses) | 1814 |
| &nbsp;&nbsp;— status = pending_review | 132 |
| &nbsp;&nbsp;— status = approved | 1682 |
| Approved questions | 1682 |
| Successfully audited | 1682 |
| Skipped (audit error) | 0 |
| Explanation/answer-key MISMATCH | 73 |
| Explanation/answer-key MATCH | 467 |
| Unclear explanations | 1142 |
| Missing explanations | 0 |
| Missing answer keys (MISSING_CORRECT_OPTION) | 0 |
| Multiple correct answers | 0 |
| Missing options | 0 |
| Empty options | 0 |
| Duplicate option rows | 4 |
| Stale answer-key metadata (post-hoc edit signal) | 1 |
| Potential duplicate/near-duplicate questions | 420 |
| **Total flagged questions** | **78** |
| **Critical mismatches** | **73** |

### Severity Breakdown

| Severity | Count |
| --- | ---: |
| CRITICAL | 73 |
| HIGH | 0 |
| MEDIUM | 1 |
| LOW | 4 |

## Subject Summary

| Subject | Total | Mismatch | % | Unclear | Missing Key | Other Issues |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Physics | 402 | 34 | 8.5 | 208 | 0 | 4 |
| Chemistry | 413 | 24 | 5.8 | 257 | 0 | 2 |
| Botany | 487 | 10 | 2.1 | 392 | 0 | 0 |
| Zoology | 380 | 5 | 1.3 | 285 | 0 | 0 |

## Difficulty Summary

| Difficulty | Total | Mismatch | % | Unclear | Other Issues |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 860 | 26 | 3.0 | 588 | 2 |
| medium | 797 | 42 | 5.3 | 541 | 4 |
| hard | 25 | 5 | 20.0 | 13 | 0 |

## Confidence vs. Mismatch Rate

| Confidence bucket | Total | Mismatches | Mismatch % |
| --- | ---: | ---: | ---: |
| < 0.50 | 38 | 2 | 5.3 |
| 0.50–0.70 | 31 | 0 | 0.0 |
| 0.70–0.85 | 243 | 15 | 6.2 |
| 0.85–0.95 | 133 | 12 | 9.0 |
| > 0.95 | 1237 | 44 | 3.6 |

## Critical Mismatches — full detail (73 total, showing all)

### Question `28fa5bd0-87bd-4be9-8ffd-fb35a16ae443`

- Subject/Chapter/Topic: Botany / Photosynthesis in Higher Plants / Factors affecting photosynthesis
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #112
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** 'Availability of water'
- **Explanation's apparent answer:** 'Amount of chlorophyll' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Availability of water' but the explanation appears to conclude 'Amount of chlorophyll' (detected via text_conclusion_cue).

### Question `381c65a6-3a7e-4e02-9133-75bdeb6c6d63`

- Subject/Chapter/Topic: Botany / Principles of Inheritance and Variation / Inheritance of Two Genes
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #112
- Confidence: overall=0.9, answer_key=1.0
- **Stored answer key:** '0'
- **Explanation's apparent answer:** '25' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '0' but the explanation appears to conclude '25' (detected via trailing_numeric_conclusion).

### Question `4b23b0f6-7667-47ac-9543-aebfb6fa7c56`

- Subject/Chapter/Topic: Botany / Evolution / Origin of Life
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #140
- Confidence: overall=0.2, answer_key=1.0
- **Stored answer key:** '3 bya'
- **Explanation's apparent answer:** '2 bya' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '3 bya' but the explanation appears to conclude '2 bya' (detected via trailing_numeric_conclusion).

### Question `59c95e83-2dd1-414e-a4b6-22aaff436ecb`

- Subject/Chapter/Topic: Botany / Biodiversity and Conservation / Biodiversity - Patterns of Biodiversity
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #103
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'straight line.'
- **Explanation's apparent answer:** 'rectangular hyperbola.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'straight line.' but the explanation appears to conclude 'rectangular hyperbola.' (detected via text_conclusion_cue).

### Question `94179870-721f-4077-ad4d-553e5fbc8cea`

- Subject/Chapter/Topic: Botany / Photosynthesis in Higher Plants / Pigments of Photosynthesis
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #122
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** '700 nm.'
- **Explanation's apparent answer:** '680 nm.' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '700 nm.' but the explanation appears to conclude '680 nm.' (detected via trailing_numeric_conclusion).

### Question `9cbe518e-6c91-4864-9527-15820e312277`

- Subject/Chapter/Topic: Botany / Principles of Inheritance and Variation / Linkage and Recombination
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #126
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** 'Alfred Sturtevant'
- **Explanation's apparent answer:** 'Thomas Hunt Morgan' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Alfred Sturtevant' but the explanation appears to conclude 'Thomas Hunt Morgan' (detected via text_conclusion_cue).

### Question `d6438240-9f0c-4a97-8a95-37f9ce150845`

- Subject/Chapter/Topic: Botany / Reproductive Health / Methods of Birth Control
- Question type: single_correct | Difficulty: easy
- Source paper: MS-11_15-Feb-2026_ROI_Dropper_Ph-4_Code_962_Questions.pdf.pdf (upload `747a8d05-6aab-4272-a1dc-c3a9e3a78094`), source question #138
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** 'All of these'
- **Explanation's apparent answer:** 'Inhibiting ovulation' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'All of these' but the explanation appears to conclude 'Inhibiting ovulation' (detected via text_conclusion_cue).

### Question `e66ffab8-32ad-4f54-ac8b-505d1ffc95df`

- Subject/Chapter/Topic: Botany / Ecosystem / Energy Flow
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #122
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** '10,000 J'
- **Explanation's apparent answer:** '1,000 J' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '10,000 J' but the explanation appears to conclude '1,000 J' (detected via text_conclusion_cue).

### Question `eb9da426-e17f-479c-8cca-f3af0de1eaaf`

- Subject/Chapter/Topic: Botany / Cell: The Unit of Life / Cell Membrane
- Question type: single_correct | Difficulty: easy
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #108
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'cell membrane.'
- **Explanation's apparent answer:** 'cell wall.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'cell membrane.' but the explanation appears to conclude 'cell wall.' (detected via text_conclusion_cue).

### Question `ef5c731e-4f7d-4704-96bb-b71c2b9618f0`

- Subject/Chapter/Topic: Botany / Cell: The Unit of Life / Prokaryotic Cells
- Question type: single_correct | Difficulty: easy
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #95
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** 'pili.'
- **Explanation's apparent answer:** 'basal body.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'pili.' but the explanation appears to conclude 'basal body.' (detected via text_conclusion_cue).

### Question `2271ac67-d124-4305-bcd2-1741340419b9`

- Subject/Chapter/Topic: Chemistry / Electrochemistry / Faraday's Laws of Electrolysis
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #65
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '16'
- **Explanation's apparent answer:** '8' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '16' but the explanation appears to conclude '8' (detected via trailing_numeric_conclusion).

### Question `269cdcd4-edab-4c7a-b2f1-abd0afef97d7`

- Subject/Chapter/Topic: Chemistry / Haloalkanes and Haloarenes / Polyhalogen compounds
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #86
- Confidence: overall=0.95, answer_key=0.99
- **Stored answer key:** 'HCHO'
- **Explanation's apparent answer:** 'H_3CCHO' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'HCHO' but the explanation appears to conclude 'H_3CCHO' (detected via text_conclusion_cue).

### Question `328ca278-2b3e-4dd5-9814-711ac0736c3b`

- Subject/Chapter/Topic: Chemistry / Chemical Equilibrium / Le Chatelier's Principle
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #55
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Right hand side'
- **Explanation's apparent answer:** 'Left hand side' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Right hand side' but the explanation appears to conclude 'Left hand side' (detected via text_conclusion_cue).

### Question `3b11fa34-177c-4b1d-bc91-dcd9b71a0a77`

- Subject/Chapter/Topic: Chemistry / Qualitative Analysis / Group Analysis of Cations
- Question type: single_correct | Difficulty: hard
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #65
- Confidence: overall=0.8, answer_key=0.8
- **Stored answer key:** '2'
- **Explanation's apparent answer:** '1' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2' but the explanation appears to conclude '1' (detected via trailing_numeric_conclusion).

### Question `3e05ec1c-89c3-448e-b015-48d33dbedebd`

- Subject/Chapter/Topic: Chemistry / Thermodynamics / Relation between Delta H and Delta U
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #81
- Confidence: overall=0.99, answer_key=0.99
- **Stored answer key:** '-5.67\\text{ kJ}'
- **Explanation's apparent answer:** '-8.73\\text{ kJ}' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '-5.67\\text{ kJ}' but the explanation appears to conclude '-8.73\\text{ kJ}' (detected via explicit_option_reference).

### Question `440ede28-0fc6-459a-9bab-aed7d24edaf6`

- Subject/Chapter/Topic: Chemistry / Biomolecules / Nucleic Acids
- Question type: single_correct | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #49
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Deoxyribose'
- **Explanation's apparent answer:** 'Ribose' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Deoxyribose' but the explanation appears to conclude 'Ribose' (detected via text_conclusion_cue).

### Question `5f3cf81c-7d89-4e06-91d6-b8b622878ce6`

- Subject/Chapter/Topic: Chemistry / Redox Reactions / Balancing of Redox Reactions
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #87
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '8'
- **Explanation's apparent answer:** '5' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '8' but the explanation appears to conclude '5' (detected via trailing_numeric_conclusion).

### Question `5f3dd4bb-086e-45e4-ae6b-6d996bf09937`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Alkanes - Isomerism
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #87
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '10'
- **Explanation's apparent answer:** '9' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '10' but the explanation appears to conclude '9' (detected via trailing_numeric_conclusion).

### Question `667bdce9-8e3f-4e6f-9dc5-1f0439427050`

- Subject/Chapter/Topic: Chemistry / Chemical Bonding and Molecular Structure / VSEPR Theory and Molecular Geometry
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #85
- Confidence: overall=0.99, answer_key=1.0
- **Stored answer key:** '12'
- **Explanation's apparent answer:** '4' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '12' but the explanation appears to conclude '4' (detected via trailing_numeric_conclusion).

### Question `6d0dd8fd-d63f-4b94-966e-c304c266d45b`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Alkenes
- Question type: single_correct | Difficulty: hard
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #41
- Confidence: overall=0.9, answer_key=0.9
- **Stored answer key:** '5'
- **Explanation's apparent answer:** '3' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '5' but the explanation appears to conclude '3' (detected via trailing_numeric_conclusion).

### Question `6d58bc0b-1949-4876-9312-7234ad1dbdce`

- Subject/Chapter/Topic: Chemistry / p-Block Elements / Compounds of Lead and Ammonium
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #76
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** 'PbSO_4'
- **Explanation's apparent answer:** '(NH_4)_2S' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'PbSO_4' but the explanation appears to conclude '(NH_4)_2S' (detected via text_conclusion_cue).

### Question `6fe7a3dc-c56f-49a0-967c-40183c6c4073`

- Subject/Chapter/Topic: Chemistry / Aldehydes, Ketones and Carboxylic Acids / Chemical Properties of Aldehydes and Ketones
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #70
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** 'Acetaldehyde'
- **Explanation's apparent answer:** 'Formic acid' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Acetaldehyde' but the explanation appears to conclude 'Formic acid' (detected via text_conclusion_cue).

### Question `7a0f86b8-c080-4d34-82e3-71a495518a76`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Alkanes
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #67
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** '4'
- **Explanation's apparent answer:** '1' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '4' but the explanation appears to conclude '1' (detected via trailing_numeric_conclusion).

### Question `7abec85f-3622-4588-9298-c8bddae20f9e`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Aromaticity
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #49
- Confidence: overall=0.3, answer_key=1.0
- **Stored answer key:** '4'
- **Explanation's apparent answer:** '2' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '4' but the explanation appears to conclude '2' (detected via trailing_numeric_conclusion).

### Question `84737d1e-0f46-49ab-a877-c70b9ab06ce2`

- Subject/Chapter/Topic: Chemistry / Chemical Bonding and Molecular Structure / Molecular Orbital Theory
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #70
- Confidence: overall=0.9, answer_key=0.98
- **Stored answer key:** '1'
- **Explanation's apparent answer:** '2' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1' but the explanation appears to conclude '2' (detected via trailing_numeric_conclusion).

### Question `b4b91055-bac2-4f25-9198-3df919632710`

- Subject/Chapter/Topic: Chemistry / Some Basic Principles and Techniques / Chromatography
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #43
- Confidence: overall=0.8, answer_key=1.0
- **Stored answer key:** 'R_f = \\frac{y}{x}'
- **Explanation's apparent answer:** 'R_f = y' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'R_f = \\frac{y}{x}' but the explanation appears to conclude 'R_f = y' (detected via text_conclusion_cue).

### Question `b791a8d8-1212-4047-9ed3-529b25ba2496`

- Subject/Chapter/Topic: Chemistry / Some Basic Concepts of Chemistry / Atomic and Molecular Masses
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #86
- Confidence: overall=0.8, answer_key=0.95
- **Stored answer key:** '73.93%'
- **Explanation's apparent answer:** '76.85%' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '73.93%' but the explanation appears to conclude '76.85%' (detected via trailing_numeric_conclusion).

### Question `c135def1-af1c-49b6-89ef-a598f3277046`

- Subject/Chapter/Topic: Chemistry / Organic Chemistry - Some Basic Principles and Techniques / Qualitative Analysis of Organic Compounds
- Question type: match_following | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #49
- Confidence: overall=0.8, answer_key=0.95
- **Stored answer key:** 'A-IV; B-III; C-II; D-I'
- **Explanation's apparent answer:** 'A-II; B-I; C-IV; D-III' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A-IV; B-III; C-II; D-I' but the explanation appears to conclude 'A-II; B-I; C-IV; D-III' (detected via explicit_option_reference).

### Question `c36edbc0-7b05-42c2-8b39-804a6bfe740b`

- Subject/Chapter/Topic: Chemistry / Solutions / Elevation of Boiling Point
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #82
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** '101.04 °C'
- **Explanation's apparent answer:** '100.52 °C' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '101.04 °C' but the explanation appears to conclude '100.52 °C' (detected via trailing_numeric_conclusion).

### Question `d2d2113f-2519-4eaf-a2e0-c43fa1089c84`

- Subject/Chapter/Topic: Chemistry / d- and f-Block Elements / Lanthanoids - Oxidation States
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #70
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** '+3'
- **Explanation's apparent answer:** '+5' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '+3' but the explanation appears to conclude '+5' (detected via trailing_numeric_conclusion).

### Question `deae1d57-d944-431d-9916-2982beca3317`

- Subject/Chapter/Topic: Chemistry / Equilibrium / Chemical Equilibrium and Kp
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #76
- Confidence: overall=0.85, answer_key=0.99
- **Stored answer key:** '200'
- **Explanation's apparent answer:** '100' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '200' but the explanation appears to conclude '100' (detected via explicit_option_reference).

### Question `e6122e0a-8e7f-4333-bc8b-2a698446aa0e`

- Subject/Chapter/Topic: Chemistry / Organic Chemistry - Some Basic Principles and Techniques / Nomenclature of Organic Compounds
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #57
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '4-Ethyl-3-methylhex-5-en-1-yne'
- **Explanation's apparent answer:** '3-Ethyl-4-methylhex-1-en-5-yne' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '4-Ethyl-3-methylhex-5-en-1-yne' but the explanation appears to conclude '3-Ethyl-4-methylhex-1-en-5-yne' (detected via text_conclusion_cue).

### Question `e6c13ead-720a-4c75-b2e8-119c1295906e`

- Subject/Chapter/Topic: Chemistry / Some Basic Principles of Organic Chemistry / Purification and Characterisation of Organic Compounds
- Question type: single_correct | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #75
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Eluant'
- **Explanation's apparent answer:** 'Adsorbent' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Eluant' but the explanation appears to conclude 'Adsorbent' (detected via text_conclusion_cue).

### Question `ff3c2d0f-7033-460c-99e8-8210ae9f3b21`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Alkyne reactions
- Question type: single_correct | Difficulty: hard
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #32
- Confidence: overall=0.9, answer_key=0.9
- **Stored answer key:** 'Hexane-1,2-diol'
- **Explanation's apparent answer:** 'Hexane-3,4-diol' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Hexane-1,2-diol' but the explanation appears to conclude 'Hexane-3,4-diol' (detected via text_conclusion_cue).

### Question `0168d020-c55d-4fbf-9302-52efd80e1d10`

- Subject/Chapter/Topic: Physics / Nuclei / Binding Energy per Nucleon
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #43
- Confidence: overall=0.95, answer_key=0.99
- **Stored answer key:** '2(x_2 - x_1)'
- **Explanation's apparent answer:** '2(x_1 + x_2)' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2(x_2 - x_1)' but the explanation appears to conclude '2(x_1 + x_2)' (detected via explicit_option_reference).

### Question `1d978d92-7b79-4a04-8e8c-6898b9d7b86d`

- Subject/Chapter/Topic: Physics / Thermal Properties of Matter / Measurement of Temperature
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #16
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** '$40^{\\circ}\\text{C}$'
- **Explanation's apparent answer:** '$30^{\\circ}\\text{C}$' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '$40^{\\circ}\\text{C}$' but the explanation appears to conclude '$30^{\\circ}\\text{C}$' (detected via trailing_numeric_conclusion).

### Question `38f8cad4-594a-4e5f-8cdc-eb807f370e86`

- Subject/Chapter/Topic: Physics / Electromagnetic Induction / Magnetic Flux and Faraday's Law of Induction
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #37
- Confidence: overall=0.9, answer_key=1.0
- **Stored answer key:** '2\\text{ C}'
- **Explanation's apparent answer:** '4\\text{ C}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2\\text{ C}' but the explanation appears to conclude '4\\text{ C}' (detected via trailing_numeric_conclusion).

### Question `3a8e5b5f-b8f0-4eff-94d7-6dee0d4a5e0d`

- Subject/Chapter/Topic: Physics / Kinetic Theory of Gases / Molecular Speeds (RMS, Average, and Most Probable Speed)
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #8
- Confidence: overall=0.85, answer_key=0.85
- **Stored answer key:** '28'
- **Explanation's apparent answer:** '8' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '28' but the explanation appears to conclude '8' (detected via trailing_numeric_conclusion).

### Question `43199c56-933d-49bd-a992-27d9900fa120`

- Subject/Chapter/Topic: Physics / Work, Energy and Power / Work Done by a Constant Force
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #15
- Confidence: overall=0.9, answer_key=1.0
- **Stored answer key:** '10 J'
- **Explanation's apparent answer:** '14 J' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '10 J' but the explanation appears to conclude '14 J' (detected via trailing_numeric_conclusion).

### Question `44a686ad-6f4c-4a4b-bdbf-6e83cc998d5c`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electrostatic Potential Energy
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #38
- Confidence: overall=0.7, answer_key=0.7
- **Stored answer key:** '4.50\\text{ J}'
- **Explanation's apparent answer:** '3.75\\text{ J}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 1 ('3.75\\text{ J}') but is_correct is now set on a different option ('4.50\\text{ J}') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '4.50\\text{ J}' but the explanation appears to conclude '3.75\\text{ J}' (detected via trailing_numeric_conclusion).

### Question `489d9cb3-48e4-4d42-9f92-b2f09cbda841`

- Subject/Chapter/Topic: Physics / Dual Nature of Radiation and Matter / Electron Emission and Specific Charge
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #38
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '1.76 \\times 10^{7}\\text{ C}'
- **Explanation's apparent answer:** '1.76 \\times 10^{5}\\text{ C}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1.76 \\times 10^{7}\\text{ C}' but the explanation appears to conclude '1.76 \\times 10^{5}\\text{ C}' (detected via trailing_numeric_conclusion).

### Question `4a218162-2bd0-4a42-aa08-4fd42c530bc8`

- Subject/Chapter/Topic: Physics / System of Particles and Rotational Motion / Center of Mass of Continuous Bodies
- Question type: image_dependent | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #20
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '20 cm'
- **Explanation's apparent answer:** '5 cm' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '20 cm' but the explanation appears to conclude '5 cm' (detected via trailing_numeric_conclusion).

### Question `7cdc53cb-7202-49e1-858f-390a97ecb6b1`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Reflection at Plane Surfaces
- Question type: single_correct | Difficulty: hard
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #37
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '14\\text{ cm/s}'
- **Explanation's apparent answer:** '26\\text{ cm/s}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '14\\text{ cm/s}' but the explanation appears to conclude '26\\text{ cm/s}' (detected via trailing_numeric_conclusion).

### Question `8057dae8-9a3b-47a4-81c7-c06713f3d142`

- Subject/Chapter/Topic: Physics / Thermodynamics / First Law of Thermodynamics and Cyclic Processes
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #2
- Confidence: overall=0.8, answer_key=0.95
- **Stored answer key:** '-20\\text{ J}'
- **Explanation's apparent answer:** '-5\\text{ J}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '-20\\text{ J}' but the explanation appears to conclude '-5\\text{ J}' (detected via trailing_numeric_conclusion).

### Question `82b867a7-9430-42ab-b311-0fcec8743bda`

- Subject/Chapter/Topic: Physics / Units and Measurement / Significant Figures
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #11
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '175\\text{ cm}^2,\\text{ }157\\text{ cm}^3'
- **Explanation's apparent answer:** '175.1\\text{ cm}^2,\\text{ }157.6\\text{ cm}^3' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '175\\text{ cm}^2,\\text{ }157\\text{ cm}^3' but the explanation appears to conclude '175.1\\text{ cm}^2,\\text{ }157.6\\text{ cm}^3' (detected via text_conclusion_cue).

### Question `865a5236-2de2-4486-b4b1-8f696648de82`

- Subject/Chapter/Topic: Physics / Motion in a Plane / Projectile Motion
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #17
- Confidence: overall=0.99, answer_key=0.99
- **Stored answer key:** '60^{\\circ}'
- **Explanation's apparent answer:** '45^{\\circ}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '60^{\\circ}' but the explanation appears to conclude '45^{\\circ}' (detected via trailing_numeric_conclusion).

### Question `89ff4b34-b5d7-494f-9c12-9658db8225b9`

- Subject/Chapter/Topic: Physics / Motion in a Straight Line / Kinematic Equations for Uniformly Accelerated Motion
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #33
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '40 m'
- **Explanation's apparent answer:** '20 m' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '40 m' but the explanation appears to conclude '20 m' (detected via trailing_numeric_conclusion).

### Question `8a40c450-66d8-47a8-8730-4d7b919cbc73`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Solids / Stress and Strain
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #20
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '1\\text{ cm}'
- **Explanation's apparent answer:** '0.5\\text{ cm}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1\\text{ cm}' but the explanation appears to conclude '0.5\\text{ cm}' (detected via trailing_numeric_conclusion).

### Question `91ba1e16-de23-459f-8c03-2597cea0526f`

- Subject/Chapter/Topic: Physics / Motion in a Straight Line / Average Speed
- Question type: image_dependent | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #38
- Confidence: overall=0.8, answer_key=0.98
- **Stored answer key:** '\\frac{3(v_1 v_2 v_3)}{(v_1 v_2 + v_2 v_3 + v_3 v_1)}'
- **Explanation's apparent answer:** '\\frac{3v_1 v_2 v_3}{v_1 v_2 + v_2 v_3 + v_3 v_1}' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '\\frac{3(v_1 v_2 v_3)}{(v_1 v_2 + v_2 v_3 + v_3 v_1)}' but the explanation appears to conclude '\\frac{3v_1 v_2 v_3}{v_1 v_2 + v_2 v_3 + v_3 v_1}' (detected via text_conclusion_cue).

### Question `95d8c9b9-cf71-4a73-bd07-2b5d73183cb2`

- Subject/Chapter/Topic: Physics / Mechanical Properties of Fluids / Torricelli's Law and Fluid Flow
- Question type: single_correct | Difficulty: hard
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #40
- Confidence: overall=0.8, answer_key=0.9
- **Stored answer key:** '\\frac{a}{A}'
- **Explanation's apparent answer:** '\\frac{A}{2a}' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '\\frac{a}{A}' but the explanation appears to conclude '\\frac{A}{2a}' (detected via explicit_option_reference).

### Question `96252234-4e2f-41a3-baea-befc2e2ec81d`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Refraction at plane surfaces
- Question type: image_dependent | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #40
- Confidence: overall=0.8, answer_key=0.9
- **Stored answer key:** '2a + \\frac{2b}{\\sqrt{3}}'
- **Explanation's apparent answer:** '\\frac{2}{\\sqrt{3}}a + 2b' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2a + \\frac{2b}{\\sqrt{3}}' but the explanation appears to conclude '\\frac{2}{\\sqrt{3}}a + 2b' (detected via explicit_option_reference).

### Question `a3ac92d7-9ef4-422d-ad36-414fbff92ddd`

- Subject/Chapter/Topic: Physics / Motion in a Plane / Relative Motion in River Boat Problems
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #18
- Confidence: overall=0.98, answer_key=0.99
- **Stored answer key:** '150\\text{ min}'
- **Explanation's apparent answer:** '160\\text{ min}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '150\\text{ min}' but the explanation appears to conclude '160\\text{ min}' (detected via trailing_numeric_conclusion).

### Question `b4d24485-0001-48e4-b3fa-de9ed435f1ed`

- Subject/Chapter/Topic: Physics / Electric Charges and Fields / Gauss's Law and its Applications
- Question type: image_dependent | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #39
- Confidence: overall=0.8, answer_key=0.99
- **Stored answer key:** '\\frac{2}{\\sqrt{3}}\\Phi_0'
- **Explanation's apparent answer:** '\\frac{\\sqrt{3}}{2}\\Phi_0' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '\\frac{2}{\\sqrt{3}}\\Phi_0' but the explanation appears to conclude '\\frac{\\sqrt{3}}{2}\\Phi_0' (detected via explicit_option_reference).

### Question `babddac3-9401-470b-a66d-6b7dcabc76c7`

- Subject/Chapter/Topic: Physics / Waves / Standing Waves and Organ Pipes
- Question type: single_correct | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #45
- Confidence: overall=0.98, answer_key=1.0
- **Stored answer key:** '150 Hz'
- **Explanation's apparent answer:** '250 Hz' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '150 Hz' but the explanation appears to conclude '250 Hz' (detected via trailing_numeric_conclusion).

### Question `bbf7ae5a-1018-4435-82e4-0188ee3996b5`

- Subject/Chapter/Topic: Physics / Motion in a Straight Line / Kinematic Equations
- Question type: single_correct | Difficulty: easy
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #17
- Confidence: overall=0.85, answer_key=1.0
- **Stored answer key:** '2.5'
- **Explanation's apparent answer:** '2' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2.5' but the explanation appears to conclude '2' (detected via trailing_numeric_conclusion).

### Question `c0bed34b-73ff-4852-a515-d13c981a4fef`

- Subject/Chapter/Topic: Physics / Semiconductor Electronics / Optoelectronic Junction Devices (LED)
- Question type: single_correct | Difficulty: easy
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #15
- Confidence: overall=0.9, answer_key=0.99
- **Stored answer key:** '620 nm, Red'
- **Explanation's apparent answer:** '500 nm, Green' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '620 nm, Red' but the explanation appears to conclude '500 nm, Green' (detected via trailing_numeric_conclusion).

### Question `c4a771d1-96f3-44cc-a404-214da0b5c8f4`

- Subject/Chapter/Topic: Physics / Wave Optics / Diffraction due to a single slit
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #32
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '\\sin^{-1}\\left(\\frac{2}{3}\\right)'
- **Explanation's apparent answer:** '\\sin^{-1}(1)' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '\\sin^{-1}\\left(\\frac{2}{3}\\right)' but the explanation appears to conclude '\\sin^{-1}(1)' (detected via explicit_option_reference).

### Question `c7464d24-b811-40f3-bfae-4ef2b46d7677`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Harmonic Motion
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #7
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '1 s'
- **Explanation's apparent answer:** '3 s' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1 s' but the explanation appears to conclude '3 s' (detected via trailing_numeric_conclusion).

### Question `cf8edc86-6970-4362-8e2a-5c74211cb04b`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Reflection of Light
- Question type: single_correct | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #26
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '0.69\\text{ m}'
- **Explanation's apparent answer:** '0.75\\text{ m}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '0.69\\text{ m}' but the explanation appears to conclude '0.75\\text{ m}' (detected via trailing_numeric_conclusion).

### Question `d7c750d8-74f2-4d9f-a726-6c11600cde54`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Refraction at Spherical Surfaces and Lens Maker's Formula
- Question type: single_correct | Difficulty: medium
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #12
- Confidence: overall=0.99, answer_key=0.99
- **Stored answer key:** '1.5'
- **Explanation's apparent answer:** '1.33' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1.5' but the explanation appears to conclude '1.33' (detected via trailing_numeric_conclusion).

### Question `d9c7dc22-4888-4017-b61d-209322cbf240`

- Subject/Chapter/Topic: Physics / Laws of Motion / Equilibrium of Forces
- Question type: image_dependent | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #36
- Confidence: overall=0.8, answer_key=0.99
- **Stored answer key:** '2'
- **Explanation's apparent answer:** '3' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '2' but the explanation appears to conclude '3' (detected via trailing_numeric_conclusion).

### Question `dbdc14fe-d5a4-4395-abcd-9ef21bf5ced4`

- Subject/Chapter/Topic: Physics / Motion in a Plane / Relative Velocity
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #20
- Confidence: overall=0.85, answer_key=0.85
- **Stored answer key:** '$(2\\hat{i}-2\\hat{j})\\text{ m/s}$'
- **Explanation's apparent answer:** '$(2\\hat{i}+2\\hat{j})\\text{ m/s}$' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '$(2\\hat{i}-2\\hat{j})\\text{ m/s}$' but the explanation appears to conclude '$(2\\hat{i}+2\\hat{j})\\text{ m/s}$' (detected via explicit_option_reference).

### Question `dcde3901-4045-4498-b073-cccc5e5c37a2`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Optical Instruments (Microscopes)
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #42
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '500'
- **Explanation's apparent answer:** '1000' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '500' but the explanation appears to conclude '1000' (detected via trailing_numeric_conclusion).

### Question `ecc57b21-4e0d-47da-b83c-2010b5aa25c1`

- Subject/Chapter/Topic: Physics / Semiconductor Electronics: Materials, Devices and Simple Circuits / Zener Diode
- Question type: image_dependent | Difficulty: medium
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #11
- Confidence: overall=0.8, answer_key=0.99
- **Stored answer key:** '20\\text{ mA}'
- **Explanation's apparent answer:** '15\\text{ mA}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '20\\text{ mA}' but the explanation appears to conclude '15\\text{ mA}' (detected via trailing_numeric_conclusion).

### Question `f064f44b-72f3-4e15-88f1-b2ac0a95f50d`

- Subject/Chapter/Topic: Physics / Electromagnetic Induction / Self Induction and Induced EMF
- Question type: single_correct | Difficulty: medium
- Source paper: MS-11_15-Feb-2026_ROI_Dropper_Ph-4_Code_962_Questions.pdf.pdf (upload `747a8d05-6aab-4272-a1dc-c3a9e3a78094`), source question #40
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '1 s'
- **Explanation's apparent answer:** '2 s' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '1 s' but the explanation appears to conclude '2 s' (detected via trailing_numeric_conclusion).

### Question `f2157cfa-acfa-4691-8bcf-d98605cb9884`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electric Charges and Fields
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #2
- Confidence: overall=0.9, answer_key=0.99
- **Stored answer key:** '0 N'
- **Explanation's apparent answer:** '0.9 N' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '0 N' but the explanation appears to conclude '0.9 N' (detected via trailing_numeric_conclusion).

### Question `f232dd3c-b951-4ddf-9548-39e45b273df5`

- Subject/Chapter/Topic: Physics / Laws of Motion / Newton's First Law and Inertia
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #14
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** 'Both (1) and (3)'
- **Explanation's apparent answer:** 'may not be accelerated.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Both (1) and (3)' but the explanation appears to conclude 'may not be accelerated.' (detected via text_conclusion_cue).

### Question `f2bd8f9f-98a1-496e-bb05-1b74e17946fe`

- Subject/Chapter/Topic: Physics / Laws of Motion / Equilibrium of Concurrent Forces
- Question type: image_dependent | Difficulty: medium
- Source paper: Mastery Test Series-1.3_DROPPER NEET (2025-26)_Date-10-02-2026_Question paper.pdf.pdf (upload `b8ac0fbd-fcfd-477c-90ea-66e2c6edbf6b`), source question #25
- Confidence: overall=0.8, answer_key=1.0
- **Stored answer key:** '10'
- **Explanation's apparent answer:** '15' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '10' but the explanation appears to conclude '15' (detected via trailing_numeric_conclusion).

### Question `5e2e930c-e89d-4ecb-a93a-5620f54769da`

- Subject/Chapter/Topic: Zoology / Chemical Coordination and Integration / Hormones of Endocrine Glands
- Question type: multi_statement_count | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #173
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'A and D'
- **Explanation's apparent answer:** 'B and C' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A and D' but the explanation appears to conclude 'B and C' (detected via text_conclusion_cue).

### Question `6896dd01-2234-4107-84b5-f50255798820`

- Subject/Chapter/Topic: Zoology / Body Fluids and Circulation / Blood - Formed Elements
- Question type: match_following | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #140
- Confidence: overall=0.8, answer_key=1.0
- **Stored answer key:** 'A-I, B-IV, C-II, D-III'
- **Explanation's apparent answer:** 'A-III, B-IV, C-I, D-II' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A-I, B-IV, C-II, D-III' but the explanation appears to conclude 'A-III, B-IV, C-I, D-II' (detected via explicit_option_reference).

### Question `b9ee52ea-ec5b-4384-976e-70ac4f8391b9`

- Subject/Chapter/Topic: Zoology / Human Reproduction / Spermatogenesis and Semen
- Question type: single_correct | Difficulty: medium
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #170
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '40%'
- **Explanation's apparent answer:** '60%' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '40%' but the explanation appears to conclude '60%' (detected via trailing_numeric_conclusion).

### Question `d347e1fe-658b-47b8-8f6f-6482e3a89b97`

- Subject/Chapter/Topic: Zoology / Structural Organisation in Animals / Animal Tissues
- Question type: match_following | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #140
- Confidence: overall=0.8, answer_key=1.0
- **Stored answer key:** 'A-II, B-I, C-IV, D-III'
- **Explanation's apparent answer:** 'A-II, B-III, C-I, D-IV' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A-II, B-I, C-IV, D-III' but the explanation appears to conclude 'A-II, B-III, C-I, D-IV' (detected via explicit_option_reference).

### Question `d47c73d3-13df-4676-a62b-a9a45823ac02`

- Subject/Chapter/Topic: Zoology / Body Fluids and Circulation / Electrocardiograph (ECG)
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #141
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Depolarisation of the ventricles.'
- **Explanation's apparent answer:** 'Repolarisation of the ventricles.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Depolarisation of the ventricles.' but the explanation appears to conclude 'Repolarisation of the ventricles.' (detected via text_conclusion_cue).

## Non-Critical Flagged Questions (structural/completeness issues)

Total: 5. Grouped by issue code below (question IDs only — full detail in the JSON report).

- **DUPLICATE_OPTION** (4): 4795439e-e033-4f40-991e-d79e7812d1cd, 68646132-9a22-418f-84af-963d5bfff984, 8c99a101-1579-4e4e-94a7-f60d799cacf6, 9e320681-8550-4740-a9ab-16ab97295c94
- **UNEXPECTED_OPTION_COUNT** (1): 75b39d67-8c7d-4df3-988c-9e5ad07b6675

## Potential Duplicate / Near-Duplicate Questions (420)

Threshold: SequenceMatcher ratio >= 0.85, compared within the same subject only.

| Subject | Similarity | Same correct answer? | Question A | Question B |
| --- | ---: | --- | --- | --- |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `532017bf-d493-4daa-8e04-451cc8d106ac` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | yes | `532017bf-d493-4daa-8e04-451cc8d106ac` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `7386d62a-1c57-4908-a3b8-68794e19bcdd` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `7386d62a-1c57-4908-a3b8-68794e19bcdd` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `f0818b6c-6449-4b1a-ad72-f333be7b1423` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `b0416020-3013-489d-9b7d-945d2dea7ed0` | `c8229a7c-722a-4e55-8e0b-84ceaf4ad2dc` |
| Chemistry | 1.0 | **NO** | `b80c6da3-01e9-47f3-9bb8-e7b6108e4ec3` | `df57bd4e-3186-41c1-85cc-cce9cd268604` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `491e5164-e379-450e-ae63-c509d6e004a3` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `739a4455-9977-490e-8be9-f964ce9b4ed7` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `7414bd37-cdac-4339-ab05-d883e4b642f2` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `76d8f762-2ab9-4440-8f09-38be1e74eb4e` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `79bc0766-b2a1-4efa-bdae-fadfa5e7e520` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `8247d8c5-f68b-42f4-abba-091db5469519` |
| Chemistry | 1.0 | yes | `1b2716ff-4322-4822-872e-54134a50f28c` | `c135def1-af1c-49b6-89ef-a598f3277046` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `c5bd33e2-5d57-4ba9-9c43-a9cd99cec346` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `cf915bd6-3769-4750-98a3-17a123bd6b30` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `ef0c86d0-f31e-481b-8fc0-0a0b78535a42` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `739a4455-9977-490e-8be9-f964ce9b4ed7` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `7414bd37-cdac-4339-ab05-d883e4b642f2` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `76d8f762-2ab9-4440-8f09-38be1e74eb4e` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `79bc0766-b2a1-4efa-bdae-fadfa5e7e520` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `8247d8c5-f68b-42f4-abba-091db5469519` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `c135def1-af1c-49b6-89ef-a598f3277046` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `c5bd33e2-5d57-4ba9-9c43-a9cd99cec346` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `cf915bd6-3769-4750-98a3-17a123bd6b30` |
| Chemistry | 1.0 | **NO** | `491e5164-e379-450e-ae63-c509d6e004a3` | `ef0c86d0-f31e-481b-8fc0-0a0b78535a42` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `7414bd37-cdac-4339-ab05-d883e4b642f2` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `76d8f762-2ab9-4440-8f09-38be1e74eb4e` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `79bc0766-b2a1-4efa-bdae-fadfa5e7e520` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `8247d8c5-f68b-42f4-abba-091db5469519` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `c135def1-af1c-49b6-89ef-a598f3277046` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `c5bd33e2-5d57-4ba9-9c43-a9cd99cec346` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `cf915bd6-3769-4750-98a3-17a123bd6b30` |
| Chemistry | 1.0 | **NO** | `739a4455-9977-490e-8be9-f964ce9b4ed7` | `ef0c86d0-f31e-481b-8fc0-0a0b78535a42` |
| Chemistry | 1.0 | **NO** | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `76d8f762-2ab9-4440-8f09-38be1e74eb4e` |
| Chemistry | 1.0 | yes | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `79bc0766-b2a1-4efa-bdae-fadfa5e7e520` |
| Chemistry | 1.0 | **NO** | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `8247d8c5-f68b-42f4-abba-091db5469519` |
| Chemistry | 1.0 | **NO** | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `c135def1-af1c-49b6-89ef-a598f3277046` |
| Chemistry | 1.0 | **NO** | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `c5bd33e2-5d57-4ba9-9c43-a9cd99cec346` |
| Chemistry | 1.0 | **NO** | `7414bd37-cdac-4339-ab05-d883e4b642f2` | `cf915bd6-3769-4750-98a3-17a123bd6b30` |

_...and 370 more — see JSON report for the full list._

## Verification

The detection heuristic above was validated by hand, not just run once and trusted:

1. **Ground-truth case.** The UI-reported example ("Question 5", four options 4/12/14/26 cm/s, stored key = option 3 = "14 cm/s", explanation concludes "26 cm/s") was located in the database (`source_question_number=37`, Physics) and confirmed correctly detected as a CRITICAL mismatch before this audit was run at full scale.
2. **20 MISMATCH records manually read in full** (raw stored answer + full, untruncated explanation text) at each iteration of the heuristic. Three distinct false-positive patterns were found and fixed this way: (a) a bare "option N" mention being read as a conclusion even when the surrounding sentence was ruling that option OUT; (b) a numeric match firing on option sets that were not actually numeric-answer questions (e.g. a shared leading quantity like "1 g of X" reducing one option to a coincidental single number); (c) both the numeric and text strategies matching a number/phrase inside a contrast clause ("...while plants account for 22%", "...even after the helper T-lymphocytes...") instead of the actual conclusion. All three fixes are described inline in the script and reflected in the Methodology section above. Re-running after each fix reduced total mismatches from 123 to 73 across four iterations, with each drop manually confirmed to be false positives leaving the flagged set, not genuine mismatches being suppressed.
3. **20 MATCH records manually spot-checked** (false-positive-in-the-other-direction check) at the final iteration — all 20 had the stored answer and detected explanation conclusion in genuine, defensible agreement; none were found to be a MATCH that should have been UNCLEAR or MISMATCH.
4. This is real, non-exhaustive validation, not a formal accuracy measurement — the **Known limitations** subsection above documents the specific gaps found during this process that were not cheap to fix, so a human reviewer knows exactly what kind of case to double-check when reading the CRITICAL list.
