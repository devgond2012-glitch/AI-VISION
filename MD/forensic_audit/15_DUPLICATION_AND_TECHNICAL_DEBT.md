# 15 — Duplication and Technical Debt

## 1. Verified Duplicates Found
1. **Duplicate test suites:** `Vision/main folder/automation/test_*.py` contains copies of tests also present in `Vision/main folder/tests/test_*.py` (e.g., `automation/test_module_routes.py` is 682 lines vs `tests/test_module_routes.py` 636 lines).
2. **Duplicate legacy scripts at root & `legacy/`:** 12 flat files sit at `Vision/main folder/` root (`ai_service.py`, `attachment_service.py`, `chat_history.py`, `command.py`, `config.py`, `image_provider.py`, `learning_technique.py`, `live.py`, `media_service.py`, `memory_store.py`, `my.py` [0 B], `train_model.py`).
3. **Private cross-module helper sharing:** `automation/file_generator.py` imports private `_extract_title_and_body`, `_extract_topic_slug`, and `_parse_markdown_blocks` from `automation/pdf_tool.py`.
4. **Companion backend duplication:** `Vision/vision_backend/main.py` re-implements Groq chat and Tavily web search instead of importing shared adapters.
5. **Stray / unrelated folders:**
   - `app/backend/` — TrendHive e-commerce FastAPI scaffold (18 zero-byte files + `_init_.py`).
   - `Vision/Vision/` — Empty nested `.gitattributes` + `README.md`.
   - `Vision/unwanted/` — Archived data/images (unreferenced by active code).

## 2. Structural Technical Debt
- **Monolithic frontend files:** `index.html` (3,966 lines) & `module-app.js` (1,700 lines).
- **Overloaded `automation/` package:** 31 files mixing Documents, Voice, Gesture, Live/OS Control, Eval/Sandbox, and duplicate tests.
- **Uncommitted working tree drift:** Many modified, deleted, and untracked files relative to `bd87f24`, making accidental overwrites easy (as previously happened with `sarvam_service.py` and the Memory Clear button).
- **In-memory mutable state:** `_jobs`, `conversation_history`, `_live_response_cache`.
