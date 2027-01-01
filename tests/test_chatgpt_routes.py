import http.client
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlparse

import server
from sprechly import config
from sprechly.api_keys import anthropic_key
from sprechly.chatgpt_auth import ChatGPTAuth, ChatGPTAuthError, COOKIE_NAME
from tests import test_chatgpt_auth as auth_tests


class ChatGPTRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        auth_tests.ChatGPTAuthTests.setUpClass()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "index.html").write_text("Sprechly")
        self.auth = ChatGPTAuth(self.root / "private-auth")
        self.logs = []
        self.patchers = [
            mock.patch.object(server, "ASSET_ROOT", self.root),
            mock.patch.object(server, "CHATGPT_AUTH_DIR", self.auth.directory),
            mock.patch.object(config, "OPENAI_KEY_PATH", self.root / "openai" / "api_key.json"),
            mock.patch.object(config, "ANTHROPIC_KEY_PATH", self.root / "anthropic" / "api_key.json"),
            mock.patch.object(anthropic_key, "_rejected_key_hash", ""),
            mock.patch.object(anthropic_key, "_models", ("", [])),
            mock.patch.object(server, "get_chatgpt_auth", return_value=self.auth),
            mock.patch.object(server, "list_saved_items", return_value=[]),
            mock.patch.object(server, "thorsten_model_status", return_value={"installed": False, "ready": False}),
            mock.patch.object(server.SprechlyHandler, "log_message", lambda _handler, message, *args: self.logs.append(message % args)),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.SprechlyHandler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.httpd.shutdown()
        self.thread.join(timeout=5)
        self.httpd.server_close()

    def request(self, method, path, payload=None, headers=None):
        request_headers = dict(headers or {})
        data = None
        if payload is not None:
            data = json.dumps(payload)
            request_headers.setdefault("Content-Type", "application/json")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(method, path, body=data, headers=request_headers)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def test_unconnected_status_and_loopback_bootstrap(self):
        status, headers, raw = self.request("GET", "/api/chatgpt/status")
        self.assertEqual(status, 200)
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertFalse(json.loads(raw)["ready"])
        status, _, raw = self.request("POST", "/api/chatgpt/connect", {})
        self.assertEqual(status, 200)
        link = urlparse(json.loads(raw)["sign_in_url"])
        self.assertEqual(link.netloc, f"127.0.0.1:{self.port}")
        status, headers, _ = self.request("GET", f"{link.path}?{link.query}")
        self.assertEqual(status, 302)
        self.assertTrue(headers["Location"].startswith("https://auth.openai.com/"))
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", headers["Set-Cookie"])
        self.assertEqual(self.request("GET", f"{link.path}?{link.query}")[0], 400)
        self.assertNotIn(link.query.split("=")[1], " ".join(self.logs))
        self.assertTrue(json.loads(self.request("GET", "/api/chatgpt/status")[2])["pending"])
        status, _, raw = self.request("POST", "/api/chatgpt/cancel", {})
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(raw)["pending"])

    def test_host_origin_content_type_and_cross_site_requests_are_rejected(self):
        for headers in (
            {"Host": f"evil.test:{self.port}"},
            {"Origin": "https://evil.test"},
            {"Content-Type": "text/plain"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Sec-Fetch-Site": "same-site"},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("POST", "/api/chatgpt/connect", {}, headers)[0], 403)
                self.assertEqual(self.request("POST", "/api/openai-key/text", {"enabled": True}, headers)[0], 403)
        self.assertFalse(self.auth.path.exists())

    def test_callback_rejects_mismatched_cookie_without_logging_code(self):
        _, _, raw = self.request("POST", "/api/chatgpt/connect", {})
        link = urlparse(json.loads(raw)["sign_in_url"])
        _, headers, _ = self.request("GET", f"{link.path}?{link.query}")
        state = parse_qs(urlparse(headers["Location"]).query)["state"][0]
        query = urlencode({"state": state, "code": "secret-callback-code", "client_id": "oaiapp_test"})
        status, headers, body = self.request("GET", f"/auth/chatgpt/callback?{query}")
        self.assertEqual(status, 400)
        self.assertIn(b"could not be verified", body)
        self.assertNotIn("secret-callback-code", " ".join(self.logs))
        self.assertIn("Max-Age=0", headers["Set-Cookie"])

    def test_the_sign_in_window_speaks_the_language_of_the_browser(self):
        path = "/auth/chatgpt/callback?" + urlencode({"state": "x", "code": "y"})
        for language, expected, unexpected in (
            ("de-CH,de;q=0.9,en;q=0.8", "Die Anmeldung hat nicht geklappt", "Return to Sprechly"),
            ("en-US,en;q=0.9,de;q=0.8", "ChatGPT connection", "Anmeldung"),
        ):
            with self.subTest(language=language):
                body = self.request("GET", path, headers={"Accept-Language": language})[2].decode("utf-8")
                self.assertIn(expected, body)
                self.assertNotIn(unexpected, body)

    def test_connect_reuses_registration_after_callback_exchange_failure(self):
        _, _, raw = self.request("POST", "/api/chatgpt/connect", {})
        link = urlparse(json.loads(raw)["sign_in_url"])
        _, headers, _ = self.request("GET", f"{link.path}?{link.query}")
        original = parse_qs(urlparse(headers["Location"]).query)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        query = urlencode({"state": original["state"][0], "code": "failed-code", "client_id": "oaiapp_retry"})
        with mock.patch.object(self.auth, "_form", side_effect=ChatGPTAuthError("Exchange failed")):
            status, _, _ = self.request("GET", "/auth/chatgpt/callback?" + query, headers={"Cookie": cookie})
        self.assertEqual(status, 400)
        _, _, raw = self.request("GET", "/api/chatgpt/status")
        self.assertFalse(json.loads(raw)["ready"])
        self.assertEqual(json.loads(raw)["accounts"], [])
        _, _, raw = self.request("POST", "/api/chatgpt/connect", {})
        retry_link = urlparse(json.loads(raw)["sign_in_url"])
        _, headers, _ = self.request("GET", f"{retry_link.path}?{retry_link.query}")
        retry = parse_qs(urlparse(headers["Location"]).query)
        self.assertEqual(retry["client_id"], ["oaiapp_retry"])
        self.assertNotIn("agent_name_hint", retry)
        for field in ("state", "nonce", "code_challenge"):
            self.assertNotEqual(retry[field], original[field])

    def test_round_trip_callback_models_and_text_request_share_subscription(self):
        # Reuse the fake issuer and genuine signed JWT from the auth unit tests.
        fixture = auth_tests.ChatGPTAuthTests("test_dynamic_registration_and_protected_storage")
        fixture.key = auth_tests.ChatGPTAuthTests.key
        fixture.jwk = auth_tests.ChatGPTAuthTests.jwk
        fixture.calls = []
        fixture.auth = self.auth
        fixture.subject = "user-one"
        self.auth.urlopen = fixture.urlopen
        query, cookie, _ = fixture.prepare_login()
        status, _, _ = self.request("GET", "/auth/chatgpt/callback?" + urlencode(query), headers={"Cookie": f"{COOKIE_NAME}={cookie}"})
        self.assertEqual(status, 200)
        status, _, raw = self.request("GET", "/api/chatgpt/models")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["model"], "available")
        self.assertEqual(self.request("POST", "/api/chatgpt/model", {"model": "hidden"})[0], 400)
        self.assertEqual(self.request("POST", "/api/chatgpt/model", {"model": "second"})[0], 200)
        _, _, raw = self.request("GET", "/api/status")
        self.assertTrue(json.loads(raw)["ai_ready"])
        stream = b'data: {"type":"response.completed","response":{"status":"completed","output_text":"### Wort\\nMeaning"}}\n\n'
        import io
        with mock.patch.object(server, "urlopen", return_value=io.BytesIO(stream)) as opener:
            result = server.call_responses_text("German tutor", "Explain Wort")
        self.assertIn("Meaning", result)
        self.assertEqual(opener.call_args.args[0].get_header("Authorization"), "Bearer first-access")

    def test_credential_directory_encoded_paths_head_and_symlink_alias_are_private(self):
        self.auth.start_login(self.port)
        (self.root / "alias").symlink_to(self.auth.directory, target_is_directory=True)
        for path in ("/private-auth", "/private-auth/", "/private-auth/accounts.json", "/%70rivate-auth/accounts.json", "/alias/accounts.json", "/alias/session.lock"):
            for method in ("GET", "HEAD"):
                with self.subTest(path=path, method=method):
                    self.assertEqual(self.request(method, path)[0], 404)
        self.assertEqual(self.request("GET", "/")[0], 200)

    @mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""})
    def test_legacy_tts_key_needs_explicit_text_consent_and_can_revoke_it(self):
        config.OPENAI_KEY_PATH.parent.mkdir()
        config.OPENAI_KEY_PATH.write_text('{"api_key":"sk-legacy"}')
        route = "/api/openai-key/text"
        for invalid in (None, 1, "true", []):
            self.assertEqual(self.request("POST", route, {"enabled": invalid})[0], 400)
        with mock.patch.object(server, "urlopen") as opener:
            for enabled in (None, True, False):
                if enabled is not None:
                    status, _, raw = self.request("POST", route, {"enabled": enabled})
                    self.assertEqual(status, 200)
                    self.assertNotIn(b"sk-legacy", raw)
                    self.assertIs(json.loads(raw)["api_key_text_enabled"], enabled)
                state = json.loads(self.request("GET", "/api/status")[2])
                self.assertTrue(state["api_key_present"])
                self.assertEqual(state["ai_ready"], bool(enabled))
                self.assertEqual(state["ai_provider"], "api_key" if enabled else "chatgpt")
                if enabled:
                    opener.return_value = io.BytesIO(b'{"status":"completed","output_text":"House"}')
                    self.assertEqual(server.call_responses_text("Tutor", "Haus"), "House")
                    opener.assert_called_once()
                    opener.reset_mock()
                else:
                    with self.assertRaises(RuntimeError):
                        server.call_responses_text("Tutor", "Haus")
                    opener.assert_not_called()
        self.assertEqual(server.require_api_key(), "sk-legacy")

    @mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": ""})
    def test_anthropic_key_routes_save_choose_and_hide_the_key(self):
        def anthropic(request, timeout=None):
            return io.BytesIO(b'{"data":[{"id":"claude-sonnet-6","display_name":"Claude Sonnet 6","created_at":"2028"}]}')

        self.assertEqual(self.request("POST", "/api/anthropic-key/text", {"enabled": True})[0], 400)
        with mock.patch.object(anthropic_key, "check_api_key", side_effect=lambda key, **_: anthropic(None).read()):
            replies = [
                self.request("POST", "/api/anthropic-key", {"api_key": "sk-ant-secret-1234"}),
                self.request("POST", "/api/anthropic-key/text", {"enabled": True}),
                self.request("POST", "/api/anthropic-key/model", {"model": "claude-sonnet-6"}),
                self.request("GET", "/api/anthropic-key/models"),
                self.request("GET", "/api/status"),
            ]
            self.assertEqual(self.request("POST", "/api/anthropic-key/model", {"model": "gone"})[0], 400)
        for status, _, raw in replies:
            self.assertEqual(status, 200)
            self.assertNotIn(b"sk-ant-secret", raw)
        self.assertEqual(json.loads(replies[3][2])["model"], "claude-sonnet-6")
        self.assertEqual(json.loads(replies[4][2])["ai_provider"], "anthropic_key")
        self.assertEqual(self.request("GET", "/anthropic/api_key.json")[0], 404)
        with mock.patch.object(anthropic_key, "check_api_key", side_effect=RuntimeError("offline")):
            status, _, raw = self.request("GET", "/api/anthropic-key/models")
            self.assertEqual((status, json.loads(raw)), (200, {
                "models": [], "model": "claude-sonnet-6", "active_model": "claude-sonnet-6"}))
        with mock.patch.object(anthropic_key, "check_api_key", return_value=b""):
            restricted = json.loads(self.request("GET", "/api/anthropic-key/models")[2])
            self.assertEqual(restricted["models"], [])
            self.assertEqual(restricted["active_model"], "claude-sonnet-6")
            self.assertEqual(self.request("POST", "/api/anthropic-key/model", {"model": ""})[0], 200)
            automatic = json.loads(self.request("GET", "/api/anthropic-key/models")[2])
            self.assertEqual(automatic["active_model"], config.ANTHROPIC_TEXT_MODEL)
        with mock.patch.object(anthropic_key, "check_api_key", side_effect=ValueError("Invalid key")):
            self.assertEqual(self.request("GET", "/api/anthropic-key/models")[0], 502)
        rejected = json.loads(self.request("GET", "/api/status")[2])
        self.assertTrue(rejected["anthropic_key_rejected"])
        self.assertFalse(rejected["ai_ready"])
        self.assertEqual(self.request("POST", "/api/anthropic-key/delete", {})[0], 200)
        self.assertFalse(json.loads(self.request("GET", "/api/status")[2])["ai_ready"])

    def test_openai_key_directory_and_temporary_writes_are_private(self):
        directory = config.OPENAI_KEY_PATH.parent
        directory.mkdir()
        config.OPENAI_KEY_PATH.write_text("{}")
        (directory / "api_key.test.tmp").write_text("{}")
        (self.root / "alias").symlink_to(directory, target_is_directory=True)
        for path in ("/openai/", "/openai/api_key.json", "/alias/api_key.json", "/openai/api_key.test.tmp"):
            for method in ("GET", "HEAD"):
                with self.subTest(path=path, method=method):
                    self.assertEqual(self.request(method, path)[0], 404)

    def test_credential_directory_stays_private_after_its_symlink_is_repointed(self):
        link = self.root / "auth-link"
        for name in ("store-a", "store-b"):
            (self.root / name).mkdir()
            (self.root / name / "accounts.json").write_text('{"refresh_token": "secret"}')
        link.symlink_to(self.root / "store-a", target_is_directory=True)
        with mock.patch.object(server, "CHATGPT_AUTH_DIR", link):
            self.assertEqual(self.request("GET", "/store-a/accounts.json")[0], 404)
            link.unlink()
            link.symlink_to(self.root / "store-b", target_is_directory=True)
            self.assertEqual(self.request("GET", "/store-b/accounts.json")[0], 404)

    def test_dot_paths_are_never_served(self):
        # Credentials left in a checkout's .data after SPRECHLY_DATA_DIR moves.
        stale = self.root / ".data" / "chatgpt"
        stale.mkdir(parents=True)
        (stale / "accounts.json").write_text('{"refresh_token": "old"}')
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[core]")
        (self.root / "data-alias").symlink_to(self.root / ".data", target_is_directory=True)
        for path in ("/.data/chatgpt/accounts.json", "/%2Edata/chatgpt/accounts.json",
                     "/.git/config", "/data-alias/chatgpt/accounts.json", "/.data/"):
            for method in ("GET", "HEAD"):
                with self.subTest(path=path, method=method):
                    self.assertEqual(self.request(method, path)[0], 404)
        self.assertEqual(self.request("GET", "/index.html")[0], 200)


if __name__ == "__main__":
    unittest.main()
