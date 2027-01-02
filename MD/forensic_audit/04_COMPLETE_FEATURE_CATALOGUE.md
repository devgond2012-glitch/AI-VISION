# 04 — Complete Feature Catalogue

| Feature | Location | Frontend | Backend | Status | Priority |
|---|---|---|---|---|---|
| **Home Dashboard & Holographic Core** | `routes/pages.py`, `HolographicEarth.js` | `index.html` | `/` | Verified working | Medium |
| **Multi-Model AI Chat & SSE Streaming** | `routes/chat.py`, `ai_engine/llm_service.py` | `index.html`, `vision-rich-renderer.js` | `/chat`, streaming | Verified working (offline tests mock/fail DNS) | High |
| **Brain Modes & 3D Scenes** | `ai_engine/brain.py`, `vision-3d-engine.js` | `index.html` | `routes/intelligence.py` | Verified working (`test_brain_engine.py`) | Medium |
| **Memory CRUD + Export + Clear** | `routes/memory.py`, `core/memory_store.py` | `module-app.js` | `/api/memory` | Verified working (Clear button restored) | High |
| **Web Search** | `routes/search.py`, `ai_engine/web_search.py` | `module-app.js` | `/api/search` | Partially verified (requires Tavily/Gemini key) | Medium |
| **3-Tier Voice TTS (Sarvam → Edge → WinRT)** | `ai_engine/sarvam_service.py`, `routes/voice.py`, `desktop.py` | `index.html` (`speakText`) | `/voice/speak`, `/voice/sarvam/*` | Verified via mocked tests; live requires `SARVAM_API_KEY`/network | High |
| **Voice STT (Whisper / Groq)** | `automation/offline_voice.py`, `routes/voice.py` | `module-app.js` (`voice`) | `/voice/transcribe` | Partially verified (model file required locally) | Medium |
| **Live Mode 1: Voice AI Assistant** | `routes/live.py`, `automation/live_control.py` | `module-app.js` | `/live/command`, `/live/stop`, `/live/status` | Partially working (cursor check fails in sandbox) | High |
| **Live Mode 2: Hand Gesture Cursor** | `automation/gesture_classifier.py`, `gesture_cursor.py` | `module-app.js` | `/live/gesture/*` | Implemented; requires live webcam | Medium |
| **Vexa 3D Gesture Lab** | `Vision/Gesture tech/Vexa.py` | Chat trigger (`handle_vexa_command`) | `subprocess.Popen` | Implemented (standalone MediaPipe app) | Low |
| **Screen Observation & Control** | `automation/screen_vision.py`, `screen_control.py` | `desktop.py`, `module-app.js` | `/live/screen/*` | Active (uncommitted restore); requires desktop consent | High |
| **Image Creation V3 (Procedural HDR + SVG)** | `media/creative_engine/*` | `module-app.js` (`media`) | `/api/creative/{image,capabilities}` | Verified working (6× 1920×1080 PNGs inspected) | High |
| **Video Creation (Local MP4 + TTS)** | `media/creative_engine/video_engine.py`, `media_service.py` | `module-app.js` (`media`) | `/api/creative/video`, `/video_status/*` | Verified working (`test_media_pipeline.py`) | Medium |
| **PDF & Docs Studio (PDF/DOCX/CSV + Q&A)** | `automation/pdf_tool.py`, `file_generator.py`, `services/document_service.py` | `module-app.js` (`documents`) | `/api/documents/*` | Verified working (topic-named executive exports) | High |
| **House Price Predictor (ML)** | `ml/price_predictor.py`, `routes/ml.py` | `module-app.js` (`house-price`) | `/api/ml/*` | Implemented (uses `House_Data.csv`) | Low |
| **Provider Health / Benchmark / Sandbox** | `routes/intelligence.py`, `benchmark_runner.py`, `tool_sandbox.py` | `module-app.js` (`settings`) | `/api/providers/health` | Implemented | Medium |
| **Hosted Web Auth** | `core/security.py` | Login form | Middleware | Verified (`test_hosted_web.py`) | High |
| **Desktop App Wrapper** | `desktop.py`, `VisionDesktop.spec` | `pywebview` | Werkzeug `127.0.0.1:0` | Verified import/unit; EXE rebuild needed for latest changes | High |
| **Companion Mobile API + Flutter App** | `vision_backend/main.py`, `vision_mobile/lib/main.dart` | Flutter UI | FastAPI v2.0.0 (`vision.db`) | Implemented; not tested in this audit (no Flutter run) | Medium |
