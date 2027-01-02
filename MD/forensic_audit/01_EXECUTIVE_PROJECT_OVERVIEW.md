# 01 — Executive Project Overview

**Project:** AI VISION  
**Audit Date:** 2027-01-02  
**Audit Scope:** Full repository forensic review (read-only; zero application source files modified)  
**Git HEAD:** `bd87f24` (`chore: checkpoint modular refactor packages and unified test suite`)

## 1. What Exactly Is AI VISION?
AI VISION is a multi-surface personal AI assistant and creative workstation built primarily in Python (Flask + `pywebview`) with a single-page holographic web dashboard (HTML/JS/CSS/Three.js), a standalone MediaPipe 3D hand-gesture lab (`Vexa.py`), and a companion FastAPI + Flutter mobile pair (`vision_backend/` + `vision_mobile/`).

## 2. Live Repository Snapshot (Excluding Caches/Builds/Venvs)
- **Folders:** `103` (19 build/cache/venv dirs excluded)
- **Files:** `354` (`71` generated artifacts, `11` runtime/unwanted data files)
- **Breakdown:** `140` Python · `77` media/model assets · `48` Markdown · `32` test files · `27` config · `22` JS/JSX · `8` JSON · `3` CSS · `2` HTML · `27` other
- **Primary Backend:** `Vision/main folder/` (Flask Blueprint factory, 10 Blueprints)
- **Desktop Shell:** `Vision/main folder/desktop.py` (`pywebview` + Werkzeug threaded server + PyInstaller `VisionDesktop.spec`)
- **Voice System:** 3-tier TTS chain (`Sarvam AI Bulbul` → `Microsoft Edge TTS` → `Windows WinRT local TTS`) + STT (`Whisper` / `Groq`)
- **Creative Media:** V3 float32 HDR procedural image engine (`NumPy`/`OpenCV`/`Pillow`) + MoviePy video pipeline
- **Companion Stack:** FastAPI v2.0.0 (`Vision/vision_backend/main.py`) + Flutter Android app (`Vision/vision_mobile/lib/main.dart`)
- **Unrelated Scaffold:** `app/backend/` (TrendHive e-commerce stub with 18 zero-byte files + `_init_.py`)

## 3. Core Audit Verdict
- **Strengths:** Working modular Flask Blueprint structure, real multi-provider fallback (Groq/Gemini/HF), genuine 3-tier Hindi/English voice chain, upgraded V3 procedural image engine with honest capability reporting, strong PDF/DOCX/CSV engine, and broad `unittest` suite.
- **Top Risks:** Massive uncommitted working tree, duplicate legacy & test files (`automation/test_*.py` alongside `tests/test_*.py`), missing `opencv-python` declaration in `requirements*.txt`, monolithic frontend files (`index.html` 3,966 lines, `module-app.js` 1,700 lines), and JSON-file storage unsuitable for multi-user scale.

See [20_MASTER_AUDIT_SUMMARY.md](20_MASTER_AUDIT_SUMMARY.md) for the complete index of all 20 reports.
