# DYNAMISM — Phase 04 understanding benchmark

- Generated: 2026-12-14T14:27:54Z
- Platform: Windows-11-10.0.26300-SP0
- Python: 3.12.10
- Runs per source: 3
- Failed jobs: 0 · retries observed: 0

| Measurement | n | p50 ms | p95 ms | min ms | max ms |
|---|---:|---:|---:|---:|---:|
| report.docx queue insert | 3 | 15.42 | 29.29 | 11.8 | 30.83 |
| report.docx understanding job | 3 | 92.42 | 114.75 | 78.88 | 117.23 |
| report.docx job CPU time | 3 | 93.75 | 107.81 | 78.12 | 109.38 |
| revenue.xlsx queue insert | 3 | 11.75 | 11.82 | 11.14 | 11.82 |
| revenue.xlsx understanding job | 3 | 203.65 | 226.31 | 180.07 | 228.83 |
| revenue.xlsx job CPU time | 3 | 203.12 | 231.25 | 156.25 | 234.38 |
| data.csv queue insert | 3 | 12.42 | 12.42 | 12.14 | 12.43 |
| data.csv understanding job | 3 | 48.36 | 64.97 | 47.45 | 66.82 |
| data.csv job CPU time | 3 | 46.88 | 75.0 | 46.88 | 78.12 |
| screenshot.png queue insert | 3 | 10.4 | 10.55 | 10.0 | 10.57 |
| screenshot.png understanding job | 3 | 3744.97 | 13400.53 | 3675.16 | 14473.37 |
| screenshot.png job CPU time | 3 | 34203.12 | 77431.25 | 33531.25 | 82234.38 |
| quarterly.png queue insert | 3 | 11.37 | 11.41 | 10.96 | 11.42 |
| quarterly.png understanding job | 3 | 3765.8 | 4391.87 | 3557.59 | 4461.44 |
| quarterly.png job CPU time | 3 | 32515.62 | 43526.56 | 32343.75 | 44750.0 |
| meeting.wav queue insert | 3 | 11.67 | 12.02 | 10.84 | 12.06 |
| meeting.wav understanding job | 3 | 801.61 | 1391.1 | 742.67 | 1456.6 |
| meeting.wav job CPU time | 3 | 3453.12 | 4971.88 | 3187.5 | 5140.62 |
| demo.mp4 queue insert | 3 | 26.48 | 27.29 | 11.62 | 27.38 |
| demo.mp4 understanding job | 3 | 3644.32 | 3757.49 | 3119.68 | 3770.07 |
| demo.mp4 job CPU time | 3 | 84937.5 | 86751.56 | 69390.62 | 86953.12 |
| scan.pdf queue insert | 3 | 26.11 | 30.6 | 24.93 | 31.1 |
| scan.pdf understanding job | 3 | 1010.99 | 1798.69 | 902.42 | 1886.21 |
| scan.pdf job CPU time | 3 | 23265.62 | 38509.38 | 21234.38 | 40203.12 |

## Per source

| Source | Format | Input bytes | Observations | p50 job ms | p95 job ms |
|---|---|---:|---:|---:|---:|
| report.docx | docx | 36847 | 49 | 92.42 | 114.75 |
| revenue.xlsx | xlsx | 13167 | 5 | 203.65 | 226.31 |
| data.csv | csv | 12775 | 1 | 48.36 | 64.97 |
| screenshot.png | png | 13538 | 8 | 3744.97 | 13400.53 |
| quarterly.png | chart_png | 4433 | 14 | 3765.8 | 4391.87 |
| meeting.wav | wav | 254214 | 8 | 801.61 | 1391.1 |
| demo.mp4 | mp4 | 13258 | 13 | 3644.32 | 3757.49 |
| scan.pdf | scanned_pdf | 9097 | 5 | 1010.99 | 1798.69 |

Python traced memory (peak, allocations only): 233.54 MB
Peak process RSS: 4756.8 MB
GPU: NVIDIA GeForce RTX 5060 Laptop GPU · peak allocated 4229.7 MB · peak reserved 4504.0 MB

## Limitations

- In-process TestClient timing includes the whole ASGI stack but no network latency.
- tracemalloc measures Python allocations only. Peak RSS is the process working set at the end of the run.
- Peak GPU memory is the PyTorch allocator maximum; it does not include other processes.
- Speech numbers use the local model that the probe found; without one, ASR reports unavailable.
- OCR runs in-process; a restart clears the cached engine, so the first run includes engine load.
