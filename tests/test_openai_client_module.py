import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import config, openai_client


class OpenAIClientModuleTests(unittest.TestCase):
    def setUp(self):
        # A key saved in this checkout must not leak into the "no key" cases.
        patcher = mock.patch.object(config, "OPENAI_KEY_PATH", Path(tempfile.mkdtemp()) / "missing.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_parses_response_text_and_json_objects(self):
        self.assertEqual(
            openai_client.read_response_text(
            {
                    "output": [
                        {
                            "content": [
                                {"type": "text", "text": "Hello"},
                                {"type": "output_text", "text": "world"},
                            ]
                        }
                    ]
                }
            ),
            "Hello\nworld",
        )
        self.assertEqual(
            openai_client.extract_json_object("prefix {\"ok\": true} suffix"),
            {"ok": True},
        )

    def test_require_api_key_reads_environment(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "secret"}, clear=True):
            self.assertEqual(openai_client.require_api_key(), "secret")
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "No OpenAI API key is set"):
                openai_client.require_api_key()

    def test_empty_json_reply_is_an_invalid_model_reply(self):
        with self.assertRaises(openai_client.InvalidModelJSONError):
            openai_client.call_responses_json(
                "System",
                "User",
                text_model="model",
                responses_api_url="https://example.invalid/responses",
                timeout_seconds=5,
                post_json_fn=lambda url, payload, timeout_seconds=None: b"{}",
                read_response_text_fn=lambda payload: "",
                extract_json_object_fn=json.loads,
            )

    def test_calls_responses_with_injected_transport(self):
        raw_payload = {
            "output_text": json.dumps({"answer": 42}),
        }

        result = openai_client.call_responses_json(
            "System",
            "User",
            text_model="model",
            responses_api_url="https://example.invalid/responses",
            timeout_seconds=5,
            post_json_fn=lambda url, payload, timeout_seconds=None: json.dumps(raw_payload).encode("utf-8"),
            read_response_text_fn=lambda payload: payload["output_text"],
            extract_json_object_fn=json.loads,
        )
        text = openai_client.call_responses_text(
            "System",
            "User",
            text_model="model",
            responses_api_url="https://example.invalid/responses",
            timeout_seconds=5,
            post_json_fn=lambda url, payload, timeout_seconds=None: json.dumps(raw_payload).encode("utf-8"),
            read_response_text_fn=lambda payload: payload["output_text"],
            clean_multiline_text_fn=lambda value: value.strip(),
        )

        self.assertEqual(result, {"answer": 42})
        self.assertEqual(text, json.dumps({"answer": 42}))

    def test_generates_vocab_meaning_markdown_with_injected_helper(self):
        result = openai_client.generate_vocab_meaning_markdown(
            "  Meaning prompt  ",
            call_responses_text_fn=lambda system_prompt, prompt: f"{system_prompt} :: {prompt}",
        )

        self.assertIn("German tutor", result)
        self.assertTrue(result.endswith("Meaning prompt"))

    def test_tagebuch_feedback_asks_once_and_needs_a_prompt_and_a_reply(self):
        calls = []

        def fake_call(system_prompt, prompt):
            calls.append((system_prompt, prompt))
            return "## Korrigierter Text\nHallo."

        self.assertEqual(
            openai_client.generate_tagebuch_feedback_markdown("  Korrigiere bitte.  ", call_responses_text_fn=fake_call),
            "## Korrigierter Text\nHallo.",
        )
        self.assertEqual(len(calls), 1)
        self.assertIn("diary entry", calls[0][0])
        self.assertEqual(calls[0][1], "Korrigiere bitte.")
        with self.assertRaises(ValueError):
            openai_client.generate_tagebuch_feedback_markdown("   ", call_responses_text_fn=fake_call)
        with self.assertRaises(RuntimeError):
            openai_client.generate_tagebuch_feedback_markdown("Text", call_responses_text_fn=lambda *_: "")

    def test_server_tagebuch_feedback_uses_the_plan_text_call(self):
        with mock.patch.object(server, "call_responses_text", return_value="## Anmerkungen\n- Keine Fehler.") as call:
            self.assertEqual(server.create_tagebuch_feedback("Prompt"), {"raw_response": "## Anmerkungen\n- Keine Fehler."})
        call.assert_called_once()

    def test_server_wrappers_keep_patch_points(self):
        with (
            mock.patch.object(server, "post_json", return_value=b'{"output_text": "ok"}') as post_json_mock,
            mock.patch.object(server, "read_response_text", return_value='{"ok": true}'),
            mock.patch.object(server, "extract_json_object", return_value={"ok": True}),
            mock.patch.object(server, "clean_multiline_text", side_effect=lambda value: value.strip()),
        ):
            self.assertEqual(server.call_responses_json("System", "User"), {"ok": True})
            self.assertEqual(server.call_responses_text("System", "User"), '{"ok": true}')

        self.assertTrue(post_json_mock.called)


if __name__ == "__main__":
    unittest.main()
