import ast
import io
import json
import os
import re
import socket
import ssl
import tempfile
import threading
import time
import unittest
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection, HTTPSConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID

import server
from sprechly import backup, chatgpt_auth, config, http_handler, phone_access, phone_handler
from sprechly.routes import chatgpt_routes, system_routes
from sprechly.routes.request_guard import PHONE_REQUESTS, is_local_app_request, is_same_origin_request, phone_may_request

HOME = "127.0.0.1"
NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
# Written out again on purpose: opening another route to phones has to be decided in two places.
OPEN_ROUTES = {
    "GET /api/status", "GET /api/library/list", "POST /api/library/load", "POST /api/library/playback-progress",
    "GET /api/grammar/status", "POST /api/grammar/lookup", "GET /api/local-provider/status", "POST /api/speech/recognize",
    "GET /api/stats/summary", "POST /api/stats/log", "POST /api/library/practice",
    "GET /api/speaking/topics", "GET /api/speaking/recording", "POST /api/speaking/topics",
    "POST /api/speaking/topics/delete", "POST /api/speaking/recordings", "POST /api/speaking/recordings/delete",
    "POST /api/speaking/evaluate", "POST /api/speaking/say",
    "GET /api/vocab/deck", "GET /api/vocab/review", "POST /api/vocab/review", "POST /api/vocab/review-audio",
}


def app_routes():
    """Every route in the source of the app, so a new one is tested here without being added."""
    found = {*system_routes.API_KEY_ROUTES, chatgpt_auth.CALLBACK_PATH}
    for module in (http_handler, chatgpt_routes, system_routes):
        for node in ast.walk(ast.parse(Path(module.__file__).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found.update(re.findall(r"^/(?:api|auth)/[\w/-]*\w$", node.value))
    return sorted(found)


def trusting_context():
    """Accepts only the certificate that the computer saved, and only for its address."""
    return ssl.create_default_context(cafile=config.PHONE_CERTIFICATE_PATH)


class Phone:
    """The browser of a phone."""

    def __init__(self, link):
        self.host = link.removeprefix("https://")
        self.cookie = ""

    def request(self, method, path, body=None, **changes):
        headers = {"Origin": f"https://{self.host}", "Cookie": self.cookie, **changes}
        if isinstance(body, dict):
            body = json.dumps(body)
            headers.setdefault("Content-Type", "application/json")
        connection = HTTPSConnection(self.host, timeout=5, context=trusting_context())
        try:
            connection.request(method, path, body, {name: value for name, value in headers.items() if value is not None})
            response = connection.getresponse()
            return response.status, response.read(), response.headers
        finally:
            connection.close()

    def json(self, method, path, body=None, **changes):
        status, answer, _headers = self.request(method, path, body, **changes)
        return status, json.loads(answer)

    def raw(self, *lines):
        """The status of a request that http.client would not send."""
        with socket.create_connection(self.host.split(":"), timeout=5) as plain, \
                trusting_context().wrap_socket(plain, server_hostname=HOME) as connection:
            connection.sendall("\r\n".join([*lines, "", ""]).encode())
            reply = b""
            while chunk := connection.recv(1000):
                reply += chunk
                # Older Python versions answer a first line they can't read with the page alone.
                if status := re.search(rb"(?:^HTTP/1\.\d|code:) (\d{3})", reply):
                    return int(status[1])

    def upload(self, path, fields, audio=b"sound", content_type="audio/webm;codecs=opus"):
        boundary = uuid.uuid4().hex
        parts = [f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}'.encode() for name, value in fields.items()]
        parts.append(f'Content-Disposition: form-data; name="audio"; filename="x"\r\nContent-Type: {content_type}\r\n\r\n'
                     .encode() + audio)
        body = b"".join(b"--%s\r\n%s\r\n" % (boundary.encode(), part) for part in parts) + b"--%s--\r\n" % boundary.encode()
        return self.json("POST", path, body, **{"Content-Type": f"multipart/form-data; boundary={boundary}"})

    def sign_in(self, code):
        status, answer, headers = self.request("POST", "/login", {"code": code})
        if status == 200:
            self.cookie = headers["Set-Cookie"].partition(";")[0]
        return status, json.loads(answer)


class CertificateTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "data" / "phone" / "certificate.pem"
        patcher = mock.patch.object(config, "PHONE_CERTIFICATE_PATH", self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def saved(self, addresses=("192.168.1.20",), now=NOW):
        phone_access.certificate_context(list(addresses), now)
        return self.path.read_bytes()

    def test_it_follows_the_rules_of_iphones(self):
        certificate = x509.load_pem_x509_certificate(phone_access.create_certificate(["192.168.1.20", "10.0.0.5"], NOW))
        extension = lambda kind: certificate.extensions.get_extension_for_class(kind).value

        names = extension(x509.SubjectAlternativeName).get_values_for_type(x509.IPAddress)
        self.assertEqual([str(name) for name in names], ["192.168.1.20", "10.0.0.5"])
        self.assertEqual(list(extension(x509.ExtendedKeyUsage)), [ExtendedKeyUsageOID.SERVER_AUTH])
        self.assertFalse(extension(x509.BasicConstraints).ca)
        self.assertIsInstance(certificate.signature_hash_algorithm, hashes.SHA256)
        self.assertIsInstance(certificate.public_key().curve, ec.SECP256R1)
        self.assertLessEqual(certificate.not_valid_after_utc - certificate.not_valid_before_utc, timedelta(days=825))
        self.assertLess(certificate.not_valid_before_utc, NOW)
        self.assertGreater(certificate.not_valid_after_utc, NOW + timedelta(days=365))

    def test_it_stays_the_same_until_something_changed(self):
        first = self.saved(["192.168.1.20", "10.0.0.5"])

        self.assertEqual(self.saved(["192.168.1.20", "10.0.0.5"], NOW + timedelta(days=300)), first)
        self.assertEqual(self.saved(["10.0.0.5"]), first)

    def test_it_is_renewed_when_it_can_no_longer_be_used(self):
        damages = {
            "expired": lambda _data: phone_access.create_certificate(["192.168.1.20"], NOW - timedelta(days=500)),
            "ends today": lambda _data: phone_access.create_certificate(
                ["192.168.1.20"], NOW - timedelta(days=phone_access.CERTIFICATE_DAYS - 1.5)),
            "not valid yet": lambda _data: phone_access.create_certificate(["192.168.1.20"], NOW + timedelta(days=30)),
            "other address": lambda _data: phone_access.create_certificate(["192.168.1.21"], NOW),
            "damaged": lambda data: data[:-200],
            "without its key": lambda data: data[data.index(b"-----BEGIN CERTIFICATE"):],
            "key of another": lambda data: phone_access.create_certificate(["192.168.1.20"], NOW)
            .partition(b"-----BEGIN CERTIFICATE")[0] + data[data.index(b"-----BEGIN CERTIFICATE"):],
            "empty": lambda _data: b"",
        }
        for name, damage in damages.items():
            with self.subTest(name):
                broken = damage(self.saved())
                self.path.write_bytes(broken)
                renewed = self.saved()
                self.assertNotEqual(renewed, broken)
                certificate = x509.load_pem_x509_certificate(renewed)
                self.assertLess(certificate.not_valid_before_utc, NOW)
                self.assertGreater(certificate.not_valid_after_utc, NOW + timedelta(days=365))
                self.assertEqual(self.saved(), renewed)

    @unittest.skipIf(os.name == "nt", "Windows has no such permissions")
    def test_only_this_user_can_read_the_key(self):
        def modes():
            return [path.stat().st_mode & 0o777 for path in (self.path.parent, self.path)]

        self.saved()
        self.assertEqual(modes(), [0o700, 0o600])
        self.path.parent.chmod(0o755)
        self.path.chmod(0o644)
        self.saved()
        self.assertEqual(modes(), [0o700, 0o600])

    def test_only_addresses_of_the_local_network_are_offered(self):
        found = ["192.168.1.20", "127.0.0.1", "8.8.8.8", "169.254.3.4", "0.0.0.0", "10.0.0.5", "192.168.1.20"]
        with mock.patch.object(phone_access, "_hardware_addresses", return_value=found), \
                mock.patch.object(phone_access, "_main_address", return_value=["10.0.0.5"]), \
                mock.patch.object(phone_access, "_named_addresses", return_value=["192.168.1.30", "10.0.0.5"]):
            self.assertEqual(phone_access.local_addresses(), ["10.0.0.5", "192.168.1.20"])
            # Only Linux tells which addresses belong to real network cards.
            found.clear()
            self.assertEqual(phone_access.local_addresses(), ["10.0.0.5", "192.168.1.30"])


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.login = phone_access.PhoneLogin(clock=lambda: self.now)
        self.wrong = f"{(int(self.login.code) + 1) % 10 ** 8:08d}"

    def refused(self, address, code):
        """What happened: "wrong" when the code was checked, "paused" when it was not."""
        with self.assertRaises(phone_access.WrongCode) as failed:
            self.login.open_session(address, code)
        return "paused" if isinstance(failed.exception, phone_access.TooManyWrongCodes) else "wrong"

    def test_the_code_is_random_and_always_has_eight_digits(self):
        self.assertEqual(len({phone_access.PhoneLogin().code for _ in range(20)}), 20)
        with mock.patch.object(phone_access.secrets, "randbelow", return_value=42) as random:
            self.assertEqual(phone_access.PhoneLogin().code, "00000042")
        random.assert_called_once_with(100_000_000)

    def test_the_right_code_opens_a_session_that_ends(self):
        token = self.login.open_session("a", f" {self.login.code[:4]} {self.login.code[4:]}\n")

        self.assertGreaterEqual(len(token), 43)
        self.assertTrue(self.login.knows(token))
        self.assertFalse(self.login.knows(""))
        self.assertFalse(self.login.knows(token[:-1]))
        self.assertNotIn(token, repr(vars(self.login)))
        self.now += phone_access.SESSION_SECONDS - 1
        self.assertTrue(self.login.knows(token))
        self.now += 1
        self.assertFalse(self.login.knows(token))
        self.assertEqual(self.login.session_count(), 0)

    def test_signing_in_again_replaces_the_session_of_that_phone(self):
        first = self.login.open_session("a", self.login.code)
        other = self.login.open_session("a", self.login.code)
        second = self.login.open_session("a", self.login.code, old_token=first)

        self.assertEqual([self.login.knows(token) for token in (first, other, second)], [False, True, True])
        self.assertEqual(self.login.session_count(), 2)

    def test_every_character_of_the_code_counts(self):
        for code in ("", self.wrong, self.login.code[:-1], self.login.code + "0", "0" + self.login.code, "x" * 50):
            with self.subTest(code=code):
                self.assertEqual(self.refused(uuid.uuid4().hex, code), "wrong")

    def test_the_code_is_compared_in_constant_time(self):
        with mock.patch.object(phone_access.hmac, "compare_digest", return_value=False) as compare:
            self.assertEqual(self.refused("a", self.login.code), "wrong")
        compare.assert_called_once_with(self.login.code, self.login.code)

    def test_wrong_codes_pause_only_that_address(self):
        self.assertEqual([self.refused("a", self.wrong) for _ in range(5)], ["wrong"] * 5)

        self.assertEqual(self.refused("a", self.login.code), "paused")
        self.assertTrue(self.login.open_session("b", self.login.code))
        self.now += phone_access.PAUSE_SECONDS - 1
        self.assertEqual(self.refused("a", self.login.code), "paused")
        self.now += 1
        self.assertTrue(self.login.open_session("a", self.login.code))

    def test_a_right_code_forgives_earlier_mistakes(self):
        for _ in range(3):
            self.assertEqual([self.refused("a", self.wrong) for _ in range(4)], ["wrong"] * 4)
            self.assertTrue(self.login.open_session("a", self.login.code))

    def test_too_many_wrong_codes_in_total_lock_the_code_for_good(self):
        token = self.login.open_session("friend", self.login.code)
        for number in range(phone_access.WRONG_CODES_IN_TOTAL):
            self.assertFalse(self.login.locked)
            self.assertEqual(self.refused(f"address {number}", self.wrong), "wrong")

        self.assertTrue(self.login.locked)
        self.now += 7 * 24 * 60 * 60
        self.assertEqual(self.refused("new address", self.login.code), "paused")
        self.now -= 7 * 24 * 60 * 60
        self.assertTrue(self.login.knows(token))

    def test_many_tries_at_once_do_not_get_past_the_limits(self):
        def slowly(entered, code):
            time.sleep(0.001)
            return entered == code

        with mock.patch.object(phone_access.hmac, "compare_digest", slowly), ThreadPoolExecutor(16) as pool:
            one = list(pool.map(lambda _: self.refused("a", self.wrong), range(60)))
            many = list(pool.map(lambda number: self.refused(str(number), self.wrong), range(60)))

        self.assertEqual(one.count("wrong"), phone_access.WRONG_CODES_PER_ADDRESS)
        self.assertEqual(one.count("wrong") + many.count("wrong"), phone_access.WRONG_CODES_IN_TOTAL)


class PhoneServerCase(unittest.TestCase):
    """The app with its own temporary data, and phone access that listens on this computer only."""

    quiet = True

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for name in ("library", "cards", "entries", "cache"):
            (self.root / name).mkdir()
        serve_forever = phone_access.PhoneServer.serve_forever
        self.access = phone_access.PhoneAccess(phone_handler.PhoneHandler)
        for target, name, value in (
            (config, "PHONE_CERTIFICATE_PATH", self.root / "phone" / "certificate.pem"),
            (config, "PHONE_HOST", HOME),
            (config, "PHONE_PORT", 0),
            (config, "OPENAI_KEY_PATH", self.root / "openai" / "api_key.json"),
            (config, "ANTHROPIC_KEY_PATH", self.root / "anthropic" / "api_key.json"),
            (phone_access.PhoneServer, "serve_forever", lambda phones: serve_forever(phones, 0.02)),
            (server, "phone_access", self.access),
            (server, "CHATGPT_AUTH_DIR", self.root / "chatgpt"),
            (server, "LIBRARY_DIR", self.root / "library"),
            (server, "CACHE_DIR", self.root / "cache"),
            (server, "VOCAB_DECK_CARDS_DIR", self.root / "cards"),
            (server, "VOCAB_BASKET_PATH", self.root / "basket.json"),
            (server, "TAGEBUCH_ENTRIES_DIR", self.root / "entries"),
            (server, "SPEAKING_DIR", self.root / "speaking"),
            (server, "STATS_PATH", self.root / "stats.json"),
            *([(server.SprechlyHandler, "log_message", mock.Mock())] if self.quiet else []),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.dict(os.environ, OPENAI_API_KEY="", ANTHROPIC_API_KEY="")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.access.switch, False)

    def switch_on(self, language="en"):
        status = self.access.switch(True, language)
        return status, Phone(status["links"][0])

    def signed_in(self, language="en"):
        status, phone = self.switch_on(language)
        self.assertEqual(phone.sign_in(status["code"]), (200, {}))
        return phone

    def local_app(self):
        httpd = ThreadingHTTPServer((HOME, 0), server.SprechlyHandler)
        thread = threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        host = f"{HOME}:{httpd.server_address[1]}"

        def request(method, path, body=None, **changes):
            headers = {"Origin": f"http://{host}", "Content-Type": "application/json", **changes}
            connection = HTTPConnection(host, timeout=5)
            try:
                connection.request(method, path, json.dumps(body) if isinstance(body, dict) else body,
                                   {name: value for name, value in headers.items() if value is not None})
                response = connection.getresponse()
                return response.status, response.read(), response.headers
            finally:
                connection.close()

        return request

    def connect(self, status, encrypted=False):
        connection = socket.create_connection((HOME, status["port"]), timeout=5)
        if encrypted:
            connection = trusting_context().wrap_socket(connection, server_hostname=HOME)
        self.addCleanup(connection.close)
        return connection

    def assert_closed_soon(self, *connections):
        started = time.monotonic()
        for connection in connections:
            try:
                self.assertEqual(connection.recv(1), b"")
            except (ConnectionError, ssl.SSLError):
                pass
        self.assertLess(time.monotonic() - started, 2)


class SwitchTests(PhoneServerCase):
    def test_it_starts_off_and_every_start_has_a_new_code(self):
        self.assertEqual(self.access.status(), {"enabled": False})
        self.assertEqual(self.access.switch(False), {"enabled": False})

        status, phone = self.switch_on()
        self.assertEqual({**status, "qr": None, "code": None}, {
            "enabled": True, "language": "en", "links": [f"https://{HOME}:{status['port']}"], "port": status["port"],
            "code": None, "locked": False, "qr": None, "phones": 0,
        })
        self.assertRegex(status["code"], r"^\d{8}$")
        self.assertEqual(self.access.switch(True), status)
        phone.sign_in(status["code"])
        self.assertEqual(self.access.status()["phones"], 1)

        self.assertEqual(self.access.switch(False), {"enabled": False})
        self.assertNotEqual(self.access.switch(True)["code"], status["code"])
        self.assertEqual(self.access.status()["phones"], 0)

    def test_the_qr_code_holds_the_address_and_the_code_behind_the_hash(self):
        with mock.patch.object(phone_access, "qr_modules", return_value=[[1]]) as qr_modules:
            status, _phone = self.switch_on()

        qr_modules.assert_called_once_with(f"https://{HOME}:{status['port']}/login#code={status['code']}")
        self.assertEqual(status["qr"], {"size": 1, "path": "M0 0h1v1h-1z"})

    def test_switching_off_ends_connections_and_sessions_at_once(self):
        status, phone = self.switch_on()
        phone.sign_in(status["code"])
        connections = self.connect(status), self.connect(status, encrypted=True)
        started = time.monotonic()

        self.access.switch(False)

        self.assertLess(time.monotonic() - started, 2)
        self.assert_closed_soon(*connections)
        with self.assertRaises(ConnectionRefusedError):
            self.connect(status)
        with mock.patch.object(config, "PHONE_PORT", status["port"]):
            self.assertEqual(self.access.switch(True)["port"], status["port"])
        self.assertEqual(phone.request("GET", "/api/status")[0], 401)

    def test_a_taken_port_moves_on_to_the_next_one(self):
        with socket.create_server((HOME, 0)) as taken:
            port = taken.getsockname()[1]
            with mock.patch.object(config, "PHONE_PORT", port):
                self.assertIn(self.switch_on()[0]["port"], range(port + 1, port + phone_access.PORT_COUNT))
                self.access.switch(False)
                with mock.patch.object(phone_access, "PORT_COUNT", 1), \
                        self.assertRaisesRegex(phone_access.PhoneAccessError, f"Ports {port} to {port} are all used"):
                    self.access.switch(True)
        self.assertEqual(self.access.status(), {"enabled": False})

    def test_problems_are_explained(self):
        with mock.patch.object(config, "PHONE_HOST", "0.0.0.0"), \
                mock.patch.object(phone_access, "local_addresses", return_value=[]), \
                self.assertRaisesRegex(phone_access.PhoneAccessError, "not in a network"):
            self.access.switch(True)
        with mock.patch.object(phone_access, "write_file_atomic", side_effect=OSError), \
                self.assertRaisesRegex(phone_access.PhoneAccessError, "Could not save the certificate"):
            self.access.switch(True)
        self.assertEqual(self.access.status(), {"enabled": False})

    def test_another_network_changes_address_and_certificate(self):
        status, _phone = self.switch_on()
        with mock.patch.object(self.access, "_addresses", return_value=["192.168.7.7"]):
            moved = self.access.status()
            names = x509.load_pem_x509_certificate(config.PHONE_CERTIFICATE_PATH.read_bytes()).extensions \
                .get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)
            self.assertEqual([str(name) for name in names], ["192.168.7.7"])
            self.assertEqual((moved["links"], moved["code"]), ([f"https://192.168.7.7:{status['port']}"], status["code"]))
            # Only the addresses shown in Settings are open, not every way into this computer.
            self.assert_closed_soon(self.connect(status))
        with mock.patch.object(self.access, "_addresses", return_value=[]):
            self.assertEqual((self.access.status()["links"], self.access.status()["qr"]), ([], {"size": 0, "path": ""}))

    def test_only_the_app_on_this_computer_can_use_the_switch(self):
        request = self.local_app()
        self.assertEqual(json.loads(request("GET", "/api/phone-access")[1]), {"enabled": False})
        for changes in ({"Origin": "https://example.com"}, {"Host": "example.com"}, {"Content-Type": "text/plain"}):
            with self.subTest(changes):
                self.assertEqual(request("POST", "/api/phone-access", {"enabled": True}, **changes)[0], 403)
        self.assertEqual(request("GET", "/api/phone-access", Origin="https://example.com")[0], 403)
        for body in ({}, {"enabled": "yes"}, {"enabled": 1}, b"[]", b"{"):
            with self.subTest(body):
                self.assertEqual(request("POST", "/api/phone-access", body)[0], 400)
        self.assertEqual(self.access.status(), {"enabled": False})

        status, answer, headers = request("POST", "/api/phone-access", {"enabled": True})
        self.assertEqual((status, headers["Cache-Control"]), (200, "no-store"))
        self.assertEqual(json.loads(answer), self.access.status())
        with mock.patch.object(self.access, "_start", side_effect=phone_access.PhoneAccessError("No network.")):
            self.access.switch(False)
            self.assertEqual(request("POST", "/api/phone-access", {"enabled": True})[:2], (503, b'{"error": "No network."}'))

    def test_the_phone_speaks_the_language_of_the_app(self):
        request = self.local_app()
        for sent, language in ({}, "en"), ({"language": "de"}, "de"), ({"language": "fr"}, "en"), ({"language": ["de"]}, "en"):
            with self.subTest(sent):
                status = json.loads(request("POST", "/api/phone-access", {"enabled": True, **sent})[1])
                self.assertEqual(status["language"], language)
                phone = Phone(status["links"][0])
                mark = f'<html data-phone="{language}" lang="en"'.encode()
                self.assertIn(mark, phone.request("GET", "/login")[1])
                phone.sign_in(status["code"])
                self.assertIn(mark, phone.request("GET", "/")[1])
        self.assertNotIn(b"data-phone=", request("GET", "/")[1])

    def test_closing_the_app_switches_it_off(self):
        status, _phone = self.switch_on()
        app = mock.Mock(server_address=(HOME, 1), serve_forever=mock.Mock(side_effect=KeyboardInterrupt))
        with mock.patch.object(server, "warm_saved_library_entry_cache"), \
                mock.patch.object(server, "add_bundled_certificates"), \
                redirect_stdout(io.StringIO()), self.assertRaises(KeyboardInterrupt):
            server.serve(app, [])

        self.assertEqual(self.access.status(), {"enabled": False})
        with self.assertRaises(ConnectionRefusedError):
            self.connect(status)

    def test_the_key_is_neither_in_backups_nor_served(self):
        request = self.local_app()
        phone = self.signed_in()
        server.create_speech_text_item("Am See", "Heute gehen wir an den See.")
        saved = config.PHONE_CERTIFICATE_PATH.read_bytes()

        status, data, _headers = request("GET", "/api/backup")
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertGreater(len(archive.namelist()), 1)
            for name in archive.namelist():
                self.assertNotRegex(name, "phone|certificate|pem")
                self.assertNotIn(b"PRIVATE KEY", archive.read(name))
            files = {name: archive.read(name) for name in archive.namelist() if name != "manifest.json"}

        def restore(extra):
            changed = io.BytesIO()
            with zipfile.ZipFile(changed, "w") as archive:
                for name, content in {**files, **extra}.items():
                    archive.writestr(name, content)
                archive.writestr("manifest.json", json.dumps({"format": backup.FORMAT, "files": archive.namelist()}))
            return request("POST", "/api/backup/restore", changed.getvalue(), **{
                "Content-Type": "application/zip", "X-Sprechly-Restore": "replace",
            })[0]

        self.assertEqual([restore({}), restore({"phone/certificate.pem": b"foreign"})], [200, 400])
        self.assertEqual(config.PHONE_CERTIFICATE_PATH.read_bytes(), saved)

        # Even when the data folder lies inside the folder of the app.
        with mock.patch.object(server, "ASSET_ROOT", self.root), mock.patch.object(server, "ROOT", self.root):
            self.assertEqual(request("GET", "/phone/certificate.pem")[0], 404)
            self.assertEqual(phone.request("GET", "/phone/certificate.pem")[0], 403)


class PhoneRequestTests(PhoneServerCase):
    def reached(self):
        """Replaces the app behind the checks, so only what gets past them is answered with 299."""
        def answer(handler):
            handler.rfile.read(int(handler.headers.get("Content-Length") or 0))
            handler.respond_bytes(299, b"", "text/plain")

        for name in ("do_GET", "do_POST"):
            patcher = mock.patch.object(server.SprechlyHandler, name, answer)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_every_route_of_the_app_is_closed_unless_it_is_on_the_list(self):
        self.reached()
        routes = app_routes()
        self.assertGreater(len(routes), 70)
        self.assertLessEqual({request.split()[1] for request in OPEN_ROUTES}, set(routes))
        phone = self.signed_in()
        guest = Phone(f"https://{phone.host}")

        for route in routes:
            for method in ("GET", "POST"):
                with self.subTest(method=method, route=route):
                    body = {"slug": "x"} if method == "POST" else None
                    self.assertEqual(guest.request(method, route, body)[0], 401)
                    self.assertEqual(phone.request(method, route, body)[0], 299 if f"{method} {route}" in OPEN_ROUTES else 403)

    def test_other_methods_are_closed(self):
        self.reached()
        phone = self.signed_in()
        for method in ("HEAD", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "X"):
            for path in ("/", "/api/status", "/api/library/list", "/login", "/static/js/app.js"):
                with self.subTest(method=method, path=path):
                    self.assertEqual(phone.request(method, path)[0], 403)
                    self.assertEqual(Phone(f"https://{phone.host}").request(method, path)[0], 401)

    def test_files_are_closed_unless_they_belong_to_the_page_or_a_text(self):
        self.reached()
        phone = self.signed_in()
        for path in ("/", "/?tab=vocab", "/static/js/app.js?v=1", "/static/css/features/phone.css", "/static/icon.svg",
                     "/static/backgrounds/violet-dusk.webp", "/library/am-see/audio/001.mp3?v=2", "/library/am-see/video/source.mp4",
                     "/speaking/topic/recording.webm"):
            with self.subTest(path):
                self.assertEqual(phone.request("GET", path)[0], 299)
                self.assertEqual(phone.request("POST", path, {})[0], 403)
        for path in ("/index.html", "/server.py", "/README.md", "/pyproject.toml", "/sprechly/config.py", "/static", "/static/",
                     "/static/js/", "/static/phone-login.html", "/static/.hidden.js", "/static/.git/x.js", "/library/", "/library/am-see/item.json",
                     "/library/am-see/audio/", "/library/am-see/audio/deep/001.mp3", "/speaking/topic", "/speaking/a/b/c",
                     "/library/../server.py/audio/x", "/library/x/audio/..", "/library/x/audio/%2e%2e", "/library/x/audio/..%2f..%2fitem.json",
                     "/static/%2e%2e/server.js", "/static/..%5c..%5cserver.js", "/static/js/app%00.js", "/library/x/audio/a%0d%0ab.mp3", "/static/js/app.js%00",
                     "/api/status/", "/API/status", "/api//status", "/api/%73tatus", "/api/library/list/../delete"):
            with self.subTest(path):
                self.assertEqual(phone.request("GET", path)[0], 403)
                self.assertEqual(phone.request("POST", path, {})[0], 403)

    def test_a_path_that_can_be_read_in_two_ways_is_refused(self):
        self.reached()
        phone = self.signed_in()
        for path, status in (("/api/status;x", 400), (f"https://{phone.host}/api/status", 400), ("http://example.com/api/status", 400),
                             ("https://[/api/status", 400), ("/api/status#x", 400), ("/api/backup;/api/status", 403),
                             ("/api/status;/api/backup", 403), ("/static/js/app.js;/../../server.py", 403), ("api/status", 403), ("*", 403)):
            for method in ("GET", "POST"):
                with self.subTest(method=method, path=path):
                    self.assertEqual(phone.raw(f"{method} {path} HTTP/1.1", f"Host: {phone.host}", f"Origin: https://{phone.host}",
                                               f"Cookie: {phone.cookie}", "Content-Length: 0"), status)

    def test_allowed_requests_work(self):
        phone = self.signed_in()
        sound = server.CACHE_DIR / "sound.mp4"
        sound.write_bytes(b"sound")
        transcript = {"snippets": [{"text": "Guten Tag, wie geht es dir?", "start": 0, "duration": 2}]}
        with mock.patch.object(server.youtube_import_service, "fetch_german_transcript", return_value=transcript), \
                mock.patch.object(server.youtube_import_service, "download_youtube_audio", return_value=sound):
            slug = server.create_youtube_library_item("Am See", "https://www.youtube.com/watch?v=abcdefghijk")["slug"]
        for kind, name in (("audio", "001.wav"), ("video", "source.mp4")):
            media = server.saved_item_dir(slug) / kind / name
            media.parent.mkdir(exist_ok=True)
            media.write_bytes(b"0123456789")
        card = server.save_vocab_card("Haus", "Haus", "Das Haus ist alt.")["card"]
        words = [{"word": "Hallo", "start": 0.1, "end": 0.6}]
        recognise = mock.Mock(return_value={"text": "Hallo", "words": words, "model": "german-small", "duration_seconds": 5.0})
        today = {"date": "2026-12-31", "speaking_seconds": 20, "log_id": "one"}
        topic, recording = {}, {}

        def add_topic():
            status, answer = phone.json("POST", "/api/speaking/topics", {
                "mode": "talk", "title": "Brot backen", "points": ["Hefe"], "minutes": 3})
            topic.update(answer["topic"])
            return status, answer

        def add_recording():
            status, answer = phone.upload("/api/speaking/recordings", {"topic_id": topic["id"], "duration_seconds": 5})
            recording.update(answer["recording"])
            return status, answer

        def part(path):
            status, body, headers = phone.request("GET", path, Range="bytes=2-4")
            self.assertEqual((headers["Content-Range"], body), ("bytes 2-4/10", b"234"))
            return status, body

        ids = lambda: {"topic_id": topic["id"], "id": recording["id"]}
        media_url = f"/library/{slug}"
        checks = {
            "GET /": lambda: phone.request("GET", "/"),
            "GET /static/**.css": lambda: phone.request("GET", "/static/css/main.css"),
            "GET /static/**.js": lambda: phone.request("GET", "/static/js/speaking/results.js"),
            "GET /static/**.svg": lambda: phone.request("GET", "/static/icon.svg"),
            "GET /static/**.webp": lambda: phone.request("GET", "/static/backgrounds/violet-dusk.webp"),
            "GET /api/status": lambda: phone.json("GET", "/api/status"),
            "GET /api/library/list": lambda: phone.json("GET", "/api/library/list"),
            "GET /library/*/audio/*": lambda: part(f"{media_url}/audio/001.wav?v=1"),
            "GET /library/*/video/*": lambda: part(f"{media_url}/video/source.mp4"),
            "POST /api/library/load": lambda: phone.json("POST", "/api/library/load", {"slug": slug}),
            "POST /api/library/playback-progress": lambda: phone.json("POST", "/api/library/playback-progress", {
                "slug": slug, "word_index": 1, "total_words": 6}),
            "GET /api/grammar/status": lambda: phone.json("GET", "/api/grammar/status"),
            "POST /api/grammar/lookup": lambda: phone.json("POST", "/api/grammar/lookup", {"lines": []}),
            "GET /api/local-provider/status": lambda: phone.json("GET", "/api/local-provider/status"),
            "POST /api/speech/recognize": lambda: phone.upload("/api/speech/recognize", {"expected": "Hallo"}, b"RIFF", "audio/wav"),
            "GET /api/stats/summary": lambda: phone.json("GET", "/api/stats/summary?year=2026&month=12"),
            "POST /api/stats/log": lambda: phone.json("POST", "/api/stats/log", today),
            "POST /api/library/practice": lambda: phone.json("POST", "/api/library/practice", {"slug": slug, "practice_seconds": 20}),
            "POST /api/speaking/topics": add_topic,
            "GET /api/speaking/topics": lambda: phone.json("GET", "/api/speaking/topics"),
            "POST /api/speaking/recordings": add_recording,
            "GET /speaking/*/*": lambda: phone.request("GET", f"/speaking/{topic['id']}/{recording['file']}", Range="bytes=0-1"),
            "POST /api/speaking/evaluate": lambda: phone.upload("/api/speaking/evaluate", ids(), b"RIFF", "audio/wav"),
            "GET /api/speaking/recording": lambda: phone.json(
                "GET", f"/api/speaking/recording?topic_id={topic['id']}&id={recording['id']}"),
            "POST /api/speaking/say": lambda: phone.request("POST", "/api/speaking/say", {"text": "Schlafen ist gesund."}),
            "POST /api/speaking/recordings/delete": lambda: phone.json("POST", "/api/speaking/recordings/delete", ids()),
            "POST /api/speaking/topics/delete": lambda: phone.json("POST", "/api/speaking/topics/delete", {"id": topic["id"]}),
            "GET /api/vocab/deck": lambda: phone.json("GET", "/api/vocab/deck"),
            "GET /api/vocab/review": lambda: phone.json("GET", "/api/vocab/review?limit=20"),
            "POST /api/vocab/review": lambda: phone.json("POST", "/api/vocab/review", {"card_key": card["key"], "rating": "good"}),
            "POST /api/vocab/review-audio": lambda: phone.request("POST", "/api/vocab/review-audio", {
                "text": "Das Haus ist alt.", "openai_voice": "coral"}),
        }
        self.assertEqual(set(checks), set(PHONE_REQUESTS))
        with mock.patch.object(server, "recognise_speech", recognise), \
                mock.patch.object(server, "request_local_audio", return_value=(b"RIFF", "wav")), \
                mock.patch.object(server, "request_vocab_sentence_audio", return_value=(b"RIFF", "wav")) as card_audio:
            for request, check in checks.items():
                with self.subTest(request):
                    answer = check()
                    self.assertIn(answer[0], (200, 206), answer[1])
                    self.assertTrue(answer[1])

        # The voice that costs money stays on this computer.
        card_audio.assert_called_once_with(text="Das Haus ist alt.", voice="", openai_voice="")
        self.assertEqual(recognise.call_count, 2)
        self.assertEqual(server.load_stats_store()["daily"]["2026-12-31"]["speaking_seconds"], 20)
        self.assertEqual(server.list_vocab_cards()["cards"][0]["srs"]["review_count"], 1)
        self.assertEqual(server.saved_item_playback_progress(slug)["word_index"], 1)

    def test_only_audio_of_recordings_leaves_the_speaking_folder(self):
        phone = self.signed_in()
        topic = phone.json("POST", "/api/speaking/topics", {"mode": "talk", "title": "Brot", "points": [], "minutes": 3})[1]["topic"]
        phone.upload("/api/speaking/recordings", {"topic_id": topic["id"], "duration_seconds": 5})
        others = [path.name for path in (server.SPEAKING_DIR / topic["id"]).iterdir() if path.suffix == ".json"]

        self.assertTrue(others)
        for name in others:
            self.assertEqual(phone.request("GET", f"/speaking/{topic['id']}/{name}")[0], 404)

    def test_a_long_request_is_refused_before_the_app_reads_it(self):
        self.reached()
        phone = self.signed_in()
        with mock.patch.object(phone_handler, "MAX_JSON_BYTES", 100), mock.patch.object(phone_handler, "MAX_RECORDING_BYTES", 200):
            for path, size, status in (("/api/library/load", 100, 299), ("/api/library/load", 101, 413), ("/api/library/load", 0, 413),
                                       ("/api/speaking/evaluate", 200, 299), ("/api/speaking/evaluate", 201, 413)):
                with self.subTest(path=path, size=size):
                    self.assertEqual(phone.request("POST", path, b"x" * size)[0], status)
            for changes in ({"Transfer-Encoding": "chunked", "Content-Length": None}, {"Content-Length": "-5"}, {"Content-Length": "many"}):
                with self.subTest(changes):
                    self.assertEqual(phone.request("POST", "/api/library/load", b"", **changes)[0], 413)

    def test_other_pages_and_other_names_are_refused(self):
        self.reached()
        phone = self.signed_in()
        port = phone.host.partition(":")[2]
        for origin in (f"http://{phone.host}", f"https://{HOME}", f"https://localhost:{port}", "https://example.com", "null", ""):
            with self.subTest(origin=origin):
                self.assertEqual(phone.request("GET", "/api/status", Origin=origin)[0], 403)
                self.assertEqual(phone.request("POST", "/api/library/load", {}, Origin=origin)[0], 403)
                self.assertEqual(phone.request("POST", "/login", {"code": "1"}, Origin=origin)[0], 403)
        # Only a GET may come without one, as when an address is opened or a sound is played.
        self.assertEqual(phone.request("GET", "/api/status", Origin=None)[0], 299)
        self.assertEqual(phone.request("POST", "/api/library/load", {}, Origin=None)[0], 403)
        self.assertEqual(phone.request("POST", "/login", {"code": "1"}, Origin=None)[0], 403)
        for host in ("example.com", f"example.com:{port}", f"localhost:{port}", HOME, f"{HOME}:1", ""):
            with self.subTest(host=host):
                for path in ("/", "/login", "/api/status"):
                    self.assertEqual(phone.request("GET", path, Host=host, Origin=None)[0], 421)
                self.assertEqual(phone.request("POST", "/login", {"code": "1"}, Host=host, Origin=f"https://{host}")[0], 421)

        self.assertEqual(phone.raw("GET /login HTTP/1.1", f"Host: {phone.host}"), 200)
        self.assertEqual(phone.raw("GET /login HTTP/1.1", f"Host: {phone.host}", "Host: example.com"), 421)
        self.assertEqual(phone.raw("GET /login HTTP/1.1"), 421)

    def test_a_phone_never_counts_as_the_app_on_this_computer(self):
        headers = {"Host": "127.0.0.1:8484", "Origin": "https://127.0.0.1:8484", "Content-Type": "application/json"}
        phone = mock.Mock(headers=headers, client_address=(HOME, 5), phone_connection=True)
        phone.server.server_address = (HOME, 8484)
        self.assertFalse(is_local_app_request(phone))
        self.assertTrue(is_same_origin_request(phone, mutation=True))
        phone.headers = {**headers, "Origin": "http://127.0.0.1:8484"}
        self.assertFalse(is_local_app_request(phone))
        self.assertFalse(is_same_origin_request(phone))
        app = mock.Mock(headers=phone.headers, client_address=(HOME, 5), phone_connection=False)
        app.server.server_address = (HOME, 8484)
        self.assertTrue(is_local_app_request(app))
        app.headers = headers
        self.assertFalse(is_same_origin_request(app))

    def test_the_page_learns_that_it_runs_on_a_phone_but_nothing_about_the_computer(self):
        request = self.local_app()
        phone = self.signed_in()
        for route in ("/api/status", "/api/local-provider/status", "/api/library/list", "/api/vocab/deck", "/api/speaking/topics"):
            with self.subTest(route):
                answer = json.dumps(phone.json("GET", route)[1])
                for private in (str(self.root), str(Path.home()), str(server.ROOT), "OPENAI", "api_key.json"):
                    self.assertNotIn(json.dumps(private)[1:-1], answer)
        here, there = json.loads(request("GET", "/api/status")[1]), phone.json("GET", "/api/status")[1]

        self.assertEqual((here["phone_connection"], there["phone_connection"]), (False, True))
        self.assertEqual((here["local_app_request"], there["local_app_request"]), (True, False))
        self.assertEqual(set(here) - set(there), {"warning"})
        with mock.patch.dict(os.environ, OPENAI_API_KEY="not-a-key"):
            self.assertTrue(json.loads(request("GET", "/api/status")[1])["api_key_present"])
            self.assertFalse(phone.json("GET", "/api/status")[1]["api_key_present"])

    def test_an_empty_list_entry_or_a_typo_opens_nothing(self):
        for request in PHONE_REQUESTS:
            method, path = request.split()
            self.assertIn(method, ("GET", "POST"))
            self.assertTrue(path.startswith("/"))
            self.assertTrue(phone_may_request(method, path.replace("**", "x").replace("*", "x")), request)
            self.assertFalse(phone_may_request({"GET": "POST", "POST": "GET"}[method], path.replace("*", "x") + "/x"), request)


class PhoneLoginRequestTests(PhoneServerCase):
    def test_nothing_is_served_before_the_login(self):
        status, phone = self.switch_on()

        self.assertEqual(phone.request("GET", "/login")[0], 200)
        answer = phone.request("GET", "/")
        self.assertEqual((answer[0], answer[2]["Location"], answer[1]), (303, "/login", b""))
        for path in ("/api/status", "/static/js/app.js", "/static/icon.svg", "/library/x/audio/001.mp3", "/x"):
            with self.subTest(path):
                self.assertEqual(phone.request("GET", path)[0], 401)
        phone.cookie = "__Host-sprechly-phone=" + "x" * 43
        self.assertEqual(phone.request("GET", "/api/status")[0], 401)
        phone.cookie = ""
        phone.sign_in(status["code"])
        self.assertEqual(phone.request("GET", "/api/status", Cookie=f"a=b; {phone.cookie}; c=d")[0], 200)
        self.assertEqual(phone.request("GET", "/api/status", Cookie=phone.cookie.replace("__Host-", ""))[0], 401)

    def test_the_cookie_stays_on_this_server_and_out_of_scripts(self):
        status, phone = self.switch_on()

        _status, _answer, headers = phone.request("POST", "/login", {"code": status["code"]})

        cookie, *flags = headers["Set-Cookie"].split("; ")
        self.assertRegex(cookie, r"^__Host-sprechly-phone=[\w-]{43}$")
        self.assertEqual(set(flags), {"Path=/", "Max-Age=43200", "Secure", "HttpOnly", "SameSite=Strict"})
        self.assertEqual(headers["Cache-Control"], "no-store")
        for path in ("/login", "/"):
            headers = phone.request("GET", path, Cookie=cookie)[2]
            self.assertEqual(headers["Content-Security-Policy"], "frame-ancestors 'none'")
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_wrong_codes_are_limited(self):
        status, phone = self.switch_on()
        wrong = f"{(int(status['code']) + 1) % 10 ** 8:08d}"

        for _ in range(phone_access.WRONG_CODES_PER_ADDRESS):
            code, answer, headers = phone.request("POST", "/login", {"code": wrong})
            self.assertEqual((code, json.loads(answer), headers["Set-Cookie"]),
                             (401, {"error": "This code is not right. Check it on your computer."}, None))
        self.assertEqual(phone.sign_in(status["code"]), (429, {"error": "Too many wrong codes. Wait 5 minutes, then try again."}))
        self.assertEqual(phone.cookie, "")
        self.assertFalse(self.access.status()["locked"])
        with mock.patch.object(phone_access, "WRONG_CODES_IN_TOTAL", 5):
            self.assertEqual(phone.sign_in(status["code"]), (429, {
                "error": "Too many wrong codes. Turn phone access off and on again on your computer, then use the new code."}))
            self.assertTrue(self.access.status()["locked"])

    def test_broken_logins_are_answered(self):
        status, phone = self.switch_on()
        for body, expected in ((b"", 400), (b"{", 400), (b"[]", 400), (b'{"code": null}', 401), (b'{"code": ["1"]}', 401),
                               (b'{"code": "%s"}' % (b"1" * 1100), 413)):
            with self.subTest(body[:20]):
                self.assertEqual(phone.request("POST", "/login", body, **{"Content-Type": "application/json"})[0], expected)
        self.assertEqual(phone.sign_in(int(status["code"]) if status["code"][0] != "0" else status["code"])[0], 200)


class PhoneLogTests(PhoneServerCase):
    quiet = False

    def test_neither_code_nor_cookie_is_logged(self):
        with redirect_stderr(io.StringIO()) as log:
            status, phone = self.switch_on()
            phone.sign_in("12 34")
            phone.sign_in(status["code"])
            phone.request("GET", f"/api/vocab/deck?q={status['code']}")
            phone.request("GET", f"/login#code={status['code']}")
            phone.request("GET", f"/{status['code']};x")
            phone.request("GET", "/api/openai-key")
            self.access.switch(False)

        lines = log.getvalue()
        self.assertIn('"POST /login" 200', lines)
        self.assertIn('"GET /api/vocab/deck" 200', lines)
        self.assertIn('"GET /api/openai-key" 403', lines)
        self.assertNotIn(status["code"], lines)
        self.assertNotIn(phone.cookie.partition("=")[2], lines)
        self.assertNotIn("Traceback", lines)

    def test_broken_requests_are_answered_without_an_error_in_the_log(self):
        with redirect_stderr(io.StringIO()) as log:
            phone = self.switch_on()[1]
            host = f"Host: {phone.host}"
            for lines, status in ((["GET"], 400), (["GET /login FTP/1.1", host], 400), (["GET /login HTTP/9.9", host], 505),
                                  (["GET /login x HTTP/1.1", host], 400), (["GET https://[/x HTTP/1.1", host], 400),
                                  (["GET /" + "x" * 70000 + " HTTP/1.1", host], 414), (["GET /login HTTP/1.1", *[host] * 200], 431)):
                with self.subTest(lines[0][:40]):
                    self.assertEqual(phone.raw(*lines), status)
            self.access.switch(False)

        self.assertNotIn("Traceback", log.getvalue())


class SlowPhoneTests(PhoneServerCase):
    def test_silent_connections_do_not_hold_up_others(self):
        status, phone = self.switch_on()
        for first in (b"", b"\x16", b"\x16\x03\x01\x02\x00\x01", b"G") * 4:
            self.connect(status).sendall(first)
        started = time.monotonic()

        self.assertEqual(phone.sign_in(status["code"])[0], 200)
        self.assertEqual(phone.request("GET", "/api/status")[0], 200)
        self.assertLess(time.monotonic() - started, 2)

    def test_the_number_of_connections_is_limited(self):
        def open_connections(count):
            end = time.monotonic() + 5
            while len(self.access._server._connections) != count and time.monotonic() < end:
                time.sleep(0.01)

        with mock.patch.object(phone_access, "CONNECTIONS_PER_ADDRESS", 3):
            status, phone = self.switch_on()
            waiting = [self.connect(status) for _ in range(3)]
            open_connections(3)
            with self.assertRaises(OSError):
                phone.request("GET", "/login")
            waiting[0].close()
            open_connections(2)
            self.assertEqual(phone.request("GET", "/login")[0], 200)
            open_connections(2)
        with mock.patch.object(phone_access, "CONNECTIONS_IN_TOTAL", 2):
            with self.assertRaises(OSError):
                phone.request("GET", "/login")

    def test_a_connection_that_never_signs_in_is_closed(self):
        phone = self.signed_in()
        status = self.access.status()
        with mock.patch.object(phone_access, "LOGIN_SECONDS", 0.5):
            encrypted = self.connect(status, encrypted=True)
            encrypted.sendall(b"GET /login HTTP/1.1\r\n")
            self.assert_closed_soon(self.connect(status), encrypted)

            # After the login there is time for uploads and for the check of a recording.
            with mock.patch.object(server, "list_saved_items", side_effect=lambda: time.sleep(0.8) or []):
                self.assertEqual(phone.request("GET", "/api/library/list")[0], 200)

    def test_a_request_that_never_ends_is_closed(self):
        with mock.patch.object(phone_access, "REQUEST_SECONDS", 0.2):
            phone = self.signed_in()
            connection = self.connect(self.access.status(), encrypted=True)
            connection.sendall((f"POST /api/library/load HTTP/1.1\r\nHost: {phone.host}\r\nOrigin: https://{phone.host}\r\n"
                                f"Cookie: {phone.cookie}\r\nContent-Type: application/json\r\nContent-Length: 50\r\n\r\n{{").encode())
            self.assert_closed_soon(connection)

    def test_an_address_without_https_leads_to_the_right_one(self):
        status, phone = self.switch_on()
        connection = self.connect(status)
        connection.sendall(b"GET /anything HTTP/1.1\r\nHost: example.com\r\n\r\n")

        answer = connection.recv(1000).decode()

        self.assertTrue(answer.startswith("HTTP/1.1 307 "))
        self.assertIn(f"\r\nLocation: https://{phone.host}/\r\n", answer)

    def test_old_encryption_is_refused(self):
        context = self.switch_on() and self.access._server.context
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)


if __name__ == "__main__":
    unittest.main()
