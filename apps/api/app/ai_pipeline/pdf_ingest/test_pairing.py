from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, pair_documents

Q_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
A_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"
Q_TEXT = "Topics Covered\nPhysics:\nGENERAL INSTRUCTIONS:\n1. Immediately fill in..."
A_TEXT = "ANSWER KEY\n(PHYSICS)\n1.\n(4)\n"


def test_real_fixture_pair_matches_with_high_confidence():
    result = pair_documents(Q_NAME, Q_TEXT, A_NAME, A_TEXT)
    assert result.outcome is PairingOutcome.PAIRED
    assert result.confidence >= 0.85
    assert result.question_document_index == 0
    assert result.solution_document_index == 1


def test_mismatched_code_requires_review_not_silent_pairing():
    other_q_name = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_999_Questions.pdf"
    result = pair_documents(other_q_name, Q_TEXT, A_NAME, A_TEXT)
    assert result.outcome is PairingOutcome.PAIRING_REVIEW_REQUIRED
    assert result.question_document_index is None
    assert "code" in str(result.reasons)


def test_two_question_papers_cannot_pair():
    result = pair_documents(Q_NAME, Q_TEXT, Q_NAME, Q_TEXT)
    assert result.outcome is PairingOutcome.PAIRING_REVIEW_REQUIRED


def test_unrecognized_filename_requires_review():
    result = pair_documents("random.pdf", Q_TEXT, A_NAME, A_TEXT)
    assert result.outcome is PairingOutcome.PAIRING_REVIEW_REQUIRED
    assert result.confidence == 0.0
