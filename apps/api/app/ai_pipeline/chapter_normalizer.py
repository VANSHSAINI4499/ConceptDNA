"""Canonical NEET Class-11 chapter names + a normaliser.

The classifier (Gemini) returns free-text chapter names, and on the real
data it produces the SAME chapter under different punctuation/spelling
across questions — "Cell - The Unit of Life" vs "Cell: The Unit of Life",
"Structural Organisation" vs "Structural Organization". Persisting the raw
string fragments every chapter-wise query. `normalize_chapter()` maps a
raw model string to exactly one canonical form; a string that can't be
confidently matched is returned title-cased and punctuation-cleaned (never
the raw model output) and flagged so CANONICAL_CHAPTERS can grow.

Used by scripts/classify_pdf_ingest.py and any future pdf_ingest
classification path — one place, so grouping never breaks.
"""

import difflib
import re

# NCERT / standard PW-coaching Class-11 chapter names, per subject. British
# spelling ("Organisation") to match NCERT. Extend as new papers surface
# chapters not listed here.
CANONICAL_CHAPTERS: dict[str, list[str]] = {
    "Physics": [
        "Mathematical Tools",
        "Units and Measurements",
        "Motion in a Straight Line",
        "Motion in a Plane",
        "Laws of Motion",
        "Work, Energy and Power",
        "System of Particles and Rotational Motion",
        "Gravitation",
        "Mechanical Properties of Solids",
        "Mechanical Properties of Fluids",
        "Thermal Properties of Matter",
        "Thermodynamics",
        "Kinetic Theory",
        "Oscillations",
        "Waves",
    ],
    "Chemistry": [
        "Some Basic Concepts of Chemistry",
        "Structure of Atom",
        "Classification of Elements and Periodicity in Properties",
        "Chemical Bonding and Molecular Structure",
        "Chemical Thermodynamics",
        "Equilibrium",
        "Redox Reactions",
        "The p-Block Elements",
        "Organic Chemistry - Some Basic Principles and Techniques",
        "Hydrocarbons",
    ],
    "Botany": [
        "The Living World",
        "Biological Classification",
        "Plant Kingdom",
        "Morphology of Flowering Plants",
        "Anatomy of Flowering Plants",
        "Cell: The Unit of Life",
        "Cell Cycle and Cell Division",
        "Photosynthesis in Higher Plants",
        "Respiration in Plants",
        "Plant Growth and Development",
    ],
    "Zoology": [
        "Animal Kingdom",
        "Structural Organisation in Animals",
        "Breathing and Exchange of Gases",
        "Body Fluids and Circulation",
        "Excretory Products and their Elimination",
        "Locomotion and Movement",
        "Neural Control and Coordination",
        "Chemical Coordination and Integration",
        "Biomolecules",
    ],
}

_ALL_CANONICAL = sorted({c for v in CANONICAL_CHAPTERS.values() for c in v})

# British<->American and a few common variants the model emits.
_SPELLING = [
    (r"organization", "organisation"),
    (r"organiz", "organis"),
    (r"ioniz", "ionis"),
    (r"analyze", "analyse"),
]


def _key(s: str) -> str:
    """Loose comparison key: lowercase, spelling-folded, punctuation and
    filler stripped, whitespace collapsed."""
    s = (s or "").lower().strip()
    for pat, repl in _SPELLING:
        s = re.sub(pat, repl, s)
    s = re.sub(r"[-–—:;,.()]+", " ", s)          # punctuation -> space
    s = re.sub(r"\b(the|and|of|in|a)\b", " ", s)  # drop filler words
    s = re.sub(r"\s+", " ", s).strip()
    return s


_CANON_BY_KEY = {_key(c): c for c in _ALL_CANONICAL}
_KEYS = list(_CANON_BY_KEY)


def _title_clean(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = re.sub(r"\s*[-–—:]\s*", ": ", s, count=1) if re.search(r"\s[-–—:]\s", s) else s
    return s.strip(" .,-:;")


def normalize_chapter(raw: str, subject: str | None = None) -> tuple[str, bool]:
    """Return (canonical_chapter, matched). `matched=False` means no
    confident canonical hit — the returned string is a cleaned form of the
    input (title-cased, tidy punctuation), never the raw model output, and
    the caller should surface it so CANONICAL_CHAPTERS can be extended."""
    if not raw or not raw.strip():
        return "", False

    pool = CANONICAL_CHAPTERS.get(subject or "", _ALL_CANONICAL)
    pool_keys = {_key(c): c for c in pool}

    k = _key(raw)
    if k in pool_keys:
        return pool_keys[k], True
    if k in _CANON_BY_KEY:  # right chapter, wrong subject bucket — still canonicalise
        return _CANON_BY_KEY[k], True

    close = difflib.get_close_matches(k, list(pool_keys), n=1, cutoff=0.82)
    if close:
        return pool_keys[close[0]], True
    close = difflib.get_close_matches(k, _KEYS, n=1, cutoff=0.88)
    if close:
        return _CANON_BY_KEY[close[0]], True

    # Section-title concatenation: the model sometimes returns the paper's
    # whole section heading ("Units and Measurements, Mathematical Tools")
    # as one chapter. Split on comma / " and " / " & " / " / "; if EXACTLY
    # ONE part resolves to a canonical, use it. If two+ parts resolve, it's
    # genuinely ambiguous -> flagged (matched=False) with the first.
    parts = [p for p in re.split(r"\s*(?:,|/| & )\s*", raw) if p.strip()]
    if len(parts) > 1:
        hits = []
        for p in parts:
            pk = _key(p)
            if pk in _CANON_BY_KEY:
                hits.append(_CANON_BY_KEY[pk])
        if len(hits) == 1:
            return hits[0], True
        if hits:
            return hits[0], False

    return _title_clean(raw), False
