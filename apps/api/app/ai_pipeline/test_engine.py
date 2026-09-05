"""Coverage for the DocumentExtractionEngine factory and the Gemini wrapper
(LOCAL_EXTRACTION_PIPELINE.md Phase 2)."""

import pytest

from app.ai_pipeline.engine import GeminiExtractionEngine, LocalExtractionEngine, get_extraction_engine


def test_factory_returns_gemini_engine_by_default(monkeypatch):
    from app.core import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("DOCUMENT_EXTRACTION_ENGINE", "gemini")
    config.get_settings.cache_clear()

    assert isinstance(get_extraction_engine(), GeminiExtractionEngine)
    config.get_settings.cache_clear()


def test_factory_returns_local_engine_when_configured(monkeypatch):
    from app.core import config

    monkeypatch.setenv("DOCUMENT_EXTRACTION_ENGINE", "local")
    config.get_settings.cache_clear()

    assert isinstance(get_extraction_engine(), LocalExtractionEngine)
    config.get_settings.cache_clear()


def test_factory_rejects_unknown_engine_name(monkeypatch):
    from app.core import config

    monkeypatch.setenv("DOCUMENT_EXTRACTION_ENGINE", "bogus")
    config.get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="Unknown document_extraction_engine"):
        get_extraction_engine()
    config.get_settings.cache_clear()


def test_gemini_engine_extract_page_delegates_unchanged(monkeypatch):
    import app.ai_pipeline.extractor as extractor_module

    sentinel = ("parsed", "gemini-3.6-flash")
    calls = []

    def fake_extract_page(png_bytes, page_number, declared_topics=None, *, upload_id=None):
        calls.append((png_bytes, page_number, declared_topics, upload_id))
        return sentinel

    monkeypatch.setattr(extractor_module, "extract_page", fake_extract_page)

    engine = GeminiExtractionEngine()
    result = engine.extract_page(b"png", 3, "Kinematics", upload_id="u1")

    assert result is sentinel
    assert calls == [(b"png", 3, "Kinematics", "u1")]


def test_gemini_engine_extract_solution_page_delegates_unchanged(monkeypatch):
    import app.ai_pipeline.extractor as extractor_module

    sentinel = ("parsed", "gemini-3.6-flash")
    calls = []

    def fake_extract_solution_page(png_bytes, page_number, *, upload_id=None):
        calls.append((png_bytes, page_number, upload_id))
        return sentinel

    monkeypatch.setattr(extractor_module, "extract_solution_page", fake_extract_solution_page)

    engine = GeminiExtractionEngine()
    result = engine.extract_solution_page(b"png", 5, upload_id="u2")

    assert result is sentinel
    assert calls == [(b"png", 5, "u2")]


def test_local_engine_raises_not_implemented_for_extract_page():
    with pytest.raises(NotImplementedError):
        LocalExtractionEngine().extract_page(b"png", 1)


def test_local_engine_raises_not_implemented_for_extract_solution_page():
    with pytest.raises(NotImplementedError):
        LocalExtractionEngine().extract_solution_page(b"png", 1)
