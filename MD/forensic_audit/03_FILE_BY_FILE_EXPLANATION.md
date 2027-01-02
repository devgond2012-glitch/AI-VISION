# 03 — File-by-File Explanation (Active Source Modules)

**Source:** AST scan of `123` Python files across `Vision/main folder/`, `Vision/vision_backend/`, and `Vision/Gesture tech/` (all parsed with 0 syntax errors), plus JS/HTML/CSS inspection.

## 1. Entry Points & Desktop
| File | Lines | Responsibility & Key Symbols | Status / Notes |
|---|---:|---|---|
| `Vision/main folder/main.py` | 86 | Re-exports core symbols for compatibility/tests and instantiates `app = create_app()` | Active entry point (`127.0.0.1:5000` / Gunicorn) |
| `Vision/main folder/desktop.py` | 277 | `DesktopFileApi` (`capture_screen`, `set_screen_capture_enabled`, `save_generated_pdf`, `get_tts_status`, `synthesize_voice`), `start_local_server`, `run_desktop`, `main` | Active desktop wrapper; `sys.path` guard placed before local imports |

## 2. Core Layer (`Vision/main folder/core/`)
| File | Role |
|---|---|
| `app_factory.py` | `create_app()`, `resolve_asset_folders()`, `register_error_handlers()` (413 handler), registers 10 Blueprints |
| `config.py` | Loads `.env.local` in priority order, resolves `IS_FROZEN`/`VISION_DATA_DIR`, exposes API keys (Groq, Gemini, HF, Tavily, Sarvam) |
| `security.py` | Hosted web auth middleware (`hosted_web_enabled`, `require_hosted_login`) |
| `compat.py` | `resolve_main_attr` compatibility lookup so unit tests can monkeypatch `main.*` |
| `memory_store.py` | Thread-safe (`threading.Lock`) atomic JSON persistence (`tempfile.mkstemp` + `os.replace`) for profiles, learning notes, manual memories, and conversation history |
| `chat_history.py` | JSON chat history persistence |

## 3. Flask Blueprints (`Vision/main folder/routes/`)
- `pages.py` — HTML dashboard & `/health`
- `chat.py` — `/chat` & SSE streaming endpoints
- `memory.py` — `/api/memory` (`GET`, `POST`, `PATCH`, `DELETE`)
- `search.py` — Web search endpoint
- `documents.py` — `/api/documents/{extract,summarize,generate,ask}`
- `voice.py` (405 lines) — `/voice/speak`, `/voice/options`, `/voice/transcribe`, `/voice/sarvam/{status,voices,speak}` (3-tier TTS chain)
- `live.py` — `/live/command` (with 60s idempotency cache), `/live/stop`, `/live/status`, `/live/screen/{status,start,stop,capture}`, `/live/gesture/*`
- `media.py` — `/api/creative/{capabilities,image,video,job/<id>}`, `/video_status/<id>`, `/generated/<path:filename>`, `/image/status`
- `ml.py` — House price prediction API
- `intelligence.py` — Provider health, brain modes/scenes, benchmark, sandbox endpoints

## 4. AI Engine (`Vision/main folder/ai_engine/`)
- `llm_service.py` (630 lines) — Groq/Gemini prompt construction, streaming, learning note summarization
- `provider_router.py` (309 lines) — `ProviderResult`, cooldown tracking, error classification, multi-provider fallback (Groq/Gemini/HF)
- `chat_orchestrator.py` (407 lines) — Dispatches chat commands (Vexa launcher, PDF, DOCX/CSV, browser, live, ML, media, educational images, LLM)
- `brain.py` (601 lines) — `BrainAnalyzer`, `ResponseEvaluator`, `SessionTopicState`, response modes
- `intelligence_core.py` (434 lines) — `AgentRegistry`, `IntelligenceRouter`, `EmotionalTone`, routing decisions
- `long_context.py` (272 lines) — Document chunking, keyword retrieval, rolling summaries, context planning
- `task_engine.py` (321 lines) — Multi-step task & screen workflow execution
- `visual_planner.py` — Diagram / 3D visual scene planning
- `intent_router.py` (45 lines) — Fast regex/keyword intent classification
- `web_search.py` — Tavily & Gemini web search adapter
- `sarvam_service.py` (330 lines) — Sarvam Bulbul TTS (`hi-IN`/`en-IN`), `SarvamQuotaExceededError`, Microsoft Edge TTS backup

## 5. Creative Media Engine (`Vision/main folder/media/`)
- `image_provider.py` — Optional external Hugging Face FLUX adapter
- `media_service.py` (418 lines) — MoviePy video assembly + Edge/gTTS narration (with `sys.path` guard)
- `creative_engine/prompt_interpreter.py` (381 lines) — V3 structured scene spec + 10 styles
- `creative_engine/lighting_engine.py` — Float32 HDR sky, FBM clouds, fog, volumetric rays, rippled reflections, bloom, ACES tone mapping
- `creative_engine/quality_validator.py` — Quantitative image checks, controlled correction, honest CPU/GPU check
- `creative_engine/image_engine.py` (1,077 lines) — V3 multi-layer scene renderers (city, phone, villa, vehicle, mountains, poster, abstract, SVG)
- `creative_engine/video_engine.py` & `job_manager.py` — Local MP4 video rendering & semaphore-limited background jobs

## 6. Automation, ML, Learning & Companion Files
- **Documents:** `automation/pdf_tool.py` (634 lines — executive ASCII & Hindi/Unicode Pillow PDF + topic slug naming), `automation/file_generator.py` (executive DOCX + CSV + topic naming), `automation/attachment_tool.py` (PDF/DOCX/TXT/image extraction)
- **Voice:** `automation/voice_service.py` (Windows WinRT SAPI TTS), `automation/offline_voice.py` (Whisper STT)
- **Gesture:** `automation/gesture_classifier.py` (339 lines), `automation/gesture_cursor.py` (571 lines), `Vision/Gesture tech/Vexa.py` (836 lines — standalone MediaPipe 3D Gesture Lab)
- **Live/OS:** `automation/live_control.py`, `automation/screen_control.py`, `automation/screen_vision.py`, `automation/computer_control.py`, `automation/browser_tool.py`
- **Eval/Safety:** `automation/tool_sandbox.py`, `automation/workspace_inspector.py`, `automation/benchmark_runner.py`
- **ML & Learning:** `ml/price_predictor.py`, `ml/train_model.py`, `learning/learner.py`
- **Companion Backend:** `Vision/vision_backend/main.py` (617 lines — FastAPI v2.0.0, SQLite `vision.db`, HMAC Bearer auth, `/auth/login`, `/auth/me`, `/chats*`, Groq + Tavily)
- **Companion Mobile:** `Vision/vision_mobile/lib/main.dart` (508 lines — Flutter chat/voice UI talking to `VISION_API_URL`)
- **Frontend:** `Vision/templates/index.html` (3,966 lines), `static/js/module-app.js` (1,700 lines), `HolographicEarth.js` (682 lines), `vision-3d-engine.js` (620 lines), `vision-rich-renderer.js`, `AIStateContext.js`, `static/css/modules.css` (639 lines)

## 7. Legacy / Duplicate Root Scripts
12 flat Python files sit at `Vision/main folder/` root (`ai_service.py`, `attachment_service.py`, `chat_history.py`, `command.py`, `config.py`, `image_provider.py`, `learning_technique.py`, `live.py`, `media_service.py`, `memory_store.py`, `my.py` [0 B], `train_model.py`). They are superseded by the modular packages.
