# 13 — Dependency and Configuration Audit

## 1. Dependency Manifests Inspected
- `Vision/main folder/requirements.txt` (22 packages — desktop/full)
- `Vision/main folder/requirements-web.txt` (19 packages — Render/Docker hosted web)
- `Vision/main folder/desktop-build-requirements.txt` (`-r requirements.txt` + `pyinstaller>=6.10`)
- `Vision/vision_backend/requirements.txt` (4 packages: `fastapi`, `uvicorn[standard]`, `groq`, `requests`)

## 2. Issues Identified
| Severity | Manifest | Finding | Recommended Action |
|---|---|---|---|
| **High** | `requirements.txt`, `requirements-web.txt` | **Missing `opencv-python` / `opencv-python-headless`** — actively imported as `cv2` by `media/creative_engine/{image_engine,lighting_engine,quality_validator}.py` and `automation/gesture_cursor.py`. | Add `opencv-python>=4.10` to `requirements.txt` and `opencv-python-headless>=4.10` to `requirements-web.txt`. |
| **Medium** | `vision_backend/requirements.txt` | Missing explicit `pydantic` pin (works only transitively via `fastapi`). | Add `pydantic>=2.0`. |
| **Medium** | `requirements.txt` | `scipy` is installed (`1.17.1`) and `torch 2.10.0+cpu` is installed (via Whisper), neither explicitly constrained for reproducible builds. | Keep `torch` transitive via `openai-whisper` or lock exact versions in a constraints file. |
| **Low** | `requirements.txt` | `winrt-*` packages are Windows-only. | Ensure Linux/hosted installs continue using `requirements-web.txt` (already separated cleanly). |
| **Info** | `Vision/.env.local` & `.env.example` | `.env.example` documents `GROQ_*`, `GEMINI_*`, `HF_*`, `TAVILY_API_KEY`, `SARVAM_*`, and `VISION_HOSTED_WEB`. Real secret values are excluded from this report. | Also document `SARVAM_API_KEY` in `render.yaml` (`sync: false`) if used in hosted deployment. |
