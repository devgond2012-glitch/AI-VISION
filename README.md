# Vision AI

Vision AI is a Windows-first assistant project with a PyWebView/Flask desktop
application, an optional FastAPI chat service, an Android Flutter client, and a
separate Gemini Live/Jarvis prototype. This repository documents the components
that are present; experimental features are identified as such rather than
presented as production-ready.

## Features

### Windows desktop app

- Flask-served dashboard inside a native PyWebView window.
- AI chat through Groq or OpenAI; OpenAI is selected by default when configured.
- Tavily web search for explicit and current-information queries, with OpenAI
  web search as a fallback when a Tavily key is not configured. OpenAI usage,
  including search-tool calls, may incur account charges.
- Microphone transcription through local Whisper (requires downloading its
  model); Windows Runtime voices for speech playback.
- PDF, DOCX, TXT, Markdown and supported image attachments.
- Local document text extraction and PDF summary generation. Scanned PDFs do
  not have OCR support. If AI summary providers are unavailable, the summary
  code can use a local extractive fallback.
- Chat history is session-scoped. Explicitly saved learned notes and profile
  preferences persist in local JSON storage and may be shared across chat
  sessions for this installation.
- Existing local utilities, media-generation integrations, and a house-price
  feature that needs its data/model files supplied separately.
- Holographic Earth dashboard and animated startup intro.

### Other components

- `Vision/vision_backend/`: standalone FastAPI chat service with a local
  SQLite store; Groq is required for AI replies and Tavily is optional.
- `Vision/api/`: optional image-generation API backed by the configured
  Hugging Face Inference provider.
- `Vision/vision_mobile/`: Flutter Android client for the shared API. It is an
  experimental client, not the desktop dashboard.
- `Vision/Jarvis/`: separate legacy Gemini Live voice assistant. Its
  screen-analysis tools capture a screenshot and send it to Google's Gemini
  API when those tools are invoked. Review that data flow and grant the
  required permissions before using it. This is separate from the desktop
  dashboard's Live page.

## Screenshots

No verified screenshot of the current application is included. The image
`Vision/templates/AI Vision Holographic Command Center (1).png` is a reference
mockup, not a faithful capture of the current app, and is intentionally not
published. Add reviewed screenshots to [`screenshots/`](screenshots/README.md)
and link them here after capturing the current UI.

## Technology

- Python 3.14.5 is the runtime used for the current desktop test environment.
- Flask, PyWebView, Windows Runtime speech synthesis, Whisper and FFmpeg.
- Groq/OpenAI APIs and optional Tavily/Hugging Face services.
- FastAPI and SQLite for the optional shared backend.
- Flutter/Dart for the Android client.
- HTML, CSS, JavaScript and WebGL for the desktop dashboard.

The desktop requirements are in [`requirements.txt`](requirements.txt), which
includes [`Vision/main folder/requirements.txt`](<Vision/main folder/requirements.txt>).
Jarvis, the FastAPI service, and Flutter maintain separate dependency
manifests. Python package availability can vary by Python version and Windows
architecture; Python 3.14.5 is the version exercised in this workspace.

## Repository layout

```text
Vision/
  main folder/       Desktop entry point, Flask routes, services and tests
  templates/         Shared dashboard HTML
  main folder/static/ Dashboard assets, JavaScript and styles
  api/               Optional image-generation API
  vision_backend/    Optional FastAPI chat backend
  vision_mobile/     Flutter/Android client
  Jarvis/            Separate Gemini Live prototype
  Gesture tech/      Gesture demo source (model downloaded when needed)
screenshots/         Reviewed screenshots (none committed yet)
```

Generated builds, local data, the copied nested Git repository, and the
incomplete unrelated `app/` scaffold are intentionally not part of this
publication.

## Windows installation

Install Python 3.14 (64-bit) and Git. For the Android client, install Flutter
and Android Studio separately.

From the repository root in PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example Vision\.env.local
notepad Vision\.env.local
```

Set `GROQ_API_KEY` or `OPENAI_API_KEY` for desktop AI chat. If both are
configured, OpenAI is the default provider; you can change the provider in
Settings. Add only the optional credentials for services you plan to use.
Restart the application after changing environment variables.

### Optional offline speech recognition

The Whisper package is installed with the desktop dependencies, but the
multilingual `base` model is not committed. Download it once into Whisper's
standard cache:

```powershell
python -c "import whisper; whisper.load_model('base')"
```

The Windows voice selector uses installed Windows Runtime voices. The source
install does not need a bundled audio model for speech synthesis.

## Run Vision Desktop

From the repository root:

```powershell
python "Vision/main folder/desktop.py"
```

Or double-click `Vision/main folder/START_VISION_DESKTOP.bat`. The local Flask
server binds to loopback on a temporary port and stops when the app window
closes.

## Deploy the browser version on Render

The Render setup runs the existing Flask dashboard as a protected web app.
Chat, web search, document extraction, and PDF summaries are hosted features.
Hosted microphone transcription uses Groq when `GROQ_API_KEY` is configured;
speech playback falls back to the browser's native speech synthesis because
Windows Runtime voices are unavailable in the cloud. Live requests microphone
and screen permission when you start it. A single screen frame is sent to
OpenAI only when you ask a screen-related question and `OPENAI_API_KEY` is
configured. Windows app control, the desktop's native screen capture, local
workspace access, and offline Whisper transcription remain desktop-only. The
app cannot control your personal PC through a website.

1. Push the deployment files to the GitHub `main` branch.
2. In Render, choose **New → Blueprint**, connect `devgond2012-glitch/Ai-Vision`,
   select `main`, and apply the `render.yaml` blueprint.
3. When prompted, set `VISION_WEB_USERNAME`, a unique
   password-manager-generated `VISION_WEB_PASSWORD`, and the provider keys
   required by the features you use (`GROQ_API_KEY`, `OPENAI_API_KEY`, and
   optionally `TAVILY_API_KEY`). Never add keys to repository files.
4. Wait for the Docker build and deploy to finish. Render shows the generated
   `onrender.com` URL on the service page; open it and use the browser's
   username/password prompt.

Add provider keys in Render's environment settings only if you want those
integrations. Keep all provider keys and the web password there; never put
them in Git. The included free-plan
setup uses temporary storage: chat history, memory, and generated PDFs can be
lost when the service restarts or is redeployed, and the service may sleep
when idle. Persistent data requires a paid persistent disk and a corresponding
`VISION_DATA_DIR` change.

The hosted Flask app is protected by HTTP Basic login; do not remove that
protection for a public service.

Run the focused desktop test suite from the application directory:

```powershell
Push-Location "Vision/main folder"
python -m unittest discover -s automation -p "test_*.py"
Pop-Location
```

## API configuration

| Variable | Used by | Required |
| --- | --- | --- |
| `GROQ_API_KEY` | Desktop chat and FastAPI chat backend | Yes for Groq AI replies |
| `OPENAI_API_KEY` | OpenAI chat, image understanding, and fallback web search | Only for OpenAI features |
| `TAVILY_API_KEY` | Preferred current-information/web search provider | Required if OpenAI is not configured |
| `HF_TOKEN` | Hugging Face image generation | Optional |
| `HF_IMAGE_MODEL` | Hugging Face image model override | Optional |

Never commit `.env`, `.env.local`, provider tokens, or database files. The root
`.env.example` contains placeholders only. The standalone FastAPI service
reads `GROQ_API_KEY` and `TAVILY_API_KEY` from its process environment; set
them in the current PowerShell session before running it:

```powershell
$env:GROQ_API_KEY = "your-key"
$env:TAVILY_API_KEY = "your-key" # optional
Push-Location Vision\vision_backend
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
Pop-Location
```

Do not bind an unauthenticated development API to a public network.

The optional Hugging Face image endpoint is in `Vision/api/server.py`; run it
from the repository root with:

```powershell
python "Vision/api/server.py"
```

It also uses port `8000` by default, so do not start it at the same time as
the FastAPI service on that port without changing one service's port.

## Voice, Live and privacy

- Microphone permission is requested only after an explicit start action.
  Hosted recordings are sent to Groq for transcription; desktop transcription
  uses local Whisper. Hosted speech playback uses browser speech synthesis;
  desktop playback prefers installed Windows Runtime voices.
- Starting Live requests microphone access and screen permission. The browser
  Live view needs display-capture support; the desktop PyWebView app uses its
  consent-gated native still capture. Each screen-related question sends one
  frame to OpenAI; continuous video is not transmitted. Screenshot upload is
  available when browser display capture is unsupported.
- Enter `/vision/struc` in chat to show a bounded, sanitized project tree.
  Private/generated paths are omitted; source-file contents are never returned.
- The separate `Vision/Jarvis/` prototype has Gemini Live and screenshot-based
  screen tools. Invoking screen analysis transmits a screenshot to Google.
  That cloud data flow is not part of the desktop Live page.
- `Vision/vision_mobile/` connects to the shared API. Set the endpoint for
  your target device using `--dart-define=VISION_API_URL=...`; the Android
  emulator and physical-device network addresses differ.

## Attachments, documents and PDFs

The desktop chat accepts supported text documents and images subject to the
limits shown in the UI. Document extraction is local. Image understanding
requires the OpenAI provider; images are not sent to the text-only Groq model.
Scanned/image-only PDFs are reported as unreadable because OCR is not
configured. PDF summaries are generated from extracted text and can be saved
through the desktop native Save As dialog.

## Known limitations

- Groq, OpenAI, Tavily and Hugging Face require separate accounts/keys and
  network access for the associated cloud feature.
- Search is unavailable without Tavily; core local UI and document extraction
  do not require it.
- There is no OCR pipeline for scanned PDFs.
- Source-based voice transcription needs the Whisper model download above.
- The house-price model and source dataset are excluded; provide a properly
  licensed dataset and train a model locally before using that feature.
- The optional mobile app requires a reachable, configured backend and is not
  a standalone AI service.
- The Render version cannot control the user's local Windows computer and
  has temporary storage on the included free plan.
- The public repository intentionally has no license until the owner selects
  one.

## Troubleshooting

- **Missing Groq key:** set `GROQ_API_KEY` in `Vision/.env.local` and restart.
- **Search setup message:** configure `TAVILY_API_KEY` or `OPENAI_API_KEY`;
  web search requires at least one of them.
- **Image generation unavailable:** configure a Hugging Face token with
  Inference Providers access.
- **Whisper model missing:** run the one-time model download command above.
- **No Windows speech voices:** install a Windows speech voice in system
  settings and restart Vision.
- **OneDrive file errors:** in File Explorer, right-click the affected source
  or documentation file and select **Always keep on this device**. Wait for
  synchronization, then retry Git. Do not replace an unreadable placeholder
  with an empty file.
- **Android cannot reach the API:** configure `VISION_API_URL` for the emulator
  or device and ensure the backend is listening on a reachable interface.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Please report major changes before
starting implementation and never include private data, credentials, generated
builds, or screenshots containing personal information.

## License

No license has been selected or included. All rights remain with the
respective copyright holders; publication does not grant permission to reuse,
modify, or redistribute the code. Choose and add a license before inviting
external contributions or reuse.
