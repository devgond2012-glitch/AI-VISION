# Vision AI Project Status

Updated: 2026-12-05

## Summary

The existing Flask/Jinja/JavaScript dashboard remains the Render application;
PyWebView provides the Windows desktop shell. The code changes below are
locally committed and tested, but not yet published to GitHub or deployed.
The assistant cannot inspect the user's Copilot credit balance; the user
estimates about 10% remains.

## Completed locally

- Live starts voice capture and requests screen permission. A user-approved
  still frame is sent only for screen-related questions; leaving Live stops
  microphone and screen capture.
- Hosted screen analysis is bounded, requires OpenAI, and keeps desktop
  controls disabled in hosted mode.
- OpenAI is the default chat provider when configured. Tavily is preferred
  for search; OpenAI Responses web search is the fallback.
- Updated Render Blueprint declarations, README, architecture notes, and
  progress tracking.

## Validation

- Full Python automation suite: 93 tests passed.
- Focused module-route suite after final provider-status assertion: 26 passed.
- JavaScript syntax, Python compilation, Render YAML parsing, and
  `git diff --check` passed.
- A token-pattern scan found no common provider-token patterns among
  tracked/non-ignored text files. Ignored `.env` files and the protected
  `app/backend` tree were excluded and not read.
- No live OpenAI/Tavily API call or physical microphone/screen capture was
  performed.

## Git and publication

- Branch: `main`; implementation commit is
  `e8d07eb81c36a7442e0be43647de0f41f160a934`, followed by two local
  report-only refresh commits and this manual-push handover update. Local
  `main` is four commits ahead of remote
  `origin/main`, which remains at
  `8fde15705d1786235b75c222ab7b53c9fe85ed23`.
- Remote: `https://github.com/devgond2012-glitch/AI-VISION`.
- All 26 reviewed files, including `.gitignore`, are committed locally.
- Two normal push attempts failed because the GitHub credential prompt could
  not open; the second failed even after the owner indicated auth was ready.
- The owner chose to push manually from an authenticated terminal. No further
  push attempt will be made from this session.
- The worktree is clean after this status refresh commit.
- No tracked files are deleted. No `.env` or `app/backend` paths are tracked.

## Render

- Service: `vision-ai-dashboard`, Blueprint-managed, branch `main`.
- Public URL: <https://vision-ai-dashboard.onrender.com>
- Current deployed commit: `8fde157`; the Render dashboard showed it as Live.
- `/health` returned `200 {"ok":true}` on the final check (an earlier request
  returned 503).
- Render currently has `GROQ_API_KEY`, hosted-login variables, and
  `VISION_DATA_DIR`; `OPENAI_API_KEY` and `TAVILY_API_KEY` are absent.
- Do not copy secret values from local files into Render through this session.
  The owner must add needed keys directly in Render Environment settings.

## Remaining / next action

1. Owner runs `git push origin main` in an authenticated terminal. Do not send
   a credential in chat.
2. Owner adds `OPENAI_API_KEY` in Render Environment settings (and
   `TAVILY_API_KEY` if desired), without sharing the values in chat.
3. Verify the resulting GitHub commit, Render deploy, and public health URL.
4. Then continue the image/video-generation and Android/input audits.
