import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

from sprechly import config, openai_client
from sprechly.api_keys import openai_key
from sprechly.routes import system_routes


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def accepting_urlopen(request, timeout=None):
    accepting_urlopen.request = request
    return FakeResponse(b"{}")


def rejecting_urlopen(request, timeout=None):
    raise HTTPError(request.full_url, 401, "Unauthorized", {}, None)


def offline_urlopen(request, timeout=None):
    raise URLError("offline")


class IsolatedKeyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.path = root / "openai" / "api_key.json"
        for patcher in (
            mock.patch.object(config, "OPENAI_KEY_PATH", self.path),
            mock.patch.object(config, "ANTHROPIC_KEY_PATH", root / "anthropic" / "api_key.json"),
            mock.patch.dict(os.environ, {}, clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)


class OpenAiKeyTests(IsolatedKeyTests):
    def test_windows_retries_removing_a_key_that_is_being_read(self):
        openai_key.save_api_key("sk-good", urlopen_fn=accepting_urlopen)
        openai_key.set_text_enabled(True)
        real_unlink = Path.unlink
        refused = set()

        def busy_once(path, *args, **kwargs):
            if path not in refused:
                refused.add(path)
                raise PermissionError(13, "The file is in use")
            real_unlink(path, *args, **kwargs)

        with mock.patch("sprechly.file_storage.os") as fake_os, mock.patch("sprechly.file_storage.time.sleep"), \
                mock.patch.object(Path, "unlink", busy_once):
            fake_os.name = "nt"
            openai_key.remove_api_key()
        self.assertEqual(refused, {self.path, self.path.with_name("text_key.sha256")})
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_saved_key_is_private_checked_and_removable(self):
        self.assertEqual(openai_key.api_key_source(), "")
        openai_key.save_api_key("  sk-good  ", urlopen_fn=accepting_urlopen)
        self.assertEqual(accepting_urlopen.request.get_header("Authorization"), "Bearer sk-good")
        if os.name != "nt":  # Windows has no Unix modes; the folder under %LOCALAPPDATA% is private.
            self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(openai_key.api_key(), "sk-good")
        self.assertEqual(openai_key.api_key_source(), "saved")
        openai_key.remove_api_key()
        openai_key.remove_api_key()
        self.assertEqual(openai_key.api_key(), "")

    def test_environment_key_wins_over_saved_key(self):
        openai_key.save_api_key("sk-saved", urlopen_fn=accepting_urlopen)
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-env"}):
            self.assertEqual(openai_key.api_key(), "sk-env")
            self.assertEqual(openai_key.api_key_source(), "environment")

    def test_text_opt_in_is_private_and_specific_to_the_active_key(self):
        openai_key.save_api_key("sk-saved", urlopen_fn=accepting_urlopen)
        self.assertFalse(openai_key.key_status()["api_key_text_enabled"])
        openai_key.set_text_enabled(True)
        self.assertTrue(openai_key.key_status()["api_key_text_enabled"])
        path = self.path.with_name("text_key.sha256")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertNotIn("sk-saved", path.read_text())
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-env"}):
            self.assertFalse(openai_key.key_status()["api_key_text_enabled"])
            openai_key.set_text_enabled(True)
            self.assertTrue(openai_key.key_status()["api_key_text_enabled"])
            self.assertNotIn("sk-env", path.read_text() + self.path.read_text())
        self.assertFalse(openai_key.key_status()["api_key_text_enabled"])
        openai_key.set_text_enabled(True)
        openai_key.save_api_key("sk-new", urlopen_fn=accepting_urlopen)
        self.assertFalse(openai_key.key_status()["api_key_text_enabled"])
        openai_key.set_text_enabled(True)
        openai_key.remove_api_key()
        self.assertFalse(path.exists())

    def test_unreadable_consent_and_key_change_before_send_block_text_only(self):
        openai_key.save_api_key("sk-saved", urlopen_fn=accepting_urlopen)
        self.path.with_name("text_key.sha256").write_bytes(b"\xff")
        self.assertFalse(openai_key.key_status()["api_key_text_enabled"])
        self.assertEqual(openai_client.require_api_key(), "sk-saved")
        openai_key.set_text_enabled(True)
        auth = mock.Mock()
        auth.status.return_value = {"connected": False}
        opener = mock.Mock()
        with self.assertRaisesRegex(RuntimeError, "changed"):
            openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth,
                                    require_api_key_fn=lambda: "sk-new", urlopen_fn=opener)
        opener.assert_not_called()

    def test_plan_reconnecting_during_key_lookup_blocks_billed_text(self):
        openai_key.save_api_key("sk-saved", urlopen_fn=accepting_urlopen)
        openai_key.set_text_enabled(True)
        auth = mock.Mock()
        auth.status.return_value = {"connected": False}
        opener = mock.Mock(return_value=FakeResponse(b'{"status": "completed"}'))

        def reconnect():
            auth.status.return_value = {"connected": True}
            return openai_key.api_key()

        with self.assertRaisesRegex(RuntimeError, "provider changed"):
            openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth,
                                    require_api_key_fn=reconnect, urlopen_fn=opener)
        opener.assert_not_called()

    def test_missing_or_rejected_key_cannot_enable_text(self):
        with self.assertRaises(ValueError):
            openai_key.set_text_enabled(True)
        openai_key.save_api_key("sk-saved", urlopen_fn=accepting_urlopen)
        with mock.patch.object(openai_key, "_rejected_key_hash", openai_key._hash("sk-saved")):
            with self.assertRaises(ValueError):
                openai_key.set_text_enabled(True)
            openai_key.set_text_enabled(False)

    def test_rejected_blank_or_unreachable_keys_are_not_saved(self):
        with self.assertRaisesRegex(ValueError, "did not accept"):
            openai_key.save_api_key("sk-bad", urlopen_fn=rejecting_urlopen)
        for bad in ["", "   ", "sk with space", "x" * 600, None]:
            with self.assertRaises(ValueError):
                openai_key.save_api_key(bad, urlopen_fn=accepting_urlopen)
        with self.assertRaisesRegex(RuntimeError, "Could not reach"):
            openai_key.save_api_key("sk-good", urlopen_fn=offline_urlopen)
        self.assertFalse(self.path.exists())

    def test_key_rejected_during_use_is_reported_until_replaced(self):
        self.addCleanup(openai_key.mark_rejected, "")
        openai_key.save_api_key("sk-saved-key-1234", urlopen_fn=accepting_urlopen)
        self.assertEqual(openai_key.key_status()["api_key_hint"], "1234")

        def unauthorized(request, timeout=None):
            raise HTTPError(request.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error": {"code": "invalid_api_key"}}'))

        with self.assertRaisesRegex(RuntimeError, "did not accept your API key"):
            openai_client.post_json("https://api.openai.com/v1/audio/speech", {}, urlopen_fn=unauthorized)
        self.assertTrue(openai_key.key_status()["api_key_rejected"])

        openai_key.save_api_key("sk-other-key-5678", urlopen_fn=accepting_urlopen)
        self.assertFalse(openai_key.key_status()["api_key_rejected"])
        # Saving the same key again after OpenAI accepts it clears the flag too.
        openai_key.mark_rejected("sk-other-key-5678")
        openai_key.save_api_key("sk-other-key-5678", urlopen_fn=accepting_urlopen)
        self.assertFalse(openai_key.key_status()["api_key_rejected"])

    def test_restricted_key_without_model_list_permission_is_saved(self):
        def forbidden(request, timeout=None):
            raise HTTPError(request.full_url, 403, "Forbidden", {}, None)

        openai_key.save_api_key("sk-restricted", urlopen_fn=forbidden)
        self.assertEqual(openai_key.api_key(), "sk-restricted")

    def test_rejected_environment_key_points_to_the_variable(self):
        self.addCleanup(openai_key.mark_rejected, "")
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-env-key"}):
            message = openai_client.openai_api_error(401, "", "sk-env-key")
        self.assertIn("OPENAI_API_KEY", message)
        self.assertNotIn("settings", message)

    def test_api_errors_become_readable_messages(self):
        quota = '{"error": {"type": "insufficient_quota", "message": "You exceeded your quota."}}'
        self.assertIn("no credit left", openai_client.openai_api_error(429, quota, "sk-x"))
        self.assertEqual(openai_client.openai_api_error(400, '{"error": {"message": "Bad voice."}}', "sk-x"), "Bad voice.")
        self.assertEqual(openai_client.openai_api_error(500, "plain text", "sk-x"), "plain text")
        self.assertFalse(openai_key.key_status()["api_key_rejected"])

    def test_unreadable_file_counts_as_no_key(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("not json", encoding="utf-8")
        self.assertEqual(openai_key.api_key(), "")


class FakeHandler:
    def __init__(self, payload):
        self.payload = payload
        self.responses = []

    def read_json_body(self):
        return self.payload, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))


class OpenAiKeyRouteTests(IsolatedKeyTests):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(system_routes, "require_local_app_request", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_save_reports_source_but_never_the_key(self):
        handler = FakeHandler({"api_key": "sk-good"})
        with mock.patch.object(openai_key, "check_api_key"):
            system_routes.handle_openai_key_request(handler, "/api/openai-key")
        status, payload = handler.responses[0]
        self.assertEqual(status, 200)
        self.assertEqual(payload["api_key_source"], "saved")
        self.assertTrue(payload["api_key_present"])
        self.assertNotIn("sk-good", json.dumps(payload))

        handler = FakeHandler({})
        system_routes.handle_openai_key_request(handler, "/api/openai-key/delete")
        self.assertEqual(handler.responses[0][1]["api_key_present"], False)

    def test_rejected_key_is_a_bad_request(self):
        handler = FakeHandler({"api_key": "sk-bad"})
        with mock.patch.object(openai_key, "check_api_key", side_effect=ValueError("OpenAI did not accept this API key.")):
            system_routes.handle_openai_key_request(handler, "/api/openai-key")
        self.assertEqual(handler.responses[0][0], 400)
        self.assertFalse(self.path.exists())

    def test_other_pages_cannot_read_the_key_status(self):
        handler = FakeHandler({})
        with mock.patch.object(system_routes, "require_local_app_request", return_value=False):
            system_routes.handle_openai_key_status_request(handler)
        self.assertEqual(handler.responses, [])

    def test_other_pages_cannot_change_the_key(self):
        handler = FakeHandler({"api_key": "sk-good"})
        with mock.patch.object(system_routes, "require_local_app_request", return_value=False):
            system_routes.handle_openai_key_request(handler, "/api/openai-key")
        self.assertEqual(handler.responses, [])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
