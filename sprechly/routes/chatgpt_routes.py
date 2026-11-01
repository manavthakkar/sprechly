"""Loopback-only account controls and OAuth redirects."""

import html
import ipaddress
from http import HTTPStatus
from http.cookies import SimpleCookie
from urllib.parse import urlparse

from sprechly.chatgpt_auth import CALLBACK_PATH, COOKIE_NAME, LOGIN_TTL, ChatGPTAuthError


def local_request(handler, *, mutation=False):
    try:
        host = urlparse(f"http://{handler.headers.get('Host', '')}")
        port = handler.server.server_address[1]
        valid = (
            ipaddress.ip_address(handler.client_address[0]).is_loopback
            and host.hostname in {"127.0.0.1", "localhost", "::1"}
            and (host.port or 80) == port
            and not host.username and not host.password
        )
        origin = handler.headers.get("Origin")
        if origin:
            valid = valid and origin == f"http://{handler.headers.get('Host', '')}"
        if mutation:
            valid = valid and handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json"
            valid = valid and handler.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"}
        if valid:
            return True
    except (ValueError, TypeError):
        pass
    handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "ChatGPT account controls are available only from the local Sprechly app."})
    return False


def auth_json(handler, operation):
    try:
        payload = operation()
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except ChatGPTAuthError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except (OSError, RuntimeError):
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": "Could not update the ChatGPT connection. Please try again."})
        return
    handler.respond_json(HTTPStatus.OK, payload)


def handle_get(handler, route, query):
    if route not in {"/api/chatgpt/status", "/api/chatgpt/models", "/auth/chatgpt/authorize", CALLBACK_PATH}:
        return False
    if not local_request(handler):
        return True
    auth = handler.app.get_chatgpt_auth()
    if route == "/api/chatgpt/status":
        auth_json(handler, auth.status)
    elif route == "/api/chatgpt/models":
        refresh = (query.get("refresh") or [""])[0] == "1"
        auth_json(handler, lambda: auth.models_with_selection(refresh=refresh))
    elif route == "/auth/chatgpt/authorize":
        try:
            url, cookie = auth.authorize((query.get("ticket") or [""])[0])
            handler.send_response(HTTPStatus.FOUND)
            handler.send_header("Location", url)
            handler.send_header("Set-Cookie", f"{COOKIE_NAME}={cookie}; Path=/auth/chatgpt; HttpOnly; SameSite=Lax; Max-Age={LOGIN_TTL}")
            # end_headers adds Cache-Control and Referrer-Policy for these routes.
            handler.send_header("Cross-Origin-Opener-Policy", "same-origin")
            handler.send_header("Content-Length", "0")
            handler.end_headers()
        except ChatGPTAuthError as exc:
            callback_page(handler, str(exc), success=False)
    else:
        cookies = SimpleCookie()
        try:
            cookies.load(handler.headers.get("Cookie", ""))
            cookie = cookies[COOKIE_NAME].value if COOKIE_NAME in cookies else ""
            if any(len(values) != 1 for values in query.values()):
                raise ChatGPTAuthError("ChatGPT sign-in could not be verified. Please try again.")
            status = auth.complete_login({key: values[0] for key, values in query.items()}, cookie)
            message = "You’re connected. Return to Sprechly; you can close this window."
            if not status["plan_enabled"]:
                message = "You’re signed in without plan access. Return to Sprechly and choose Allow plan access to use AI features."
            callback_page(handler, message)
        except ChatGPTAuthError as exc:
            callback_page(handler, str(exc), success=False)
        except Exception:
            callback_page(handler, "Could not finish ChatGPT sign-in. Return to Sprechly and try again.", success=False)
    return True


def handle_post(handler, route):
    if route not in {"/api/chatgpt/connect", "/api/chatgpt/cancel", "/api/chatgpt/disconnect", "/api/chatgpt/model"}:
        return False
    if not local_request(handler, mutation=True):
        return True
    payload, error = handler.read_json_body()
    if error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "Expected a JSON object."})
        return True
    auth = handler.app.get_chatgpt_auth()
    if route == "/api/chatgpt/connect":
        auth_json(handler, lambda: auth.start_login(handler.server.server_address[1], str(payload.get("account_id") or "")))
    elif route == "/api/chatgpt/cancel":
        auth_json(handler, auth.cancel_login)
    elif route == "/api/chatgpt/disconnect":
        auth_json(handler, auth.disconnect)
    else:
        auth_json(handler, lambda: auth.set_model(str(payload.get("model") or "")))
    return True


def callback_page(handler, message, *, success=True):
    title = "ChatGPT connected" if success else "ChatGPT connection"
    body = (f"<!doctype html><html lang='en'><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>{title} · Sprechly</title><h1>{title}</h1>"
            f"<p>{html.escape(message)}</p></html>").encode("utf-8")
    handler.send_response(HTTPStatus.OK if success else HTTPStatus.BAD_REQUEST)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    handler.send_header("Set-Cookie", f"{COOKIE_NAME}=; Path=/auth/chatgpt; HttpOnly; SameSite=Lax; Max-Age=0")
    handler.end_headers()
    handler.wfile.write(body)
