# DYNAMISM — Phase 07 agent benchmark

- Generated: 2026-12-15T08:51:31Z
- Platform: win32
- Model: qwen3:4b-instruct-2507-q4_K_M (local Ollama through the Phase 06 gateway)
- The stub phase measures framework overhead only and is not AI inference.

## stub — framework_stub_router

- Runs: 20 · completed: 20 · failures: 0 (0.0%)
- Retries: 0
- Python traced peak: 0.8 MB

| Measure | p50 ms | p95 ms | min ms | max ms |
|---|---:|---:|---:|---:|
| Total execution | 15.0 | 16.0 | 0.0 | 16.0 |
| Context assembly | 3.8 | 5.7 | 2.4 | 15.0 |
| Tools | 3.5 | 5.4 | 2.3 | 14.7 |
| Skill handlers | 4.6 | 7.1 | 3.5 | 16.8 |
| Model Router wait | 0.0 | 0.1 | 0.0 | 0.1 |
| Gateway inference | 10.0 | 10.0 | 10.0 | 10.0 |
| Validation / startup | 0.0 | 0.6 | 0.0 | 3.1 |

- Queue delay: 0.0 ms (individual agents run synchronously; no agent queue).
- Prompt chars (median): 4474.0

## live — live_local_model

- Runs: 8 · completed: 8 · failures: 0 (0.0%)
- Retries: 0
- Python traced peak: not measured

| Measure | p50 ms | p95 ms | min ms | max ms |
|---|---:|---:|---:|---:|
| Total execution | 18859.5 | 25547.0 | 16079.0 | 25547.0 |
| Context assembly | 3.0 | 3.7 | 1.4 | 3.7 |
| Tools | 3.2 | 14.7 | 1.4 | 14.7 |
| Skill handlers | 18847.5 | 25552.0 | 16082.5 | 25552.0 |
| Model Router wait | 18192.1 | 21324.7 | 15405.7 | 21324.7 |
| Gateway inference | 17711.2 | 20836.6 | 14642.5 | 20836.6 |
| Validation / startup | 0.0 | 2.0 | 0.0 | 2.0 |

- Queue delay: 0.0 ms (individual agents run synchronously; no agent queue).
- Prompt chars (median): 4621.0

