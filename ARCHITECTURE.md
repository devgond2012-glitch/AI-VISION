# Vision AI Architecture

## Application map

The repository contains several distinct applications; they do not all run as
one deployed service.

| Component | Entry point | Runtime | Purpose and current boundary |
| --- | --- | --- | --- |
| Vision desktop/dashboard | `Vision/main folder/desktop.py`, `Vision/main folder/main.py` | Python, Flask, PyWebView; browser UI in `Vision/templates/index.html` and `Vision/main folder/static/` | Main Windows application. The same Flask app is hosted on Render, where Windows-only controls and local workspace access are disabled. |
| Shared chat API | `Vision/vision_backend/main.py` | FastAPI, SQLite | Separate API used by the experimental Flutter client. It is not the Render dashboard backend. |
| Mobile client | `Vision/vision_mobile/lib/main.dart` | Flutter/Dart, Android | Experimental mobile client that connects to a separately configured API URL. |
| Image generation API | `Vision/api/server.py` | Python API | Optional Hugging Face-backed image-generation service. |
| Jarvis prototype | `Vision/Jarvis/` | Python, Gemini integrations | Separate legacy voice/screen prototype. Its screenshot tools can transmit captured screen content to Google's service when invoked. |

## Main dashboard request flow

1. Flask serves the dashboard and its JSON endpoints.
2. The browser JavaScript manages chat, microphone recording, attachments,
   document tools, and module views.
3. Chat and search integrations are selected/configured on the server. Secrets
   are expected in environment variables, not browser code.
4. Desktop-only speech synthesis, offline transcription, and local computer
   utilities depend on Windows/local resources and are not available in the
   hosted Render container.
5. Uploaded document extraction and PDF summary generation are separate Flask
   endpoints. The desktop and hosted modes share the dashboard code but have
   different local-resource capabilities.

## Deployment boundary

The existing Render Blueprint runs the Flask dashboard only. The FastAPI
backend, Flutter application, optional image API, and Jarvis prototype are
separate components and are not implicitly deployed with it. Render's
configured `/tmp/vision-data` is ephemeral; shared Basic Auth is not
per-user identity. The current Live/search changes are local and have not been
deployed; hosted screen analysis also requires `OPENAI_API_KEY` in Render.

## Audit findings and constraints

- Hosted voice transcription uses Groq's Whisper endpoint when configured;
  desktop transcription continues to use local Whisper. Hosted speech
  playback falls back to browser-native speech synthesis when Windows Runtime
  speech is unavailable.
- Opening Live requests microphone and screen permission. The browser uses
  display capture where supported; the desktop PyWebView app uses its explicit
  consent-gated native still capture. Screen-related questions send one frame
  through the existing OpenAI image-attachment path. Leaving Live stops both
  microphone and screen capture. It does not send continuous video, and
  screenshot upload remains available where display capture is unsupported.
  Hosted local PC commands remain intentionally blocked.
- The exact `/vision/struc` command returns only a bounded directory tree.
  Private/generated paths are omitted; source file contents are not read or
  returned. Natural-language structure questions do not trigger local file
  inspection.
- Browser screen capture must be explicitly initiated by the user, handled
  only in secure contexts and supported browsers, and stopped when the user
  ends the session. A one-shot screenshot upload is the honest fallback where
  display capture is unavailable.
- The repository is in a OneDrive location. Some files and Flutter build
  assets are cloud placeholders and cannot be read or deleted reliably until
  synchronized. Do not replace these with empty files or remove them to make
  tools pass.
- The OneDrive process is currently not running. Attempts to read
  `Vision/api/README.md`, `Vision/api/requirements.txt`,
  `Vision/api/run_api.bat`, and `Vision/main folder/main.spec` fail with
  "The cloud file provider is not running." These paths remain excluded until
  they can be read and reviewed.
- An ignored `app/backend` tree has backend/frontend-shaped folders, but its
  files are reparse points and their contents could not be verified. The
  `/app/` ignore rule is intentionally unchanged; do not include or discard
  this tree until it is synchronized and its relationship to Vision AI is
  established.
- `Vision/Vision` is ignored and resolves to the parent repository rather than
  a separately detected Git repository. It was not staged.
- The pre-staged `.gitignore` contained literal PowerShell here-string
  commands. Those wrapper lines were removed without changing its ignore-rule
  intent; checks confirm that environment files remain ignored and
  `.env.example` remains publishable.
- Local ignored environment files contain configured credential values. Two
  `HF_TOKEN` values resemble Hugging Face token formats; Google/Gemini,
  weather-provider, and admin-password variables are also configured. Values
  were kept hidden. These files are not tracked, and no common provider-token
  patterns were found in the 21 reachable Git commits scanned.

## Baseline verification

- Main Flask desktop suite: 72 tests passed.
- Optional image API suite: 7 tests passed when invoked from `Vision`.
- Flutter static analysis: no issues found.
- The default Flutter widget-test command could not remove the read-only
  OneDrive placeholder at `Vision/vision_mobile/build/unit_test_assets`.
  Flutter tests pass with `flutter test --no-test-assets`.
- Final validation: 74 Flask tests, 7 optional image API tests, Flutter widget
  tests with `--no-test-assets`, JavaScript syntax checks, and ignore-rule
  checks passed.
- Latest dashboard validation after memory, intent-routing, source-URL, and
  provider-error fixes: 18 learning tests, 11 utility tests, 2 provider error
  tests, and 78 dashboard tests passed.
- Docker is unavailable locally, so a Docker image build cannot be claimed.
- The local `main` branch matches the cached `origin/main` reference. No fetch,
  commit, or push was performed during this continuation.

## Planned implementation phases

1. Architecture and progress records are in place.
2. Hosted/mobile voice is implemented and covered by tests. The browser
   requests microphone permission explicitly, and hosted audio is disclosed as
   being sent to Groq.
3. Screen-aware Live is implemented with explicit browser permission, one-frame
   analysis, an upload fallback, and cleanup when the user stops sharing or
   leaves the module.
4. `/vision/struc` is implemented as an exact command returning a bounded,
   sanitized tree only; it does not inspect local files in hosted mode.
5. Review directly related document, security, and mobile behavior; update
   documentation and add focused tests.
6. Critical automated checks pass. Publication is still blocked until the
   OneDrive-only files are synchronized, the final upload list is reviewed,
   and any credentials previously exposed elsewhere are rotated.

## Current development assessment

The requested Claude self-analysis (13 parts) and ChatGPT architecture report
were not found in the readable workspace. Filename searches returned no report
files; a content search hit OneDrive's unavailable-file error. The roadmap below
is based only on verified source code and the user's requested capability list.

### Existing implementation

- The Flask dashboard routes chat through `process_chat_message`; provider
  calls, recent in-memory context, and optional web search are handled by
  `ai_engine.llm_service`. Tool routing is direct function dispatch, not a
  generic tool registry.
- Long-term learning, profile, and manual memory data use a JSON store;
  conversation history is also persisted separately. Learned notes now require
  an explicit remember/note/save request; the existing name/location/like
  profile extractor remains cross-session for this single-user-oriented app.
- The dashboard has bounded attachment/document routes, Groq/OpenAI provider
  selection, hosted/local voice paths, and permission-gated single-frame Live
  analysis. Tavily is preferred for web search; OpenAI Responses web search is
  used when Tavily is not configured. Returned source links are restricted to
  credential-free HTTP(S) URLs and bounded query/context sizes. These are
  existing features; they are not proposed migrations.
- Chat, Live, and document-question routes reject malformed/unsupported model
  provider values rather than silently selecting Groq. Document Q&A opts out
  of prior chat history and history retention.
- The codebase has separate Flask, FastAPI, and Flutter components. The present
  Render deployment boundary remains Flask-only.

### Architecture evaluation (verified; no stack migration)

- **Separation:** the main UI is Flask-rendered HTML plus JavaScript; routes and
  services are Python modules. FastAPI and Flutter are separate existing
  components. Replacing the UI with Next.js/TypeScript would duplicate working
  surfaces without solving a demonstrated problem.
- **Realtime:** Live explicitly requests screen capture and analyzes one frame
  only after user action. A WebSocket/video-stream migration is unnecessary for
  this contract and would increase privacy and bandwidth risk.
- **Persistence and identity:** the dashboard stores memory/chat history as
  local JSON, while the separate FastAPI component uses SQLite. Render sets
  `VISION_DATA_DIR=/tmp/vision-data`, which is ephemeral. Hosted access uses a
  single Basic Auth username/password and origin checks, not per-user identity.
  Durable multi-user hosting therefore needs a separate identity and storage
  design before adopting a shared database.
- **Retrieval:** document text is capped at 50,000 characters for Q&A and the
  current feature asks about one uploaded document. A vector database/RAG
  migration is not justified for this scope; it becomes relevant for a
  searchable multi-document corpus.
- **Background work:** video generation runs in a daemon thread and keeps job
  status in process memory. Jobs/status are not durable across restarts. A
  queue is only justified if durable retries or multi-worker status are
  required.
- **Monitoring and CI/CD:** `/health` exists and Render uses the checked-in
  Dockerfile/Blueprint. No GitHub Actions workflow files were found. Docker
  build validation is unavailable in this environment; structured,
  persistent monitoring is not established by the inspected files.

### Proposed, not implemented architecture work

- Profile memories still share across chat session IDs. Before multi-user
  hosting, separate user identity from conversation IDs and scope profile
  access accordingly; that is a data/auth design change, not part of this
  small fix.
- Finish document malformed-input/size coverage without changing providers or
  endpoint contracts.
- Consider a tool registry, per-user identity, persistent database, vector
  retrieval, or background task system only after measuring a concrete need.
  No migration to Next.js, TypeScript, PostgreSQL, Redis, or another stack is
  planned by this assessment.
