from app.ai_pipeline.pdf_ingest.metadata_parser import parse_metadata


def test_real_fixture_footer_block():
    text = (
        "M.MARKS: 720 \n"
        "DATE: 14/06/2026 \n"
        "DURATION: 180 Minutes \n"
        "Phase-2 \n"
        "Milestone Test-01 \n"
        "WEEKDAY \n"
        "11th NEET \n"
    )
    meta = parse_metadata(text)
    assert meta.max_marks == 720
    assert meta.test_date_raw == "14/06/2026"
    assert meta.duration_minutes == 180
    assert meta.phase == "2"
    assert meta.test_name == "Milestone Test-01"
    assert meta.standard_hint == "11th"


def test_marking_scheme_from_general_instructions():
    text = "Each correct answer will give 4 Mark while 1 Mark will be deducted for a wrong answer."
    meta = parse_metadata(text)
    assert meta.marking_positive == 4
    assert meta.marking_negative == 1


def test_missing_fields_return_none_not_a_guess():
    meta = parse_metadata("completely unrelated text")
    assert meta.max_marks is None
    assert meta.test_date_raw is None
    assert meta.test_name is None
