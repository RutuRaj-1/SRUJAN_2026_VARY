# FIRESTORE_USAGE_AUDIT.md

Date: 2026-12-19  
Environment Audited: Persistent Firestore Emulator (`demo-jansetu-ai`, `127.0.0.1:8088`, seeded with all `100` approved local `data/reviewed/` schemes / `987` documents)  
Production Protection: **Zero** reads, writes, deletions, or probes were performed against live Cloud Firestore (`jansetu-ai-6bbcb`).

---

## 1. Executive Summary

Live Cloud Firestore (`jansetu-ai-6bbcb`) approached its Spark daily read quota (50,000 reads/day) because a **single** 7-stage citizen journey previously triggered **6,184 billed document reads** (`98` direct `.get()` reads + `6,086` query docs across `317` queries). That meant **~8 complete journeys** could exhaust an entire day's quota.

With app-scoped bounded caching for immutable public catalogue collections (`CATALOGUE_COLLECTIONS` only — never citizen-scoped records), health probe caching (`30s` TTL), and removal of unconditional `?probe=true` from frontend initial mounts:

| Scenario (Real 100-Scheme 7-Stage FastAPI Journey) | Total Billed Doc Reads | Direct `.get()` Reads | Query Calls | Query Docs Returned | Cache Hits | Reduction vs BEFORE |
|---|---:|---:|---:|---:|---:|---:|
| **BEFORE** (catalogue cache disabled) | **6,184** | 98 | 317 | 6,086 | 0 | Baseline |
| **AFTER** (first cold journey with cache) | **1,065** | 34 | 239 | 1,031 | 142 | **-82.8%** |
| **AFTER** (steady-state warm catalogue cache) | **454** | 34 | 235 | 420 | 146 | **-92.7%** |

---

## 2. Root Causes Identified

### A. Unfiltered Full-Collection Scans on Public Catalogue Collections (Fixed)
Every API route instantiated a fresh `FirestoreRepository(manager)` and scanned entire public catalogue collections on every request:
- `services/retrieval.py`: `schemes`, `scheme_versions`, `source_versions`, `scheme_localizations` on every search.
- `services/shortlist.py`: 7 full-collection scans (`source_versions`, `schemes`, `scheme_versions`, `scheme_localizations`, `document_groups`, `document_group_members`, `document_types`).
- `services/eligibility.py`: 4 full-collection scans (`source_versions`, `schemes`, `scheme_versions`, `eligibility_rules`).
- `services/questionnaire.py`: 3 full-collection scans (`fields`, `eligibility_rules`, `source_versions`).
- `services/document_checks.py`: 5 full-collection scans (`document_types`, `document_group_members`, `document_groups`).
- `services/dependency_graph.py`: 5 full-collection scans (`source_versions`, `document_types`, `prerequisite_services`, `application_steps`, `dependency_edges`).
- `services/scheme_details.py`: 5 full-collection scans (`eligibility_rules`, `document_types`, `document_group_members`, `document_groups`, `application_steps`).

**Per-collection read impact measured (1 citizen journey):**

| Collection | BEFORE (No Cache) | AFTER (Cold) | AFTER (Warm) |
|---|---:|---:|---:|
| `source_versions` | 1,456 | 112 | **1** |
| `scheme_localizations` | 929 | 304 | **4** |
| `schemes` | 813 | 101 | **1** |
| `scheme_versions` | 813 | 101 | **1** |
| `document_types` | 636 | 48 | **48** |
| `document_group_members` | 520 | 52 | **52** |
| `document_groups` | 346 | 37 | **37** |
| `application_steps` | 236 | 49 | **49** |
| `dependency_edges` | 88 | 22 | **22** |
| `eligibility_rules` | 70 | 10 | **10** |
| `prerequisite_services` | 66 | 18 | **18** |
| `fields` | 47 | 47 | **47** |

### B. Unconditional Health Probe Reads on Page Load (Fixed)
- `frontend/src/api/health.ts` previously sent `GET /api/v1/health?probe=true` on every mount/reload, executing a Firestore query even when the backend was already connected.
- Fixed to call `GET /api/v1/health` by default (optional `probe = false` parameter) and added a `30s` probe cache in `FirestoreClientManager.verify_connection()`.

### C. Remaining Citizen-Scoped N+1 Query Hotspots (Recommended Next Optimization)
Even after caching public catalogue reads, the benchmark surfaced three citizen-scoped query patterns that should be batched/memoized in a follow-up before returning to live Spark quota:
- `document_checks`: **168 queries** in one journey (returning 0 docs each — billed as 168 minimum reads in live Firestore) because document checks are queried inside a per-document loop instead of fetched once per session.
- `facts`: **35 queries** in one journey (should be loaded once per request / passed down to helpers).
- `evaluations`: **20 queries** in one journey (returned **142** docs across repeated loads).

---

## 3. Optimizations Implemented

1. **Repository-Level Telemetry (`FirestoreUsageMetrics`)** in `backend/app/repositories/firestore.py`:
   - Thread-safe counters for `doc_reads`, `query_calls`, `query_docs_returned`, `writes`, `cache_hits`, `cache_misses`, `cache_invalidations`, and per-collection maps.
   - Shared per FastAPI app instance via `FirestoreClientManager`.
2. **Bounded App-Scoped Public Catalogue Cache (`_PublicCatalogueCache`)** in `backend/app/repositories/firestore.py`:
   - Strictly restricted to `CATALOGUE_COLLECTIONS` (`domains`, `schemes`, `source_versions`, `scheme_versions`, `scheme_localizations`, `fields`, `eligibility_rules`, `document_types`, `document_groups`, `document_group_members`, `prerequisite_services`, `dependency_edges`, `application_steps`).
   - **Never** caches any `CITIZEN_SCOPED_COLLECTIONS` or `OPERATIONAL_COLLECTIONS`.
   - Bounded LRU (`max_entries=128`), TTL (`300s`), deep-copy isolation on reads and writes.
   - Automatically invalidated on `create`, `update`, `delete`, `batch_write`, and editorial/system `run_transaction` writes.
   - Cleared on `FirestoreClientManager.reset()`.
3. **Health Probe Reduction**:
   - `frontend/src/api/health.ts` defaults to `GET /api/v1/health` without `?probe=true`.
   - `backend/app/repositories/firebase_client.py` caches verified connection state for `30s`.
4. **Fail-Closed Emulator Safety Guard**:
   - `FirestoreClientManager` refuses to fall back to live Cloud Firestore whenever `DEMO_MODE=true` or `FIREBASE_PROJECT_ID=demo-jansetu-ai` without `FIRESTORE_EMULATOR_HOST`.
