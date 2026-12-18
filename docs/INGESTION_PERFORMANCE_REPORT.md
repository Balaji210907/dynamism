# Ingestion Performance Report

## Environment

- Windows 11 Home, build 26300, AMD64.
- Intel Core i7-14650HX, 16 physical cores, 24 logical processors.
- 23.7 GB RAM.
- NVIDIA GeForce RTX 5060 Laptop GPU, 8 GB VRAM (not used by Phase 03).
- 707 GB free disk at measurement time.
- Python 3.12.10, local SQLite, in-process `TestClient`, one worker.

## Method

`scripts/benchmark_ingestion.py` builds a real PDF, DOCX, XLSX (1,500 data rows), CSV
(4,000 rows), PNG and MP4. It uploads all six plus one instruction, starts the task,
runs the real worker to completion, and repeats twice in a fresh project.

These numbers describe this machine and this implementation. They are not a comparison
with any other product.

## Results

| Metric | Run 1 | Run 2 |
|---|---:|---:|
| Median upload | 5.24 ms | 12.63 ms |
| Total upload | 35.31 ms | 75.63 ms |
| Upload throughput | 4.20 MB/s | 1.96 MB/s |
| Queue wait | 35.87 ms | 49.25 ms |
| Total ingestion | 682.84 ms | 692.77 ms |
| Sources completed | 7 / 7 | 7 / 7 |
| Extracted characters | 81,667 | 81,667 |
| Payload | 155,337 bytes | 155,337 bytes |

Per-job times (ms): 17.63, 88.12, 138.39, 232.26, 153.94, 36.48, 15.16 (run 1);
17.69, 15.00, 178.92, 322.03, 114.21, 31.63, 12.27 (run 2).

## Observations

- Upload time is dominated by hashing and storage, not network transport in this test.
- XLSX extraction is the slowest step because row and cell structures are preserved.
- The first run includes cold Python imports; the second is not consistently faster.
- CPU-only ingestion stays under one second for this mixed 155 KB task.
- The benchmark does not measure large PDFs, scanned documents, audio decoding or video,
  and does not measure GPU use. Those belong to Phase 04.

## Limits that bound the work

200 MB per file, 1 GB per task, 25 MB per URL, 120 s extraction timeout, 1,000,000
extracted characters, 10,000 segments, 2,000 sheet rows, 100 columns, 500 MB archive
expansion. Queue concurrency is one worker in this test.

## Not claimed

No speed claim is made against another product. No p95 across many runs is claimed; the
sample is two runs.
