from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint


def test_identical_content_same_fingerprint():
    fp1 = compute_fingerprint("What is 2+2?", ["3", "4", "5", "6"])
    fp2 = compute_fingerprint("What is 2+2?", ["3", "4", "5", "6"])
    assert fp1 == fp2


def test_whitespace_and_case_insensitive():
    fp1 = compute_fingerprint("What  is 2+2?", ["3", "4", "5", "6"])
    fp2 = compute_fingerprint("what is 2+2?", ["3", "4", "5", "6"])
    assert fp1 == fp2


def test_different_content_different_fingerprint():
    fp1 = compute_fingerprint("What is 2+2?", ["3", "4", "5", "6"])
    fp2 = compute_fingerprint("What is 3+3?", ["3", "4", "5", "6"])
    assert fp1 != fp2


def test_option_order_matters():
    fp1 = compute_fingerprint("Q", ["a", "b"])
    fp2 = compute_fingerprint("Q", ["b", "a"])
    assert fp1 != fp2
