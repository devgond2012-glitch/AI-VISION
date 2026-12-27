# AI VISION — Modular Multimodal Assistant & Explanation Engine

**AI VISION** is a modular Python + Web + Desktop AI assistant built with Flask, PyWebView, MediaPipe, and multi-provider LLM orchestration (Groq, Google Gemini, Hugging Face).

## Key Capabilities
- **Artificial Brain & Adaptive Explanation Engine** (`ai_engine.reasoning`): Intent decomposition, 8 response modes (`AUTO`, `QUICK_ANSWER`, `DEEP_EXPLANATION`, `VISUAL_LEARNING`, `TUTOR_MODE`, `TECHNICAL_MODE`, `RESEARCH_MODE`, `PRACTICAL_MODE`), 10 explanation styles, contextual follow-up continuity, and English/Hindi/Hinglish detection.
- **Multimodal Visual & 3D Learning** (`ai_engine.multimodal`, `static/js/vision-3d-engine.js`, `static/js/vision-rich-renderer.js`): Inline educational illustrations, Mermaid diagrams, KaTeX math rendering, interactive SVG charts, and 6 interactive Three.js 3D models with 2D Canvas fallback.
- **Multi-Provider AI Router** (`ai_engine.providers`): Primary + automatic fallback routing across Groq, Gemini, and Hugging Face with cooldown health tracking.
- **Hand Gesture Control** (`modules.gesture`): MediaPipe hand landmark tracking, hysteresis pinch-to-click FSM, smooth cursor mapping, two-finger scroll, and live MJPEG telemetry.
- **Voice & Offline Speech** (`modules.voice`): Windows WinRT TTS (`edge-tts` / `gTTS` fallback) and local Whisper / hosted Groq speech transcription.
- **Documents & RAG** (`modules.documents`, `services.document_service`): Multi-page PDF/DOCX/TXT/MD extraction, chunked retrieval, and Unicode PDF/DOCX generation.
- **Media Studio** (`modules.media`): Image generation and asynchronous video generation jobs.

## Modular Architecture
The active application lives in `Vision/main folder/`:
- `main.py` — Flask/WSGI entry point (`app`).
- `desktop.py` — Windows PyWebView desktop application entry point.
- `core/` — App factory, configuration, security middleware, memory store, chat history, compatibility helpers.
- `ai_engine/` — Organized into `providers/`, `chat/`, `reasoning/`, and `multimodal/` subpackages.
- `modules/` — Domain feature packages: `voice/`, `gesture/`, `documents/`, `media/`, `search/`, `ml/`.
- `services/` — Business logic & OS automation services (`document_service`, `computer_control`, `live_control`, `browser_tool`, `workspace_inspector`, `tool_sandbox`, `benchmark_runner`).
- `routes/` — Thin Flask Blueprints (`pages`, `chat`, `intelligence`, `memory`, `search`, `documents`, `media`, `live`, `voice`, `ml`).
- `static/` & `Vision/templates/` — Frontend UI, Three.js 3D engine, and rich multimodal renderer.
- `tests/` — Unified unit, integration, and architecture tests.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full architecture diagram and request lifecycle.

## Quick Start

1. Copy `.env.example` to `Vision/.env.local` and configure your API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `HF_TOKEN`, `TAVILY_API_KEY`).
2. Install dependencies:
   ```bash
   pip install -r "Vision/main folder/requirements-web.txt"
   ```
3. Run the web server:
   ```bash
   cd "Vision/main folder"
   python main.py
   ```
4. Run the test suite:
   ```bash
   cd "Vision/main folder"
   python -m unittest discover -s tests -v
   ```

## Deployment
- **Docker / Render:** Configured via root `Dockerfile` and `render.yaml` (`VISION_HOSTED_WEB=true`, `gunicorn ... main:app`).
