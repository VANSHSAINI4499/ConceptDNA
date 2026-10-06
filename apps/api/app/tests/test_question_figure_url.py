from unittest.mock import MagicMock, patch

from app.tests.router import _question_figure_url


def _q(extra, page_key="source_documents/d/pages/page-0002.png"):
    q = MagicMock()
    q.extra = extra
    q.source_page_image_url = page_key
    return q


@patch("app.tests.router.storage.presigned_url", side_effect=lambda key: f"signed:{key}")
def test_auto_detected_figure_is_shown(_):
    q = _q({"figure_image_key": "source_documents/d/figures/q-011.png"})
    assert _question_figure_url(q) == "signed:source_documents/d/figures/q-011.png"


@patch("app.tests.router.storage.presigned_url", side_effect=lambda key: f"signed:{key}")
def test_older_real_crop_still_shown(_):
    assert _question_figure_url(_q({"crop_source": "embedded"}, "crop.png")) == "signed:crop.png"


@patch("app.tests.router.storage.presigned_url", side_effect=lambda key: f"signed:{key}")
def test_full_page_is_never_shown_to_a_student(_):
    # pdf_ingest questions point source_page_image_url at the WHOLE page,
    # which includes neighbouring questions — never a student-facing figure.
    assert _question_figure_url(_q({})) is None
    assert _question_figure_url(_q({"crop_source": "full_page"})) is None
