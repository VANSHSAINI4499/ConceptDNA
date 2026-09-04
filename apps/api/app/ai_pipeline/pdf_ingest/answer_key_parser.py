"""Deterministic answer-key parsing (plan §7 Phase 4 + §5 check 3): "N.
(option)" per subject block -> {N: option}, every option validated 1-4.

Confirmed live against the real fixture: this block extracts with zero
Private-Use-Area glyphs and a clean, uniform "N.\\n(opt)\\n" repeating
pattern — the highest-confidence deterministic parse in this whole pipeline,
no vision fallback ever needed for this stage on documents of this format.
"""

import re
from dataclasses import dataclass

# Subject headers as literally printed, e.g. "(PHYSICS)" — parenthesized,
# upper-case, alone on their own line. Detected from the document itself
# (plan §7 Phase 5: "fixed ranges only as a fallback... not a hardcoded
# rule") — used here purely as free provenance, not as a final subject
# classification, which stays Phase 5's job.
SUBJECT_HEADER_RE = re.compile(r"^\((?P<subject>[A-Z]+)\)[ \t]*$", re.MULTILINE)
ENTRY_RE = re.compile(r"(?P<num>\d{1,3})\.\s*\((?P<opt>[1-4])\)", re.MULTILINE)


@dataclass(frozen=True)
class ParsedAnswer:
    question_number: int
    correct_option: int  # 1-4
    subject_hint: str | None  # provenance only — never authoritative (Phase 5 decides subject)


@dataclass(frozen=True)
class AnswerKeyParseResult:
    answers: list[ParsedAnswer]
    duplicate_numbers: list[int]
    invalid_options: list[tuple[int, str]]  # (question_number, raw_option_text) that wasn't 1-4


def parse_answer_key(answer_key_block_text: str, expected_max: int = 180) -> AnswerKeyParseResult:
    """`answer_key_block_text` is the ANSWER KEY section only — the caller
    (pipeline.py) is responsible for slicing that out from the
    "Hints & Solutions" section, since only one of the two should ever be
    fed here (both contain "N. (opt)" but only this one is the actual key).
    """
    headers = list(SUBJECT_HEADER_RE.finditer(answer_key_block_text))

    def subject_for(pos: int) -> str | None:
        current = None
        for h in headers:
            if h.start() <= pos:
                current = h.group("subject")
            else:
                break
        return current

    seen: dict[int, list[ParsedAnswer]] = {}
    invalid: list[tuple[int, str]] = []
    for m in ENTRY_RE.finditer(answer_key_block_text):
        n = int(m.group("num"))
        if not (1 <= n <= expected_max):
            continue
        opt_raw = m.group("opt")
        try:
            opt = int(opt_raw)
        except ValueError:
            invalid.append((n, opt_raw))
            continue
        if not (1 <= opt <= 4):
            invalid.append((n, opt_raw))
            continue
        seen.setdefault(n, []).append(ParsedAnswer(n, opt, subject_for(m.start())))

    duplicates = [n for n, v in seen.items() if len(v) > 1]
    answers = [v[0] for v in seen.values()]  # first occurrence per number; duplicates reported, not silently merged
    answers.sort(key=lambda a: a.question_number)

    return AnswerKeyParseResult(answers=answers, duplicate_numbers=sorted(duplicates), invalid_options=invalid)
