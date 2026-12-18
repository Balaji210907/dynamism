# DYNAMISM — Storage and Dependency Audit

| Field | Value |
|---|---|
| Date | 2026-12-16 |
| Storage state | 607.9 GB free of 952.3 GB |

## 1. Dependencies

- **New Python packages:** none.
- **New npm packages:** none.
- **New model weights:** none (no download performed).
- Reused libraries: python-docx, pypdf, openpyxl, python-pptx, Pillow, PyYAML, fastapi,
  SQLAlchemy, alembic, existing Ollama models and RapidOCR/Whisper/diarization assets.
- Python distributions installed: 88; `pip check` was not re-run in this session.

## 2. Files added

- `apps/api/dynamism/db/conversion_models.py`
- `database/migrations/versions/a1b2c3d4e5f6_conversion_and_rag.py`
- `apps/api/dynamism/services/conversion/__init__.py`, `engine.py`
- `apps/api/dynamism/services/rag/__init__.py`, `service.py`
- `apps/api/dynamism/api/v1/conversions.py`, `rag.py`
- `apps/web/app/conversions/page.tsx`, `apps/web/components/conversion/converter.tsx`
- `tests/integration/test_conversions_and_rag.py`
- Ten audit/report documents `DYNAMISM_*.md` at repository root

## 3. Files changed

- `apps/api/dynamism/services/deliverables/renderers.py` — six new renderers; two media
  renderers remain deferred.
- `apps/api/dynamism/services/deliverables/service.py` — auto-build CES from existing
  observations in transformation creation.
- `apps/api/dynamism/main.py` — register conversion and RAG routers.
- `services/model_gateway/registry.py`, `models/registry.yaml` — translation and
  long_context capabilities on qwen3 4B.
- `catalog/outputs/*.yaml` — 111 definitions changed `status: draft` → `active` where all
  declared formats have operational renderers (audio/video definitions kept draft/blocked).
- `catalog/ui/routes.yaml`, `catalog/ui/features.yaml` — register conversions page and RAG feature.
- `apps/web/components/app-shell.tsx`, `apps/web/lib/api.ts`, `apps/web/lib/types.ts` — nav and API client.
- Tests updated for new counts: `tests/integration/test_transformations.py`,
  `tests/integration/test_deliverable_renderers.py`, `tests/unit/test_deliverables_registry.py`.

## 4. Files removed

None. No user documents, outputs, databases or model files were deleted.

## 5. Storage impact

- New tables add negligible size (empty until used); conversion outputs and RAG chunks
  use the existing local data directory and blob store.
- Model storage unchanged: 3.8 GB in `models/`, ~2.8 GB in Ollama.
- Running services from `My Stuff Copy 6` were not modified.
