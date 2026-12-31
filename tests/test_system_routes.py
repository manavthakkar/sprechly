import os
import tempfile
import unittest
from http import HTTPStatus
from pathlib import Path
from unittest import mock

from sprechly import config
from sprechly.routes import request_guard, system_routes


class FakeApp:
    CACHE_DIR = Path("/tmp/cache")
    VOICE_PREVIEW_DIR = Path("/tmp/voice-previews")
    LIBRARY_DIR = Path("/tmp/library")
    STATS_PATH = Path("/tmp/stats.json")
    SUPPORTED_VOICE_OPTIONS = ["alloy", "echo"]
    RETIRED_VOICE_OPTIONS = ["nova"]
    DEFAULT_VOICE_NAME = "alloy"
    DEFAULT_THORSTEN_VOICE_OPTIONS = ["thorsten-low", "thorsten-medium", "thorsten-high"]
    THORSTEN_VOICE_OPTIONS = ["thorsten-medium", "thorsten-high"]
    DEFAULT_THORSTEN_VOICE_NAME = "thorsten-high"
    DEFAULT_VOICE_INSTRUCTIONS = "Speak clearly."
    VOICE_PREVIEW_TEMPLATE = "Hallo, Ich bin {voice_name}"

    def __init__(self, preview_error=None):
        self.preview_error = preview_error

    def list_saved_items(self):
        return [{"slug": "one"}, {"slug": "two"}]

    def get_chatgpt_auth(self):
        return self

    def status(self):
        return {"ready": False, "connected": False}

    def build_voice_preview_urls(self):
        if self.preview_error:
            raise RuntimeError(self.preview_error)
        return {"alloy": "/assets/voice-previews/alloy.mp3"}

    def local_provider_status(self):
        return {"ready": True, "voice_options": self.THORSTEN_VOICE_OPTIONS}

    def thorsten_model_status(self, voice):
        return {"voice": voice, "ready": True}

    def default_ready_thorsten_voice(self):
        ready = [voice for voice in self.THORSTEN_VOICE_OPTIONS if self.thorsten_model_status(voice)["ready"]]
        return self.DEFAULT_THORSTEN_VOICE_NAME if self.DEFAULT_THORSTEN_VOICE_NAME in ready or not ready else ready[0]

    def install_local_provider_voice(self, voice, part=""):
        self.install_part = part
        if voice == "bad":
            raise RuntimeError("install failed")
        if voice == "download-error":
            raise OSError("download failed")
        return {"ready": True, "selected": voice}


class FakeServer:
    server_address = ("127.0.0.1", 8000)


class FakeHandler:
    def __init__(self, app=None):
        self.app = app or FakeApp()
        self.responses = []

    def respond_json(self, status, payload):
        self.responses.append((status, payload))


class LocalFakeHandler(FakeHandler):
    server = FakeServer()
    client_address = ("127.0.0.1", 50000)
    headers = {"Host": "127.0.0.1:8000", "Content-Type": "application/json"}


class SystemRoutesTests(unittest.TestCase):
    def setUp(self):
        # A key saved in this checkout must not leak into the "no key" cases.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        for patcher in (
            mock.patch.object(config, "OPENAI_KEY_PATH", root / "openai" / "api_key.json"),
            mock.patch.object(config, "ANTHROPIC_KEY_PATH", root / "anthropic" / "api_key.json"),
            mock.patch.dict(os.environ, OPENAI_API_KEY="", ANTHROPIC_API_KEY=""),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_status_reports_whether_the_page_may_use_loopback_only_actions(self):
        cases = {
            "this computer": (("127.0.0.1", 50000), "127.0.0.1:8000", True),
            "localhost name": (("127.0.0.1", 50000), "localhost:8000", True),
            "over the LAN": (("192.168.1.20", 50000), "192.168.1.5:8000", False),
        }
        for label, (client_address, host, expected) in cases.items():
            with self.subTest(label):
                handler = FakeHandler()
                handler.headers = {"Host": host}
                handler.server = FakeServer()
                handler.client_address = client_address

                system_routes.handle_status_request(handler)

                self.assertIs(handler.responses[0][1]["local_app_request"], expected)

    def test_docker_peer_must_be_explicit_and_still_needs_the_local_page(self):
        handler = LocalFakeHandler()
        handler.client_address = ("172.17.0.1", 50000)
        handler.headers = {**handler.headers, "Origin": "http://127.0.0.1:8000"}
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(request_guard.is_local_app_request(handler, mutation=True))
            os.environ["SPRECHLY_LOCAL_PEER"] = "172.17.0.1"
            self.assertTrue(request_guard.is_local_app_request(handler, mutation=True))
            for headers in (
                {"Host": "example.org:8000", "Origin": "http://example.org:8000"},
                {"Host": "localhost:8001", "Origin": "http://localhost:8001"},
                {"Origin": "http://example.org"},
                {"Sec-Fetch-Site": "cross-site"},
            ):
                with self.subTest(headers=headers), mock.patch.dict(handler.headers, headers):
                    self.assertFalse(request_guard.is_local_app_request(handler, mutation=True))
            handler.client_address = ("172.17.0.2", 50000)
            handler.headers["X-Forwarded-For"] = "172.17.0.1"
            self.assertFalse(request_guard.is_local_app_request(handler, mutation=True))

    def test_status_response_uses_runtime_app_values(self):
        handler = FakeHandler()

        with mock.patch.dict(os.environ, {}, clear=True):
            system_routes.handle_status_request(handler)

        self.assertEqual(len(handler.responses), 1)
        status, payload = handler.responses[0]
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(payload["ready"])
        self.assertFalse(payload["api_key_present"])
        self.assertEqual(payload["cache_dir"], str(Path("/tmp/cache")))
        self.assertEqual(payload["voice_preview_dir"], str(Path("/tmp/voice-previews")))
        self.assertEqual(payload["library_dir"], str(Path("/tmp/library")))
        self.assertEqual(payload["stats_path"], str(Path("/tmp/stats.json")))
        self.assertEqual(payload["saved_count"], 2)
        self.assertEqual(payload["voice_options"], ["alloy", "echo"])
        self.assertEqual(payload["retired_voice_options"], ["nova"])
        self.assertEqual(payload["default_voice"], "alloy")
        self.assertEqual(payload["thorsten_voice_options"], ["thorsten-medium", "thorsten-high"])
        self.assertEqual(payload["default_thorsten_voice"], "thorsten-high")
        self.assertEqual(payload["vocab_review_audio_voice"], "thorsten-high")
        self.assertTrue(payload["vocab_review_audio_ready"])
        self.assertEqual(payload["default_voice_prompt"], "Speak clearly.")
        self.assertIn("warning", payload)

    def test_status_response_reports_review_audio_not_ready_when_thorsten_missing(self):
        class MissingReviewAudioApp(FakeApp):
            def thorsten_model_status(self, voice):
                return {"voice": voice, "ready": False}

        handler = FakeHandler(MissingReviewAudioApp())

        with mock.patch.dict(os.environ, {}, clear=True):
            system_routes.handle_status_request(handler)

        _status, payload = handler.responses[0]
        self.assertEqual(payload["vocab_review_audio_voice"], "thorsten-high")
        self.assertFalse(payload["vocab_review_audio_ready"])

    def test_status_response_reports_the_installed_voice_when_the_default_is_missing(self):
        class MediumOnlyApp(FakeApp):
            def thorsten_model_status(self, voice):
                return {"voice": voice, "ready": voice == "thorsten-medium"}

        handler = FakeHandler(MediumOnlyApp())
        with mock.patch.dict(os.environ, {}, clear=True):
            system_routes.handle_status_request(handler)

        _status, payload = handler.responses[0]
        self.assertEqual(payload["vocab_review_audio_voice"], "thorsten-medium")
        self.assertTrue(payload["vocab_review_audio_ready"])

    def key_only_status(self, *, local=True, plan=None, rejected=False, enabled=True):
        handler = FakeHandler()
        if plan is not None:
            handler.app.status = lambda: plan
        with (
            mock.patch.dict(os.environ, {"OPENAI_API_KEY": "secret"}, clear=True),
            mock.patch.object(system_routes, "is_local_app_request", return_value=local),
            mock.patch.object(system_routes.openai_key, "text_enabled", return_value=enabled),
            mock.patch.object(system_routes.openai_key, "_rejected_key_hash",
                              system_routes.openai_key._hash("secret") if rejected else ""),
        ):
            system_routes.handle_status_request(handler)
        return handler.responses[0][1]

    def test_api_key_needs_opt_in_for_text(self):
        payload = self.key_only_status(enabled=False)
        self.assertTrue(payload["api_key_present"])
        self.assertFalse(payload["ai_ready"])
        self.assertIn("Use my API key for AI features", payload["warning"])

        payload = self.key_only_status()
        self.assertTrue(payload["api_key_present"])
        self.assertTrue(payload["ai_ready"])
        self.assertEqual(payload["ai_provider"], "api_key")
        self.assertFalse(payload["chatgpt_connected"])
        self.assertNotIn("warning", payload)

    def test_api_key_is_not_offered_while_a_plan_needs_attention(self):
        payload = self.key_only_status(plan={"ready": False, "connected": True})
        self.assertFalse(payload["ai_ready"])
        self.assertEqual(payload["ai_provider"], "chatgpt")

    def test_unreadable_connection_does_not_enable_billed_text(self):
        with mock.patch.object(FakeApp, "status", side_effect=RuntimeError("Could not read")):
            payload = self.key_only_status()
        self.assertTrue(payload["api_key_present"])
        self.assertFalse(payload["ai_ready"])
        self.assertEqual(payload["ai_provider"], "chatgpt")
        self.assertIn("Could not read", payload["warning"])

    def test_rejected_api_key_does_not_enable_text_features(self):
        payload = self.key_only_status(rejected=True)
        self.assertFalse(payload["ai_ready"])
        self.assertIn("warning", payload)

    def test_api_key_is_not_offered_to_other_devices(self):
        payload = self.key_only_status(local=False)
        self.assertFalse(payload["ai_ready"])
        self.assertEqual(payload["ai_provider"], "chatgpt")

    def test_vocab_meaning_refuses_other_devices_when_only_the_key_would_pay(self):
        from sprechly.routes import vocab_routes

        handler = FakeHandler()
        handler.read_json_body = mock.Mock(side_effect=AssertionError("must refuse before reading"))
        with (
            mock.patch.dict(os.environ, {"OPENAI_API_KEY": "secret"}, clear=True),
            mock.patch.object(request_guard, "is_local_app_request", return_value=False),
            mock.patch.object(system_routes.openai_key, "text_enabled", return_value=True),
        ):
            vocab_routes.handle_vocab_meaning_request(handler)
        self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)

    def test_no_plan_and_no_key_asks_for_either(self):
        handler = FakeHandler()

        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(system_routes, "is_local_app_request", return_value=True):
            system_routes.handle_status_request(handler)

        _status, payload = handler.responses[0]
        self.assertFalse(payload["ai_ready"])
        self.assertIn("Use my API key for AI features", payload["warning"])

    def test_subscription_enables_text_features_without_an_api_key(self):
        handler = FakeHandler()
        handler.app.status = lambda: {"ready": True, "connected": True}
        with mock.patch.dict(os.environ, {}, clear=True):
            system_routes.handle_status_request(handler)
        _status, payload = handler.responses[0]
        self.assertTrue(payload["ai_ready"])
        self.assertEqual(payload["ai_provider"], "chatgpt")
        self.assertTrue(payload["chatgpt_connected"])
        self.assertFalse(payload["api_key_present"])
        self.assertIn("OpenAI API key", payload["warning"])

    def test_status_hides_the_key_ending_from_other_devices(self):
        for local, expected in ((True, "1234"), (False, "")):
            with self.subTest(local=local):
                handler = FakeHandler()
                with (
                    mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-env-key-1234"}, clear=True),
                    mock.patch.object(system_routes, "is_local_app_request", return_value=local),
                ):
                    system_routes.handle_status_request(handler)
                self.assertEqual(handler.responses[0][1]["api_key_hint"], expected)

    def test_status_omits_warning_with_subscription_and_api_key(self):
        handler = FakeHandler()
        handler.app.status = lambda: {"ready": True, "connected": True}
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "secret"}, clear=True):
            system_routes.handle_status_request(handler)
        _status, payload = handler.responses[0]
        self.assertNotIn("warning", payload)

    def test_voice_previews_response_uses_runtime_app_values(self):
        handler = FakeHandler()

        system_routes.handle_voice_previews_request(handler)

        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "preview_text_template": "Hallo, Ich bin {voice_name}",
                        "preview_urls": {"alloy": "/assets/voice-previews/alloy.mp3"},
                    },
                )
            ],
        )

    def test_voice_previews_response_reports_generation_errors(self):
        handler = FakeHandler(FakeApp(preview_error="preview failed"))

        system_routes.handle_voice_previews_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "preview failed"})])

    def test_local_provider_status_response_uses_runtime_app(self):
        handler = FakeHandler()

        system_routes.handle_local_provider_status_request(handler)

        self.assertEqual(
            handler.responses,
            [(HTTPStatus.OK, {"ready": True, "voice_options": ["thorsten-medium", "thorsten-high"]})],
        )

    def test_local_provider_install_response_returns_status_or_gateway_error(self):
        handler = LocalFakeHandler()
        handler.read_json_body = lambda: ({"voice": "thorsten-high"}, None)

        system_routes.handle_local_provider_install_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.OK, {"ready": True, "selected": "thorsten-high"})])
        self.assertEqual(handler.app.install_part, "")

        for part, status in (("translation", HTTPStatus.OK), ("other", HTTPStatus.BAD_REQUEST)):
            part_handler = LocalFakeHandler()
            part_handler.read_json_body = lambda: ({"voice": "thorsten-high", "part": part}, None)
            system_routes.handle_local_provider_install_request(part_handler)
            self.assertEqual(part_handler.responses[0][0], status)

        error_handler = LocalFakeHandler()
        error_handler.read_json_body = lambda: ({"voice": "bad"}, None)

        system_routes.handle_local_provider_install_request(error_handler)

        self.assertEqual(error_handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "install failed"})])

        download_error_handler = LocalFakeHandler()
        download_error_handler.read_json_body = lambda: ({"voice": "download-error"}, None)

        system_routes.handle_local_provider_install_request(download_error_handler)

        self.assertEqual(download_error_handler.responses, [(HTTPStatus.BAD_GATEWAY, {"error": "download failed"})])

    def test_local_provider_install_rejects_non_objects_and_invalid_parts(self):
        for body in (None, [], False, {"part": None}, {"part": False}, {"part": 0}, {"part": []}, {"part": {}}):
            with self.subTest(body=body):
                handler = LocalFakeHandler()
                handler.read_json_body = lambda: (body, None)
                handler.app.install_local_provider_voice = mock.Mock()
                system_routes.handle_local_provider_install_request(handler)
                self.assertEqual(handler.responses[0][0], HTTPStatus.BAD_REQUEST)
                handler.app.install_local_provider_voice.assert_not_called()

    def test_local_provider_install_refuses_other_sites_and_devices(self):
        json_headers = LocalFakeHandler.headers
        cases = {
            "plain text from another site": ("127.0.0.1", {"Host": "127.0.0.1:8000", "Content-Type": "text/plain"}),
            "another origin": ("127.0.0.1", {**json_headers, "Origin": "https://example.test"}),
            "another device": ("192.168.1.20", json_headers),
        }
        for label, (address, headers) in cases.items():
            with self.subTest(label):
                handler = LocalFakeHandler()
                handler.client_address = (address, 50000)
                handler.headers = headers
                handler.read_json_body = mock.Mock(side_effect=AssertionError("must refuse before reading"))
                system_routes.handle_local_provider_install_request(handler)
                self.assertEqual(handler.responses[0][0], HTTPStatus.FORBIDDEN)


if __name__ == "__main__":
    unittest.main()
