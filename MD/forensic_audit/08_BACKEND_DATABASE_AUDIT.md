# 08 — Backend and Database Audit

## 1. Backend Architecture
- **Primary Web/Desktop App:** Flask 3.x factory (`core/app_factory.py`) registering 10 Blueprints (`pages`, `memory`, `search`, `documents`, `chat`, `ml`, `media`, `live`, `voice`, `intelligence`).
- **Companion Mobile API:** FastAPI v2.0.0 (`Vision/vision_backend/main.py`) with 8 endpoints (`/auth/login`, `/auth/me`, `/health`, `/chats`, `/chats/{chat_id}`, `/chats/{chat_id}/messages`).

## 2. Storage & Database Findings
- **Primary Flask App:** Uses **JSON flat files** (`Vision/memory.json` at 774 KB, `Vision/chat_history.json` at 37 KB) protected by `threading.Lock` and atomic `tempfile.mkstemp` + `os.replace`.
  - **Pros:** Zero external DB setup; atomic writes prevent partial-file corruption.
  - **Cons:** Single-process lock only (unsafe across multiple Gunicorn workers), no indexing/queries, full file rewrite on every save, and `global` memory bucket leaks across sessions in a multi-user deployment.
- **Companion FastAPI Backend:** Uses **SQLite** (`vision.db`) with `PRAGMA foreign_keys = ON` and parameterized queries (`?` placeholders — zero SQL f-string injection findings).

## 3. Key Backend Risks
1. **In-memory state:** `conversation_history`, `_live_response_cache`, and `creative_engine._jobs` live in Python dicts — lost on restart and unshared across workers.
2. **Global memory cross-talk:** `core/memory_store.py` writes learned profile details into `"global"` as well as `session_id`, which is appropriate for single-user desktop mode but **must be removed for multi-user SaaS**.
3. **Compatibility shim coupling:** `core/compat.py` (`resolve_main_attr`) forces `main.py` to re-export internals for tests.
4. **No centralized structured logging:** Mixes `print(...)` and `logging.*` across modules.
