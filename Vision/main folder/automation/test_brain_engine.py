import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

from ai_engine.brain import (
    BrainAnalyzer,
    EXPLANATION_STYLES,
    RESPONSE_MODES,
    ResponseEvaluator,
    build_brain_directive,
    clear_session_state,
    detect_language_preference,
    get_session_state,
)
from ai_engine.visual_planner import SCENE_3D_CATALOG, list_3d_scenes, match_3d_scene
from core.app_factory import create_app


class BrainEngineTests(unittest.TestCase):
    def setUp(self):
        self.session_id = "test_brain_session"
        clear_session_state(self.session_id)

    def tearDown(self):
        clear_session_state(self.session_id)

    def test_simple_factual_question_uses_quick_answer(self):
        plan = BrainAnalyzer.analyze("What is the capital of France?", session_id=self.session_id)
        self.assertEqual(plan.response_mode, "QUICK_ANSWER")
        self.assertEqual(plan.complexity, "simple")
        self.assertFalse(plan.use_structured_teaching)
        self.assertEqual(plan.language, "english")

    def test_complex_scientific_explanation_triggers_deep_and_diagram(self):
        plan = BrainAnalyzer.analyze(
            "Explain how photosynthesis works in plants in detail",
            session_id=self.session_id,
        )
        self.assertIn(plan.response_mode, ("DEEP_EXPLANATION", "VISUAL_LEARNING"))
        self.assertTrue(plan.use_structured_teaching)
        self.assertTrue(plan.needs_diagram)
        self.assertIn("scientific", plan.explanation_styles)

    def test_mathematical_step_by_step_and_latex_evaluation(self):
        plan = BrainAnalyzer.analyze(
            "Solve and explain the quadratic formula step by step",
            session_id=self.session_id,
        )
        self.assertIn("step_by_step", plan.explanation_styles)
        reply = "The roots are given by $$x = \\frac{-b \\pm \\sqrt{b^2 - 4ac}}{2a}$$."
        meta = ResponseEvaluator.evaluate(reply, plan)
        self.assertTrue(meta["has_math"])

    def test_coding_explanation_selects_technical_mode(self):
        plan = BrainAnalyzer.analyze(
            "Explain Python async await event loop and fix this bug",
            session_id=self.session_id,
        )
        self.assertEqual(plan.response_mode, "TECHNICAL_MODE")
        self.assertIn("technical_deep", plan.explanation_styles)

    def test_hindi_and_hinglish_detection(self):
        self.assertEqual(detect_language_preference("प्रकाश संश्लेषण क्या है?"), "hindi")
        self.assertEqual(detect_language_preference("Photosynthesis kaise kaam karta hai samjhao"), "hinglish")
        self.assertEqual(detect_language_preference("Explain gravity simply"), "english")

        plan_hi = BrainAnalyzer.analyze("गुरुत्वाकर्षण क्या है?", session_id=self.session_id)
        self.assertEqual(plan_hi.language, "hindi")
        directive = build_brain_directive(plan_hi)
        self.assertIn("Language: hindi", directive)

    def test_contextual_followup_continuity(self):
        p1 = BrainAnalyzer.analyze("Explain photosynthesis", session_id=self.session_id)
        self.assertEqual(p1.topic.lower(), "photosynthesis")
        self.assertEqual(p1.follow_up_intent, "new_topic")

        p2 = BrainAnalyzer.analyze("Show me how it works", session_id=self.session_id)
        self.assertEqual(p2.topic.lower(), "photosynthesis")
        self.assertEqual(p2.follow_up_intent, "visualize")
        self.assertEqual(p2.response_mode, "VISUAL_LEARNING")
        self.assertTrue(p2.needs_diagram)

        p3 = BrainAnalyzer.analyze("Explain it more deeply", session_id=self.session_id)
        self.assertEqual(p3.topic.lower(), "photosynthesis")
        self.assertEqual(p3.follow_up_intent, "deepen")
        self.assertEqual(p3.knowledge_level, "advanced")
        self.assertGreaterEqual(get_session_state(self.session_id).depth_level, 2)

        p4 = BrainAnalyzer.analyze("Give me a real-world example", session_id=self.session_id)
        self.assertEqual(p4.topic.lower(), "photosynthesis")
        self.assertEqual(p4.follow_up_intent, "example")
        self.assertIn("real_world", p4.explanation_styles)

        p5 = BrainAnalyzer.analyze("Make it easier", session_id=self.session_id)
        self.assertEqual(p5.topic.lower(), "photosynthesis")
        self.assertEqual(p5.follow_up_intent, "simplify")
        self.assertEqual(p5.knowledge_level, "beginner")
        self.assertIn("beginner", p5.explanation_styles)

    def test_3d_scene_matching_and_catalog(self):
        self.assertEqual(len(SCENE_3D_CATALOG), 6)
        self.assertEqual(match_3d_scene("Explain the solar system and planets").id, "solar_system")
        self.assertEqual(match_3d_scene("Show a water molecule H2O covalent bond").id, "atom_molecule")
        self.assertEqual(match_3d_scene("Explain mitochondria in a eukaryotic cell").id, "cell_biology")
        self.assertEqual(match_3d_scene("How does a transverse wave propagate?").id, "physics_wave")
        self.assertEqual(match_3d_scene("Explain gear ratio and torque").id, "mechanical_gear")
        self.assertEqual(match_3d_scene("Show microservice load balancer network architecture").id, "network_arch")

        scenes = list_3d_scenes()
        self.assertEqual(len(scenes), 6)
        for s in scenes:
            self.assertTrue(s["hotspots"])
            self.assertTrue(s["disclaimer"])

    def test_modes_and_styles_completeness(self):
        self.assertEqual(len(RESPONSE_MODES), 8)
        self.assertEqual(len(EXPLANATION_STYLES), 10)


class BrainAPIIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("VISION_HOSTED_WEB", "0")
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_brain_modes_and_scenes_endpoints(self):
        r1 = self.client.get("/api/brain/modes")
        self.assertEqual(r1.status_code, 200)
        modes = r1.get_json()["modes"]
        self.assertTrue(any(m["id"] == "VISUAL_LEARNING" for m in modes))

        r2 = self.client.get("/api/brain/scenes")
        self.assertEqual(r2.status_code, 200)
        scenes = r2.get_json()["scenes"]
        self.assertEqual(len(scenes), 6)

    def test_index_serves_rich_renderer_and_3d_engine(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("vision-3d-engine.js", html)
        self.assertIn("vision-rich-renderer.js", html)
        self.assertIn("response-mode-select", html)

    def test_chat_endpoint_returns_brain_and_routing_metadata(self):
        with patch("ai_engine.chat_orchestrator.resolve_main_attr") as mock_resolve:
            def _fake_resolve(name, default=None):
                if name == "ask_groq":
                    return lambda *a, **kw: "## Solar System\nPlanets orbit the Sun.\n```mermaid\ngraph LR\nSun-->Earth\n```"
                if name == "check_image_engine":
                    return lambda: {"configured": True}
                if name == "generate_image":
                    return lambda prompt: b"\x89PNG\r\n\x1a\nfakepng"
                return default
            mock_resolve.side_effect = _fake_resolve
            resp = self.client.post("/chat", json={
                "message": "Explain the solar system in 3D",
                "session_id": "api_test_1",
                "response_mode": "VISUAL_LEARNING",
            })
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("reply", data)
        self.assertIn("routing", data)
        self.assertIn("brain", data)
        self.assertIn("image", data)
        self.assertTrue(data["image"].startswith("data:image/png;base64,"))
        self.assertEqual(data["brain"]["response_mode"], "VISUAL_LEARNING")
        self.assertEqual(data["brain"]["scene_3d"]["id"], "solar_system")
        self.assertTrue(data["brain"]["has_mermaid"])
        self.assertTrue(data["brain"]["needs_image"])

    @patch("routes.chat.stream_ask_groq")
    def test_chat_stream_sse_emits_brain_meta_and_chunks(self, mock_stream):
        mock_stream.return_value = iter([
            {"type": "chunk", "text": "Photosynthesis converts light "},
            {"type": "chunk", "text": "into chemical energy."},
            {
                "type": "done",
                "reply": "Photosynthesis converts light into chemical energy.",
                "routing": {"agent_id": "science", "agent_name": "Science Agent", "task_mode": "REASONING", "deep_thinking": False},
                "brain": {"response_mode": "DEEP_EXPLANATION", "topic": "Photosynthesis"},
            },
        ])
        resp = self.client.post("/chat/stream", json={
            "message": "Explain photosynthesis",
            "session_id": "stream_test_1",
        })
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        events = [
            json.loads(line[6:])
            for line in body.splitlines()
            if line.startswith("data: ")
        ]
        self.assertGreaterEqual(len(events), 3)
        self.assertEqual(events[0]["type"], "meta")
        self.assertIn("brain", events[0])
        self.assertEqual(events[-1]["type"], "done")
        self.assertIn("brain", events[-1])

    def test_clear_conversation_resets_brain_state(self):
        BrainAnalyzer.analyze("Explain quantum mechanics", session_id="clear_test")
        self.assertEqual(get_session_state("clear_test").current_topic, "quantum mechanics")
        resp = self.client.post("/clear_conversation", json={"session_id": "clear_test"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(get_session_state("clear_test").current_topic, "")


if __name__ == "__main__":
    unittest.main()
