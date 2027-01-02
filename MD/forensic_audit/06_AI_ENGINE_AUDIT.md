# 06 — AI Engine and Intelligence Audit

## 1. Request Flow
```text
User Input (index.html / module-app.js / desktop.py)
  → routes/chat.py (or routes/live.py)
    → ai_engine/chat_orchestrator.py (intent_router + tool dispatch)
      ├─ Vexa / PDF / DOCX / CSV / Browser / Live / ML / Media shortcuts
      └─ ai_engine/llm_service.py (brain directive + memory/profile + long_context RAG + web_search)
           → ai_engine/provider_router.py (cooldown check → Groq → Gemini → HF fallback)
             → Stream SSE / JSON response → UI (vision-rich-renderer.js) + Voice TTS
```

## 2. Strengths Observed
- **Provider fallback & cooldowns:** `provider_router.py` tracks transient vs. fatal failures and skips cooled-down providers.
- **Reasoning & session state:** `brain.py` tracks topic continuity, knowledge level, language preference (Hindi/Hinglish/English), and response modes.
- **Context management:** `long_context.py` chunks documents (>12,000 chars) and retrieves top-K relevant sections with rolling summaries.
- **Orchestration metadata:** `intelligence_core.py` exposes `AgentRegistry`, `IntelligenceRouter`, and `EmotionalTone`.

## 3. Issues & Risks Identified
1. **Upward coupling:** `ai_engine/chat_orchestrator.py` imports from `automation.*`, `media.*`, `ml.*`, `learning.*`, and `core.*`. It behaves as an application orchestrator, not a pure AI engine.
2. **TTS inside `ai_engine/`:** `sarvam_service.py` lives under `ai_engine/` rather than `integrations/sarvam/`.
3. **Hardcoded default models:** `core/config.py` defaults to `GROQ_MODEL="openai/gpt-oss-120b"` and `GEMINI_MODEL="gemini-3.5-flash-lite"` — verify availability against live provider dashboards regularly.
4. **Companion backend drift:** `Vision/vision_backend/main.py` calls Groq and Tavily directly without sharing `provider_router.py`.
5. **No semantic embeddings RAG:** `long_context.py` uses lexical token scoring (`_tokenize`), which works offline with zero cost but misses synonyms/paraphrases.
6. **Offline sandbox DNS warnings:** Unmocked unit tests in `test_upgrade_modules.py` attempt real outbound HTTP calls to Groq/Gemini/Sarvam/Edge TTS when running offline.
