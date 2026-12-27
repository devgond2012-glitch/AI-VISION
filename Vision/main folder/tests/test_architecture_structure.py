import importlib
import sys
import unittest
from pathlib import Path

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))


class ModularArchitectureTests(unittest.TestCase):
    def test_modular_packages_import_cleanly(self):
        packages = [
            "core",
            "ai_engine",
            "ai_engine.providers",
            "ai_engine.chat",
            "ai_engine.reasoning",
            "ai_engine.multimodal",
            "modules",
            "modules.voice",
            "modules.gesture",
            "modules.documents",
            "modules.media",
            "modules.search",
            "modules.ml",
            "services",
            "services.document_service",
            "routes",
        ]
        for pkg in packages:
            mod = importlib.import_module(pkg)
            self.assertIsNotNone(mod, f"Failed to import {pkg}")

    def test_app_factory_and_blueprints_register(self):
        from core.app_factory import create_app

        app = create_app()
        expected_blueprints = {
            "pages",
            "memory",
            "search",
            "documents",
            "chat",
            "ml",
            "media",
            "live",
            "voice",
            "intelligence",
        }
        self.assertTrue(expected_blueprints.issubset(set(app.blueprints.keys())))

    def test_service_layer_exports_match_module_boundaries(self):
        import services
        import modules.gesture as gesture
        import modules.voice as voice
        import modules.documents as docs
        import ai_engine.reasoning as reasoning

        self.assertTrue(callable(services.generate_structured_document))
        self.assertTrue(callable(services.answer_document_question))
        self.assertTrue(hasattr(gesture, "GestureStateMachine"))
        self.assertTrue(hasattr(gesture, "gesture_controller"))
        self.assertTrue(callable(voice.synthesize_speech))
        self.assertTrue(callable(docs.create_structured_pdf))
        self.assertTrue(hasattr(reasoning, "BrainAnalyzer"))
        self.assertTrue(hasattr(reasoning, "IntelligenceRouter"))


if __name__ == "__main__":
    unittest.main()
