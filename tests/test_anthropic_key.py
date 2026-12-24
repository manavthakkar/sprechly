import io
import json
import os
import tempfile
import unittest
from http.client import IncompleteRead
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

import server
from sprechly import config, openai_client
from sprechly.api_keys import AnthropicKey, anthropic_key, openai_key
from tests import test_speech_translation

MODELS = [
    ("claude-opus-9", "2028-02-01"), ("claude-sonnet-5-6", "2026-11-01"),
    ("claude-sonnet-6", "2028-01-01"), ("claude-haiku-6", "2027-01-01"),
]


class FakeAnthropic:
    """Serves the model list and answers messages, like the Anthropic API."""

    def __init__(self, models=MODELS, stop_reason="end_turn", error=None):
        self.models, self.stop_reason, self.error = models, stop_reason, error
        self.retired, self.sent = set(), []

    def __call__(self, request, timeout=None):
        assert request.get_header("X-api-key") == "sk-ant-test"
        if "/v1/models" in request.full_url:
            return io.BytesIO(json.dumps({
                "data": [{"id": name, "display_name": name.title(), "created_at": date} for name, date in self.models],
            }).encode())
        body = json.loads(request.data)
        self.sent.append(body)
        if self.error or body["model"] in self.retired:
            code, kind = self.error or (404, "not_found_error")
            detail = json.dumps({"type": "error", "error": {"type": kind, "message": "Details"}}).encode()
            raise HTTPError(request.full_url, code, "", {}, io.BytesIO(detail))
        return io.BytesIO(json.dumps({"stop_reason": self.stop_reason, "content": [
            {"type": "thinking", "thinking": ""}, {"type": "text", "text": "Haus "}, {"type": "text", "text": "= house"},
        ]}).encode())


class AnthropicKeyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for patcher in (
            mock.patch.object(config, "OPENAI_KEY_PATH", root / "openai" / "api_key.json"),
            mock.patch.object(config, "ANTHROPIC_KEY_PATH", root / "anthropic" / "api_key.json"),
            mock.patch.object(anthropic_key, "_models", AnthropicKey._models),
            mock.patch.object(anthropic_key, "_rejected_key_hash", ""),
            mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-openai", "ANTHROPIC_API_KEY": "sk-ant-test"}, clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.plan = mock.Mock(**{"status.return_value": {"connected": False}})

    def ask(self, api):
        return openai_client.call_responses_text(
            "Tutor", "Haus", post_json_fn=lambda url, payload, **kwargs: openai_client.post_json(
                url, payload, urlopen_fn=api, chatgpt_auth=self.plan))

    def test_only_one_key_pays_for_text(self):
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "")
        openai_key.set_text_enabled(True)
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "api_key")
        anthropic_key.set_text_enabled(True)
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "anthropic_key")
        self.assertFalse(openai_key.text_enabled("sk-openai"))
        openai_key.set_text_enabled(True)
        self.assertFalse(anthropic_key.text_enabled("sk-ant-test"))
        self.plan.status.return_value = {"connected": True}
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "")

    def test_text_request_uses_the_newest_sonnet_and_joins_the_reply(self):
        anthropic_key.set_text_enabled(True)
        api = FakeAnthropic()
        self.assertEqual(self.ask(api), "Haus = house")
        self.assertEqual(api.sent, [{
            "model": "claude-sonnet-6", "max_tokens": config.ANTHROPIC_MAX_TOKENS, "system": "Tutor",
            "messages": [{"role": "user", "content": "Haus"}],
        }])

    def test_a_retired_model_is_replaced_by_the_newest_of_its_kind(self):
        anthropic_key.set_text_enabled(True)
        api = FakeAnthropic()
        anthropic_key.models(urlopen_fn=api)
        anthropic_key.choose_model("claude-haiku-6")
        with self.assertRaises(ValueError):
            anthropic_key.choose_model("made-up")
        api.retired.add("claude-haiku-6")
        api.models = [("claude-opus-9", "2028-02-01"), ("claude-haiku-7", "2028-01-01")]
        self.assertEqual(self.ask(api), "Haus = house")
        self.assertEqual([body["model"] for body in api.sent], ["claude-haiku-6", "claude-haiku-7"])

    def test_a_missing_model_list_uses_the_built_in_model(self):
        with mock.patch.object(anthropic_key, "check_api_key", side_effect=RuntimeError("offline")):
            self.assertEqual(anthropic_key.text_model(), config.ANTHROPIC_TEXT_MODEL)

    def test_translation_keeps_its_provider_after_settings_change(self):
        anthropic_key.set_text_enabled(True)
        anthropic_key.models(urlopen_fn=FakeAnthropic())

        def translate(request, timeout=None):
            self.assertEqual(request.full_url, config.ANTHROPIC_MESSAGES_URL)
            openai_key.set_text_enabled(True)
            text = json.dumps({"translations": [{"id": 1, "english": "Hello."}, {"id": 2, "english": "How are you?"}]})
            return io.BytesIO(json.dumps({"stop_reason": "end_turn", "content": [{"type": "text", "text": text}]}).encode())

        with (
            tempfile.TemporaryDirectory() as directory,
            mock.patch.object(server, "LIBRARY_DIR", Path(directory)),
            mock.patch.object(server, "get_chatgpt_auth", return_value=self.plan),
            mock.patch.object(server, "urlopen", side_effect=translate),
        ):
            # The route's restrict_text_billing sets this holder.
            token = openai_client.text_provider_pin.set({})
            self.addCleanup(openai_client.text_provider_pin.reset, token)
            test_speech_translation.TranslateSavedItemEnglishTests().write_item("demo")
            server.translate_saved_item_english("demo")
            self.assertEqual(server.load_saved_item("demo")["english_transcript_kind"], "anthropic")

    def test_rechecks_consent_after_discovery_and_before_retry(self):
        for change in ("disable", "replace", "connect", "switch on retry"):
            with self.subTest(change=change):
                os.environ["ANTHROPIC_API_KEY"] = "sk-ant-test"
                self.plan.status.return_value = {"connected": False}
                anthropic_key.set_text_enabled(True)
                anthropic_key._models = AnthropicKey._models
                api = FakeAnthropic()
                if change == "switch on retry":
                    anthropic_key.models(urlopen_fn=api)
                    api.retired.add("claude-sonnet-6")
                    api.models = [("claude-sonnet-7", "2029-01-01")]

                def opener(request, timeout=None):
                    result = api(request, timeout)
                    if "/v1/models" in request.full_url:
                        if change == "disable":
                            anthropic_key.set_text_enabled(False)
                        elif change == "replace":
                            os.environ["ANTHROPIC_API_KEY"] = "sk-ant-replaced"
                            anthropic_key.set_text_enabled(True)
                        elif change == "connect":
                            self.plan.status.return_value = {"connected": True}
                        else:
                            openai_key.set_text_enabled(True)
                    return result

                with self.assertRaisesRegex(RuntimeError, "provider changed"):
                    self.ask(opener)
                self.assertEqual(len(api.sent), 1 if api.retired else 0)

    def test_model_list_401_disables_text_without_sending_a_message(self):
        anthropic_key.set_text_enabled(True)
        opener = mock.Mock(side_effect=HTTPError("models", 401, "Unauthorized", {}, None))
        with self.assertRaisesRegex(RuntimeError, "did not accept"):
            self.ask(opener)
        opener.assert_called_once()
        self.assertIn("/v1/models", opener.call_args.args[0].full_url)
        self.assertTrue(anthropic_key.key_status()["anthropic_key_rejected"])
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "")

    def test_interrupted_model_list_and_invalid_blocks_are_handled(self):
        with self.assertRaisesRegex(RuntimeError, "Could not reach"):
            anthropic_key.models(urlopen_fn=mock.Mock(side_effect=IncompleteRead(b"{")))
        anthropic_key.set_text_enabled(True)
        anthropic_key.models(urlopen_fn=FakeAnthropic())
        for content in ([None], [{"type": "text", "text": 1}], "bad"):
            body = json.dumps({"stop_reason": "end_turn", "content": content}).encode()
            opener = mock.Mock(return_value=io.BytesIO(body))
            with self.subTest(content=content), self.assertRaisesRegex(RuntimeError, "invalid response"):
                self.ask(opener)
            opener.assert_called_once()

    def test_failed_requests_explain_themselves_and_are_not_repeated(self):
        anthropic_key.set_text_enabled(True)
        for api, message in (
            (FakeAnthropic(stop_reason="refusal"), "declined"),
            (FakeAnthropic(stop_reason="max_tokens"), "too long"),
            (FakeAnthropic(error=(402, "billing_error")), "credit"),
            (FakeAnthropic(error=(400, "invalid_request_error")), "Details"),
            (FakeAnthropic(error=(401, "authentication_error")), "did not accept"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(RuntimeError, message):
                self.ask(api)
            self.assertEqual(len(api.sent), 1)
        self.assertTrue(anthropic_key.key_status()["anthropic_key_rejected"])
        self.assertEqual(openai_client.text_uses_api_key(self.plan), "")


if __name__ == "__main__":
    unittest.main()
