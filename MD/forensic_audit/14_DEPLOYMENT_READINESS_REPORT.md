# 14 — Deployment Readiness Report

## 1. Deployment Targets Inspected
| Target | Config | Status |
|---|---|---|
| **Local Web Dev** | `python "Vision/main folder/main.py"` (`127.0.0.1:5000`) | Working (`app = create_app()`) |
| **Windows Desktop App** | `desktop.py`, `VisionDesktop.spec`, `BUILD_VISION_DESKTOP.bat`, `START_VISION_DESKTOP.bat` | Working from source; **EXE must be rebuilt** to include latest V3 image, PDF/DOCX, Memory Clear, and Sarvam/Edge TTS updates |
| **Docker / Render Hosted Web** | `Dockerfile` (`python:3.12-slim`, Gunicorn 1 worker, 4 threads, port 10000), `render.yaml` | Configured; **blocked on missing `opencv-python-headless`** in `requirements-web.txt`! |
| **Companion Mobile Backend** | `Vision/vision_backend/main.py` (FastAPI v2.0.0) | Configured; no `Dockerfile` present |
| **Companion Flutter Mobile** | `Vision/vision_mobile/` (`pubspec.yaml`, `android/`) | Android project exists; requires `VISION_API_URL` HTTPS endpoint for production |

## 2. Production-Readiness Checklist
- [x] `VISION_HOSTED_WEB=true` & health check (`/health`) configured in `render.yaml`.
- [x] `debug=False` in both `main.py` and `desktop.py`.
- [x] `SARVAM_API_KEY` documented in `.env.example`.
- [ ] Add `opencv-python-headless>=4.10` to `Vision/main folder/requirements-web.txt` (**blocker for clean Docker build**).
- [ ] Add `SARVAM_API_KEY` (`sync: false`) to `render.yaml` if cloud TTS is desired on Render.
- [ ] Add rate limiting (`flask-limiter`) and structured JSON logging.
- [ ] Replace single-file `memory.json` with PostgreSQL/SQLite for multi-user hosting (data on `/tmp/vision-data` is ephemeral on Render free tier!).
- [ ] Rebuild `VisionDesktop.exe` via `BUILD_VISION_DESKTOP.bat` after committing changes.
