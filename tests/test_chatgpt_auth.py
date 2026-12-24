import http.client
import io
import json
import os
import tempfile
import threading
import time
import unittest
from email.utils import formatdate
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from unittest import mock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from sprechly import openai_client
from sprechly.chatgpt_auth import (
    ChatGPTAuth, ChatGPTAuthError, DISCOVERY_URL, ISSUER, PLAN_SCOPE, RESOURCE, TOKEN_URL,
)


class ChatGPTAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.key.public_key()))
        cls.jwk.update({"kid": "test-key", "alg": "RS256", "use": "sig"})

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.auth = ChatGPTAuth(Path(self.temp.name) / "auth", urlopen_fn=self.urlopen)
        self.calls = []
        self.token_payload = {}
        self.subject = "user-one"

    def urlopen(self, request, timeout=None):
        self.calls.append(request)
        url = request.full_url
        if url == DISCOVERY_URL:
            payload = {"issuer": ISSUER, "jwks_uri": f"{ISSUER}/keys", "revocation_endpoint": f"{ISSUER}/revoke"}
        elif url == f"{ISSUER}/keys":
            payload = {"keys": [self.jwk]}
        elif url == TOKEN_URL:
            fields = parse_qs(request.data.decode())
            if fields["grant_type"] == ["refresh_token"]:
                payload = {"access_token": "renewed-access", "refresh_token": "renewed-refresh", "expires_in": 3600, "token_type": "Bearer"}
            else:
                payload = self.token_payload
        elif url == f"{RESOURCE}/models":
            payload = {"models": [
                {"slug": "available", "display_name": "Available model", "visibility": "list"},
                {"slug": "hidden", "visibility": "hide"},
                {"slug": "second", "visibility": "list"},
            ]}
        elif url == f"{ISSUER}/revoke":
            return io.BytesIO(b"")
        else:
            self.fail(f"Unexpected request: {url}")
        return io.BytesIO(json.dumps(payload).encode())

    def prepare_login(self, account_id="", *, claims=None, scope=PLAN_SCOPE, issued_client_id="oaiapp_test"):
        result = self.auth.start_login(8123, account_id)
        ticket = parse_qs(urlparse(result["sign_in_url"]).query)["ticket"][0]
        url, cookie = self.auth.authorize(ticket)
        params = {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}
        client_id = issued_client_id if params["client_id"] == "dynamic_agent_client" else params["client_id"]
        body = {"iss": ISSUER, "aud": client_id, "sub": self.subject,
                "iat": int(time.time()), "exp": int(time.time()) + 3600,
                "nonce": params["nonce"], "email": "learner@example.test"}
        body.update(claims or {})
        self.token_payload = {
            "id_token": jwt.encode(body, self.key, algorithm="RS256", headers={"kid": "test-key"}),
            "access_token": "first-access", "refresh_token": "first-refresh", "expires_in": 3600,
            "scope": scope, "token_type": "Bearer",
        }
        return {"state": params["state"], "code": "test-code", "client_id": client_id}, cookie, params

    def login(self):
        query, cookie, _ = self.prepare_login()
        return self.auth.complete_login(query, cookie)

    def test_dynamic_registration_and_protected_storage(self):
        query, cookie, params = self.prepare_login()
        self.assertEqual(params["client_id"], "dynamic_agent_client")
        self.assertEqual(params["agent_name_hint"], "Sprechly")
        self.assertEqual(params["redirect_uri"], "http://127.0.0.1:8123/auth/chatgpt/callback")
        status = self.auth.complete_login(query, cookie)
        self.assertTrue(status["ready"])
        public = json.dumps(status)
        self.assertNotIn("first-access", public)
        self.assertNotIn("first-refresh", public)
        self.assertNotIn("id_token", public)
        if os.name != "nt":  # Windows has no Unix modes; the folder under %LOCALAPPDATA% is private.
            self.assertEqual(self.auth.path.stat().st_mode & 0o777, 0o600)
        data = self.auth._load()
        self.assertTrue(data["host_id"].startswith("urn:uuid:"))
        token_request = next(r for r in self.calls if r.full_url == TOKEN_URL)
        fields = parse_qs(token_request.data.decode())
        self.assertEqual(fields["client_id"], ["oaiapp_test"])
        self.assertNotIn("client_secret", fields)

    def test_signin_does_not_depend_on_the_computer_clock(self):
        def with_date(request, timeout=None):
            response = self.urlopen(request, timeout)
            if request.full_url == TOKEN_URL:
                response.headers = {"Date": formatdate(server_time, usegmt=True)}
            return response

        for offset in (30, 7200, -7200, 86400):
            with self.subTest(offset=offset):
                server_time = time.time() + offset
                self.auth = ChatGPTAuth(Path(self.temp.name) / str(offset), urlopen_fn=with_date)
                times = {"iat": int(server_time), "exp": int(server_time) + 3600}
                query, cookie, _ = self.prepare_login(claims=times)
                self.assertTrue(self.auth.complete_login(query, cookie)["ready"])
                # Expired or future by OpenAI's clock is still refused.
                for wrong in (-7200, 7200):
                    query, cookie, _ = self.prepare_login(claims={key: value + wrong for key, value in times.items()})
                    with self.assertRaisesRegex(ChatGPTAuthError, "identity could not be verified"):
                        self.auth.complete_login(query, cookie)

    def test_token_times_allow_one_minute_either_way(self):
        def with_date(request, timeout=None):
            response = self.urlopen(request, timeout)
            response.headers = {"Date": formatdate(server_time, usegmt=True)}
            return response

        self.auth.urlopen = with_date
        # OpenAI's clock is an hour ahead; only the reply's own date counts.
        server_time = time.time() + 3600
        now = int(server_time)
        for claim, ok_at, refused_at in (("iat", now + 59, now + 61), ("nbf", now + 59, now + 61), ("exp", now - 59, now - 61)):
            for value, accepted in ((ok_at, True), (refused_at, False)):
                with self.subTest(claim=claim, seconds=value - now, signin=True):
                    query, cookie, _ = self.prepare_login(claims={"iat": now, "exp": now + 3600, claim: value})
                    if accepted:
                        self.assertTrue(self.auth.complete_login(query, cookie)["ready"])
                    else:
                        with self.assertRaisesRegex(ChatGPTAuthError, "identity could not be verified"):
                            self.auth.complete_login(query, cookie)
        query, cookie, _ = self.prepare_login(claims={"iat": now, "exp": now + 3600})
        self.auth.complete_login(query, cookie)
        account_id = self.auth._load()["active_account_id"]
        for claim, ok_at, refused_at in (("iat", now + 59, now + 61), ("exp", now - 59, now - 61)):
            for value, accepted in ((ok_at, True), (refused_at, False)):
                with self.subTest(claim=claim, seconds=value - now, refresh=True):
                    data = self.auth._load()
                    data["accounts"][account_id]["expires_at"] = 0
                    self.auth._save(data)
                    body = {"iss": ISSUER, "aud": "oaiapp_test", "sub": self.subject, "iat": now, "exp": now + 3600, claim: value}
                    original = self.urlopen

                    def refresh(request, timeout=None):
                        if request.full_url != TOKEN_URL:
                            return with_date(request, timeout)
                        response = io.BytesIO(json.dumps({
                            "access_token": "renewed-access", "refresh_token": "renewed-refresh", "expires_in": 3600,
                            "token_type": "Bearer", "scope": PLAN_SCOPE,
                            "id_token": jwt.encode(body, self.key, algorithm="RS256", headers={"kid": "test-key"}),
                        }).encode())
                        response.headers = {"Date": formatdate(server_time, usegmt=True)}
                        return response

                    self.auth.urlopen = refresh
                    if accepted:
                        self.assertEqual(self.auth.access_token(), "renewed-access")
                    else:
                        with self.assertRaisesRegex(ChatGPTAuthError, "identity could not be verified"):
                            self.auth.access_token()
                    self.auth.urlopen = original
                    self.assertEqual(self.auth._load()["accounts"][account_id]["refresh_token"], "renewed-refresh")

    def test_token_times_must_be_finite_numbers(self):
        now = int(time.time())
        for claims in ({"exp": "Infinity"}, {"exp": float("inf")}, {"iat": "-Infinity"}, {"iat": float("-inf")},
                       {"nbf": float("nan")}, {"exp": 10**350}, {"exp": str(now + 3600)}, {"iat": True}, {"exp": None}):
            with self.subTest(claims=claims):
                query, cookie, _ = self.prepare_login(claims=claims)
                with self.assertRaisesRegex(ChatGPTAuthError, "identity could not be verified"):
                    self.auth.complete_login(query, cookie)
                self.assertFalse(self.auth.status()["connected"])

    def test_refresh_saves_the_new_token_whatever_the_date_header_says(self):
        dates = {"value": formatdate(time.time() + 7200, usegmt=True)}

        def with_date(request, timeout=None):
            response = self.urlopen(request, timeout)
            response.headers = {} if dates["value"] is None else {"Date": dates["value"]}
            return response

        self.auth.urlopen = with_date
        now = int(time.time())
        query, cookie, _ = self.prepare_login(claims={"iat": now + 7200, "exp": now + 10800})
        self.assertTrue(self.auth.complete_login(query, cookie)["ready"])
        for value in (None, "", "not a date", "Mon, 99 Foo 2026 99:99:99 GMT"):
            with self.subTest(value=value):
                dates["value"] = value
                data = self.auth._load()
                account = data["accounts"][data["active_account_id"]]
                account.update(expires_at=0, access_token="old-access", refresh_token="old-refresh")
                self.auth._save(data)
                self.assertEqual(self.auth.access_token(), "renewed-access")
                self.assertEqual(self.auth._load()["accounts"][data["active_account_id"]]["refresh_token"], "renewed-refresh")
                # The two-hour adjustment of the first reply no longer applies.
                query, cookie, _ = self.prepare_login()
                self.assertTrue(self.auth.complete_login(query, cookie)["ready"])

    def test_state_cookie_and_single_use_callback(self):
        query, cookie, _ = self.prepare_login()
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login({**query, "state": "wrong"}, cookie)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login(query, "wrong-cookie")
        self.assertFalse(self.calls)
        self.assertNotIn("unverified_client_id", self.auth._load())
        self.auth.complete_login(query, cookie)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login(query, cookie)

    def test_issued_registration_survives_failed_exchange_and_restart(self):
        failures = {
            "invalid_grant": lambda: HTTPError(
                TOKEN_URL, 400, "Bad request", {}, io.BytesIO(b'{"error":"invalid_grant"}'),
            ),
            "timeout": lambda: TimeoutError("Exchange timed out"),
            "network": lambda: URLError("Connection lost"),
        }
        for name, failure in failures.items():
            with self.subTest(failure=name):
                self.auth = ChatGPTAuth(Path(self.temp.name) / name, urlopen_fn=self.urlopen)
                query, cookie, first_params = self.prepare_login()
                issued_id = query["client_id"]
                exchange_snapshots = []

                def fail_exchange(request, timeout=None):
                    self.assertEqual(request.full_url, TOKEN_URL)
                    exchange_snapshots.append(self.auth._load())
                    raise failure()

                self.auth.urlopen = fail_exchange
                with self.assertRaises(ChatGPTAuthError):
                    self.auth.complete_login(query, cookie)
                self.assertEqual(exchange_snapshots[0].get("unverified_client_id"), issued_id)
                self.assertFalse(self.auth.pending)
                stored = self.auth._load()
                self.assertEqual(stored.get("unverified_client_id"), issued_id)
                self.assertEqual(stored["accounts"], {})
                self.assertEqual(stored["active_account_id"], "")
                status = self.auth.status()
                self.assertFalse(status["ready"])
                self.assertFalse(status["connected"])
                self.assertEqual(status["accounts"], [])
                self.assertNotIn(issued_id, json.dumps(status))
                self.assertNotIn("first-access", self.auth.path.read_text())
                self.assertNotIn("first-refresh", self.auth.path.read_text())

                # A consumed code is never reused, even after an exchange error.
                with self.assertRaises(ChatGPTAuthError):
                    self.auth.complete_login(query, cookie)
                self.assertEqual(len(exchange_snapshots), 1)

                self.auth = ChatGPTAuth(self.auth.directory, urlopen_fn=self.urlopen)
                retry_query, retry_cookie, retry_params = self.prepare_login()
                self.assertEqual(retry_params["client_id"], issued_id)
                self.assertNotIn("agent_name_hint", retry_params)
                self.assertEqual(retry_params["ext_agent_host_id"], first_params["ext_agent_host_id"])
                for field in ("state", "nonce", "code_challenge"):
                    self.assertNotEqual(retry_params[field], first_params[field])
                # Returning callbacks may omit client_id; use the retained one.
                retry_query.pop("client_id")
                retry_query["code"] = "fresh-code"
                result = self.auth.complete_login(retry_query, retry_cookie)
                self.assertTrue(result["ready"])
                self.assertEqual(len(result["accounts"]), 1)
                self.assertNotIn("unverified_client_id", self.auth._load())
                fields = parse_qs(next(r for r in reversed(self.calls) if r.full_url == TOKEN_URL).data.decode())
                self.assertEqual(fields["client_id"], [issued_id])
                self.assertEqual(fields["code"], ["fresh-code"])

    def test_unverified_registration_does_not_replace_an_active_account(self):
        status = self.login()
        previous = self.auth._load()
        query, cookie, _ = self.prepare_login(issued_client_id="oaiapp_unverified")
        with mock.patch.object(self.auth, "_form", side_effect=ChatGPTAuthError("Exchange failed")):
            with self.assertRaises(ChatGPTAuthError):
                self.auth.complete_login(query, cookie)
        stored = self.auth._load()
        self.assertEqual(stored.get("unverified_client_id"), "oaiapp_unverified")
        self.assertEqual(stored["accounts"], previous["accounts"])
        self.assertEqual(stored["active_account_id"], previous["active_account_id"])
        self.assertTrue(self.auth.status()["ready"])
        _, _, retry_params = self.prepare_login()
        self.assertEqual(retry_params["client_id"], "oaiapp_unverified")
        _, _, saved_params = self.prepare_login(status["active_account_id"])
        self.assertEqual(saved_params["client_id"], "oaiapp_test")

    def test_invalid_jwt_claims_or_signature_never_save_credentials(self):
        for claims in (
            {"nonce": "wrong"}, {"aud": "another-app"}, {"iss": "https://example.test"},
            {"exp": 1}, {"sub": ""}, {"azp": "another-app"},
            {"aud": ["oaiapp_test", "another-app"]},
        ):
            with self.subTest(claims=claims):
                query, cookie, _ = self.prepare_login(claims=claims)
                with self.assertRaises(ChatGPTAuthError):
                    self.auth.complete_login(query, cookie)
                self.assertFalse(self.auth.status()["connected"])
        query, cookie, _ = self.prepare_login()
        pieces = self.token_payload["id_token"].split(".")
        pieces[2] = ("A" if pieces[2][0] != "A" else "B") + pieces[2][1:]
        self.token_payload["id_token"] = ".".join(pieces)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login(query, cookie)

    def test_signin_without_plan_consent_is_retained_but_cannot_infer(self):
        query, cookie, _ = self.prepare_login(scope="openid email")
        status = self.auth.complete_login(query, cookie)
        self.assertTrue(status["connected"])
        self.assertFalse(status["ready"])
        with self.assertRaisesRegex(ChatGPTAuthError, "Use your ChatGPT plan"):
            self.auth.access_token()
        _, _, params = self.prepare_login(status["active_account_id"])
        self.assertEqual(params["prompt"], "consent")

    def test_reauthorization_reuses_host_registration_and_validates_identity(self):
        status = self.login()
        host_id = self.auth._load()["host_id"]
        query, cookie, params = self.prepare_login(status["active_account_id"])
        self.assertEqual(params["client_id"], "oaiapp_test")
        self.assertEqual(params["ext_agent_host_id"], host_id)
        self.assertIn("id_token_hint", params)
        self.assertNotIn("agent_name_hint", params)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login({**query, "client_id": "oaiapp_other"}, cookie)
        self.subject = "other-person"
        query, cookie, _ = self.prepare_login(status["active_account_id"])
        with self.assertRaises(ChatGPTAuthError):
            self.auth.complete_login(query, cookie)
        self.assertEqual(self.auth._load()["accounts"][status["active_account_id"]]["subject"], "user-one")

    def test_signin_after_disconnect_reuses_the_registration(self):
        status = self.login()
        account_id = status["active_account_id"]
        data = self.auth._load()
        data["accounts"][account_id]["model"] = "available"
        self.auth._save(data)
        self.auth.disconnect()
        query, cookie, params = self.prepare_login(account_id)
        self.assertEqual(params["client_id"], "oaiapp_test", "no new registration")
        status = self.auth.complete_login(query, cookie)
        self.assertEqual(status["active_account_id"], account_id)
        self.assertEqual(status["model"], "available", "the saved model survives reconnecting")
        self.assertEqual(len(self.auth._load()["accounts"]), 1)

    def test_signin_after_disconnect_may_use_another_account(self):
        first = self.login()["active_account_id"]
        self.auth.disconnect()
        self.subject = "other-person"
        query, cookie, params = self.prepare_login(first)
        self.assertEqual(params["client_id"], "oaiapp_test")
        status = self.auth.complete_login(query, cookie)
        self.assertTrue(status["ready"])
        self.assertNotEqual(status["active_account_id"], first)
        self.assertEqual(self.auth._load()["accounts"][first]["subject"], "user-one", "the old account is left as it was")

    def test_models_come_from_signed_in_catalog_and_selection_persists(self):
        self.login()
        self.assertEqual(self.auth.selected_model(), "available")
        self.assertEqual(len(self.auth.models()), 2)
        self.auth.set_model("second")
        self.assertEqual(self.auth.selected_model(), "second")
        with self.assertRaises(ValueError):
            self.auth.set_model("hidden")
        reloaded = ChatGPTAuth(self.auth.directory, urlopen_fn=self.urlopen)
        self.assertEqual(reloaded.selected_model(), "second")

    def test_model_selection_rechecks_account_after_catalog_lookup(self):
        self.login()
        models = self.auth._models
        other = ChatGPTAuth(self.auth.directory, urlopen_fn=self.urlopen)

        def switch_account():
            self.subject = "another-person"
            self.login()

        for change in (switch_account, other.disconnect):
            def lookup(refresh=False):
                catalog = models(refresh)
                change()
                return catalog

            with self.subTest(change=change.__name__), mock.patch.object(self.auth, "_models", side_effect=lookup):
                with self.assertRaisesRegex(ChatGPTAuthError, "account changed"):
                    self.auth.set_model("second")
                self.assertTrue(all(not account["model"] for account in other._load()["accounts"].values()))

    def test_refresh_rotation_is_serialized_across_instances(self):
        self.login()
        data = self.auth._load()
        data["accounts"][data["active_account_id"]]["expires_at"] = 0
        self.auth._save(data)
        other = ChatGPTAuth(self.auth.directory, urlopen_fn=self.urlopen)
        results, errors = [], []

        def refresh(auth):
            try:
                results.append(auth.access_token())
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=refresh, args=(auth,)) for auth in [self.auth, other] * 3]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        self.assertEqual(errors, [])
        self.assertEqual(results, ["renewed-access"] * 6)
        refreshes = [r for r in self.calls if r.full_url == TOKEN_URL and b"grant_type=refresh_token" in r.data]
        self.assertEqual(len(refreshes), 1)
        self.assertEqual(self.auth._load()["accounts"][data["active_account_id"]]["refresh_token"], "renewed-refresh")

    def test_signed_out_error_points_to_sprechly_settings(self):
        with self.assertRaisesRegex(ChatGPTAuthError, "in Sprechly settings"):
            self.auth.access_token()

    def test_response_errors_point_to_sprechly_settings(self):
        for code in ("invalid_token", "unknown_error"):
            with self.subTest(code=code):
                self.assertIn("in Sprechly settings", openai_client.chatgpt_response_error(code))
        self.assertIn("Continue with ChatGPT", openai_client.chatgpt_response_error("invalid_token"))
        self.assertIn("ChatGPT Settings > Usage", openai_client.chatgpt_response_error("rate_limit_exceeded"))

    def test_refresh_rejection_clears_tokens_but_preserves_registration(self):
        status = self.login()
        error = HTTPError(TOKEN_URL, 400, "Bad request", {}, io.BytesIO(b'{}'))
        self.auth.urlopen = mock.Mock(side_effect=error)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.access_token(rejected_token="first-access")
        self.assertFalse(self.auth.status()["connected"])
        self.assertEqual(self.auth.status()["accounts"][0]["id"], status["active_account_id"])

    def test_rotated_refresh_token_survives_failed_identity_check(self):
        self.login()
        data = self.auth._load()
        account_id = data["active_account_id"]
        data["accounts"][account_id]["expires_at"] = 0
        self.auth._save(data)
        # The refresh response carries an id_token, but the JWKS fetch fails.
        self.auth.jwks_cache = None
        original = self.urlopen

        def flaky(request, timeout=None):
            if request.full_url == TOKEN_URL:
                self.calls.append(request)
                return io.BytesIO(json.dumps({
                    "access_token": "renewed-access", "refresh_token": "renewed-refresh",
                    "id_token": self.token_payload["id_token"], "expires_in": 3600, "token_type": "Bearer",
                }).encode())
            if request.full_url == f"{ISSUER}/keys":
                raise URLError("offline")
            return original(request, timeout)

        self.auth.urlopen = flaky
        with self.assertRaises(ChatGPTAuthError):
            self.auth.access_token()
        account = self.auth._load()["accounts"][account_id]
        self.assertEqual(account["refresh_token"], "renewed-refresh")
        self.assertTrue(self.auth.status()["connected"])

    def exchange_blocked_on(self, before_exchange):
        """Run a callback whose token exchange waits until before_exchange() ran."""
        query, cookie, _ = self.prepare_login()
        entered, release = threading.Event(), threading.Event()
        original = self.urlopen

        def slow(request, timeout=None):
            if request.full_url == TOKEN_URL:
                entered.set()
                release.wait(5)
            return original(request, timeout)

        self.auth.urlopen = slow
        outcome = {}

        def run():
            try:
                outcome["status"] = self.auth.complete_login(query, cookie)
            except ChatGPTAuthError as exc:
                outcome["error"] = exc

        thread = threading.Thread(target=run)
        thread.start()
        self.assertTrue(entered.wait(5))
        observed = before_exchange()
        release.set()
        thread.join(5)
        return outcome, observed

    def test_status_never_pairs_old_credentials_with_a_finished_signin(self):
        query, cookie, _ = self.prepare_login()
        real_load = self.auth._load
        intercept = threading.Event()
        callback = threading.Thread(target=lambda: self.auth.complete_login(query, cookie))

        def load_then_let_callback_finish():
            data = real_load()
            if intercept.is_set():
                intercept.clear()
                # The poll has read the old credentials; now let the callback
                # try to save and clear its pending entry.
                callback.start()
                callback.join(1)
            return data

        with mock.patch.object(self.auth, "_load", side_effect=load_then_let_callback_finish):
            intercept.set()
            status = self.auth.status()
        callback.join(5)
        self.assertFalse(not status["pending"] and not status["connected"],
                         "pending=False must imply the saved sign-in is visible")
        self.assertTrue(self.auth.status()["ready"])

    def test_signin_stays_pending_until_the_exchange_finishes(self):
        outcome, observed = self.exchange_blocked_on(lambda: self.auth.status()["pending"])
        self.assertTrue(observed)
        self.assertTrue(outcome["status"]["ready"])
        self.assertFalse(self.auth.status()["pending"])

    def test_disconnect_during_exchange_is_not_undone_by_the_callback(self):
        self.auth.urlopen = self.urlopen
        outcome, _ = self.exchange_blocked_on(self.auth.disconnect)
        self.assertIn("cancelled or replaced", str(outcome["error"]))
        status = self.auth.status()
        self.assertFalse(status["connected"])
        self.assertEqual(status["error"], "")

    def test_cancel_during_exchange_keeps_the_current_account(self):
        self.login()
        outcome, _ = self.exchange_blocked_on(self.auth.cancel_login)
        self.assertIn("cancelled or replaced", str(outcome["error"]))
        status = self.auth.status()
        self.assertTrue(status["ready"], "cancelling a sign-in never signs out the current account")
        self.assertFalse(status["pending"])
        self.assertEqual(status["error"], "")

    def test_newer_signin_replaces_an_exchanging_callback(self):
        outcome, _ = self.exchange_blocked_on(lambda: self.auth.start_login(8123))
        self.assertIn("cancelled or replaced", str(outcome["error"]))
        status = self.auth.status()
        self.assertFalse(status["connected"])
        self.assertTrue(status["pending"])

    def test_status_does_not_wait_for_a_slow_refresh(self):
        self.login()
        acquired, release = threading.Event(), threading.Event()

        def hold():
            with self.auth.lock:
                acquired.set()
                release.wait(5)

        thread = threading.Thread(target=hold)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(release.set)
        acquired.wait(5)
        self.assertTrue(self.auth.status()["ready"])

    def test_models_are_cached_unless_refresh_is_requested(self):
        self.login()
        self.auth.models_with_selection()
        self.auth.request_credentials()
        model_calls = lambda: [r for r in self.calls if r.full_url == f"{RESOURCE}/models"]
        self.assertEqual(len(model_calls()), 1)
        self.assertEqual(self.auth.models_with_selection(refresh=True)["model"], "available")
        self.assertEqual(len(model_calls()), 2)

    def test_revocation_accepts_a_non_json_success_body(self):
        self.login()
        original = self.urlopen

        def plain_revoke(request, timeout=None):
            if request.full_url == f"{ISSUER}/revoke":
                self.calls.append(request)
                return io.BytesIO(b"OK")
            return original(request, timeout)

        self.auth.urlopen = plain_revoke
        self.assertEqual(self.auth.disconnect()["warning"], "")

    def test_disconnect_revokes_refresh_token_and_preserves_registration(self):
        self.login()
        self.assertFalse(self.auth.disconnect()["connected"])
        request = next(r for r in self.calls if r.full_url.endswith("/revoke"))
        self.assertEqual(parse_qs(request.data.decode())["token"], ["first-refresh"])
        self.assertNotIn("first-refresh", self.auth.path.read_text())
        self.assertEqual(len(self.auth.status()["accounts"]), 1)

    def test_disconnect_reports_failed_remote_revocation(self):
        self.login()
        self.auth.urlopen = mock.Mock(side_effect=OSError("offline"))
        status = self.auth.disconnect()
        self.assertIn("not confirmed", status["warning"])
        self.assertFalse(status["connected"])

    def test_disconnect_invalidates_inflight_request_credentials(self):
        self.login()
        account_id, token, model = self.auth.request_credentials()
        self.assertEqual(token, "first-access")
        self.assertEqual(model, "available")
        self.auth.disconnect()
        with self.assertRaisesRegex(ChatGPTAuthError, "account changed"):
            self.auth.check_request_account(account_id)
        with self.assertRaises(ChatGPTAuthError):
            self.auth.refresh_request_token(account_id, token)

    def test_another_process_switching_accounts_cannot_mix_request_credentials(self):
        self.login()

        def switch_account(data, models):
            switched = self.auth._load()
            switched["active_account_id"] = "another-registration"
            self.auth._save(switched)
            return "another-model"

        with mock.patch.object(self.auth, "_pick_model", side_effect=switch_account):
            with self.assertRaisesRegex(ChatGPTAuthError, "account changed"):
                self.auth.request_credentials()


class ChatGPTResponseTests(unittest.TestCase):
    def setUp(self):
        # Exercise provider selection with text billing explicitly allowed.
        for patcher in (
            mock.patch.object(openai_client.anthropic_key, "api_key", return_value=""),
            mock.patch.object(openai_client.openai_key, "text_enabled", return_value=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    @staticmethod
    def stream(*events):
        return io.BytesIO(b"".join(b"data: " + json.dumps(event).encode() + b"\r\n\r\n" for event in events))

    def test_returns_text_only_after_completion(self):
        response = self.stream(
            {"type": "response.output_text.delta", "delta": "Hallo"},
            {"type": "response.completed", "response": {"status": "completed"}},
        )
        self.assertEqual(json.loads(openai_client.read_chatgpt_stream(response))["output_text"], "Hallo")

    def test_partial_failed_incomplete_and_interrupted_streams_do_not_return_text(self):
        for terminal in (None, {"type": "response.failed", "response": {"error": {"code": "subscription_sharing_usage_limit_exceeded"}}}, {"type": "response.incomplete"}):
            with self.subTest(terminal=terminal):
                events = [{"type": "response.output_text.delta", "delta": "Partial"}]
                if terminal:
                    events.append(terminal)
                with self.assertRaises(RuntimeError):
                    openai_client.read_chatgpt_stream(self.stream(*events))

    def test_subscription_payload_and_one_401_refresh_prefer_plan_over_api_key(self):
        auth = mock.Mock()
        auth.status.return_value = {"ready": True, "connected": True}
        auth.request_credentials.return_value = ("account-one", "old", "account-model")
        auth.refresh_request_token.return_value = "new"
        calls = []

        def opener(request, timeout=None):
            calls.append(request)
            if len(calls) == 1:
                raise HTTPError(request.full_url, 401, "expired", {}, io.BytesIO(b'{}'))
            return self.stream({"type": "response.completed", "response": {"status": "completed", "output_text": "ok"}})

        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "must-not-use"}):
            result = openai_client.post_json(openai_client.RESPONSES_API_URL, {"input": [], "instructions": "Tutor"}, chatgpt_auth=auth, urlopen_fn=opener)
        self.assertEqual(json.loads(result)["output_text"], "ok")
        payload = json.loads(calls[-1].data)
        self.assertEqual(payload["model"], "account-model")
        self.assertFalse(payload["store"])
        self.assertTrue(payload["stream"])
        self.assertEqual(calls[-1].get_header("Authorization"), "Bearer new")
        auth.refresh_request_token.assert_called_with("account-one", "old")

    def test_unconnected_text_request_without_api_key_asks_for_chatgpt(self):
        with tempfile.TemporaryDirectory() as directory:
            auth = ChatGPTAuth(Path(directory) / "auth")
            opener = mock.Mock()
            with mock.patch.object(openai_client.openai_key, "api_key", return_value=""):
                with self.assertRaisesRegex(RuntimeError, "Continue with ChatGPT"):
                    openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)
            opener.assert_not_called()

    def test_unconnected_text_request_falls_back_to_api_key(self):
        with tempfile.TemporaryDirectory() as directory:
            auth = ChatGPTAuth(Path(directory) / "auth")
            calls = []

            def opener(request, timeout=None):
                calls.append(request)
                return io.BytesIO(b'{"status": "completed", "output_text": "ok"}')

            with mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"):
                result = openai_client.post_json(
                    openai_client.RESPONSES_API_URL,
                    {"model": "gpt-test", "stream": True, "input": []},
                    chatgpt_auth=auth,
                    urlopen_fn=opener,
                )
        self.assertEqual(json.loads(result)["output_text"], "ok")
        self.assertEqual(calls[0].get_header("Authorization"), "Bearer sk-test")
        payload = json.loads(calls[0].data)
        self.assertEqual(payload["model"], "gpt-test")
        self.assertFalse(payload["stream"])

    def test_key_response_requires_completed_status_before_publishing_text(self):
        auth = mock.Mock()
        auth.status.return_value = {"connected": False}
        for status in ("incomplete", "failed", "in_progress", None):
            with self.subTest(status=status), mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"):
                result = {"output_text": "Partial"}
                if status:
                    result["status"] = status
                opener = mock.Mock(return_value=io.BytesIO(json.dumps(result).encode()))
                with self.assertRaisesRegex(RuntimeError, "did not complete"):
                    openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)

    def test_interrupted_key_response_becomes_an_error_without_retry(self):
        auth = mock.Mock()
        auth.status.return_value = {"connected": False}
        for error in (http.client.IncompleteRead(b"{"), ConnectionResetError()):
            response = mock.MagicMock()
            response.__enter__.return_value.read.side_effect = error
            opener = mock.Mock(return_value=response)
            with (
                self.subTest(error=type(error).__name__),
                mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"),
                mock.patch.object(openai_client.openai_key, "text_enabled", return_value=True),
                self.assertRaisesRegex(RuntimeError, "interrupted"),
            ):
                openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)
            opener.assert_called_once()

    def test_interrupted_error_body_still_becomes_an_error(self):
        def failing_http_error(*_args, **_kwargs):
            body = mock.Mock()
            body.read.side_effect = http.client.IncompleteRead(b"{")
            raise HTTPError(openai_client.RESPONSES_API_URL, 500, "Server Error", {}, body)

        for connected in (False, True):
            auth = mock.Mock()
            auth.status.return_value = {"connected": connected}
            auth.request_credentials.return_value = ("account", "token", "model")
            with (
                self.subTest(connected=connected),
                mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"),
                mock.patch.object(openai_client.openai_key, "text_enabled", return_value=True),
                self.assertRaises(RuntimeError),
            ):
                openai_client.post_json(
                    openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=failing_http_error,
                )

    def test_corrupt_connection_is_not_billed_to_the_api_key(self):
        with tempfile.TemporaryDirectory() as directory:
            auth = ChatGPTAuth(Path(directory))
            auth.path.write_text("{", encoding="utf-8")
            opener = mock.Mock()
            with mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"):
                with self.assertRaisesRegex(ChatGPTAuthError, "Could not read"):
                    openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)
            opener.assert_not_called()

    def test_plan_needing_attention_is_not_billed_to_the_api_key(self):
        auth = mock.Mock()
        auth.status.return_value = {"ready": False, "connected": True}
        auth.request_credentials.side_effect = RuntimeError("Continue with ChatGPT")
        opener = mock.Mock()
        with mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"):
            with self.assertRaisesRegex(RuntimeError, "Continue with ChatGPT"):
                openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)
        opener.assert_not_called()

    def test_rejected_api_key_is_not_used_for_text(self):
        auth = mock.Mock()
        auth.status.return_value = {"ready": False, "connected": False}
        auth.request_credentials.side_effect = RuntimeError("Continue with ChatGPT")
        opener = mock.Mock()
        with (
            mock.patch.object(openai_client.openai_key, "api_key", return_value="sk-test"),
            mock.patch.object(openai_client.openai_key, "_rejected_key_hash", openai_client.openai_key._hash("sk-test")),
        ):
            with self.assertRaisesRegex(RuntimeError, "Continue with ChatGPT"):
                openai_client.post_json(openai_client.RESPONSES_API_URL, {}, chatgpt_auth=auth, urlopen_fn=opener)
        opener.assert_not_called()

    def test_response_prompt_uses_instructions_instead_of_system_messages(self):
        transport = mock.Mock(return_value=b'{"output_text": "ok"}')
        openai_client.call_responses_text("Tutor instructions", "User text", post_json_fn=transport)
        payload = transport.call_args.args[1]
        self.assertEqual(payload["instructions"], "Tutor instructions")
        self.assertEqual([item["role"] for item in payload["input"]], ["user"])


if __name__ == "__main__":
    unittest.main()
