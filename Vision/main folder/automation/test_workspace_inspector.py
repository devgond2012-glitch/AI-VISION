import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from automation import workspace_inspector
from automation.workspace_inspector import (
    WorkspaceUnavailableError,
    build_workspace_snapshot,
    resolve_workspace_root,
)
import main


class WorkspaceInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_returns_a_sanitized_tree_without_reading_private_file_contents(self):
        (self.root / "main folder").mkdir()
        (self.root / "main folder" / "app.py").write_text(
            'API_KEY = "private-api-value"\n', encoding="utf-8"
        )
        (self.root / ".env.local").write_text(
            "API_KEY=private-env-value\n", encoding="utf-8"
        )
        (self.root / "memory.json").write_text(
            '{"user": "private"}', encoding="utf-8"
        )
        (self.root / "dataset.csv").write_text(
            "private,records\n", encoding="utf-8"
        )
        (self.root / "private-notes.pdf").write_bytes(b"private document")
        (self.root / "secrets").mkdir()
        (self.root / "secrets" / "token.txt").write_text(
            "private token", encoding="utf-8"
        )
        (self.root / "data").mkdir()
        (self.root / "data" / "records.json").write_text(
            '{"private": true}', encoding="utf-8"
        )
        (self.root / "node_modules").mkdir()
        (self.root / "node_modules" / "vendor.js").write_text(
            "vendor code", encoding="utf-8"
        )

        snapshot = build_workspace_snapshot(self.root)

        self.assertIn("main folder/", snapshot["tree"])
        self.assertIn("app.py", snapshot["tree"])
        self.assertNotIn(".env.local", snapshot["tree"])
        self.assertNotIn("memory.json", snapshot["tree"])
        self.assertNotIn("dataset.csv", snapshot["tree"])
        self.assertNotIn("private-notes.pdf", snapshot["tree"])
        self.assertNotIn("secrets", snapshot["tree"])
        self.assertNotIn("data", snapshot["tree"])
        self.assertNotIn("node_modules", snapshot["tree"])
        self.assertNotIn("files", snapshot)
        self.assertNotIn("private-api-value", str(snapshot))
        self.assertNotIn("private-env-value", str(snapshot))

    def test_reports_when_folder_tree_reaches_entry_limit(self):
        (self.root / "one.py").write_text("one", encoding="utf-8")
        (self.root / "two.py").write_text("two", encoding="utf-8")

        with patch.object(workspace_inspector, "MAX_TREE_ENTRIES", 2):
            snapshot = build_workspace_snapshot(self.root)

        self.assertEqual(snapshot["entry_count"], 1)
        self.assertTrue(snapshot["truncated"])

    def test_resolves_configured_workspace_and_reports_invalid_path(self):
        with patch.dict(
            os.environ,
            {"VISION_WORKSPACE_DIRECTORY": str(self.root)},
            clear=False,
        ):
            self.assertEqual(resolve_workspace_root(), self.root.resolve())

        with patch.dict(
            os.environ,
            {"VISION_WORKSPACE_DIRECTORY": str(self.root / "missing")},
            clear=False,
        ):
            with self.assertRaises(WorkspaceUnavailableError):
                resolve_workspace_root()

    def test_exact_structure_command_returns_tree_without_file_contents_or_ai(self):
        (self.root / "example.py").write_text(
            'API_KEY = "private-source-value"\n', encoding="utf-8"
        )
        with (
            patch("main.resolve_workspace_root", return_value=self.root),
            patch("main.auto_learn_user_message") as learn,
        ):
            result = main.process_chat_message(
                " /VISION/STRUC ",
                "workspace-test",
            )

        self.assertIn("workspace", result)
        self.assertIn("example.py", result["workspace"]["tree"])
        self.assertNotIn("private-source-value", str(result))
        self.assertNotIn("files", result["workspace"])
        learn.assert_not_called()

    def test_chat_endpoint_returns_only_structure_for_exact_command(self):
        (self.root / "example.py").write_text(
            "private source content", encoding="utf-8"
        )
        with patch("main.resolve_workspace_root", return_value=self.root):
            response = main.app.test_client().post(
                "/chat",
                json={
                    "message": "/vision/struc",
                    "session_id": "workspace-api-test",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["workspace"]["root_name"], self.root.name)
        self.assertNotIn("files", response.json["workspace"])
        self.assertNotIn("private source content", response.get_data(as_text=True))

    def test_natural_language_structure_request_does_not_inspect_files(self):
        with (
            patch("main.resolve_workspace_root") as resolve_workspace,
            patch("main.ask_groq", return_value="General answer"),
        ):
            result = main.process_chat_message(
                "show my VS Code project structure",
                "workspace-test",
                memory_enabled=False,
            )

        self.assertEqual(result["reply"], "General answer")
        resolve_workspace.assert_not_called()

    def test_hosted_structure_command_never_inspects_local_files(self):
        with (
            patch.dict(os.environ, {"VISION_HOSTED_WEB": "true"}, clear=False),
            patch("main.resolve_workspace_root") as resolve_workspace,
        ):
            result = main.process_chat_message("/vision/struc", "hosted-session")

        self.assertNotIn("workspace", result)
        self.assertIn("hosted browser", result["reply"])
        resolve_workspace.assert_not_called()


if __name__ == "__main__":
    unittest.main()
