import unittest
from types import SimpleNamespace
from unittest.mock import patch

import core.memory_store as memory_store
from learning.learner import (
    LearningError,
    MAX_LEARNED_NOTE_CHARS,
    MAX_VIDEO_TRANSCRIPT_CHARS,
    _youtube_video_id,
    _is_complete_learning_note,
    auto_learn_user_message,
    find_youtube_url,
    learn_from_youtube,
    learn_from_web,
)


class LearningTechniqueTests(unittest.TestCase):
    def test_extracts_supported_youtube_url_formats(self):
        self.assertEqual(
            _youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
            "dQw4w9WgXcQ",
        )
        self.assertEqual(
            _youtube_video_id("https://youtu.be/dQw4w9WgXcQ?t=10"),
            "dQw4w9WgXcQ",
        )
        self.assertEqual(
            _youtube_video_id("https://youtube.com/shorts/dQw4w9WgXcQ"),
            "dQw4w9WgXcQ",
        )

    def test_rejects_non_youtube_hosts(self):
        self.assertIsNone(
            _youtube_video_id("https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ")
        )
        self.assertIsNone(
            _youtube_video_id("https://youtube.com/watch?v=too-short")
        )

    def test_finds_youtube_url_inside_message_and_strips_punctuation(self):
        self.assertEqual(
            find_youtube_url("Is video ko dekho: https://youtu.be/dQw4w9WgXcQ."),
            "https://youtu.be/dQw4w9WgXcQ",
        )

    def test_explicit_remember_statement_is_saved_globally(self):
        with (
            patch("learning.learner.learn_user_profile") as learn_profile,
            patch("learning.learner.save_learned_exchange") as save_note,
        ):
            learned = auto_learn_user_message(
                "Yaad rakhna: mujhe Roman Hinglish mein jawab pasand hai",
                "session-1",
            )

        self.assertTrue(learned)
        learn_profile.assert_called_once()
        save_note.assert_called_once_with(
            "global",
            "User-provided information",
            "mujhe Roman Hinglish mein jawab pasand hai",
        )

    def test_secret_like_memory_is_not_saved(self):
        with (
            patch("learning.learner.learn_user_profile") as learn_profile,
            patch("learning.learner.save_learned_exchange") as save_note,
        ):
            learned = auto_learn_user_message(
                "Remember that my API key is abc123secret",
                "session-1",
            )

        self.assertFalse(learned)
        learn_profile.assert_not_called()
        save_note.assert_not_called()

    def test_bare_provider_token_is_not_saved_as_memory(self):
        dummy_token = "sk-" + ("A" * 28)
        with (
            patch("learning.learner.learn_user_profile") as learn_profile,
            patch("learning.learner.save_learned_exchange") as save_note,
        ):
            learned = auto_learn_user_message(
                f"Remember this: {dummy_token}",
                "session-1",
            )

        self.assertFalse(learned)
        learn_profile.assert_not_called()
        save_note.assert_not_called()

    def test_ordinary_informative_statement_is_not_saved_as_global_memory(self):
        with (
            patch("learning.learner.learn_user_profile"),
            patch("learning.learner.save_learned_exchange") as save_note,
        ):
            learned = auto_learn_user_message(
                "The Vision assistant is designed to use Roman Hinglish by default.",
                "session-1",
            )

        self.assertFalse(learned)
        save_note.assert_not_called()

        with (
            patch("learning.learner.learn_user_profile"),
            patch("learning.learner.save_learned_exchange") as save_note,
        ):
            learned = auto_learn_user_message(
                "What does the Vision assistant use by default?",
                "session-1",
            )

        self.assertFalse(learned)
        save_note.assert_not_called()

    def test_chat_message_with_youtube_url_enters_learning_flow(self):
        import main

        with patch("main.learn_from_youtube", return_value="Video summary.") as learn_video:
            result = main.process_chat_message(
                "Please learn this: https://youtu.be/dQw4w9WgXcQ",
                "session-1",
            )

        self.assertIn("Video summary.", result["reply"])
        learn_video.assert_called_once()
        self.assertEqual(learn_video.call_args.args[0], "https://youtu.be/dQw4w9WgXcQ")
        self.assertIs(learn_video.call_args.args[1], main.summarize_learning_source)
        self.assertEqual(
            learn_video.call_args.kwargs["user_message"],
            "Please learn this: https://youtu.be/dQw4w9WgXcQ",
        )

    def test_profile_learning_avoids_false_name_and_shares_facts_across_sessions(self):
        memory = {"_profiles": {}}
        with (
            patch.object(memory_store, "memory", memory),
            patch.object(memory_store, "save_memory"),
        ):
            memory_store.learn_user_profile("I am a developer", "session-1")
            self.assertEqual(memory_store.get_user_profile("session-2"), {})

            memory_store.learn_user_profile("My name is Dev", "session-1")
            self.assertEqual(memory_store.get_user_profile("session-2"), {"name": "Dev"})

    def test_clear_user_memory_removes_global_and_session_notes(self):
        memory = {
            "_profiles": {"global": {"name": "Dev"}, "session-1": {"likes": "music"}},
            "_learned": {
                "global": [{"question": "Global", "answer": "Note"}],
                "session-1": [{"question": "Local", "answer": "Note"}],
            },
        }
        with (
            patch.object(memory_store, "memory", memory),
            patch.object(memory_store, "save_memory"),
        ):
            memory_store.clear_user_memory("session-1")

        self.assertEqual(memory["_profiles"], {})
        self.assertEqual(memory["_learned"], {})

    def test_youtube_transcript_is_summarized_and_saved(self):
        fetched = [
            SimpleNamespace(text="Lesson one."),
            SimpleNamespace(text="Lesson two."),
        ]
        summary = "The video teaches two lessons."

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi") as api_class,
            patch("learning.learner.save_learning_note") as save_note,
        ):
            api_class.return_value.fetch.return_value = fetched
            result = learn_from_youtube(
                "https://youtu.be/dQw4w9WgXcQ",
                lambda prompt: summary if "Lesson one. Lesson two." in prompt else "",
            )

        self.assertEqual(result, summary)
        save_note.assert_called_once_with(
            "YouTube video: https://youtu.be/dQw4w9WgXcQ",
            summary,
        )
        api_class.return_value.fetch.assert_called_once_with(
            "dQw4w9WgXcQ",
            languages=["hi", "en"],
        )

    def test_long_youtube_transcript_samples_all_timeline_sections_within_budget(self):
        fetched = [
            SimpleNamespace(text=f"SECTION_{index}_BEGIN " + "x" * 8000 + f" SECTION_{index}_END")
            for index in range(1, 9)
        ]
        prompts = []

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi") as api_class,
            patch("learning.learner.save_learning_note"),
        ):
            api_class.return_value.fetch.return_value = fetched
            learn_from_youtube(
                "https://youtu.be/dQw4w9WgXcQ",
                lambda _prompt: prompts.append(_prompt) or "Summary.",
            )

        transcript = prompts[0].split("<transcript>\n", 1)[1].split("\n</transcript>", 1)[0]
        self.assertLessEqual(len(transcript), MAX_VIDEO_TRANSCRIPT_CHARS)
        for index in range(1, 9):
            self.assertIn(f"[Video section {index}]", transcript)
            self.assertIn(f"SECTION_{index}_BEGIN", transcript)
            self.assertIn(f"SECTION_{index}_END", transcript)
        self.assertEqual(transcript.count("[Middle of this section omitted]"), 8)

    def test_youtube_summary_prompt_requests_detailed_language_matched_notes(self):
        fetched = [SimpleNamespace(text="Lesson one.")]
        prompts = []

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi") as api_class,
            patch("learning.learner.save_learning_note"),
        ):
            api_class.return_value.fetch.return_value = fetched
            learn_from_youtube(
                "https://youtu.be/dQw4w9WgXcQ",
                lambda prompt: prompts.append(prompt) or "Summary.",
                user_message="is video ke link se sekho",
            )

        self.assertIn("natural Roman Hinglish", prompts[0])
        self.assertIn("about 400-550 words", prompts[0])
        self.assertIn("main ideas, explanations, examples", prompts[0])
        self.assertIn("End with a short conclusion in a complete sentence", prompts[0])
        self.assertIn("Attribute unverified", prompts[0])
        self.assertIn("do not invent\nframeworks", prompts[0])

    def test_incomplete_youtube_summary_is_not_saved(self):
        fetched = [SimpleNamespace(text="Lesson one.")]

        with (
            patch("youtube_transcript_api.YouTubeTranscriptApi") as api_class,
            patch("learning.learner.save_learning_note") as save_note,
        ):
            api_class.return_value.fetch.return_value = fetched
            with self.assertRaisesRegex(LearningError, "unfinished learning note"):
                learn_from_youtube(
                    "https://youtu.be/dQw4w9WgXcQ",
                    lambda prompt: prompt and "The lesson explains focus, but it ends",
                )

        save_note.assert_not_called()

    def test_learning_note_completion_check_allows_markdown_closers(self):
        self.assertTrue(_is_complete_learning_note("A complete note ends here. **"))
        self.assertFalse(_is_complete_learning_note("The note ends in the middle of"))

    def test_detailed_youtube_note_is_saved_without_truncation(self):
        from learning.learner import save_learning_note

        note = "x" * (MAX_LEARNED_NOTE_CHARS + 100) + " end."
        with patch("learning.learner.save_learned_exchange") as save_note:
            save_learning_note("YouTube video: example", note)

        saved_note = save_note.call_args.args[2]
        self.assertEqual(len(saved_note), MAX_LEARNED_NOTE_CHARS)
        self.assertEqual(saved_note, note[:MAX_LEARNED_NOTE_CHARS])

    def test_groq_source_summarizer_uses_completion_budget_for_short_notes(self):
        from ai_engine.llm_service import summarize_learning_source

        with patch("ai_engine.llm_service.ask_groq_model", return_value="Complete note.") as ask:
            result = summarize_learning_source("Transcript prompt")

        self.assertEqual(result, "Complete note.")
        self.assertEqual(ask.call_args.kwargs["max_completion_tokens"], 1800)

    def test_web_learning_saves_note_with_sources(self):
        with patch("learning.learner.save_learning_note") as save_note:
            result = learn_from_web(
                "solar energy",
                lambda topic: (
                    f"Research on {topic}: Solar panels convert sunlight to electricity.",
                    [{"url": "https://example.test/solar"}],
                ),
                lambda prompt: (
                    "Solar panels convert sunlight into electricity."
                    if "https://example.test/solar" in prompt
                    else ""
                ),
            )

        self.assertIn("learning notes", result)
        save_note.assert_called_once_with(
            "Web research: solar energy",
            "Solar panels convert sunlight into electricity.",
        )

    def test_reports_missing_youtube_captions(self):
        from youtube_transcript_api import YouTubeTranscriptApiException

        with patch("youtube_transcript_api.YouTubeTranscriptApi") as api_class:
            api_class.return_value.fetch.side_effect = YouTubeTranscriptApiException(
                "captions unavailable"
            )
            with self.assertRaisesRegex(LearningError, "couldn't read captions"):
                learn_from_youtube(
                    "https://youtu.be/dQw4w9WgXcQ",
                    lambda prompt: prompt and "unused",
                )


if __name__ == "__main__":
    unittest.main()
