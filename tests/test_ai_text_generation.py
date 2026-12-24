import json
import unittest

from sprechly import ai_text_generation
from sprechly.config import SUPPORTED_VOICE_OPTIONS


class GenerateGermanTextTests(unittest.TestCase):
    def test_returns_plain_text_and_drops_speakers(self):
        calls = []

        def fake_call(system_prompt, user_prompt):
            calls.append(json.loads(user_prompt))
            return {
                "title": "Studieren im Ausland",
                "conversation": False,
                "speakers": [{"name": "Anna", "gender": "female"}],
                "text": "Ein Jahr im Ausland verändert vieles.\n\nMan lernt eine neue Kultur kennen.",
            }

        result = ai_text_generation.generate_german_text_from_description(
            "A text about studying abroad, B2 vocabulary",
            call_responses_json_fn=fake_call,
        )

        self.assertEqual(result["title"], "Studieren im Ausland")
        self.assertFalse(result["conversation"])
        self.assertEqual(result["speakers"], [])
        self.assertIn("Man lernt", result["text"])
        self.assertEqual(calls[0]["description"], "A text about studying abroad, B2 vocabulary")
        self.assertNotIn("retry_reason", calls[0])

    def test_conversation_speakers_follow_the_text(self):
        def fake_call(_system_prompt, _user_prompt):
            return {
                "title": "Ein Geschenk",
                "conversation": True,
                "speakers": [{"name": "Ben", "gender": "male"}, {"name": "Anna", "gender": "female"}],
                "text": "Anna: Was schenken wir ihr?\nBen: Vielleicht ein Buch.\nLea: Gute Idee!",
            }

        result = ai_text_generation.generate_german_text_from_description("three friends", fake_call)

        self.assertTrue(result["conversation"])
        self.assertEqual(
            result["speakers"],
            [
                {"name": "Anna", "gender": "female"},
                {"name": "Ben", "gender": "male"},
                {"name": "Lea", "gender": ""},
            ],
        )

    def test_dialogue_line_without_a_speaker_is_retried(self):
        replies = [
            {
                "title": "X",
                "conversation": True,
                "speakers": [],
                "text": "Anna: Hallo!\nDas Wetter ist schön.\nBen: Ja!",
            },
            {"title": "X", "conversation": True, "speakers": [], "text": "Anna: Hallo!\nBen: Ja!"},
        ]
        prompts = []

        def fake_call(_system_prompt, user_prompt):
            prompts.append(json.loads(user_prompt))
            return replies[len(prompts) - 1]

        with self.assertRaisesRegex(ValueError, "no speaker"):
            ai_text_generation.validate_generated_text(replies[0])
        result = ai_text_generation.generate_german_text_from_description("a dialogue", fake_call)

        self.assertEqual(len(prompts), 2)
        self.assertIn("no speaker", prompts[1]["retry_reason"])
        self.assertEqual(result["text"], "Anna: Hallo!\nBen: Ja!")

    def test_speaker_names_on_their_own_line_are_rejected(self):
        # The manual parser folds "Ben: Guten Tag!" into Anna's turn here.
        mixed = {
            "title": "X",
            "conversation": True,
            "speakers": [],
            "text": "Anna:\nHallo.\nBen: Guten Tag!\nLea:\nHi.",
        }
        with self.assertRaises(ValueError):
            ai_text_generation.validate_generated_text(mixed)

        same_speaker_twice = {
            "title": "X",
            "conversation": True,
            "speakers": [],
            "text": "Anna: Hallo. Wie geht es dir?\nAnna: Gut.\nBen: Ja!",
        }
        result = ai_text_generation.validate_generated_text(same_speaker_twice)
        self.assertEqual([speaker["name"] for speaker in result["speakers"]], ["Anna", "Ben"])

    def test_empty_reply_is_retried(self):
        from sprechly.openai_client import InvalidModelJSONError

        calls = []

        def fake_call(_system_prompt, _user_prompt):
            calls.append(1)
            if len(calls) == 1:
                raise InvalidModelJSONError("OpenAI returned an empty response.")
            return {"title": "T", "conversation": False, "speakers": [], "text": "Hallo."}

        result = ai_text_generation.generate_german_text_from_description("anything", fake_call)

        self.assertEqual(len(calls), 2)
        self.assertEqual(result["text"], "Hallo.")

    def test_unreadable_conversation_is_retried_with_reason(self):
        replies = [
            {"title": "X", "conversation": True, "speakers": [], "text": "Nur ein Satz ohne Sprecher."},
            {"title": "X", "conversation": True, "speakers": [], "text": "Anna: Hallo!\nBen: Hi!"},
        ]
        prompts = []

        def fake_call(_system_prompt, user_prompt):
            prompts.append(json.loads(user_prompt))
            return replies[len(prompts) - 1]

        result = ai_text_generation.generate_german_text_from_description("a dialogue", fake_call)

        self.assertEqual(len(prompts), 2)
        self.assertIn("retry_reason", prompts[1])
        self.assertEqual([speaker["name"] for speaker in result["speakers"]], ["Anna", "Ben"])

    def test_reply_that_is_not_json_is_retried(self):
        from sprechly.openai_client import InvalidModelJSONError

        prompts = []

        def fake_call(_system_prompt, user_prompt):
            prompts.append(json.loads(user_prompt))
            if len(prompts) == 1:
                raise InvalidModelJSONError("Model response was not valid JSON.")
            return {"title": "T", "conversation": False, "speakers": [], "text": "Hallo."}

        result = ai_text_generation.generate_german_text_from_description("anything", fake_call)

        self.assertEqual(result["text"], "Hallo.")
        self.assertIn("JSON", prompts[1]["retry_reason"])

    def test_truncated_body_is_retried_then_reported_as_runtime_error(self):
        def fake_call(_system_prompt, _user_prompt):
            raise json.JSONDecodeError("Unterminated string", "{", 1)

        with self.assertRaises(RuntimeError):
            ai_text_generation.generate_german_text_from_description("anything", fake_call)

    def test_connection_errors_are_not_retried(self):
        calls = []

        def fake_call(_system_prompt, _user_prompt):
            calls.append(1)
            raise RuntimeError("Could not reach ChatGPT. Please try again.")

        with self.assertRaisesRegex(RuntimeError, "Could not reach"):
            ai_text_generation.generate_german_text_from_description("anything", fake_call)
        self.assertEqual(len(calls), 1)

    def test_wrong_field_types_take_the_retry_path(self):
        good = {"title": "T", "conversation": False, "speakers": [], "text": "Hallo."}
        bad_replies = [
            {**good, "text": ["Hallo.", "Tschüss."]},
            {**good, "text": {"de": "Hallo."}},
            {**good, "conversation": "true"},
            {**good, "conversation": None},
            {**good, "title": ["T"]},
            {**good, "speakers": "Anna"},
            {**good, "speakers": [{"name": 3}]},
            {**good, "speakers": ["Anna"]},
        ]
        for bad in bad_replies:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    ai_text_generation.validate_generated_text(bad)

                prompts = []

                def fake_call(_system_prompt, user_prompt, bad=bad):
                    prompts.append(json.loads(user_prompt))
                    return bad if len(prompts) == 1 else good

                result = ai_text_generation.generate_german_text_from_description("anything", fake_call)
                self.assertEqual(result["text"], "Hallo.")
                self.assertIn("retry_reason", prompts[1])

    def test_repeated_bad_replies_raise_runtime_error(self):
        with self.assertRaisesRegex(RuntimeError, "The AI did not return a usable text"):
            ai_text_generation.generate_german_text_from_description(
                "anything",
                lambda _s, _u: {"title": "X", "text": ""},
            )

    def test_description_is_required_and_bounded(self):
        with self.assertRaises(ValueError):
            ai_text_generation.normalize_description("   ")
        with self.assertRaises(ValueError):
            ai_text_generation.normalize_description("x" * (ai_text_generation.DESCRIPTION_MAX_CHARS + 1))


class AssignConversationVoicesTests(unittest.TestCase):
    def test_voices_match_gender_and_stay_distinct(self):
        speakers = [
            {"name": "Anna", "gender": "female"},
            {"name": "Ben", "gender": "male"},
            {"name": "Lea", "gender": "female"},
            {"name": "Kim", "gender": ""},
        ]

        assigned = ai_text_generation.assign_conversation_voices(speakers, SUPPORTED_VOICE_OPTIONS)

        voices = [item["voice"] for item in assigned]
        self.assertEqual(voices[0], "coral")
        self.assertEqual(voices[1], "ash")
        self.assertEqual(voices[2], "shimmer")
        self.assertEqual(len(set(voices)), 4)
        self.assertEqual([item["name"] for item in assigned], ["Anna", "Ben", "Lea", "Kim"])

    def test_overflow_falls_back_to_unused_voices(self):
        speakers = [{"name": f"S{i}", "gender": "female"} for i in range(7)]

        assigned = ai_text_generation.assign_conversation_voices(speakers, SUPPORTED_VOICE_OPTIONS)

        self.assertEqual(len({item["voice"] for item in assigned}), 7)


if __name__ == "__main__":
    unittest.main()
