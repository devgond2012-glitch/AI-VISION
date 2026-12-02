# Vision desktop app (Windows)

## Run from the project

1. Install the app dependencies in the Python environment used by Vision:

   ```powershell
   python -m pip install -r "main folder\requirements.txt"
   ```

2. Double-click `main folder\START_VISION_DESKTOP.bat`, or run:

   ```powershell
   cd "main folder"
   python desktop.py
   ```

The dashboard opens in its own application window. Flask runs on a private,
temporary `127.0.0.1` port and shuts down when the window closes.
The sidebar uses independent refresh-safe routes: `/home`, `/chat`, `/memory`,
`/search`, `/media`, `/documents`, `/voice`, `/live`, and `/settings`.

The dashboard and Chat use a locally rendered WebGL holographic Earth with a
static-image fallback when WebGL is unavailable. Its listening animation is
driven by microphone input only while the user has explicitly started
recording; its speaking animation is driven by actual local speech playback.
No microphone permission is requested on page load. The desktop Live Activity
page does not capture or analyze screen contents. The separate
`Vision/Jarvis/` prototype has screenshot-based Gemini tools; invoking those
tools sends the current screenshot to Google.

## Build a standalone Windows app

Install the build tools and create the packaged app:

```powershell
python -m pip install -r "main folder\desktop-build-requirements.txt"
& "main folder\BUILD_VISION_DESKTOP.bat"
```

The distributable folder is `main folder\dist\VisionDesktop`. Keep the whole
folder together when sharing it; `VisionDesktop.exe` uses files beside it.
Windows WebView2 Runtime is required for the native window.

The packaged app stores chat history, memory, generated files, optional
`.env.local`, and its diagnostic log under `%LOCALAPPDATA%\Vision`. Add API
keys to `%LOCALAPPDATA%\Vision\.env.local`; do not put secrets in the bundle.

## Offline voice and local features

The desktop app records microphone audio locally and transcribes it with the
multilingual Whisper base model. The microphone button stops after a short
pause (or 30 seconds); Live mode listens in short speech segments. Hindi and
English are supported. The standalone build includes the Whisper model and
FFmpeg decoder, so transcription does not need a network connection. The
first transcription can take longer while the local model loads.

Voice playback uses the installed Windows Runtime speech synthesizer. The
Voice page lets you choose an installed voice and adjust its speaking pace;
the engine's SSML prosody controls are used, but unsupported emotional styles
are not simulated. Local
utilities and saved memory work offline. AI chat, web search, and cloud image
or video generation still need their configured online services; offline voice
transcription does not make those services available without internet.
Document text extraction for PDF, DOCX, TXT, and Markdown is local. AI document
summaries, document Q&A, and web search require configured AI/search services.
Manually saved memories are scoped to the current chat session and stored with
the app's local memory data.

Use the Chat **+** button to attach up to five PDF, DOCX, TXT, Markdown, or
JPEG/PNG/WebP/GIF files (10 MB per file, 20 MB combined). Document text is
extracted locally; scanned PDFs are reported as unreadable because OCR is not
configured. Image analysis requires the configured OpenAI provider and is not
sent when another provider is selected. Generated summary PDFs can be saved
with the desktop **Save PDF as…** dialog.

## Show the VS Code project structure

Ask or say **"folder structure do"** or **"show my VS Code project structure"**
in Chat. Vision displays the folder tree and expandable, line-by-line source
files in the conversation. The source app uses the Vision project root; the
desktop build looks for its project beside the packaged app. Set
`VISION_WORKSPACE_DIRECTORY` if the project is elsewhere. Environment files,
saved chat/memory data, credentials, and generated/build/vendor folders are
not shown; inline key and token assignments are redacted.
