# DYNAMISM — Phase 04 Performance Benchmarks

| Field | Value |
|---|---|
| Document | PHASE_04_PERFORMANCE_BENCHMARKS.md |
| Version | 2.0.0 |
| Date | 2026-12-14 |
| Run | 2026-12-14T14:27:54Z |
| Harness | `benchmarks/run_understanding.py --runs 3` |
| Raw output | `benchmarks/results/understanding-20261214T142754Z.json` |

All numbers below come from one run of the real API, database, worker and local models on
this machine. Nothing is estimated or projected.

---

## 1. Hardware and software

| Item | Value |
|---|---|
| CPU | Intel Core i7-14650HX, 16 cores, 24 threads |
| RAM | 23.7 GB |
| GPU | NVIDIA GeForce RTX 5060 Laptop, 8 GB VRAM, driver 617.42 |
| Disk free at run | 707 GB |
| OS | Windows 11 (10.0.26300) |
| Python | 3.12.10 |
| PyTorch | 2.11.0+cu128 (CUDA device used) |
| Transformers | 4.57.6 |
| faster-whisper | 1.2.1 (CTranslate2 4.9.3, CPU int8) |
| sherpa-onnx | 2.0.4 (CPU) |

## 2. Method

* One task holds eight sources: DOCX, XLSX, CSV, screenshot PNG, chart PNG, WAV speech, MP4
  video, and a scanned PDF.
* Each source is queued and processed three times with `force: true`, one job at a time.
* "Queue insert" is the HTTP call that writes the job row. "Understanding job" is the
  worker pass from job start to commit. "Job CPU time" is process CPU time for that pass.
* p95 uses linear interpolation over three samples, so treat it as an upper bound, not a
  stable tail estimate.

## 3. End-to-end understanding time

| Source | Format | Input | Observations | p50 ms | p95 ms |
|---|---|---:|---:|---:|---:|
| report.docx | DOCX | 36,847 B | 55 | 92.4 | 114.8 |
| revenue.xlsx | XLSX | 13,167 B | 5 | 203.7 | 226.3 |
| data.csv | CSV | 12,775 B | 1 | 48.4 | 65.0 |
| screenshot.png | PNG | 13,538 B | 8 | 3,745.0 | 13,400.5 |
| quarterly.png | PNG (chart) | 4,433 B | 14 | 3,765.8 | 4,391.9 |
| meeting.wav | WAV | 254,214 B | 8 | 801.6 | 1,391.1 |
| demo.mp4 | MP4 | 13,258 B | 13 | 3,644.3 | 3,757.5 |
| scan.pdf | scanned PDF | 9,097 B | 5 | 1,011.0 | 1,798.7 |

Queue insert stayed between 11.1 ms and 30.8 ms p50 for every source. The job table and the
event write are not a bottleneck. The DOCX and XLSX numbers rose because the run now also
scans figures, captions, correlations and trends.

## 4. What the model time means

| Observation | Number | Reading |
|---|---|---|
| `screenshot.png` first pass | 13.4 s | Includes the one-time load of the 3.6 GB vision model into VRAM |
| `screenshot.png` later passes | 3.7 s p50 | Warm model: image encode plus four short answers |
| `quarterly.png` | 3.8 s p50 | Encode plus caption, scene, objects, chart values and chart labels |
| `meeting.wav` | 0.8 s p50 | Whisper `tiny.en` on 11 s of speech plus diarization |
| `demo.mp4` | 3.6 s p50 | Frame sampling, OCR on six frames, vision on three frames, audio pipeline |
| `scan.pdf` | 1.0 s p50 | Page-image extraction plus OCR |
| Peak process RSS | 4,756 MB | Includes PyTorch, the vision model and OpenCV |
| Peak GPU memory (PyTorch) | 4,230 MB allocated, 4,504 MB reserved | Fits an 8 GB laptop GPU with room for the desktop |
| Python traced peak | 233 MB | Python objects only; model tensors are outside tracemalloc |

The vision model dominates the cost of any image or video source. A warm run costs about
3.5 s; the first run after a worker start costs about 14 s because the weights load then.

## 5. Previous run, for comparison

The earlier run at 2026-12-14T12:29:40Z used the same harness without a vision model and
without diarization:

| Source | Earlier p50 ms | Now p50 ms | Cause |
|---|---:|---:|---|
| report.docx | 67.9 | 92.4 | Figure and caption scan added |
| revenue.xlsx | 162.0 | 203.7 | Correlation and trend scan added |
| data.csv | 55.2 | 48.4 | Same work; run-to-run noise |
| screenshot.png | 1,229.9 | 3,745.0 | Vision-language description added |
| meeting.wav | 410.7 | 801.6 | Diarization added |
| demo.mp4 | 3,493.0 | 3,644.3 | Vision added, frame OCR unchanged |
| scan.pdf | 1,020.4 | 1,011.0 | Same work plus page figure count |

The image and audio numbers went up because they now do more. That is a capability cost,
not a regression, and the deterministic paths kept their speed.

## 6. Failure behaviour under load

* Failed jobs: 0 of 24.
* Retries observed: 0.
* Observations are identical across re-runs for the same source, so retry and re-run do not
  duplicate rows.

## 7. Limits of these measurements

1. In-process `TestClient` timing includes the ASGI stack but no network latency.
2. One machine, one desktop GPU, one Python process. Worker concurrency was one job.
3. Three samples per source. p95 is indicative only.
4. Peak GPU memory is the PyTorch allocator maximum, not total device usage.
5. OCR and vision models are cached per process, so a fresh worker pays the load cost once.
6. Short fixtures: a real 30-minute meeting or a 4K image will scale with content, not with
   these numbers.
