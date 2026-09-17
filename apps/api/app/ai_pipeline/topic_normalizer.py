"""Canonical topic names (per chapter) + a normaliser — same problem and
same shape as chapter_normalizer.py, one level finer-grained.

The classifier (Gemini) returns free-text topic names, and on the real data
it paraphrases the SAME topic differently across questions far more than it
does for chapter — "Bohr's Model of Atom" vs "Bohr's Atomic Model" vs
"Bohr's Model for Hydrogen Atom" vs "Bohr's Model and Energy of Hydrogen
Atom" are all the same NCERT subtopic. Persisting the raw string fragments
every topic-wise query and, more importantly, fragments topic_mastery rows
(that table groups by exact `topic` string), so a student's performance on
one real topic silently splits across near-duplicate rows.

`normalize_topic()` maps a raw model string, scoped to its (already-
canonical) chapter, to exactly one canonical topic; a string that can't be
confidently matched is returned title-cased and punctuation-cleaned (never
the raw model output) and flagged so CANONICAL_TOPICS can grow — same
contract as normalize_chapter().

Topics are keyed by CHAPTER, not (subject, chapter): a chapter name already
disambiguates enough, and "Structural Organisation in Animals" surfaces
under both Zoology and Botany in the real data (a subject-classification
slip elsewhere, out of scope here) — keying by chapter means both buckets
share the one real topic list instead of needing it duplicated.

Only chapters actually seen in the data (as of this module's writing) are
populated below. Extend CANONICAL_TOPICS as new chapters/topics surface —
same as CANONICAL_CHAPTERS's own docstring says.
"""

import difflib
import re

# Per-chapter canonical topic lists. Built from NCERT's own subsection
# structure for each chapter, cross-checked against every distinct topic
# string Gemini has actually produced for these six chapters so far.
CANONICAL_TOPICS: dict[str, list[str]] = {
    "Structure of Atom": [
        "Sub-atomic Particles",
        "Atomic Number, Mass Number, Isotopes, Isobars and Isotones",
        "Thomson's Model of Atom",
        "Bohr's Model for Hydrogen Atom",
        "Hydrogen Spectrum and Spectral Series",
        "Wave Nature of Electromagnetic Radiation",
        "Planck's Quantum Theory",
        "Photoelectric Effect",
        "Dual Behaviour of Matter",
        "Heisenberg's Uncertainty Principle",
        "Quantum Mechanical Model of Atom",
        "Quantum Numbers",
        "Shapes of Atomic Orbitals",
        "Energies of Orbitals",
        "Electronic Configuration of Atoms",
        "Isoelectronic Species",
    ],
    "Cell: The Unit of Life": [
        "Discovery of Cell",
        "Cell Theory",
        "Overview of Cell",
        "Prokaryotic Cells",
        "Prokaryotic and Eukaryotic Cells",
        "Eukaryotic Cells",
        "Cell Envelope",
        "Cell Organelles",
        "Plant Cell vs Animal Cell",
        "Introduction to Cell",
    ],
    "Structural Organisation in Animals": [
        "Animal Tissues",
        "Epithelial Tissue",
        "Connective Tissue",
        "Muscular Tissue",
        "Skeletal Tissue",
        "Neural Tissue",
    ],
    "Units and Measurements": [
        "Units and Systems of Units",
        "Dimensional Analysis",
        "Significant Figures",
        "Errors in Measurement",
        "Measuring Instruments",
        "Order of Magnitude",
        "Mathematical Tools",
    ],
    "Mathematical Tools": [
        "Vectors",
        "Trigonometry",
        "Differentiation",
        "Integration",
        "Binomial Approximation",
        "Coordinate Geometry",
        "Arithmetic Progression",
        "Algebraic Equations",
        "Mathematical Tools",
    ],
}

_ALL_CANONICAL = sorted({t for v in CANONICAL_TOPICS.values() for t in v})

# Same British/American folding as chapter_normalizer, kept independent
# (deliberately not imported) so the two modules can diverge without
# coupling — this list is topic-specific in practice even if it starts
# identical.
_SPELLING = [
    (r"organization", "organisation"),
    (r"organiz", "organis"),
    (r"ioniz", "ionis"),
    (r"analyze", "analyse"),
]

# Extra filler words beyond chapter_normalizer's set — topic phrasing uses
# "for"/"to"/"an" as connectors far more than chapter names do (e.g. "Bohr's
# Model FOR Hydrogen Atom" vs "... OF Hydrogen Atom" needs both stripped to
# collapse to one key).
_FILLER = r"\b(the|and|of|in|a|an|for|to|on)\b"


def _key(s: str) -> str:
    s = (s or "").lower().strip()
    for pat, repl in _SPELLING:
        s = re.sub(pat, repl, s)
    s = re.sub(r"[-–—:;,.()?]+", " ", s)  # punctuation -> space
    s = re.sub(_FILLER, " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# Explicit raw-phrase -> canonical overrides for real variants seen in the
# data that punctuation/spelling/filler-folding alone won't collapse (the
# core words themselves differ, e.g. "nature" vs "behaviour"). Grounded in
# the actual 91 distinct raw topic strings observed pre-normalization —
# not speculative. Applied as extra keys alongside each canonical topic's
# own key, scoped to the same chapter.
_ALIASES: dict[str, list[str]] = {
    "Structure of Atom": [
        ("Electronic Configuration", "Electronic Configuration of Atoms"),
        ("Bohr's Atomic Model", "Bohr's Model for Hydrogen Atom"),
        ("Bohr's Model of Atom", "Bohr's Model for Hydrogen Atom"),
        ("Bohr's Model and Energy of Electrons", "Bohr's Model for Hydrogen Atom"),
        ("Energy of electron in Bohr's orbit", "Bohr's Model for Hydrogen Atom"),
        ("de Broglie's relationship", "Dual Behaviour of Matter"),
        ("Dual Nature of Matter and de Broglie Relationship", "Dual Behaviour of Matter"),
        ("Dual Nature of Matter and de Broglie's Relationship", "Dual Behaviour of Matter"),
        ("Hydrogen Spectrum", "Hydrogen Spectrum and Spectral Series"),
    ],
    "Cell: The Unit of Life": [
        ("Cell Membrane Structure and Composition", "Cell Envelope"),
        ("Cell: The Unit of Life", "Overview of Cell"),
        ("Eukaryotic Cell", "Eukaryotic Cells"),
        ("Introduction to Cell Biology", "Introduction to Cell"),
        ("Prokaryotic cell", "Prokaryotic Cells"),
        ("Cell membrane", "Cell Envelope"),
        ("Cell Structure and Function", "Overview of Cell"),
        ("Difference between Plant and Animal Cells", "Plant Cell vs Animal Cell"),
        ("Prokaryotic Cells (Bacterial Morphology)", "Prokaryotic Cells"),
        ("What is a Cell?", "Introduction to Cell"),
        ("Microscopy and Cell Overview", "Overview of Cell"),
    ],
    "Structural Organisation in Animals": [
        ("Muscle Tissue", "Muscular Tissue"),
        ("Animal Tissues - Epithelial Tissue", "Epithelial Tissue"),
        ("Animal Tissues - Muscular Tissue", "Muscular Tissue"),
        ("Skeletal Tissue (Bone)", "Skeletal Tissue"),
    ],
    "Units and Measurements": [
        ("Vernier Calipers", "Measuring Instruments"),
        ("Least Count of Measuring Instruments", "Measuring Instruments"),
        ("Units of Measurement", "Units and Systems of Units"),
        ("Measurement of length", "Measuring Instruments"),
        ("Error Analysis", "Errors in Measurement"),
        ("System of units and conversion", "Units and Systems of Units"),
        ("Measurement and Errors", "Errors in Measurement"),
        ("SI Units", "Units and Systems of Units"),
        ("Basic Mathematics", "Mathematical Tools"),
        ("Measurement of Length (Screw Gauge)", "Measuring Instruments"),
    ],
}


def _build_index() -> dict[str, dict[str, str]]:
    index: dict[str, dict[str, str]] = {}
    for chapter, topics in CANONICAL_TOPICS.items():
        by_key = {_key(t): t for t in topics}
        for raw, canon in _ALIASES.get(chapter, []):
            by_key[_key(raw)] = canon
        index[chapter] = by_key
    return index


_INDEX = _build_index()
_ALL_KEYS = {k: c for by_key in _INDEX.values() for k, c in by_key.items()}


def _title_clean(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = re.sub(r"\s*[-–—:]\s*", ": ", s, count=1) if re.search(r"\s[-–—:]\s", s) else s
    return s.strip(" .,-:;")


def normalize_topic(raw: str, chapter: str | None = None) -> tuple[str, bool]:
    """Return (canonical_topic, matched) — same contract as
    normalize_chapter(). `chapter` should already be the canonical chapter
    name (normalize_chapter's own output), since topics are scoped by it."""
    if not raw or not raw.strip():
        return "", False

    pool_keys = _INDEX.get(chapter or "", {})

    k = _key(raw)
    if k in pool_keys:
        return pool_keys[k], True
    if k in _ALL_KEYS:  # right topic, wrong/unknown chapter bucket — still canonicalise
        return _ALL_KEYS[k], True

    if pool_keys:
        close = difflib.get_close_matches(k, list(pool_keys), n=1, cutoff=0.82)
        if close:
            return pool_keys[close[0]], True
    close = difflib.get_close_matches(k, list(_ALL_KEYS), n=1, cutoff=0.88)
    if close:
        return _ALL_KEYS[close[0]], True

    # Section-title concatenation, same idea as chapter_normalizer but ALSO
    # splitting on the word "and" (not just "&"/","/"/") — topic phrasing
    # concatenates with "and" far more often than chapter names do (e.g.
    # "Dimensional Analysis and its Applications"). Resolve only if EXACTLY
    # ONE part matches — two+ parts resolving means the raw string
    # genuinely spans multiple real topics, which stays flagged rather
    # than guessed at.
    parts = [p for p in re.split(r"\s*(?:,|/| & | and )\s*", raw) if p.strip()]
    if len(parts) > 1:
        hits = []
        for p in parts:
            pk = _key(p)
            hit = pool_keys.get(pk) or _ALL_KEYS.get(pk)
            if hit:
                hits.append(hit)
        if len(hits) == 1:
            return hits[0], True
        if hits:
            return hits[0], False

    return _title_clean(raw), False
