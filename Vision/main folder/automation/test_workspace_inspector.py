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

    def test_includes_folder_tree_and_source_code_but_skips_private_data(self):
        (self.root / "main folder").mkdir()
        (self.root / "main folder" / "app.py").write_text(
            'message = "hello"\n', encoding="utf-8"
        )
        (self.root / ".env.local").write_text(
            "API_KEY=not-for-display\n", encoding="utf-8"
        )
        (self.root / "memory.json").write_text(
            '{"user": "private"}', encoding="utf-8"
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
        self.assertNotIn("node_modules", snapshot["tree"])
        self.assertEqual(len(snapshot["files"]), 1)
        self.assertEqual(snapshot["files"][0]["content"], 'message = "hello"\n')
        self.assertEqual(snapshot["files"][0]["lines"], 1)

    def test_redacts_inline_secret_assignments(self):
        (self.root / "settings.py").write_text(
            'API_KEY = "private-api-value"\n'
            'GROQ_KEY = "private-provider-value"\n',
            encoding="utf-8",
        )

        snapshot = build_workspace_snapshot(self.root)

        self.assertEqual(
            snapshot["files"][0]["content"],
            'API_KEY = "[REDACTED]"\nGROQ_KEY = "[REDACTED]"\n',
        )
        self.assertNotIn("private-api-value", snapshot["files"][0]["content"])
        self.assertNotIn("private-provider-value", snapshot["files"][0]["content"])

    def test_reports_source_file_omissions_when_limits_are_reached(self):
        (self.root / "one.py").write_text("one", encoding="utf-8")
        (self.root / "two.py").write_text("two", encoding="utf-8")

        with patch.object(workspace_inspector, "MAX_SOURCE_FILES", 1):
            snapshot = build_workspace_snapshot(self.root)

        self.assertEqual(snapshot["included_file_count"], 1)
        self.assertEqual(snapshot["omitted_file_count"], 1)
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

    def test_structure_voice_command_returns_workspace_without_calling_ai(self):
        (self.root / "example.py").write_text("print('hello')\n", encoding="utf-8")
        with (
            patch("main.resolve_workspace_root", return_value=self.root),
            patch("main.auto_learn_user_message") as learn,
        ):
            result = main.process_chat_message(
                "apne VS Code ka folder structure aur saare code dikhao",
                "workspace-test",
            )

        self.assertIn("workspace", result)
        self.assertIn("example.py", result["workspace"]["tree"])
        self.assertIn("print('hello')", result["workspace"]["files"][0]["content"])
        learn.assert_not_called()

    def test_chat_endpoint_returns_expandable_workspace_data(self):
        (self.root / "example.py").write_text("print('hello')\n", encoding="utf-8")
        with patch("main.resolve_workspace_root", return_value=self.root):
            response = main.app.test_client().post(
                "/chat",
                json={
                    "message": "folder structure do",
                    "session_id": "workspace-api-test",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["workspace"]["root_name"], self.root.name)
        self.assertEqual(
            response.json["workspace"]["files"][0]["content"],
            "print('hello')\n",
        )

    def test_recognizes_folder_structure_voice_command(self):
        self.assertRegex(
            "folder structure do",
            main.WORKSPACE_STRUCTURE_PATTERN,
        )
        self.assertRegex(
            "show my VS Code project structure",
            main.WORKSPACE_STRUCTURE_PATTERN,
        )


if __name__ == "__main__":
    unittest.main()
