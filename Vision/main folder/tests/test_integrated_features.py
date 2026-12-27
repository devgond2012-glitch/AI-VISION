import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import main  # noqa: F401 - ensure resolve_main_attr targets main consistently
from ai_engine.intelligence_core import (
    AgentRegistry,
    EMOTIONAL_TONES,
    IntelligenceRouter,
    TASK_EXECUTION_MODES,
    build_orchestration_directive,
)
from ai_engine.long_context import (
    build_context_plan,
    chunk_text,
    clear_session_chunks,
    index_session_document,
    retrieve_relevant_chunks,
)
from automation.benchmark_runner import run_local_core_suite
from automation.tool_sandbox import (
    analyze_code_snippet,
    evaluate_math,
    validate_json,
)
from core.app_factory import create_app
from core.memory_store import (
    MEMORY_SCOPES,
    add_manual_memory,
    clear_user_memory,
    get_manual_memories,
    learned_prompt,
    memory,
    memory_lock,
    update_manual_memory,
)


class IntegratedFeaturesTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.session_id = "test-integrated-session"
        clear_user_memory(self.session_id)
        clear_session_chunks(self.session_id)

    def tearDown(self):
        clear_user_memory(self.session_id)
        clear_session_chunks(self.session_id)

    # 1. Multi-Agent Orchestration & Routing
    def test_agent_registry_and_routing(self):
        self.assertEqual(len(AgentRegistry.specialized_agents), 16)
        self.assertEqual(len(AgentRegistry.all_options), 17)
        self.assertEqual(set(TASK_EXECUTION_MODES.keys()), {"STANDARD", "REASONING", "RESEARCH", "CODING"})

        sec_decision = IntelligenceRouter.route(
            prompt="Audit auth endpoint for SQL injection vulnerability",
            preferred_agent_id="auto",
            selected_task_mode="STANDARD",
        )
        self.assertEqual(sec_decision.agent.id, "cybersecurity")
        self.assertTrue(sec_decision.use_deep_thinking)

        explicit_decision = IntelligenceRouter.route(
            prompt="Hello",
            preferred_agent_id="architect",
            selected_task_mode="CODING",
            deep_thinking=True,
        )
        self.assertEqual(explicit_decision.agent.id, "architect")
        self.assertEqual(explicit_decision.effective_task_mode, "CODING")
        self.assertTrue(explicit_decision.use_deep_thinking)

    def test_agents_api_and_chat_routing_metadata(self):
        res = self.client.get("/api/agents")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(len(payload["agents"]), 17)
        self.assertEqual(len(payload["task_modes"]), 4)
        self.assertEqual(len(payload["tones"]), 9)

        with patch("main.ask_groq", return_value="Verified.") as mock_ask:
            chat_res = self.client.post("/chat", json={
                "message": "Review this architecture",
                "session_id": self.session_id,
                "agent_id": "architect",
                "task_mode": "REASONING",
                "deep_thinking": True,
                "tone": "FOCUSED",
            })
        self.assertEqual(chat_res.status_code, 200)
        body = chat_res.get_json()
        self.assertEqual(body["reply"], "Verified.")
        self.assertEqual(body["routing"]["agent_id"], "architect")
        self.assertEqual(body["routing"]["task_mode"], "REASONING")
        self.assertTrue(body["routing"]["deep_thinking"])
        mock_ask.assert_called_once()

    # 2. Long-Context Engine & RAG
    def test_long_context_chunking_rag_and_budget(self):
        lines = [f"Line {i} standard telemetry log." for i in range(1, 90)]
        lines[44] = "Line 45 CRITICAL SPEC: Quantum calibration constant is 9.42e-4."
        doc = "\n".join(lines)

        chunks = chunk_text(self.session_id, "spec.txt", doc, chunk_size_chars=500, overlap_chars=80)
        self.assertGreaterEqual(len(chunks), 3)
        self.assertTrue(all(c.section_ref.startswith("Lines ") and c.token_estimate > 0 for c in chunks))

        hits = retrieve_relevant_chunks("quantum calibration constant", chunks, top_k=2)
        self.assertTrue(hits)
        self.assertIn("9.42e-4", hits[0].chunk.content)

        history = [{"role": "user" if i % 2 else "assistant", "content": f"Turn {i} " * 40} for i in range(20)]
        plan = build_context_plan("quantum calibration", history, chunks, budget_tokens=1500, top_k=2)
        self.assertGreater(plan.omitted_history_count, 0)
        self.assertIsNotNone(plan.rolling_summary)
        self.assertLessEqual(plan.utilization_percent, 100)

    def test_large_document_ask_uses_chunked_rag(self):
        large_doc = ("Background telemetry line.\n" * 600) + "UNIQUE_ANCHOR: Vision RAG works.\n" + ("Trailing line.\n" * 100)
        with patch("main.ask_groq", return_value="Vision RAG works.") as mock_ask:
            res = self.client.post("/api/documents/ask", json={
                "document": large_doc,
                "question": "What does UNIQUE_ANCHOR say?",
                "filename": "large.txt",
                "session_id": self.session_id,
            })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["reply"], "Vision RAG works.")
        self.assertTrue(len(data["chunks_used"]) > 0)
        sent_prompt = mock_ask.call_args.args[0]
        self.assertIn("UNIQUE_ANCHOR", sent_prompt)

    # 3. Safe Deterministic Tool Sandbox
    def test_tool_sandbox_and_routes(self):
        ok_math = evaluate_math("(2 + 3) * sqrt(144) - 8 / 2")
        self.assertTrue(ok_math.success)
        self.assertTrue(ok_math.output.endswith("= 56"))

        bad_math = evaluate_math("exec('rm -rf')")
        self.assertFalse(bad_math.success)

        ok_json = validate_json('{"service":"vision","agents":16}')
        self.assertTrue(ok_json.success)

        bad_json = validate_json('{"broken": NaN}')
        self.assertFalse(bad_json.success)

        code_res = analyze_code_snippet("def f():\n    # TODO: check\n    return 1\n")
        self.assertTrue(code_res.success)
        self.assertIn("TODOs: 1", code_res.output)

        r1 = self.client.post("/api/sandbox/math", json={"expression": "2^5 + 4"})
        self.assertEqual(r1.status_code, 200)
        self.assertIn("= 36", r1.get_json()["output"])

        r2 = self.client.post("/api/sandbox/math", json={"expression": "__import__('os').system('ls')"})
        self.assertEqual(r2.status_code, 422)

    # 4. Self-Diagnostic Benchmark Runner
    def test_benchmark_runner_and_route(self):
        report = run_local_core_suite()
        self.assertEqual(report["total_cases"], 6)
        self.assertEqual(report["passed_cases"], 6)
        self.assertEqual(report["accuracy_percent"], 100)

        res = self.client.post("/api/diagnostics/benchmark")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["accuracy_percent"], 100)

    # 5. Live Context Inspector Panel & API
    def test_context_inspector_api_and_ui_elements(self):
        index_session_document(self.session_id, "notes.md", "Alpha section\nBeta section")
        add_manual_memory(self.session_id, "Rule", "Always verify", scope="PROJECT")

        res = self.client.get(
            f"/api/context/inspect?session_id={self.session_id}&agent_id=coding&task_mode=CODING&tone=FOCUSED"
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["agent"]["id"], "coding")
        self.assertEqual(data["task_mode"], "CODING")
        self.assertEqual(data["tone"], "FOCUSED")
        self.assertEqual(data["active_memories_count"], 1)
        self.assertEqual(data["context_plan"]["total_indexed_chunks"], 1)

        home_html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="context-inspector-drawer"', home_html)
        self.assertIn('id="inspector-toggle"', home_html)
        self.assertIn('id="agent-select"', home_html)
        self.assertIn('id="tone-select"', home_html)

    # 6. Emotional Tone Presets
    def test_emotional_tones_and_voice_compatibility(self):
        self.assertEqual(len(EMOTIONAL_TONES), 9)
        decision = IntelligenceRouter.route("Summarize this", preferred_agent_id="writing")
        directive = build_orchestration_directive(decision, tone_id="CALM")
        self.assertIn("Response Tone (Calm)", directive)

        with patch("routes.voice.hosted_web_enabled", return_value=False), \
             patch("main.synthesize_speech", return_value=b"RIFFdemo") as mock_tts:
            res = self.client.post("/voice/speak", json={
                "text": "Hello Vision",
                "tone": "CALM",
            })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(mock_tts.call_args.kwargs["speaking_rate"], -3)

    # 7. Scoped Memory System & Backward Compatibility
    def test_scoped_memory_filtering_and_backward_compatibility(self):
        self.assertEqual(
            MEMORY_SCOPES,
            ("USER_LONG_TERM", "PROJECT", "KNOWLEDGE_SOURCE", "CONVERSATION_TEMP"),
        )
        # Simulate legacy entry in memory.json without scope or active fields
        with memory_lock:
            memory.setdefault("_manual", {})[self.session_id] = [
                {"id": "legacy-1", "title": "Legacy", "content": "Old format note"}
            ]

        m_proj = add_manual_memory(self.session_id, "Proj", "Project detail", scope="PROJECT")
        m_temp = add_manual_memory(self.session_id, "Temp", "Temp detail", scope="CONVERSATION_TEMP")

        all_items = get_manual_memories(self.session_id)
        self.assertEqual(len(all_items), 3)
        legacy = next(x for x in all_items if x["id"] == "legacy-1")
        self.assertEqual(legacy["scope"], "USER_LONG_TERM")
        self.assertTrue(legacy["active"])

        # Pause temp memory and verify learned_prompt excludes it
        update_manual_memory(self.session_id, m_temp["id"], active=False)
        prompt_text = learned_prompt(self.session_id)
        self.assertIn("Project detail", prompt_text)
        self.assertNotIn("Temp detail", prompt_text)

        # Verify HTTP filtering
        res = self.client.get(f"/api/memory?session_id={self.session_id}&scope=PROJECT&active_only=true")
        self.assertEqual(res.status_code, 200)
        filtered = res.get_json()["memories"]
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["id"], m_proj["id"])

    # 8. Streaming & Premium Markdown UI
    def test_chat_stream_sse_and_markdown_ui(self):
        def fake_stream(*args, **kwargs):
            yield {"type": "chunk", "text": "## Direct Answer\n\n"}
            yield {"type": "chunk", "text": "Use `python`:\n```python\nprint(1)\n```"}
            yield {"type": "done", "reply": "## Direct Answer\n\nUse `python`:\n```python\nprint(1)\n```", "routing": {"agent_id": "coding", "agent_name": "Coding Agent", "task_mode": "CODING", "deep_thinking": True}}

        with patch("routes.chat.stream_ask_groq", side_effect=fake_stream):
            res = self.client.post("/chat/stream", json={
                "message": "Write python print",
                "session_id": self.session_id,
            })
            self.assertEqual(res.status_code, 200)
            self.assertIn("text/event-stream", res.mimetype)
            sse_text = res.get_data(as_text=True)
        self.assertIn('"type": "meta"', sse_text)
        self.assertIn('"type": "chunk"', sse_text)
        self.assertIn('"type": "done"', sse_text)

        # Special command through /chat/stream still routes cleanly
        cmd_res = self.client.post("/chat/stream", json={
            "message": "what time is it",
            "session_id": self.session_id,
        })
        self.assertEqual(cmd_res.status_code, 200)
        self.assertIn('"type": "complete"', cmd_res.get_data(as_text=True))

        # Verify premium Markdown/code/table/streaming hooks & Copy Full Response UI in rendered HTML
        html = self.client.get("/").get_data(as_text=True)
        for token in (
            "vision-code-block",
            "vision-copy-btn",
            "vision-table",
            "/chat/stream",
            "vision-copy-response-btn",
            "Copy full response",
            "Copied ✓",
            "copyTextToClipboard",
            "setBotResponseCopyState",
            "dataset.rawResponse",
            "ClipboardItem",
            "detectCodeLanguage",
            "highlightCodeElement",
            "isSafeDownloadUrl",
            "appendPdfDownloadControls",
            "vision-math",
        ):
            self.assertIn(token, html)


if __name__ == "__main__":
    unittest.main()
