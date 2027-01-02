# 11 — Performance and Scalability Audit

> **Honesty Note:** No multi-user load benchmark was executed in this audit; therefore no speculative user-capacity numbers are claimed.

## 1. Current Performance Profile (Measured)
- **V3 Image Engine (1920×1080 PNG, CPU only):**
  - `01_indian_smart_city_2080.png`: **14.92 s** (2,912 KB)
  - `02_smartphone_product_ad.png`: **6.16 s** (2,380 KB)
  - `03_architectural_villa.png`: **5.63 s** (2,370 KB)
  - `04_futuristic_vehicle.png`: **6.96 s** (2,199 KB)
  - `05_cinematic_mountains.png`: **5.24 s** (2,555 KB)
  - `06_tech_brand_poster.png`: **6.27 s** (2,419 KB)
- **Video Rendering:** Runs in background daemon threads gated by `Semaphore(2)` (`creative_engine/job_manager.py`).
- **Deployment Server (`Dockerfile`):** Single Gunicorn worker (`--workers 1 --threads 4 --timeout 180`), which avoids `memory.json` multi-process races but limits CPU parallelism.

## 2. Primary Bottlenecks
1. **Synchronous image rendering by default:** `/api/creative/image` blocks a Flask thread for 5–15s unless `async: true` is passed.
2. **Full-file JSON rewrites:** `core/memory_store.py` rewrites the entire **774 KB** `memory.json` on every save/learn call.
3. **In-memory caches & job queues:** `conversation_history`, `_live_response_cache`, and `_jobs` prevent horizontal scaling beyond 1 worker.
4. **No generated-artifact retention policy:** `Vision/generated/` accumulates files indefinitely (65 items + 8 empty `*_frames/` folders).
5. **CPU-bound media/Whisper work inside the web process:** Heavy rendering and Whisper STT contend with HTTP request threads.

## 3. Recommended Scalability Path
- Migrate `memory_store.py` and `chat_history.py` from JSON flat files → **SQLite (WAL mode)** for desktop, **PostgreSQL** for hosted multi-user.
- Default `/api/creative/image` to `async: true` with job polling in `module-app.js` for 1080p/4K renders.
- Move heavy rendering/STT jobs to a dedicated worker queue (RQ/Celery + Redis) when moving to multi-worker production.
- Add periodic cleanup for `Vision/generated/` (e.g., delete files older than 24–72h in hosted mode).
