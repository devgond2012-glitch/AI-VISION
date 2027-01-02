# 02 — Complete Folder and File Inventory

**Method:** Live `os.walk` scan excluding `.git`, `__pycache__`, `node_modules`, `.venv`, `venv`, `dist`, `build`, `.gradle`, `.dart_tool`, `.idea`, `.kotlin`.  
**Excluded directories encountered:** `19` (listed below).

## 1. Exact Counts
| Metric | Count |
|---|---:|
| Folders (non-excluded) | 103 |
| Total files (non-excluded) | 354 |
| Generated runtime files (`Vision/generated/`, `generated_tools/`) | 71 |
| Runtime / archived data (`memory.json`, `chat_history.json`, `unwanted/`) | 11 |
| Python (`.py`) | 140 |
| JavaScript / JSX (`.js`, `.jsx`) | 22 (11 `.js`, 11 `.jsx`) |
| TypeScript (`.ts`, `.tsx`) | 0 |
| HTML (`.html`) | 2 |
| CSS (`.css`) | 3 |
| JSON (`.json`) | 8 |
| Markdown (`.md`) | 48 |
| Config (`.env*`, `.yaml`, `.xml`, `.kts`, `.properties`, `.spec`, `Dockerfile`, `.gitignore`) | 27 |
| Test files (`tests/`, `test_*`, `*_test.*`) | 32 |
| Assets (`.png`, `.jpg`, `.mp4`, `.svg`, `.task`, etc.) | 77 |
| Other (`.csv`, `.pdf`, `.docx`, `.bat`, `.iml`, `.dart`, etc.) | 27 |

## 2. Excluded Directories (19)
`.git`, `Vision/.venv`, `Vision/Vision/.git`, 10 `__pycache__` folders under `Vision/main folder/`, and 6 Flutter/Gradle build/cache folders inside `Vision/vision_mobile/`.

## 3. Actual Repository Tree (Depth ≤ 4)
```text
Ai Vision/ (5 files)
  .agents/rules/ (1 file)          — Always-on Antigravity rules (md-location.md)
  .vscode/ (1 file)                — launch.json with PYTHONPATH
  MD/ (33 files) + MD/docs/ (8)    — All project documentation & audits
  scripts/ (1 file)                — organize_md.py
  Vision/ (5 files)                — .env.local, House_Data.csv, ai_service.py, chat_history.json, memory.json
    .vscode/ (2 files)
    Gesture tech/ (2 files)        — Vexa.py (836 lines), hand_landmarker.task (7.8 MB)
    Vision/ (2 files)              — Nested .gitattributes + README.md leftover
    generated/ (65 files)          — Runtime PDFs/MP3s/MP4s + 8 empty *_frames/ + v3_samples/ (6 PNGs)
    main folder/ (21 files)        — Primary Flask app + desktop.py + legacy root duplicates
      ai_engine/ (12 files)        — + facades: chat/, multimodal/, providers/, reasoning/
      automation/ (31 files)       — Domain modules + duplicate test_*.py files
      core/ (7 files)              — app_factory, config, security, compat, memory_store, chat_history
      learning/ (3 files)          — learner.py, test_learning_technique.py
      media/ (3 files)             — media_service.py, image_provider.py
        creative_engine/ (8 files) — V3 image/video/lighting/prompt/validator/job modules
      ml/ (3 files)                — price_predictor.py, train_model.py
      modules/ (1 file)            — Facades: documents/, gesture/, media/, ml/, search/, voice/
      routes/ (11 files)           — 10 Flask Blueprints + __init__.py
      services/ (2 files)          — document_service.py + __init__.py
      static/ (2 files)            — holographic-core.png, vision-eye.svg
        css/ (1 file)              — modules.css (639 lines)
        js/ (5 files)              — module-app.js, HolographicEarth.js, vision-3d-engine.js, vision-rich-renderer.js, AIStateContext.js
      tests/ (17 files)            — Unified unittest suite
    templates/ (1 file)            — index.html (3,966 lines, 198 KB)
    unwanted/ (9 files)            — Archive/backup files (unreferenced by code)
    vision_backend/ (2 files)      — FastAPI v2.0.0 companion API
    vision_mobile/ (8 files)       — Flutter Android app (lib/main.dart, android/, test/)
  app/backend/                     — Unrelated TrendHive e-commerce scaffold (mostly 0-byte files)
```
> **Note:** `Vision/api/` and `Vision/dist/` were removed from the workspace prior to this audit (reflected in `git status -s` as deleted).
