# 16 — Recommended New Features

| Category | Recommended Feature | Why It Matters | Target Modules | Complexity | Priority |
|---|---|---|---|---|---|
| **A. Essential** | **Generated Files Library** | Browse, search, preview, delete, and open `Vision/generated/` PDFs/DOCX/CSV/PNG/MP4 inside the UI. | `routes/media.py`, `module-app.js` | Low | High |
| **A. Essential** | **One-click "Open Output Folder"** (desktop) | Instantly open `Vision/generated/` in Windows Explorer via `pywebview`. | `desktop.py`, `module-app.js` | Low | High |
| **B. AI Intelligence** | **Embedding-based Semantic RAG** | Upgrade `long_context.py` lexical scoring to vector embeddings so paraphrased document queries match accurately. | `ai_engine/long_context.py` | Medium | High |
| **C. Productivity** | **Study Mode / Quiz & Flashcard Generator** | Turn uploaded PDFs into MCQs, flashcards, and revision sheets. | `services/document_service.py`, `routes/documents.py` | Medium | Medium |
| **D. Creative** | **Optional Local Diffusion Adapter (GPU)** | Plug-in `diffusers` backend inside `creative_engine/` for true photorealism when a CUDA GPU (≥6 GB VRAM) is present. | `media/creative_engine/` | High | Medium |
| **E. Computer Intelligence** | **Voice → Document/PDF Shortcut** | Direct voice command to author, save, and open a topic-named PDF. | `ai_engine/chat_orchestrator.py`, `routes/voice.py` | Low | Medium |
| **F. Developer** | **In-App Code Workspace & Diff Viewer** | Pair `workspace_inspector.py` with safe read-only file preview and test runner triggers. | `routes/intelligence.py`, `module-app.js` | Medium | Low |
| **G. Enterprise** | **Real Multi-User Auth + DB Isolation** | Replace `memory.json` with PostgreSQL/SQLite per `user_id` + rate limiting + structured audit logs. | `core/memory_store.py`, `core/security.py` | High | High |
| **H. Future** | **In-App PDF Preview Modal** | Preview generated PDFs in an `<iframe>` / canvas before downloading. | `module-app.js`, `modules.css` | Low | Medium |
