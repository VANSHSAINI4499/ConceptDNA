"""LOCAL_EXTRACTION_PIPELINE.md — the local PaddleOCR/PP-StructureV3/
PP-FormulaNet + local-ML extraction pipeline. Kept as its own subpackage so
it never imports from the Gemini vision path (app/ai_pipeline/extractor.py,
prompts.py) or the existing text-layer parser (app/ai_pipeline/pdf_ingest/) —
only app/ai_pipeline/engine.py's LocalExtractionEngine bridges the two
worlds, translating this package's Canonical IR into the existing Question/
Option ORM shape at the persistence boundary.
"""
