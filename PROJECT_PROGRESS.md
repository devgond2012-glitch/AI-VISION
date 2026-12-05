# Vision AI Project Progress

## Initial audit (read-only)

No application files were changed before completing the initial audit and
implementation plan.

### Current state

- Main application: Flask/Jinja/JavaScript dashboard with a PyWebView Windows
  launcher.
- Separate components: FastAPI/SQLite backend, experimental Flutter Android
  client, optional image-generation API, and a distinct Gemini/Jarvis prototype.
- Render hosts the Flask dashboard only. It does not host the other components.
- Hosted microphone transcription uses Groq, while the Windows desktop keeps
  local Whisper. Browser speech synthesis is the hosted playback fallback.
- The dashboard Live page now supports permission-gated, one-frame analysis
  through OpenAI and screenshot upload fallback; the separate Jarvis prototype
  still has a distinct screenshot-to-Gemini data flow.
- `/vision/struc` is an exact command that returns only a bounded sanitized
  project tree; source contents are not read or returned.
- OneDrive contains unreadable cloud placeholders, including read-only Flutter
  build assets. The original files must not be deleted or replaced to bypass
  synchronization errors.
- The OneDrive process is currently not running; reads of the API README,
  requirements, run script, and desktop packaging spec still fail with the
  cloud-provider error.
- The ignored `app/backend` tree appears to contain a separate backend and
  frontend, but its files are OneDrive reparse points and could not be audited.
  The `/app/` ignore rule remains unchanged until those files are readable and
  their intended publication scope is confirmed.
- `Vision/Vision` is ignored and resolves to the parent repository; it was not
  found to be a distinct nested Git repository.
- A pre-staged `.gitignore` modification contained literal PowerShell
  here-string syntax. Only those wrapper lines were removed; ignore rules were
  tested, including the `.env.example` exception.
- Local ignored `.env` files contain configured values. Two `HF_TOKEN` values
  resemble Hugging Face tokens; Google/Gemini, weather-provider, and
  admin-password variables are also configured. Values were not displayed.
  The files are ignored and untracked. No common provider-token patterns were
  found in 21 reachable Git commits; this is not proof that every possible
  secret is absent.

### Baseline checks

| Check | Result |
| --- | --- |
| Flask desktop/hosted tests | 74 passed |
| Optional image API tests | 7 passed from the correct package root |
| Flutter static analysis | Passed; no issues |
| Flutter widget tests | `flutter test --no-test-assets` passed; default asset-generation path is blocked by a read-only OneDrive placeholder |
| Docker build | Not run; Docker is unavailable |

## Implementation plan and status

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Record architecture and progress; preserve existing local data and staged work | Done |
| 2 | Hosted/mobile voice input and browser speech-output fallback; preserve desktop behavior | Done |
| 3 | Permission-gated screen-aware Live, stop controls, and supported-device fallback | Done |
| 4 | Exact `/vision/struc` command returns only a bounded sanitized tree | Done |
| 5 | Focused documents/security/mobile review, related documentation, and tests | Done |
| 6 | Critical validation and security gate; no deploy before passing checks | Blocked |

## Prioritized development checklist

The requested Claude 13-part report and ChatGPT architecture report were not
found among readable workspace files. Searches encountered the stopped OneDrive
provider for some paths. This checklist is therefore provisional and grounded
in the readable source code and the capabilities listed in the request; it
must be compared with the reports if they become available.

| Priority | Finding from current source | Work | Status |
| --- | --- | --- | --- |
| P0 | `learning.learner.auto_learn_user_message` stored ordinary informative statements in the `global` memory bucket and could accept an unlabeled token-shaped value in an explicit remember request. | Make learned notes opt-in, reject labeled and common raw provider-token formats, and add regression tests. | Done |
| P1 | Spoken-math intent treated URL slashes/digits as arithmetic, search results accepted arbitrary URL schemes, and provider failures used generic messages. | Exclude URLs from implicit calculator routing, filter search sources to credential-free HTTP(S) URLs with bounded text, and report provider-specific failures without exposing exception details. | Done |
| P2 | Attachment and document routes already support bounded PDF/DOCX/TXT/Markdown extraction, summaries, and document questions. Document Q&A previously reused chat history. | Isolate document Q&A from chat history (done); complete malformed-input/size failure coverage and retain explicit extraction errors. | In progress |
| P3 | Chat command routing currently calls tools directly from `process_chat_message`; there is no shared tool registry. | Inventory permission checks and timeouts first; introduce a registry only if it reduces risk without rewriting routes. | Pending |
| P4 | Browser voice, explicit screen share, one-frame vision analysis, and upload fallback already exist. | Verify browser/mobile capability and error states; do not claim continuous screen analysis. | Pending |
| P5 | Flask dashboard, separate FastAPI/Flutter clients, JSON memory/history, and Render deployment are distinct existing components. | Document boundaries and evaluate monitoring/auth/session improvements; no stack or database migration proposed. | Pending |
| Blocked | OneDrive API/package/spec files and ignored `app/backend` contents remain unreadable. | Re-audit and decide Git inclusion only after synchronization and content review. | Blocked |

## Release gate

No push or deployment has been performed. Although publication was requested,
release remains blocked: several OneDrive cloud placeholders prevent a complete
review of required files, and locally configured credentials must remain
private. Docker is unavailable locally, so a Docker build was not verified.

### Render mobile microphone finding

- The live Render service is deployed from commit `8fde157`. Its environment
  has `VISION_HOSTED_WEB=true` and a `GROQ_API_KEY` entry, but that deployed
  commit's `/voice/transcribe` route explicitly limits offline Whisper to the
  Windows desktop app; it does not transcribe hosted recordings through Groq.
- The current local `main.py` contains the hosted Groq transcription path.
  `automation.test_hosted_web.HostedWebTests.test_hosted_voice_transcription_uses_groq`
  passes. This local change has not been pushed or deployed.
- Render logs also show a separate Windows speech-synthesis failure after a
  successful Groq chat completion; that affects spoken output, not microphone
  transcription.
- Do not deploy until the existing release gate is cleared and publication is
  explicitly authorized.

### Phase 3 validation

- Live module rendered at a 390 px mobile viewport with no horizontal overflow.
- Unsupported display-capture fallback was exercised; the share action disabled
  and screenshot upload remained available.
- The existing OpenAI attachment path and module routes passed 26 targeted
  tests; dashboard and module JavaScript syntax checks passed.
- Screen sharing itself was not started during validation to avoid capturing
  the user's actual desktop. Physical-device behavior remains unverified.

### Phase 2 validation

- The complete Flask suite passes: 74 tests, including hosted Groq transcription
  success, missing-key and invalid-format cases, and existing desktop Whisper
  behavior.
- Dashboard and module JavaScript syntax checks pass.

### Phase 4 validation

- Tests verify exact-command matching, hosted-mode blocking, tree bounds, and
  omission of secret-bearing/private paths and file contents.
- The complete Flask suite passes: 74 tests.
- Dashboard/module JavaScript syntax checks pass.

### Phase 5 and final validation

- Corrected the malformed staged `.gitignore` wrapper text and verified that
  `.env`, Flutter build/cache paths, and Python bytecode are ignored while
  `.env.example` remains eligible for publication.
- Reviewed local environment files without printing values. They are ignored
  and untracked; token-like Hugging Face values and other configured
  credentials/passwords were detected. No common provider-token patterns were
  found in 21 reachable Git commits.
- Final checks passed: 74 Flask tests, 7 optional image API tests, Flutter
  widget tests with `--no-test-assets`, inline/external JavaScript syntax, and
  `git diff --check`.
- Still unresolved: OneDrive-only files are not fully readable, the physical
  device behavior has not been tested, and Docker is unavailable. Do not push
  or deploy until OneDrive is running, required cloud files and the ignored
  `app/backend` tree are reviewed, the final upload list has been checked for
  required files/secrets, and any credentials previously exposed elsewhere
  are rotated.

### Independent development while OneDrive is unavailable

- Made general long-term learning opt-in: ordinary informative statements no
  longer create global learned notes. Explicit remember/note/save requests,
  labeled and common raw provider-token rejection, and the existing profile
  extraction remain.
- Fixed utility routing so URL paths and domains are not interpreted as
  spoken arithmetic. This restores the existing YouTube-learning route for
  links while preserving explicit calculator commands.
- Search results now exclude non-HTTP(S), malformed, credentialed, and
  non-object source entries; titles and excerpts are bounded before returning
  them to the UI/API.
- Groq/OpenAI request failures and empty responses now identify the selected
  provider and give configuration/network next steps. Logs report exception
  types, not raw exception messages.
- Chat, Live, and document-question routes now reject unknown or malformed
  model-provider values with HTTP 422 instead of silently defaulting; Live
  rejects them before any local action.
- Document Q&A now excludes prior conversation turns and does not append
  document text to in-memory chat history. Long-term memory and search remain
  disabled for that endpoint.
- Regressions were reproduced before the fixes. Afterward, 19 learning tests,
  11 utility tests, 2 provider failure tests, the search-source regression,
  3 provider-input tests, the document-isolation regression, and the full
  dashboard suite (**82 tests**) passed.
- Reports requested by the user were not available as readable workspace files;
  the roadmap above is explicitly source-grounded, not attributed to those
  reports.
- Next: document failure coverage. Tool
  registry and multi-user session changes remain evaluation-only pending a
  demonstrated need and the unread architecture/report files.

### Voice output language and hosted fallback

- Local Windows speech now accepts `en-IN` and `hi-IN`; Auto voice selection
  prefers Ravi for English and Kalpana for Hindi when installed. An explicitly
  selected Windows voice continues to take precedence.
- Voice settings now offer Auto (match conversation language) rather than
  persisting the system's default voice as though the user selected it.
- The dashboard sends its current conversation language to local speech.
  Hosted `/voice/speak` now reports that server synthesis is unavailable, so
  the existing browser speech fallback handles Render playback without
  attempting Windows-only synthesis.
- Live microphone monitoring now tolerates longer pauses, uses a lower speech
  threshold for quieter voices, and reports a no-speech timeout rather than
  uploading silence. The mobile chat composer now uses the Home view's cyan,
  rounded visual style while retaining its current controls and handlers.
- Focused validation passed: 52 voice, module-route, hosted-web, and dashboard
  tests; Node syntax checks for the inline dashboard scripts and `module-app.js`;
  and `git diff --check`.
- Real microphone behavior on a physical laptop/mobile device remains
  unverified in this session.
- These changes are local only. Render still runs its older deployed commit;
  microphone and spoken-output fixes are not live there. No push or deploy
  was performed.

### Live microphone, screen analysis, and provider defaults

- Starting Live now starts the existing continuous microphone loop and
  requests browser screen-share permission, or enables the explicitly
  consent-gated PyWebView still-capture API on desktop. Screen frames are
  attached only to screen-related questions; hosted Live chat remains
  conversational and never invokes local desktop controls.
- Leaving or rerendering the Live module stops both microphone transcription
  and screen capture, so the microphone does not remain active after navigation.
- Hosted screen analysis validates one bounded image, requires the OpenAI
  provider and `OPENAI_API_KEY`, and disables history, long-term memory, and
  web search for that request. Missing OpenAI configuration is an explicit
  503. Unsupported mobile browsers retain screenshot upload; continuous video
  is not sent.
- OpenAI becomes the default chat provider when configured, while a manually
  selected provider remains respected. Render's Blueprint now declares
  `OPENAI_API_KEY` and `TAVILY_API_KEY` as secret environment variables; no
  local secret values are copied.
- Updated README deployment and Live instructions to distinguish the hosted
  dashboard from Windows-only desktop capabilities.
- Validation: the full Python automation suite passed (92 tests);
  `module-app.js` and both inline dashboard scripts passed Node syntax checks;
  `main.py` and `desktop.py` passed Python compilation; and the desktop screen
  capture consent/size and hosted screen route cases are covered by tests.
  Real microphone/screen capture and paid provider API calls were not
  performed.
- Deployment is still pending. Render currently needs `OPENAI_API_KEY` added
  directly in its Environment settings for hosted screen analysis; do not
  paste the key into chat or commit it. OpenAI web-search fallback is now
  implemented and tested with mocked Responses API results; live provider
  compatibility and billing behavior have not been tested with a real request.

### OpenAI-backed web search fallback

- Tavily remains preferred when `TAVILY_API_KEY` is configured. Without it,
  the dashboard uses OpenAI's Responses web-search tool when
  `OPENAI_API_KEY` is available. The feature returns bounded source links,
  filters unsafe URLs, uses bounded queries, and logs only exception types.
- The hosted Search module and live-information chat routes now report
  configuration or provider failures instead of claiming results were found.
- Validation: the full Python automation suite passed (93 tests), including
  OpenAI-only search configuration, URL filtering, hosted search responses,
  and existing Tavily behavior. JavaScript/Python syntax, Render YAML parsing,
  and `git diff --check` passed. No live OpenAI/Tavily request was made.
- OpenAI's official docs confirm `POST /v1/responses`, the `web_search` tool,
  cited URL annotations, and `gpt-4o-mini` support for Responses web search.
  Real account access, rate limits, and charges remain unverified.
- Deployment remains blocked on adding `OPENAI_API_KEY` directly to Render
  and completing the release review; no secrets were read into output, staged,
  or copied into project files.
