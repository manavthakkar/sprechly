"""The switch for phone access in Settings, and the login of the server for phones."""

from http import HTTPStatus

from sprechly.phone_access import SESSION_SECONDS, PhoneAccessError, TooManyWrongCodes, WrongCode
from sprechly.routes.request_guard import require_local_app_request

LOGIN_MESSAGE = "Your phone is not signed in. Enter the code from your computer again."
# The __Host- prefix makes browsers insist on HTTPS and on this exact address.
SESSION_COOKIE = "__Host-sprechly-phone"
MAX_LOGIN_BYTES = 1024


def handle_access_status_request(handler):
    if require_local_app_request(handler):
        _answer(handler, handler.app.phone_access.status)


def handle_access_switch_request(handler):
    if not require_local_app_request(handler, mutation=True):
        return
    payload, error = handler.read_json_body()
    if error or not isinstance(payload.get("enabled"), bool):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "Choose whether phone access is on."})
        return
    _answer(handler, lambda: handler.app.phone_access.switch(payload["enabled"], payload.get("language")))


def _answer(handler, action):
    try:
        status = action()
    except PhoneAccessError as exc:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
    else:
        handler.respond_json(HTTPStatus.OK, status)


def session_token(handler):
    for part in handler.headers.get("Cookie", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == SESSION_COOKIE:
            return value
    return ""


def redirect_to_login(handler):
    handler.respond_bytes(HTTPStatus.SEE_OTHER, b"", "text/plain", {"Location": "/login", "Cache-Control": "no-store"})


def handle_login(handler):
    if handler.command == "GET":
        handler.respond_bytes(HTTPStatus.OK, handler.marked_page("static/phone-login.html"), "text/html; charset=utf-8", {
            "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
        })
        return
    if handler.body_size() > MAX_LOGIN_BYTES:
        handler.refuse(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "This is too long to send.")
        return
    payload, error = handler.read_json_body()
    if error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, error)
        return
    try:
        token = handler.server.login.open_session(
            handler.client_address[0], str(payload.get("code") or ""), session_token(handler))
    except WrongCode as exc:
        status = HTTPStatus.TOO_MANY_REQUESTS if isinstance(exc, TooManyWrongCodes) else HTTPStatus.UNAUTHORIZED
        handler.respond_json(status, {"error": str(exc)})
        return
    handler.respond_bytes(HTTPStatus.OK, b"{}", "application/json", {
        "Set-Cookie": f"{SESSION_COOKIE}={token}; Path=/; Max-Age={SESSION_SECONDS}; Secure; HttpOnly; SameSite=Strict",
        "Cache-Control": "no-store",
    })
