# ConceptDNA — Question Bank Integrity Audit

Generated: 2026-08-20T08:57:13.891058+00:00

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
| &nbsp;&nbsp;— status = approved | 1811 |
| &nbsp;&nbsp;— status = rejected | 3 |
| Approved questions | 1811 |
| Successfully audited | 1811 |
| Skipped (audit error) | 0 |
| Explanation/answer-key MISMATCH | 43 |
| Explanation/answer-key MATCH | 530 |
| Unclear explanations | 1238 |
| Missing explanations | 0 |
| Missing answer keys (MISSING_CORRECT_OPTION) | 0 |
| Multiple correct answers | 0 |
| Missing options | 0 |
| Empty options | 1 |
| Duplicate option rows | 11 |
| Stale answer-key metadata (post-hoc edit signal) | 47 |
| Potential duplicate/near-duplicate questions | 655 |
| **Total flagged questions** | **95** |
| **Critical mismatches** | **43** |

### Severity Breakdown

| Severity | Count |
| --- | ---: |
| CRITICAL | 43 |
| HIGH | 1 |
| MEDIUM | 40 |
| LOW | 11 |

## Subject Summary

| Subject | Total | Mismatch | % | Unclear | Missing Key | Other Issues |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Physics | 429 | 12 | 2.8 | 229 | 0 | 37 |
| Chemistry | 459 | 17 | 3.7 | 289 | 0 | 18 |
| Botany | 520 | 9 | 1.7 | 417 | 0 | 2 |
| Zoology | 403 | 5 | 1.2 | 303 | 0 | 5 |

## Difficulty Summary

| Difficulty | Total | Mismatch | % | Unclear | Other Issues |
| --- | ---: | ---: | ---: | ---: | ---: |
| easy | 901 | 17 | 1.9 | 617 | 19 |
| medium | 882 | 24 | 2.7 | 605 | 38 |
| hard | 28 | 2 | 7.1 | 16 | 5 |

## Confidence vs. Mismatch Rate

| Confidence bucket | Total | Mismatches | Mismatch % |
| --- | ---: | ---: | ---: |
| < 0.50 | 105 | 7 | 6.7 |
| 0.50–0.70 | 68 | 2 | 2.9 |
| 0.70–0.85 | 268 | 7 | 2.6 |
| 0.85–0.95 | 133 | 5 | 3.8 |
| > 0.95 | 1237 | 22 | 1.8 |

## Critical Mismatches — full detail (43 total, showing all)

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
- **Stored answer key:** '7'
- **Explanation's apparent answer:** '5' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 0 ('8') but is_correct is now set on a different option ('7') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '7' but the explanation appears to conclude '5' (detected via trailing_numeric_conclusion).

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
- **Stored answer key:** '3'
- **Explanation's apparent answer:** '2' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 3 ('4') but is_correct is now set on a different option ('3') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '3' but the explanation appears to conclude '2' (detected via trailing_numeric_conclusion).

### Question `7b6d1319-7bf9-484b-ac98-23af4cd36b6c`

- Subject/Chapter/Topic: Chemistry / Equilibrium / Buffer Solutions
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #79
- Confidence: overall=0.4, answer_key=0.95
- **Stored answer key:** '9.85'
- **Explanation's apparent answer:** '8.9' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: 5 option(s); NEET MCQs are expected to have exactly 4. | Stored correct option is '9.85' but the explanation appears to conclude '8.9' (detected via trailing_numeric_conclusion).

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

### Question `c135def1-af1c-49b6-89ef-a598f3277046`

- Subject/Chapter/Topic: Chemistry / Organic Chemistry - Some Basic Principles and Techniques / Qualitative Analysis of Organic Compounds
- Question type: match_following | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #49
- Confidence: overall=0.8, answer_key=0.95
- **Stored answer key:** 'A-II; B-III; C-IV; D-I'
- **Explanation's apparent answer:** 'A-II; B-I; C-IV; D-III' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 2 ('A-IV; B-III; C-II; D-I') but is_correct is now set on a different option ('A-II; B-III; C-IV; D-I') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is 'A-II; B-III; C-IV; D-I' but the explanation appears to conclude 'A-II; B-I; C-IV; D-III' (detected via explicit_option_reference).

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

### Question `e6c13ead-720a-4c75-b2e8-119c1295906e`

- Subject/Chapter/Topic: Chemistry / Some Basic Principles of Organic Chemistry / Purification and Characterisation of Organic Compounds
- Question type: single_correct | Difficulty: easy
- Source paper: MS-14_15-Feb-2026_ROI_Dropper_Ph-3_Code_934_Questions.pdf.pdf (upload `44abcc7f-551b-4adf-ae2b-cde7650797d8`), source question #75
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Eluant'
- **Explanation's apparent answer:** 'Adsorbent' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Eluant' but the explanation appears to conclude 'Adsorbent' (detected via text_conclusion_cue).

### Question `e93ee275-4a7a-45c1-b3d3-9e3dd0c0e668`

- Subject/Chapter/Topic: Chemistry / Hydrocarbons / Chemical Properties of Alkynes
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #83
- Confidence: overall=0.3, answer_key=0.99
- **Stored answer key:** 'Trans-pent-2-ene (alternate drawing)'
- **Explanation's apparent answer:** 'Trans-pent-2-ene' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Trans-pent-2-ene (alternate drawing)' but the explanation appears to conclude 'Trans-pent-2-ene' (detected via text_conclusion_cue).

### Question `f5c7c433-c3e7-4c71-826b-4ef0f7b59dba`

- Subject/Chapter/Topic: Chemistry / Coordination Compounds / Crystal Field Theory
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #56
- Confidence: overall=0.2, answer_key=1.0
- **Stored answer key:** '(d_{xy} = d_{yz} = d_{xz}) (d_{x^2-y^2} = d_{z^2})'
- **Explanation's apparent answer:** 'd_{xy} = d_{yz} = d_{xz}' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '(d_{xy} = d_{yz} = d_{xz}) (d_{x^2-y^2} = d_{z^2})' but the explanation appears to conclude 'd_{xy} = d_{yz} = d_{xz}' (detected via text_conclusion_cue).

### Question `0168d020-c55d-4fbf-9302-52efd80e1d10`

- Subject/Chapter/Topic: Physics / Nuclei / Binding Energy per Nucleon
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #43
- Confidence: overall=0.95, answer_key=0.99
- **Stored answer key:** '4(x_2 - x_1)'
- **Explanation's apparent answer:** '2(x_1 + x_2)' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 3 ('2(x_2 - x_1)') but is_correct is now set on a different option ('4(x_2 - x_1)') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '4(x_2 - x_1)' but the explanation appears to conclude '2(x_1 + x_2)' (detected via explicit_option_reference).

### Question `3a8e5b5f-b8f0-4eff-94d7-6dee0d4a5e0d`

- Subject/Chapter/Topic: Physics / Kinetic Theory of Gases / Molecular Speeds (RMS, Average, and Most Probable Speed)
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `1739deb5-09fb-48c8-b7d0-cf97121c1b4e`), source question #8
- Confidence: overall=0.85, answer_key=0.85
- **Stored answer key:** '28'
- **Explanation's apparent answer:** '8' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '28' but the explanation appears to conclude '8' (detected via trailing_numeric_conclusion).

### Question `3f59efde-bafe-46a5-b46a-bff0b836cbbe`

- Subject/Chapter/Topic: Physics / Moving Charges and Magnetism / Motion of a charged particle in a magnetic field
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #19
- Confidence: overall=0.2, answer_key=0.2
- **Stored answer key:** 'Helical'
- **Explanation's apparent answer:** 'Circular' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Helical' but the explanation appears to conclude 'Circular' (detected via text_conclusion_cue).

### Question `44a686ad-6f4c-4a4b-bdbf-6e83cc998d5c`

- Subject/Chapter/Topic: Physics / Electrostatic Potential and Capacitance / Electrostatic Potential Energy
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-10_Class-Dropper_Set-03 NEET (2025-26)_Date-29-03-2026_Question paper.pdf.pdf (upload `35c03646-5927-41e4-a175-74a422d749fd`), source question #38
- Confidence: overall=0.7, answer_key=0.7
- **Stored answer key:** '4.50\\text{ J}'
- **Explanation's apparent answer:** '3.75\\text{ J}' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 1 ('3.75\\text{ J}') but is_correct is now set on a different option ('4.50\\text{ J}') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '4.50\\text{ J}' but the explanation appears to conclude '3.75\\text{ J}' (detected via trailing_numeric_conclusion).

### Question `89ff4b34-b5d7-494f-9c12-9658db8225b9`

- Subject/Chapter/Topic: Physics / Motion in a Straight Line / Kinematic Equations for Uniformly Accelerated Motion
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #33
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '30 m'
- **Explanation's apparent answer:** '20 m' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 1 ('40 m') but is_correct is now set on a different option ('30 m') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '30 m' but the explanation appears to conclude '20 m' (detected via trailing_numeric_conclusion).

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
- **Stored answer key:** '\\frac{2a}{A}'
- **Explanation's apparent answer:** '\\frac{A}{2a}' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 3 ('\\frac{a}{A}') but is_correct is now set on a different option ('\\frac{2a}{A}') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '\\frac{2a}{A}' but the explanation appears to conclude '\\frac{A}{2a}' (detected via explicit_option_reference).

### Question `96252234-4e2f-41a3-baea-befc2e2ec81d`

- Subject/Chapter/Topic: Physics / Ray Optics and Optical Instruments / Refraction at plane surfaces
- Question type: image_dependent | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #40
- Confidence: overall=0.8, answer_key=0.9
- **Stored answer key:** '2a + 2b'
- **Explanation's apparent answer:** '\\frac{2}{\\sqrt{3}}a + 2b' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 0 ('2a + \\frac{2b}{\\sqrt{3}}') but is_correct is now set on a different option ('2a + 2b') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '2a + 2b' but the explanation appears to conclude '\\frac{2}{\\sqrt{3}}a + 2b' (detected via explicit_option_reference).

### Question `bb03e38b-0915-4149-b8f2-c3ed824018d9`

- Subject/Chapter/Topic: Physics / Electromagnetic Induction / Self-Inductance
- Question type: image_dependent | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #20
- Confidence: overall=0.2, answer_key=1.0
- **Stored answer key:** '$0.01\\text{ H}$'
- **Explanation's apparent answer:** '$0.05\\text{ H}$' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '$0.01\\text{ H}$' but the explanation appears to conclude '$0.05\\text{ H}$' (detected via trailing_numeric_conclusion).

### Question `c7464d24-b811-40f3-bfae-4ef2b46d7677`

- Subject/Chapter/Topic: Physics / Oscillations / Simple Harmonic Motion
- Question type: single_correct | Difficulty: medium
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #7
- Confidence: overall=0.95, answer_key=1.0
- **Stored answer key:** '4 s'
- **Explanation's apparent answer:** '3 s' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: metadata says the model originally picked option at position 0 ('1 s') but is_correct is now set on a different option ('4 s') — looks like a post-hoc edit that didn't regenerate the explanation. | Stored correct option is '4 s' but the explanation appears to conclude '3 s' (detected via trailing_numeric_conclusion).

### Question `dbdc14fe-d5a4-4395-abcd-9ef21bf5ced4`

- Subject/Chapter/Topic: Physics / Motion in a Plane / Relative Velocity
- Question type: single_correct | Difficulty: medium
- Source paper: MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf (upload `13091821-e522-447e-aeba-b72e29389031`), source question #20
- Confidence: overall=0.85, answer_key=0.85
- **Stored answer key:** '$(2\\hat{i}-2\\hat{j})\\text{ m/s}$'
- **Explanation's apparent answer:** '$(2\\hat{i}+2\\hat{j})\\text{ m/s}$' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '$(2\\hat{i}-2\\hat{j})\\text{ m/s}$' but the explanation appears to conclude '$(2\\hat{i}+2\\hat{j})\\text{ m/s}$' (detected via explicit_option_reference).

### Question `f232dd3c-b951-4ddf-9548-39e45b273df5`

- Subject/Chapter/Topic: Physics / Laws of Motion / Newton's First Law and Inertia
- Question type: single_correct | Difficulty: medium
- Source paper: MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf (upload `e790b4be-ad5f-4004-826f-a32b5ea286ed`), source question #14
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** 'Both (1) and (3)'
- **Explanation's apparent answer:** 'may not be accelerated.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Both (1) and (3)' but the explanation appears to conclude 'may not be accelerated.' (detected via text_conclusion_cue).

### Question `6896dd01-2234-4107-84b5-f50255798820`

- Subject/Chapter/Topic: Zoology / Body Fluids and Circulation / Blood - Formed Elements
- Question type: match_following | Difficulty: medium
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #140
- Confidence: overall=0.8, answer_key=1.0
- **Stored answer key:** 'A-I, B-IV, C-II, D-III'
- **Explanation's apparent answer:** 'A-III, B-IV, C-I, D-II' (detected via `explicit_option_reference`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A-I, B-IV, C-II, D-III' but the explanation appears to conclude 'A-III, B-IV, C-I, D-II' (detected via explicit_option_reference).

### Question `9c6b634c-fd4d-4b4b-86da-20bb371246a6`

- Subject/Chapter/Topic: Zoology / Biotechnology and its Applications / Biotechnological Applications in Agriculture and Medicine
- Question type: match_following | Difficulty: medium
- Source paper: Mastery Test Series-2.5_DROPPER NEET (2025-26)_Date-09-04-2026_Question paper (1).pdf.pdf (upload `f732ec77-242a-465e-a41d-9e4482bf5d81`), source question #171
- Confidence: overall=0.5, answer_key=1.0
- **Stored answer key:** 'A-III, B-IV, C-I, D-II'
- **Explanation's apparent answer:** 'A-III, B-I, C-IV, D-II' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'A-III, B-IV, C-I, D-II' but the explanation appears to conclude 'A-III, B-I, C-IV, D-II' (detected via text_conclusion_cue).

### Question `b9ee52ea-ec5b-4384-976e-70ac4f8391b9`

- Subject/Chapter/Topic: Zoology / Human Reproduction / Spermatogenesis and Semen
- Question type: single_correct | Difficulty: medium
- Source paper: Mastery Test Series-1.7_DROPPER NEET (2025-26)_Date-26-02-2026_Question paper.pdf.pdf (upload `66217d94-5be4-4ffe-ab85-dde5eff251ba`), source question #170
- Confidence: overall=0.95, answer_key=0.95
- **Stored answer key:** '40%'
- **Explanation's apparent answer:** '60%' (detected via `trailing_numeric_conclusion`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is '40%' but the explanation appears to conclude '60%' (detected via trailing_numeric_conclusion).

### Question `d47c73d3-13df-4676-a62b-a9a45823ac02`

- Subject/Chapter/Topic: Zoology / Body Fluids and Circulation / Electrocardiograph (ECG)
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf (upload `67935fac-897f-440a-a2bd-5427cd63668c`), source question #141
- Confidence: overall=1.0, answer_key=1.0
- **Stored answer key:** 'Depolarisation of the ventricles.'
- **Explanation's apparent answer:** 'Repolarisation of the ventricles.' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'Depolarisation of the ventricles.' but the explanation appears to conclude 'Repolarisation of the ventricles.' (detected via text_conclusion_cue).

### Question `e8c88807-cae3-471b-8ec4-609d967bcf19`

- Subject/Chapter/Topic: Zoology / Biotechnology and its Applications / Genetically Engineered Insulin
- Question type: single_correct | Difficulty: easy
- Source paper: AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf (upload `f3d48096-4d28-473c-994b-e0b6d3c4f910`), source question #165
- Confidence: overall=0.6, answer_key=1.0
- **Stored answer key:** 'The C peptide'
- **Explanation's apparent answer:** 'Disulphide bridges' (detected via `text_conclusion_cue`)
- **Status: CRITICAL MISMATCH**
- Reason: Stored correct option is 'The C peptide' but the explanation appears to conclude 'Disulphide bridges' (detected via text_conclusion_cue).

## Non-Critical Flagged Questions (structural/completeness issues)

Total: 52. Grouped by issue code below (question IDs only — full detail in the JSON report).

- **DUPLICATE_OPTION** (11): 0e20b37c-5d86-4692-9f1b-06366a25ca8c, 4144addb-ebe6-4d69-a46b-21f6e9822086, 4795439e-e033-4f40-991e-d79e7812d1cd, 6519d150-59ee-4490-bf2f-c58477792091, 68646132-9a22-418f-84af-963d5bfff984, 79cb5787-0b76-48f4-be6d-64a3a87ba849, 8c99a101-1579-4e4e-94a7-f60d799cacf6, 9e320681-8550-4740-a9ab-16ab97295c94, a0c7ce62-0a8c-4cb0-8a3c-f1ac3025969a, b1dad6c7-fc55-4151-9657-d030045b1d72, fb4cd2a5-747d-4ba0-8fb8-097eb1a36999
- **EMPTY_OPTION** (1): cf258af1-90e8-4258-8292-8d4ada5d283d
- **STALE_ANSWER_KEY_METADATA** (38): 1497795a-b149-403e-b184-709d8e7a6619, 1d978d92-7b79-4a04-8e8c-6898b9d7b86d, 2271ac67-d124-4305-bcd2-1741340419b9, 269cdcd4-edab-4c7a-b2f1-abd0afef97d7, 328ca278-2b3e-4dd5-9814-711ac0736c3b, 38f8cad4-594a-4e5f-8cdc-eb807f370e86, 3b11fa34-177c-4b1d-bc91-dcd9b71a0a77, 3e05ec1c-89c3-448e-b015-48d33dbedebd, 43199c56-933d-49bd-a992-27d9900fa120, 489d9cb3-48e4-4d42-9f92-b2f09cbda841, 4a218162-2bd0-4a42-aa08-4fd42c530bc8, 5e2e930c-e89d-4ecb-a93a-5620f54769da, 5f3dd4bb-086e-45e4-ae6b-6d996bf09937, 679a374a-9142-4f97-ba17-4dbbad14ce8a, 7cdc53cb-7202-49e1-858f-390a97ecb6b1 ...
- **UNEXPECTED_OPTION_COUNT** (2): 75b39d67-8c7d-4df3-988c-9e5ad07b6675, e75fef9f-a183-4ef8-926e-a9b6e3909127

## Potential Duplicate / Near-Duplicate Questions (655)

Threshold: SequenceMatcher ratio >= 0.85, compared within the same subject only.

| Subject | Similarity | Same correct answer? | Question A | Question B |
| --- | ---: | --- | --- | --- |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` |
| Chemistry | 1.0 | yes | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `532017bf-d493-4daa-8e04-451cc8d106ac` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `63d619ed-0959-4cd2-9140-8584c62c8530` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `0d907446-d6fd-4ebc-8f44-dfb4b7c71203` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `532017bf-d493-4daa-8e04-451cc8d106ac` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `63d619ed-0959-4cd2-9140-8584c62c8530` |
| Chemistry | 1.0 | yes | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `1dea3d4b-dcd6-421c-b1f6-72243a7be0e0` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `532017bf-d493-4daa-8e04-451cc8d106ac` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `63d619ed-0959-4cd2-9140-8584c62c8530` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `2f7fb104-b892-4fef-b089-e0d3f562eb4f` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `63d619ed-0959-4cd2-9140-8584c62c8530` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `532017bf-d493-4daa-8e04-451cc8d106ac` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | yes | `532017bf-d493-4daa-8e04-451cc8d106ac` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `63d619ed-0959-4cd2-9140-8584c62c8530` | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` |
| Chemistry | 1.0 | **NO** | `63d619ed-0959-4cd2-9140-8584c62c8530` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `63d619ed-0959-4cd2-9140-8584c62c8530` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `63d619ed-0959-4cd2-9140-8584c62c8530` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `7386d62a-1c57-4908-a3b8-68794e19bcdd` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `737cefc9-1bb7-4de8-9b0f-2da9c48b7b1b` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `7386d62a-1c57-4908-a3b8-68794e19bcdd` | `f0818b6c-6449-4b1a-ad72-f333be7b1423` |
| Chemistry | 1.0 | **NO** | `7386d62a-1c57-4908-a3b8-68794e19bcdd` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `f0818b6c-6449-4b1a-ad72-f333be7b1423` | `fd90f735-2844-45cf-8801-27008960c53c` |
| Chemistry | 1.0 | **NO** | `60ad07e4-9584-422f-b8e0-ccfad098db57` | `74d4825e-a1fc-4200-9d6d-54ac433688da` |
| Chemistry | 1.0 | **NO** | `b0416020-3013-489d-9b7d-945d2dea7ed0` | `c8229a7c-722a-4e55-8e0b-84ceaf4ad2dc` |
| Chemistry | 1.0 | **NO** | `137279b1-b4fe-4242-b263-453c40a5e211` | `b80c6da3-01e9-47f3-9bb8-e7b6108e4ec3` |
| Chemistry | 1.0 | **NO** | `137279b1-b4fe-4242-b263-453c40a5e211` | `df57bd4e-3186-41c1-85cc-cce9cd268604` |
| Chemistry | 1.0 | **NO** | `b80c6da3-01e9-47f3-9bb8-e7b6108e4ec3` | `df57bd4e-3186-41c1-85cc-cce9cd268604` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `37bf5598-3758-4738-9702-43fc7b24e6df` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `491e5164-e379-450e-ae63-c509d6e004a3` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `739a4455-9977-490e-8be9-f964ce9b4ed7` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `7414bd37-cdac-4339-ab05-d883e4b642f2` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `76d8f762-2ab9-4440-8f09-38be1e74eb4e` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `79bc0766-b2a1-4efa-bdae-fadfa5e7e520` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `8247d8c5-f68b-42f4-abba-091db5469519` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `c135def1-af1c-49b6-89ef-a598f3277046` |
| Chemistry | 1.0 | **NO** | `1b2716ff-4322-4822-872e-54134a50f28c` | `c5bd33e2-5d57-4ba9-9c43-a9cd99cec346` |

_...and 605 more — see JSON report for the full list._

## Verification

The detection heuristic above was validated by hand, not just run once and trusted:

1. **Ground-truth case.** The UI-reported example ("Question 5", four options 4/12/14/26 cm/s, stored key = option 3 = "14 cm/s", explanation concludes "26 cm/s") was located in the database (`source_question_number=37`, Physics) and confirmed correctly detected as a CRITICAL mismatch before this audit was run at full scale.
2. **20 MISMATCH records manually read in full** (raw stored answer + full, untruncated explanation text) at each iteration of the heuristic. Three distinct false-positive patterns were found and fixed this way: (a) a bare "option N" mention being read as a conclusion even when the surrounding sentence was ruling that option OUT; (b) a numeric match firing on option sets that were not actually numeric-answer questions (e.g. a shared leading quantity like "1 g of X" reducing one option to a coincidental single number); (c) both the numeric and text strategies matching a number/phrase inside a contrast clause ("...while plants account for 22%", "...even after the helper T-lymphocytes...") instead of the actual conclusion. All three fixes are described inline in the script and reflected in the Methodology section above. Re-running after each fix reduced total mismatches from 123 to 73 across four iterations, with each drop manually confirmed to be false positives leaving the flagged set, not genuine mismatches being suppressed.
3. **20 MATCH records manually spot-checked** (false-positive-in-the-other-direction check) at the final iteration — all 20 had the stored answer and detected explanation conclusion in genuine, defensible agreement; none were found to be a MATCH that should have been UNCLEAR or MISMATCH.
4. This is real, non-exhaustive validation, not a formal accuracy measurement — the **Known limitations** subsection above documents the specific gaps found during this process that were not cheap to fix, so a human reviewer knows exactly what kind of case to double-check when reading the CRITICAL list.
