# VISION AI — Architecture Overview

## Layered Modular Design

```text
Vision/main folder/
├── main.py                     # WSGI entry point (exports Flask `app`)
├── desktop.py                  # Windows PyWebView desktop host
├── core/                       # Cross-cutting infrastructure
│   ├── app_factory.py          # Flask app creation & error handlers
│   ├── config.py               # Centralized env loading & path resolution
│   ├── security.py             # Hosted Basic Auth & same-origin checks
│   ├── memory_store.py         # Scoped persistent user memory & profiles
│   ├── chat_history.py         # Session chat persistence
│   └── compat.py               # Test-safe main attribute resolution
├── ai_engine/                  # Core intelligence & orchestration
│   ├── providers/              # provider_router.py (Groq, Gemini, HF fallback)
│   ├── chat/                   # chat_orchestrator.py, intent_router.py
│   ├── reasoning/              # brain.py, intelligence_core.py, long_context.py, task_engine.py
│   ├── multimodal/             # visual_planner.py (3D scene catalog & diagram planner)
│   └── llm_service.py          # Prompt assembly, streaming & non-streaming LLM calls
├── modules/                    # Domain capabilities
│   ├── voice/                  # voice_service.py, offline_voice.py
│   ├── gesture/                # gesture_classifier.py, gesture_cursor.py
│   ├── documents/              # attachment_tool.py, pdf_tool.py, file_generator.py
│   ├── media/                  # image_provider.py, media_service.py
│   ├── search/                 # web_search.py, learner.py
│   └── ml/                     # price_predictor.py
├── services/                   # Reusable application & OS services
│   └── document_service.py     # Document generation & chunked RAG Q&A
├── routes/                     # Thin HTTP Blueprints
│   ├── pages.py, chat.py, intelligence.py, memory.py, search.py
│   └── documents.py, media.py, live.py, voice.py, ml.py
├── static/                     # Frontend JS (3D engine, rich renderer, Earth) & CSS
└── tests/                      # Unified unit, integration & architecture tests
```

## Request Lifecycle (Chat & Multimodal Explanation)
1. **HTTP / SSE Layer (`routes/chat.py`)**: Validates request payload, attachments, and provider selection; delegates to `ai_engine.chat` or `llm_service.stream_ask_groq`.
2. **Artificial Brain (`ai_engine/reasoning/brain.py`)**: `BrainAnalyzer.analyze()` detects language, knowledge level, follow-up continuity, response mode, explanation styles, and visual/3D needs.
3. **Agent & Context Planning (`ai_engine/reasoning/`)**: `IntelligenceRouter.route()` selects the specialized agent; `long_context.build_context_plan()` retrieves relevant document chunks within the token budget.
4. **Provider Execution (`ai_engine/providers/`)**: `execute_with_fallback()` routes across configured providers (Groq, Gemini, Hugging Face) with cooldown tracking.
5. **Multimodal & Frontend Rendering (`static/js/vision-rich-renderer.js`, `vision-3d-engine.js`)**: Streams Markdown incrementally, then renders Mermaid diagrams, KaTeX math, SVG charts, inline educational images, and lazy-mounted Three.js 3D scenes.
