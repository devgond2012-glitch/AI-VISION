# 18 — Complete Implementation Roadmap

| Phase | Task ID | Problem & Solution | Affected Files | Priority | Risk |
|---|---|---|---|---|---|
| **1. Critical Fixes** | `FIX-01` | Add `opencv-python>=4.10` / `opencv-python-headless>=4.10` to requirements so clean Docker builds succeed. | `requirements.txt`, `requirements-web.txt` | Critical | Low |
| **1. Critical Fixes** | `FIX-02` | Commit clean Git checkpoint so working tree drift never overwrites features again. | Git branch | Critical | Low |
| **2. Security & Reliability** | `SEC-01` | Remove `"global"` memory bleed in hosted multi-user mode. | `core/memory_store.py` | High | Medium |
| **2. Security & Reliability** | `SEC-02` | Gate `Vexa.py` launcher behind desktop-only check + add 2-step confirmation for OS shutdown. | `chat_orchestrator.py`, `live_control.py` | High | Low |
| **2. Security & Reliability** | `SEC-03` | Add rate limiting (`flask-limiter`) on LLM/TTS/Image routes. | `core/app_factory.py`, `routes/*` | Medium | Low |
| **3. Architecture & Debt** | `ARC-01` | Extract shared Markdown/slug helpers from `pdf_tool.py` → `markdown_utils.py`. | `automation/pdf_tool.py`, `file_generator.py` | Medium | Low |
| **3. Architecture & Debt** | `ARC-02` | Remove duplicate `automation/test_*.py`, `my.py`, and confirm removal of unrelated `app/backend/`. | `automation/`, `app/backend/` | Medium | Low |
| **3. Architecture & Debt** | `ARC-03` | Move `sarvam_service.py` → `integrations/sarvam/` with compatibility shim. | `ai_engine/sarvam_service.py`, `routes/voice.py` | Medium | Low |
| **4. AI Engine** | `AI-01` | Mock external network calls in `test_upgrade_modules.py` so CI passes offline with zero warnings. | `tests/test_upgrade_modules.py` | Medium | Low |
| **4. AI Engine** | `AI-02` | Add embedding-based semantic RAG option to `long_context.py`. | `ai_engine/long_context.py` | Medium | Medium |
| **5. Media Engine** | `MED-01` | Add optional local `diffusers` GPU adapter + default `/api/creative/image` to async job polling. | `media/creative_engine/*`, `routes/media.py`, `module-app.js` | Medium | Medium |
| **6. UI/UX** | `UX-01` | Split `module-app.js` into per-feature modules & add Generated Files Library. | `static/js/*`, `modules.css` | Medium | Medium |
| **7. Scalability** | `SCL-01` | Migrate `memory.json` & `chat_history.json` to SQLite (WAL) / PostgreSQL + add generated-file TTL cleanup. | `core/memory_store.py`, `core/chat_history.py` | High | High |
| **8. Advanced** | `ADV-01` | Rebuild `VisionDesktop.exe` & align `vision_backend` to reuse `ai_engine/` adapters. | `VisionDesktop.spec`, `vision_backend/main.py` | Medium | Medium |
