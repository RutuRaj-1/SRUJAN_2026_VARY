# PERFORMANCE_REPORT.md — Latency, Load & Firestore Operation Benchmarks

**Date:** 2026-12-19  
**Test Environment:** Isolated Firebase Firestore Emulator (`demo-jansetu-ai`, `127.0.0.1:8088`), 100 real approved schemes (`987` documents), FastAPI `TestClient` + `ThreadPoolExecutor`, AI providers mocked during load runs (live AI measured separately).

---

## 1. Before vs. After Firestore Read Optimization (1 Complete 7-Stage Journey)

| Scenario | Total Billed Doc Reads | Direct `.get()` Reads | Query Calls | Query Docs Returned | Cache Hits | Reduction vs Baseline |
|---|---:|---:|---:|---:|---:|---:|
| **Baseline (BEFORE cache)** | **6,184** | 98 | 317 | 6,086 | 0 | — |
| **AFTER (Cold First Journey, with `_PublicCatalogueCache`)** | **1,065** | 34 | 239 | 1,031 | 142 | **-82.8%** |
| **AFTER (Warm Steady-State Journey, pre-N+1 fix)** | **454** | 34 | 235 | 420 | 146 | **-92.7%** |
| **AFTER (Core 7-API Journey + `dependency_graph.py` N+1 fix)** | **22** | — | 27 | — | 40 | **-99.6%** on core path (`document_checks` `168` → `3`) |

---

## 2. Staged Concurrent Load Test (1, 10, 25, 50, 100 Simulated Users)

Each simulated user executed a complete 7-request flow (`POST /sessions`, `POST /discovery/search`, `PATCH /sessions/{id}`, `POST /eligibility/evaluate`, `GET /schemes/shortlist`, `POST /schemes/select`, `GET /documents/resolution`, plus `DELETE /sessions/{id}` cleanup).

| Concurrent Users | Total Requests | Errors | Error Rate | Wall Time (s) | Throughput (req/s) | p50 (ms) | p95 (ms) | p99 (ms) | Process CPU (s) | Peak Traced Mem (MB) | Billed Firestore Reads | Cache Hits |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **1** | 7 | 0 | **0.0%** | 0.341 | 20.55 | 44.71 | 73.27 | 73.27 | 0.250 | 7.06 | 22 | 40 |
| **10** | 70 | 0 | **0.0%** | 3.352 | 20.88 | 442.34 | 750.08 | 751.85 | 3.266 | 9.49 | 220 | 400 |
| **25** | 175 | 0 | **0.0%** | 8.097 | 21.61 | 1123.17 | 1865.96 | 1897.25 | 7.672 | 11.34 | 550 | 1,000 |
| **50** | 350 | 0 | **0.0%** | 15.774 | 22.19 | 1037.29 | 2351.98 | 2527.12 | 15.406 | 15.88 | 1,100 | 2,000 |
| **100** | 700 | 0 | **0.0%** | 31.116 | 22.50 | 1392.22 | 2187.26 | 2425.84 | 30.562 | 16.06 | 2,200 | 4,000 |

- **Total Requests Across All 5 Stages:** `1,302` HTTP requests (`0` errors, `0.0%` error rate).
- **Scalability Observation:** Because public catalogue collections are served from `_PublicCatalogueCache`, Firestore billed reads scale linearly at **only 22 reads per citizen journey** (`2,200` reads for `100` users instead of `~618,400` uncached reads).

---

## 3. Frontend Production Bundle & E2E Load Timing
- **Vite Production Build:** `1.30s`, `0` chunk-size warnings, `PWA v2.0.0`, `41` precached static entries (`1181.18 KiB`).
- **Playwright Initial Page Load (`Journey 1`):** `515 ms` (measured in isolated emulator preview).
- **Full 8-Screen Playwright E2E Journeys:** Journey 1 `8.5s`, Journey 2 `10.2s` (Total `20.0s`).
