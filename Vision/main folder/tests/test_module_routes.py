import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import core.memory_store as memory_store
from ai_engine import llm_service
from ai_engine import web_search
import main
from media import media_service
from automation import pdf_tool
from docx import Document
from main import app
from PIL import Image
from pypdf import PdfReader, PdfWriter


class ModuleRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_module_urls_serve_the_shared_application_shell(self):
        for route in (
            "home", "chat", "memory", "search", "media", "documents",
            "voice", "live", "settings", "house-price",
        ):
            with self.subTest(route=route):
                response = self.client.get(f"/{route}")
                self.assertEqual(response.status_code, 200)
                page = response.get_data(as_text=True)
                self.assertIn('id="module-view"', page)
                self.assertIn('data-route="memory"', page)
                self.assertIn("module-app.js", page)

    def test_image_request_reports_missing_image_provider_before_generation(self):
        with (
            patch.object(
                main,
                "check_image_engine",
                return_value={"configured": False, "error": "Set HF_TOKEN on the server."},
            ),
            patch.object(main, "generate_image") as generate_image,
        ):
            response = self.client.post(
                "/chat",
                json={"message": "Generate image of a red fox", "model": "gemini"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"], "Set HF_TOKEN on the server.")
        generate_image.assert_not_called()

    def test_image_provider_failure_is_returned_as_an_error(self):
        with (
            patch.object(main, "check_image_engine", return_value={"configured": True}),
            patch.object(
                main,
                "generate_image",
                side_effect=main.ImageGenerationError("Provider is unavailable."),
            ),
        ):
            response = self.client.post(
                "/chat",
                json={"message": "Generate image of a red fox", "model": "gemini"},
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("Provider is unavailable.", response.json["error"])
        self.assertEqual(response.json["reply"], response.json["error"])

    def test_video_request_uses_selected_provider_and_requires_image_setup(self):
        with (
            patch.object(main, "check_image_engine", return_value={"configured": True}),
            patch.object(main, "GROQ_KEY", "configured"),
            patch.object(main, "GEMINI_KEY", "configured"),
            patch.object(main.threading, "Thread") as worker,
        ):
            response = self.client.post(
                "/chat",
                json={
                    "message": "Generate video about the ocean",
                    "model": "gemini",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status_url"], f"/video_status/{response.json['job_id']}")
        self.assertEqual(worker.call_args.kwargs["args"][2], "gemini")
        worker.return_value.start.assert_called_once_with()

    def test_video_request_fails_before_queueing_without_image_provider(self):
        with (
            patch.object(
                main,
                "check_image_engine",
                return_value={"configured": False, "error": "Set HF_TOKEN on the server."},
            ),
            patch.object(main.threading, "Thread") as worker,
        ):
            response = self.client.post(
                "/chat",
                json={"message": "Generate video about the ocean", "model": "groq"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"], "Set HF_TOKEN on the server.")
        worker.assert_not_called()

    def test_video_request_fails_before_queueing_without_selected_script_provider(self):
        with (
            patch.object(main, "check_image_engine", return_value={"configured": True}),
            patch.object(main, "GROQ_KEY", None),
            patch.object(main.threading, "Thread") as worker,
        ):
            response = self.client.post(
                "/chat",
                json={"message": "Generate video about the ocean", "model": "groq"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("GROQ_API_KEY", response.json["error"])
        worker.assert_not_called()

    @patch("media.media_service.ask_groq", return_value="A short video script.")
    def test_video_script_uses_selected_ai_provider(self, ask_groq):
        script = media_service.generate_script("the ocean", model_provider="openai")

        self.assertEqual(script, "A short video script.")
        self.assertEqual(ask_groq.call_args.kwargs["model_provider"], "openai")

    def test_home_selects_gemini_when_it_is_the_only_configured_provider(self):
        with (
            patch.object(main, "GROQ_KEY", None),
            patch.object(main, "GEMINI_KEY", "configured"),
            patch.object(main, "check_image_engine", return_value={"configured": False}),
        ):
            response = self.client.get("/")

        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('const groqAvailable = false;', page)
        self.assertIn('const geminiAvailable = true;', page)
        self.assertIn('const searchConfigured = true;', page)
        self.assertIn('const defaultModel = groqAvailable ? "groq" : geminiAvailable ? "gemini"', page)
        self.assertIn('option value="groq" disabled', page)

    @patch("main.ask_groq", return_value="The screen shows a spreadsheet.")
    @patch("main.process_attachment")
    @patch("main.handle_live_command", return_value=None)
    def test_live_command_forwards_a_screen_image_to_openai_without_history(
        self, handle_live, process_attachment, ask_groq
    ):
        process_attachment.return_value = SimpleNamespace(
            kind="image",
            image_data_url="data:image/jpeg;base64,c2NyZWVu",
        )
        with patch.object(main, "GEMINI_KEY", "configured"):
            response = self.client.post(
                "/live/command",
                data={
                    "text": "What is on my screen?",
                    "session_id": "live-session",
                    "model": "gemini",
                    "screen": (io.BytesIO(b"screen-image"), "vision-screen.jpg"),
                },
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json,
            {"reply": "The screen shows a spreadsheet."},
        )
        handle_live.assert_called_once_with("What is on my screen?", "live-session")
        ask_groq.assert_called_once_with(
            "What is on my screen?",
            "live-session",
            voice_mode=True,
            auto_search=False,
            memory_enabled=False,
            model_provider="gemini",
            image_attachments=["data:image/jpeg;base64,c2NyZWVu"],
            include_history=False,
        )

    @patch("main.ask_groq")
    @patch("main.process_attachment")
    @patch("main.handle_live_command", return_value=None)
    def test_live_screen_analysis_reports_missing_openai_key(
        self, handle_live, process_attachment, ask_groq
    ):
        process_attachment.return_value = SimpleNamespace(
            kind="image",
            image_data_url="data:image/jpeg;base64,c2NyZWVu",
        )
        with patch.object(main, "GEMINI_KEY", None):
            response = self.client.post(
                "/live/command",
                data={
                    "text": "What is on my screen?",
                    "model": "gemini",
                    "screen": (io.BytesIO(b"screen-image"), "vision-screen.jpg"),
                },
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.json["error"])
        handle_live.assert_not_called()
        ask_groq.assert_not_called()

    @patch("main.process_attachment")
    @patch("main.handle_live_command")
    def test_live_screen_analysis_rejects_oversized_frame(
        self, handle_live, process_attachment
    ):
        with patch.object(main, "MAX_UPLOAD_BYTES", 2):
            response = self.client.post(
                "/live/command",
                data={
                    "text": "What is on my screen?",
                    "model": "gemini",
                    "screen": (io.BytesIO(b"123"), "vision-screen.jpg"),
                },
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 413)
        process_attachment.assert_not_called()
        handle_live.assert_not_called()


    def test_unknown_module_url_is_not_silently_redirected_home(self):
        self.assertEqual(self.client.get("/not-a-module").status_code, 404)

    def test_memory_api_supports_scoped_create_edit_delete_and_export_data(self):
        session_id = "module-test-session"
        with (
            patch.object(memory_store, "memory", {}),
            patch.object(memory_store, "save_memory"),
        ):
            created = self.client.post(
                f"/api/memory?session_id={session_id}",
                json={"title": "Language", "content": "Reply in Hindi"},
            )
            self.assertEqual(created.status_code, 201)
            memory_id = created.json["memory"]["id"]

            listing = self.client.get(f"/api/memory?session_id={session_id}")
            self.assertEqual(listing.status_code, 200)
            self.assertEqual(listing.json["memories"][0]["content"], "Reply in Hindi")

            updated = self.client.patch(
                f"/api/memory?session_id={session_id}",
                json={
                    "id": memory_id,
                    "title": "Language",
                    "content": "Reply in Hinglish",
                },
            )
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(updated.json["memory"]["content"], "Reply in Hinglish")

            deleted = self.client.delete(
                f"/api/memory?session_id={session_id}", json={"id": memory_id}
            )
            self.assertEqual(deleted.status_code, 200)
            self.assertEqual(
                self.client.get(f"/api/memory?session_id={session_id}").json["memories"],
                [],
            )

    def test_manual_memories_are_included_in_memory_prompt(self):
        original_memory = memory_store.memory
        try:
            memory_store.memory = {
                "_manual": {
                    "prompt-session": [{
                        "id": "test",
                        "title": "Language preference",
                        "content": "Use Hindi",
                    }]
                }
            }
            prompt = memory_store.learned_prompt("prompt-session")
            self.assertIn("Language preference: Use Hindi", prompt)
        finally:
            memory_store.memory = original_memory

    def test_search_api_requires_configuration_and_returns_real_sources(self):
        with (
            patch.object(main, "TAVILY_KEY", None),
            patch.object(main, "GEMINI_KEY", None),
        ):
            unavailable = self.client.post("/api/search", json={"query": "news"})
        self.assertEqual(unavailable.status_code, 503)
        self.assertIn("TAVILY_API_KEY or GEMINI_API_KEY", unavailable.json["error"])

        with (
            patch.object(main, "TAVILY_KEY", None),
            patch.object(main, "GEMINI_KEY", "configured"),
            patch.object(
                main,
                "search_web",
                return_value=(
                    "Verified content",
                    [{
                        "title": "Real source",
                        "url": "https://example.com/article",
                        "content": "Verified source excerpt",
                    }],
                ),
            ),
        ):
            response = self.client.post("/api/search", json={"query": "AI"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["sources"][0]["title"], "Real source")
        self.assertEqual(
            response.json["sources"][0]["content"], "Verified source excerpt"
        )

    def test_web_search_uses_gemini_web_search_when_tavily_is_missing(self):
        with (
            patch.object(web_search, "TAVILY_KEY", None),
            patch.object(web_search, "GEMINI_KEY", "configured"),
            patch.object(
                web_search,
                "_search_with_gemini",
                return_value=(
                    "Current results mention Vision AI.",
                    [{"title": "Current source", "url": "https://example.com/current", "content": ""}],
                ),
            ) as gemini_search,
        ):
            context, sources = web_search.search_web("latest Vision AI")

        self.assertIn("Current results mention Vision AI.", context)
        self.assertEqual(
            sources,
            [{
                "title": "Current source",
                "url": "https://example.com/current",
                "content": "",
            }],
        )
        gemini_search.assert_called_once_with("latest Vision AI")

    def test_web_search_only_returns_http_sources(self):
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "results": [
                    {
                        "title": "Safe source",
                        "url": "https://example.com/article",
                        "content": "Verified excerpt",
                    },
                    {
                        "title": "Script source",
                        "url": "javascript:alert(1)",
                        "content": "Untrusted excerpt",
                    },
                    {
                        "title": "Credentialed source",
                        "url": "https://user:password@example.com/article",
                        "content": "Untrusted excerpt",
                    },
                    {
                        "title": "Relative source",
                        "url": "/article",
                        "content": "Untrusted excerpt",
                    },
                    None,
                ]
            },
        )
        with (
            patch.object(web_search, "TAVILY_KEY", "configured"),
            patch.object(web_search.requests, "post", return_value=response),
        ):
            context, sources = web_search.search_web("Vision AI")

        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0]["url"], "https://example.com/article")
        self.assertIn("Safe source", context)
        self.assertNotIn("Untrusted excerpt", context)

    def test_document_api_extracts_plain_text_and_rejects_unknown_file_types(self):
        extracted = self.client.post(
            "/api/documents/extract",
            data={"file": (io.BytesIO(b"Vision source text"), "notes.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(extracted.status_code, 200)
        self.assertEqual(extracted.json["text"], "Vision source text")

        rejected = self.client.post(
            "/api/documents/extract",
            data={"file": (io.BytesIO(b"binary"), "notes.exe")},
            content_type="multipart/form-data",
        )
        self.assertEqual(rejected.status_code, 422)

    def test_document_question_rejects_unsupported_provider(self):
        with patch("main.ask_groq") as ask_groq:
            response = self.client.post(
                "/api/documents/ask",
                json={
                    "document": "Source text",
                    "question": "What happened?",
                    "model": ["groq"],
                },
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("provider", response.json["error"].lower())
        ask_groq.assert_not_called()

    def test_document_question_does_not_require_tavily_for_text_saying_today(self):
        messages = [{"role": "user", "content": "Document-based answer"}]
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=True),
            patch.object(llm_service, "should_search_web", return_value=True),
            patch.object(llm_service, "search_web", return_value=("", [])) as search_web,
            patch.object(llm_service, "build_messages", return_value=messages),
            patch.object(llm_service, "ask_groq_model", return_value="Meeting was today."),
            patch.object(llm_service, "auto_learn_exchange"),
            patch.object(llm_service, "add_exchange"),
        ):
            response = self.client.post(
                "/api/documents/ask",
                json={
                    "document": "The meeting happened today.",
                    "question": "When was the meeting?",
                    "session_id": "document-search-test",
                    "model": "groq",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["reply"], "Meeting was today.")
        search_web.assert_not_called()

    def test_document_question_does_not_read_or_store_chat_history(self):
        previous_document = "confidential content from a different document"
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=False),
            patch.object(
                llm_service,
                "get_history",
                return_value=[{"role": "user", "content": previous_document}],
            ) as get_history,
            patch.object(llm_service, "profile_prompt") as profile_prompt,
            patch.object(llm_service, "learned_prompt") as learned_prompt,
            patch.object(llm_service, "search_web") as search_web,
            patch.object(
                llm_service, "ask_groq_model", return_value="Document answer."
            ) as ask_model,
            patch.object(llm_service, "auto_learn_exchange") as auto_learn,
            patch.object(llm_service, "add_exchange") as add_exchange,
        ):
            response = self.client.post(
                "/api/documents/ask",
                json={
                    "document": "Private document text.",
                    "question": "What does this document say?",
                    "session_id": "document-isolation-test",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["reply"], "Document answer.")
        get_history.assert_not_called()
        profile_prompt.assert_not_called()
        learned_prompt.assert_not_called()
        search_web.assert_not_called()
        auto_learn.assert_not_called()
        add_exchange.assert_not_called()
        self.assertNotIn(
            previous_document,
            str(ask_model.call_args.args[0]),
        )

    def test_scanned_pdf_is_reported_as_unreadable_without_claiming_ocr(self):
        source = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(source)
        source.seek(0)

        response = self.client.post(
            "/api/documents/extract",
            data={"file": (source, "scan.pdf")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("OCR", response.json["error"])

    def test_document_api_extracts_docx_paragraphs_and_tables(self):
        source = io.BytesIO()
        document = Document()
        document.add_paragraph("Quarterly report facts")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Revenue"
        table.cell(0, 1).text = "$42"
        document.save(source)
        source.seek(0)

        response = self.client.post(
            "/api/documents/extract",
            data={"file": (source, "report.docx")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Quarterly report facts", response.json["text"])
        self.assertIn("Revenue | $42", response.json["text"])

    def test_summary_pdf_writer_handles_long_reports_across_pages(self):
        summary = "# Project report\n\n" + "\n\n".join(
            f"## Section {number}\n"
            + ("Verifiable source detail is retained in this report. " * 18)
            for number in range(1, 21)
        )
        with TemporaryDirectory() as directory:
            with patch.object(pdf_tool, "OUTPUT_DIR", directory):
                filename = pdf_tool._write_summary_pdf(summary)
            reader = PdfReader(str(Path(directory) / filename))
            pages = [page.extract_text() or "" for page in reader.pages]

        self.assertGreater(len(pages), 1)
        self.assertIn("Section 20", "\n".join(pages))
        self.assertTrue(all(f"PAGE  {index}  OF  {len(pages)}" in page for index, page in enumerate(pages, 1)))

    @patch("main.process_chat_message", return_value={"reply": "Document received"})
    def test_chat_sends_extracted_attachment_content_to_the_ai(self, process_message):
        response = self.client.post(
            "/chat",
            data={
                "message": "Summarize this",
                "session_id": "attachment-session",
                "model": "groq",
                "files": (io.BytesIO(b"Important source facts."), "notes.txt"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Important source facts.", process_message.call_args.args[0])
        self.assertIn("notes.txt", process_message.call_args.args[0])
        self.assertFalse(process_message.call_args.kwargs["auto_search"])

    @patch("main.process_chat_message", return_value={"reply": "Image received"})
    @patch("main.GEMINI_KEY", "configured")
    def test_chat_passes_valid_images_to_gemini_vision_provider(
        self, process_message
    ):
        image_bytes = io.BytesIO()
        Image.new("RGB", (4, 4), color="blue").save(image_bytes, format="PNG")
        image_bytes.seek(0)

        response = self.client.post(
            "/chat",
            data={
                "message": "What is in this picture?",
                "session_id": "image-session",
                "model": "gemini",
                "files": (image_bytes, "photo.png"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        image_url = process_message.call_args.kwargs["image_attachments"][0]
        self.assertTrue(image_url.startswith("data:image/jpeg;base64,"))

    @patch("main.process_chat_message")
    @patch("main.GEMINI_KEY", None)
    def test_chat_reports_missing_gemini_key_for_images(self, process_message):
        image_bytes = io.BytesIO()
        Image.new("RGB", (2, 2), color="cyan").save(image_bytes, format="PNG")
        image_bytes.seek(0)

        response = self.client.post(
            "/chat",
            data={
                "message": "Describe this",
                "model": "groq",
                "files": (image_bytes, "photo.png"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.json["error"])
        process_message.assert_not_called()

    @patch(
        "main.handle_pdf_command",
        return_value={
            "reply": "PDF ready",
            "summary": "# Summary\n\nSource facts.",
            "pdf_url": "/generated/vision_summary_012345abcdef.pdf",
            "filename": "vision_summary_012345abcdef.pdf",
        },
    )
    def test_document_summary_uses_extracted_text_and_keeps_generated_pdf_name(self, summarize):
        response = self.client.post(
            "/api/documents/summarize",
            data={"file": (io.BytesIO(b"Source facts."), "source.txt")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["filename"], "vision_summary_012345abcdef.pdf")
        self.assertEqual(response.json["source_filename"], "source.txt")
        summarize.assert_called_once_with(
            "Summarize this and create a PDF: Source facts."
        )

    @patch("main.get_available_voices")
    @patch("main.get_selected_voice")
    def test_voice_options_returns_installed_voice_choices(self, selected, available):
        voice = SimpleNamespace(id="voice-1", display_name="Installed Voice", language="en-US")
        available.return_value = [voice]
        selected.return_value = voice

        response = self.client.get("/voice/options")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["selected_voice_id"], "voice-1")
        self.assertEqual(response.json["voices"][0]["name"], "Installed Voice")

    @patch("main.synthesize_speech", return_value=b"RIFF-test-audio")
    def test_voice_speak_applies_valid_voice_and_rate_preferences(self, synthesize):
        response = self.client.post(
            "/voice/speak",
            json={
                "text": "Hello",
                "voice_id": "voice-1",
                "speaking_rate": 5,
                "language": "hi-IN",
            },
        )

        self.assertEqual(response.status_code, 200)
        synthesize.assert_called_once_with(
            "Hello",
            voice_id="voice-1",
            speaking_rate=5,
            language="hi-IN",
        )

    @patch("main.synthesize_speech")
    def test_voice_speak_rejects_out_of_range_rate(self, synthesize):
        response = self.client.post(
            "/voice/speak", json={"text": "Hello", "speaking_rate": 16}
        )

        self.assertEqual(response.status_code, 400)
        synthesize.assert_not_called()

    @patch("main.synthesize_speech")
    def test_voice_speak_rejects_unsupported_language(self, synthesize):
        for language in ("fr-FR", ["hi-IN"]):
            with self.subTest(language=language):
                response = self.client.post(
                    "/voice/speak",
                    json={"text": "Hello", "language": language},
                )
                self.assertEqual(response.status_code, 400)
        synthesize.assert_not_called()


if __name__ == "__main__":
    unittest.main()
