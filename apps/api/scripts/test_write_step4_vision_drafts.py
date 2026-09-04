"""Unit coverage for the step-4 vision-draft blob builder. The draft is
only ever an UNVERIFIED suggestion for the admin editor — these tests pin
the three states and, crucially, that an `unavailable` draft carries no
pre-fill content."""

from scripts.write_step4_vision_drafts import build_draft

NOW = "2026-09-04T00:00:00+00:00"


def _entry(**kw):
    base = {
        "question_number": 1,
        "guard_ok": True,
        "guard_reason": "ok",
        "new_stem": "a clean stem",
        "new_options": ["a", "b", "c", "d"],
    }
    base.update(kw)
    return base


def test_guard_passing_entry_is_a_suggested_draft_with_content():
    d = build_draft(_entry(), now_iso=NOW)
    assert d["status"] == "suggested"
    assert d["stem_text"] == "a clean stem"
    assert [o["order_index"] for o in d["options"]] == [1, 2, 3, 4]
    assert d["options"][0]["content"] == "a"


def test_guard_failed_but_content_present_is_flagged_and_keeps_content():
    d = build_draft(
        _entry(guard_ok=False, guard_reason="two vision options are identical after normalisation"),
        now_iso=NOW,
    )
    assert d["status"] == "flagged"
    assert d["guard_reason"] == "two vision options are identical after normalisation"
    assert d["stem_text"] == "a clean stem"
    assert len(d["options"]) == 4


def test_no_content_is_unavailable_with_no_prefill():
    d = build_draft(
        _entry(guard_ok=False, new_stem="", new_options=[], guard_reason="vision did not return this question number"),
        now_iso=NOW,
    )
    assert d["status"] == "unavailable"
    assert "stem_text" not in d
    assert "options" not in d
    assert d["guard_reason"] == "vision did not return this question number"
