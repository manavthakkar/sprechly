"""The only way in for a phone: the login first, then the exercises that request_guard allows."""

import io
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlparse

from sprechly.http_handler import SprechlyHandler
from sprechly.routes import phone_routes
from sprechly.routes.request_guard import phone_may_request
from sprechly.routes.speech_routes import MAX_RECORDING_BYTES

MAX_JSON_BYTES = 1024 * 1024
RECORDING_ROUTES = {"/api/speech/recognize", "/api/speaking/recordings", "/api/speaking/evaluate"}


class PhoneHandler(SprechlyHandler):
    # Read by request_guard. Set by this server, so no request can claim or hide it.
    phone_connection = True
    # Needed for the answer to a request that is too broken to have one.
    path = ""

    def version_string(self):
        return "Sprechly"

    def parse_request(self):
        # Every method comes through here, so nothing of the app runs before the checks.
        return super().parse_request() and self.admit()

    def admit(self):
        path = self.path.partition("?")[0]
        try:
            clear = urlparse(self.path).path == path
        except ValueError:
            clear = False
        # This line goes to the log.
        self.requestline = f"{self.command} {path if clear else ''}"
        if not clear:
            # Such as ";" or a whole address, which the routes and the file server read differently.
            self.path = ""
            return self.refuse(HTTPStatus.BAD_REQUEST, "This address is not valid.")
        host = self.server.own_host(self.connection)
        if self.headers.get_all("Host") != [host]:
            # Another name for this computer can be a trick of a foreign page (DNS rebinding).
            return self.refuse(HTTPStatus.MISDIRECTED_REQUEST,
                               "Open Sprechly with the address from Settings on your computer.")
        origin = self.headers.get("Origin")
        if origin != f"https://{host}" and (origin is not None or self.command != "GET"):
            return self.refuse(HTTPStatus.FORBIDDEN, "Only the Sprechly page can do this.")
        if path == "/login" and self.command in ("GET", "POST"):
            phone_routes.handle_login(self)
            return False
        if not self.server.login.knows(phone_routes.session_token(self)):
            if path == "/" and self.command == "GET":
                phone_routes.redirect_to_login(self)
                return False
            return self.refuse(HTTPStatus.UNAUTHORIZED, phone_routes.LOGIN_MESSAGE)
        if not phone_may_request(self.command, path):
            return self.refuse(HTTPStatus.FORBIDDEN,
                               "This is not available on your phone. Use Sprechly on your computer.")
        if self.command == "POST":
            limit = MAX_RECORDING_BYTES if path in RECORDING_ROUTES else MAX_JSON_BYTES
            if not 0 < self.body_size() <= limit:
                return self.refuse(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "This is too long to send.")
        self.server.allow_long_request(self.connection)
        return True

    def body_size(self):
        if self.headers.get("Transfer-Encoding"):
            return -1
        try:
            return int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return -1

    def refuse(self, status, message):
        # A browser drops the answer when the connection closes while it is still sending.
        remaining = min(self.body_size(), MAX_RECORDING_BYTES)
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 64 * 1024))
            if not chunk:
                break
            remaining -= len(chunk)
        self.respond_json(status, {"error": message})
        return False

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        super().end_headers()

    def marked_page(self, name):
        """The mark also tells the language. It is there from the start, so the page never shows
        what a phone may not use, not even while it loads."""
        page = (Path(self.app.ASSET_ROOT) / name).read_bytes()
        return page.replace(b"<html ", b'<html data-phone="%s" ' % self.server.language.encode("ascii"), 1)

    def send_head(self):
        if urlparse(self.path).path != "/":
            return super().send_head()
        page = self.marked_page("index.html")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        return io.BytesIO(page)
