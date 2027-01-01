"""Loopback-only account controls and OAuth redirects."""

import html
from http import HTTPStatus
from http.cookies import SimpleCookie

from sprechly.routes.request_guard import require_local_app_request
from sprechly.chatgpt_auth import CALLBACK_PATH, COOKIE_NAME, LOGIN_TTL, ChatGPTAuthError

SIGN_IN_FAILED_GERMAN = "Die Anmeldung hat nicht geklappt. Geh zurück zu Sprechly und versuch es nochmal."


def local_request(handler, *, mutation=False):
    return require_local_app_request(
        handler,
        mutation=mutation,
        error_message="ChatGPT account controls are available only from the local Sprechly app.",
    )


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
            german = "Das hat geklappt. Geh zurück zu Sprechly. Dieses Fenster kannst du schliessen."
            if not status["plan_enabled"]:
                message = "You’re signed in without plan access. Return to Sprechly and choose Allow plan access to use AI features."
                german = ("Du bist angemeldet, aber Sprechly darf dein Abo noch nicht nutzen. "
                          "Geh zurück zu Sprechly und klicke auf «Zugriff auf Abo erlauben».")
            callback_page(handler, message, german)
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


def callback_page(handler, message, german=SIGN_IN_FAILED_GERMAN, *, success=True):
    title, language = "ChatGPT connected" if success else "ChatGPT connection", "en"
    # This window is outside the app, so the browser's language decides.
    if handler.headers.get("Accept-Language", "").lower().startswith("de"):
        title, message, language = "Anmeldung bei ChatGPT", german, "de-CH"
    body = (f"<!doctype html><html lang='{language}'><meta charset='utf-8'>"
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
