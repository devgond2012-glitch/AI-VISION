# 17 — Recommended Target Architecture

> **Label:** This is a **recommended future structure**, NOT the current filesystem layout. No folders were moved during this audit.

```text
Ai Vision/
├── frontend/                  # Split incrementally from index.html + module-app.js
│   ├── core/                  # api client, router, AIStateContext.js
│   ├── shared/                # modules.css, vision-rich-renderer.js
│   └── features/              # chat, memory, search, voice, live, gesture, media, documents, ml, settings
├── backend/                   # Primary Flask app (currently Vision/main folder/)
│   ├── core/                  # app_factory.py, config.py, security.py
│   ├── api/                   # Feature Blueprints (currently routes/*)
│   ├── services/              # Document, voice, live, media, chat services
│   └── repositories/          # SQLite/PostgreSQL memory & chat history repos
├── ai_engine/                 # Pure LLM orchestration (provider-independent)
│   ├── providers/             # provider_router.py
│   ├── routing/               # intent_router.py
│   ├── orchestration/         # chat_orchestrator.py, task_engine.py
│   ├── reasoning/             # brain.py, intelligence_core.py, visual_planner.py
│   └── context/               # long_context.py (RAG)
├── integrations/              # External APIs (groq, gemini, huggingface, sarvam, edge_tts, search)
├── creative_engine/           # V3 HDR image/lighting/validator + video engine + job manager
├── desktop/                   # desktop.py, VisionDesktop.spec, BUILD/START .bat
├── gesture/                   # Vexa.py, hand_landmarker.task, classifier, cursor
├── mobile/                    # vision_mobile/ (Flutter) + vision_backend/ (FastAPI)
├── tests/                     # Single unified test suite (no automation/test_*.py duplicates)
├── scripts/                   # organize_md.py, train_model.py
├── MD/                        # All documentation & audit reports (per md-location.md rule)
└── deployment/                # Dockerfile, render.yaml, requirements*.txt
```

## Key Layer Boundaries
- **API routes** handle HTTP validation & serialization only.
- **Services** own business rules & feature orchestration.
- **Repositories** own persistence (SQLite/PostgreSQL).
- **Integrations** isolate third-party APIs (Groq, Gemini, HF, Sarvam, Edge TTS, Tavily).
- **Creative Engine** remains self-contained and runnable without external image APIs.
