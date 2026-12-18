# DYNAMISM — Phase 09 Deliverable Transformation Performance

Measured at 2026-12-15T17:25:34Z.

All runs use the real FastAPI routes, SQLite schema, Phase 08 orchestrator, Phase 07
agent runtime and Phase 09 renderers. The Model Router is a labelled deterministic stub
with no simulated latency, so these numbers show pipeline overhead, not model inference.

## Single deliverable (executive brief: md, pdf, docx)

Runs: 5; statuses: GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS.

| Stage | p50 ms | min ms | max ms |
|---|---:|---:|---:|
| source_resolution_ms | 1.0 | 0.6 | 2.3 |
| planning_ms | 6.7 | 5.3 | 20.0 |
| workflow_generation_ms | 45.6 | 43.2 | 56.7 |
| content_validation_ms | 0.1 | 0.1 | 0.1 |
| rendering_ms | 22.7 | 21.4 | 126.0 |
| artifact_validation_ms | 10.3 | 7.8 | 146.9 |
| persistence_ms | 15.6 | 8.0 | 22.5 |
| total_ms | 123.8 | 112.8 | 384.6 |
| end-to-end wall (includes poll interval) | 189.1 | 176.8 | 475.4 |

## Four deliverables (approval required: brief, technical report, management review, risk matrix; 9 files)

Runs: 3; statuses: GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS, GENERATED_WITH_WARNINGS.

| Stage | p50 ms | min ms | max ms |
|---|---:|---:|---:|
| source_resolution_ms | 0.6 | 0.5 | 0.9 |
| planning_ms | 6.9 | 5.7 | 7.4 |
| workflow_generation_ms | 151.8 | 104.8 | 220.1 |
| content_validation_ms | 0.3 | 0.3 | 0.4 |
| rendering_ms | 104.5 | 85.1 | 473.0 |
| artifact_validation_ms | 43.6 | 40.3 | 44.3 |
| persistence_ms | 38.9 | 38.6 | 44.4 |
| total_ms | 471.6 | 379.9 | 717.9 |
| end-to-end wall (includes approval call and poll interval) | 554.2 | 451.1 | 796.6 |

The end-to-end wall time includes polling every 50 ms, so it is an upper bound.
