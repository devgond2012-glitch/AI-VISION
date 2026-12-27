import unittest
from unittest.mock import patch

from ai_engine import llm_service
from main import app


class DashboardRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_renders_dashboard_and_hologram_asset(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn("Hello, there!", page)
        self.assertIn("dashboard-composer", page)
        self.assertIn("Quick Actions", page)
        self.assertNotIn("concise_response: voiceEnabled", page)
        self.assertIn('id="presence-label">Ready when you are</span>', page)
        self.assertIn('aria-label="Start voice input" aria-pressed="false"', page)
        self.assertIn('data-assistant-state="listening"', page)
        self.assertIn('data-assistant-state="speaking"', page)
        self.assertIn("Preparing speech", page)
        self.assertIn('src="/static/vision-eye.svg"', page)
        self.assertNotIn('class="brand-mark"', page)
        self.assertNotIn('>V</div>', page)
        globe_markup = page.split('id="globe-stage"', 1)[1].split(
            'id="quick-actions"', 1
        )[0]
        self.assertNotIn("vision-eye", globe_markup)
        asset = self.client.get("/static/holographic-core.png")
        try:
            self.assertEqual(asset.status_code, 200)
        finally:
            asset.close()
        eye_asset = self.client.get("/static/vision-eye.svg")
        try:
            self.assertEqual(eye_asset.status_code, 200)
            self.assertEqual(eye_asset.mimetype, "image/svg+xml")
        finally:
            eye_asset.close()

    @patch("main.process_chat_message", return_value={"reply": "Ready"})
    def test_chat_route_forwards_dashboard_preferences(self, process_message):
        response = self.client.post(
            "/chat",
            json={
                "message": "Hello",
                "session_id": "dashboard-session",
                "auto_search": False,
                "memory_enabled": False,
                "model": "gemini",
                "concise_response": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        process_message.assert_called_once_with(
            "Hello",
            "dashboard-session",
            concise_response=True,
            auto_search=False,
            memory_enabled=False,
            model_provider="gemini",
        )

    def test_chat_rejects_unsupported_provider_instead_of_defaulting(self):
        with patch("main.process_chat_message") as process_message:
            response = self.client.post(
                "/chat",
                json={"message": "Hello", "model": ["groq"]},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("provider", response.json["error"].lower())
        process_message.assert_not_called()

    def test_live_rejects_unsupported_provider_before_local_action(self):
        with (
            patch("main.handle_live_command") as handle_live,
            patch("main.process_chat_message") as process_message,
        ):
            response = self.client.post(
                "/live/command",
                json={"text": "open notepad", "model": ["groq"]},
            )

        self.assertEqual(response.status_code, 422)
        self.assertIn("provider", response.json["error"].lower())
        handle_live.assert_not_called()
        process_message.assert_not_called()

    @patch("main.handle_live_command", return_value=None)
    @patch("main.process_chat_message", return_value={"reply": "Ready"})
    def test_live_route_forwards_dashboard_preferences(
        self,
        process_message,
        _,
    ):
        response = self.client.post(
            "/live/command",
            json={
                "text": "Hello",
                "session_id": "dashboard-session",
                "auto_search": False,
                "memory_enabled": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        process_message.assert_called_once_with(
            "Hello",
            "dashboard-session",
            voice_mode=True,
            auto_search=False,
            memory_enabled=True,
            model_provider="groq",
        )

    def test_auto_search_and_memory_preferences_reach_chat_service(self):
        messages = [{"role": "user", "content": "Hello"}]
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=True),
            patch.object(llm_service, "search_web") as search_web,
            patch.object(llm_service, "build_messages", return_value=messages) as build_messages,
            patch.object(llm_service, "ask_groq_model", return_value="Ready"),
            patch.object(llm_service, "auto_learn_exchange") as auto_learn,
            patch.object(llm_service, "add_exchange"),
        ):
            reply = llm_service.ask_groq(
                "Hello",
                auto_search=False,
                memory_enabled=False,
            )

        self.assertEqual(reply, "Ready")
        search_web.assert_not_called()
        build_messages.assert_called_once_with(
            "Hello",
            "default",
            "",
            memory_enabled=False,
        )
        auto_learn.assert_not_called()

    def test_gemini_request_failure_names_the_selected_provider(self):
        from ai_engine import provider_router
        messages = [{"role": "user", "content": "Hello"}]
        with (
            patch.object(llm_service, "GEMINI_KEY", "configured"),
            patch.object(llm_service, "get_configured_providers", return_value={"groq": False, "gemini": True, "huggingface": False}),
            patch.object(provider_router, "get_configured_providers", return_value={"groq": False, "gemini": True, "huggingface": False}),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=False),
            patch.object(llm_service, "build_messages", return_value=messages),
            patch("ai_engine.provider_router._call_gemini_messages", side_effect=RuntimeError("private detail")),
        ):
            reply = llm_service.ask_groq(
                "Hello", auto_search=False, model_provider="gemini"
            )

        self.assertIn("Gemini", reply)
        self.assertNotIn("private detail", reply)

    def test_groq_request_failure_names_the_selected_provider(self):
        messages = [{"role": "user", "content": "Hello"}]
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=False),
            patch.object(llm_service, "build_messages", return_value=messages),
            patch.object(
                llm_service, "ask_groq_model", side_effect=RuntimeError("private detail")
            ),
        ):
            reply = llm_service.ask_groq("Hello", auto_search=False)

        self.assertIn("Groq", reply)
        self.assertNotIn("private detail", reply)

    def test_memory_off_excludes_saved_user_notes(self):
        with (
            patch.object(llm_service, "get_history", return_value=[]),
            patch.object(llm_service, "profile_prompt") as profile_prompt,
            patch.object(llm_service, "learned_prompt") as learned_prompt,
        ):
            llm_service.build_messages("Hello", "session", "", memory_enabled=False)

        profile_prompt.assert_not_called()
        learned_prompt.assert_not_called()

    def test_build_messages_includes_user_question_only_once(self):
        with (
            patch.object(llm_service, "get_history", return_value=[]),
            patch.object(llm_service, "profile_prompt", return_value=""),
            patch.object(llm_service, "learned_prompt", return_value=""),
        ):
            messages = llm_service.build_messages(
                "Hello Vision", "dashboard-session", "", memory_enabled=True
            )

        user_messages = [
            message["content"] for message in messages if message["role"] == "user"
        ]
        self.assertEqual(user_messages, ["Hello Vision"])

    def test_regular_chat_defaults_to_detailed_responses(self):
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=False),
            patch.object(llm_service, "get_history", return_value=[]),
            patch.object(llm_service, "profile_prompt", return_value=""),
            patch.object(llm_service, "learned_prompt", return_value=""),
            patch.object(
                llm_service, "ask_groq_model", return_value="A detailed answer."
            ) as ask_model,
            patch.object(llm_service, "auto_learn_exchange"),
            patch.object(llm_service, "add_exchange"),
        ):
            reply = llm_service.ask_groq("Explain this topic")

        self.assertEqual(reply, "A detailed answer.")
        self.assertEqual(
            ask_model.call_args.kwargs["max_completion_tokens"],
            llm_service.AI_MAX_COMPLETION_TOKENS,
        )
        system_prompt = ask_model.call_args.args[0][0]["content"]
        self.assertIn("complete, helpful answers", system_prompt)
        self.assertNotIn("usually under 50 words", system_prompt)

    def test_voice_enabled_chat_uses_concise_spoken_reply(self):
        messages = [{"role": "user", "content": "Hello"}]
        with (
            patch.object(llm_service, "client", object()),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=True),
            patch.object(
                llm_service, "search_web", return_value=("Verified search context", [])
            ) as search_web,
            patch.object(llm_service, "build_messages", return_value=messages),
            patch.object(
                llm_service, "ask_groq_model", return_value="Hello there."
            ) as ask_model,
        ):
            reply = llm_service.ask_groq("Hello", concise_response=True)

        self.assertEqual(reply, "Hello there.")
        search_web.assert_called_once_with("Hello")
        request_messages = ask_model.call_args.args[0]
        spoken_prompt = next(
            message["content"]
            for message in request_messages
            if message["role"] == "system" and "spoken aloud" in message["content"]
        )
        self.assertIn("usually under 50 words", spoken_prompt)
        self.assertIn("detailed answer", spoken_prompt)
        self.assertEqual(ask_model.call_args.kwargs["max_completion_tokens"], 256)

    def test_gemini_image_attachments_are_passed_for_multimodal_analysis(self):
        from ai_engine import provider_router
        with provider_router._health_lock:
            provider_router._provider_health.clear()
        messages = [
            {"role": "system", "content": "Vision system prompt"},
            {"role": "user", "content": "Describe this picture"},
        ]
        image_data_url = "data:image/jpeg;base64,ZmFrZQ=="
        with (
            patch.object(llm_service, "GEMINI_KEY", "configured"),
            patch.object(llm_service, "get_configured_providers", return_value={"groq": False, "gemini": True, "huggingface": False}),
            patch.object(provider_router, "get_configured_providers", return_value={"groq": False, "gemini": True, "huggingface": False}),
            patch.object(llm_service, "requires_live_search", return_value=False),
            patch.object(llm_service, "should_search_web", return_value=False),
            patch.object(llm_service, "build_messages", return_value=messages),
            patch("ai_engine.provider_router._call_gemini_messages", return_value="A blue sky.") as call_gemini,
            patch.object(llm_service, "auto_learn_exchange"),
            patch.object(llm_service, "add_exchange"),
        ):
            reply = llm_service.ask_groq(
                "Describe this picture",
                memory_enabled=False,
                model_provider="gemini",
                image_attachments=[image_data_url],
            )

        self.assertEqual(reply, "A blue sky.")
        self.assertEqual(call_gemini.call_args.kwargs["image_attachments"], [image_data_url])


if __name__ == "__main__":
    unittest.main()
