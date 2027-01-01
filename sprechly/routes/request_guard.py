"""Request checks for Sprechly pages and loopback-only actions."""

import ipaddress
import re
from functools import wraps
from http import HTTPStatus
from urllib.parse import unquote, urlparse

from sprechly.openai_client import allow_billed_text, text_provider_pin, text_uses_api_key

LOCAL_APP_ONLY_MESSAGE = "This action is available only from the local Sprechly app."

# Everything a phone may ask for after the login (sprechly/phone_handler.py). The phone server
# refuses the rest, so a new route stays closed there until it is added to this list.
# Nothing here may cost money, change settings, or create, change or delete library texts.
# "*" is one part of a path, "**" also covers folders.
PHONE_REQUESTS = (
    # The page
    "GET /",
    "GET /static/**.css",
    "GET /static/**.js",
    "GET /static/**.svg",
    "GET /static/**.webp",
    "GET /api/status",
    # Library and Practice
    "GET /api/library/list",
    "GET /library/*/audio/*",
    "GET /library/*/video/*",
    "POST /api/library/load",
    "POST /api/library/playback-progress",
    "GET /api/grammar/status",
    "POST /api/grammar/lookup",
    # Word check
    "GET /api/local-provider/status",
    "POST /api/speech/recognize",
    # Practice time
    "GET /api/stats/summary",
    "POST /api/stats/log",
    "POST /api/library/practice",
    # Speaking
    "GET /api/speaking/topics",
    "GET /api/speaking/recording",
    "GET /speaking/*/*",
    "POST /api/speaking/topics",
    "POST /api/speaking/topics/delete",
    "POST /api/speaking/recordings",
    "POST /api/speaking/recordings/delete",
    "POST /api/speaking/evaluate",
    "POST /api/speaking/say",
    # Vocab review
    "GET /api/vocab/deck",
    "GET /api/vocab/review",
    "POST /api/vocab/review",
    "POST /api/vocab/review-audio",
)
_PHONE_PATTERNS = [
    re.compile(re.escape(request).replace(r"\*\*", ".+").replace(r"\*", "[^/]+")) for request in PHONE_REQUESTS
]


def phone_may_request(method, path):
    plain = unquote(path)
    if not plain.isprintable() or any(part.startswith(".") for part in re.split(r"[/\\]", plain)):
        return False
    return any(pattern.fullmatch(f"{method} {path}") for pattern in _PHONE_PATTERNS)


def is_phone_request(handler):
    """True on the server for phones, whatever the request says about itself."""
    return getattr(handler, "phone_connection", False) is True


def is_same_origin_request(handler, *, mutation=False):
    """Check browser origin headers, allowing JSON clients that omit Origin."""
    host = handler.headers.get("Host")
    origin = handler.headers.get("Origin")
    scheme = "https" if is_phone_request(handler) else "http"
    if not host or (origin is not None and origin != f"{scheme}://{host}"):
        return False
    return not mutation or (
        handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json"
        and handler.headers.get("Sec-Fetch-Site") not in {"cross-site", "same-site"}
    )


def is_local_app_request(handler, *, mutation=False):
    """True when the request comes from this loopback server's own pages."""
    if is_phone_request(handler):
        return False
    try:
        host = urlparse(f"http://{handler.headers.get('Host', '')}")
        port = handler.server.server_address[1]
        return (
            ipaddress.ip_address(handler.client_address[0]).is_loopback
            and host.hostname in {"127.0.0.1", "localhost", "::1"}
            and (host.port or 80) == port
            and not host.username and not host.password
            and is_same_origin_request(handler, mutation=mutation)
        )
    except (ValueError, TypeError, AttributeError):
        return False


def require_local_app_request(handler, *, mutation=False, error_message=LOCAL_APP_ONLY_MESSAGE):
    """Respond 403 and return False unless the request is from the local app."""
    if is_local_app_request(handler, mutation=mutation):
        return True
    handler.respond_json(HTTPStatus.FORBIDDEN, {"error": error_message})
    return False


def restrict_text_billing(route):
    """Keep the caller's permission and first provider through every batch, even after a disconnect."""
    @wraps(route)
    def guarded(handler):
        token = allow_billed_text.set(is_local_app_request(handler, mutation=True))
        pin_token = text_provider_pin.set({})
        try:
            return route(handler)
        finally:
            text_provider_pin.reset(pin_token)
            allow_billed_text.reset(token)

    return guarded


def refuse_billed_text_from_other_devices(handler):
    """Respond 403 and return True when another device would spend the owner's
    API key on AI text (no ChatGPT plan is connected)."""
    if is_local_app_request(handler, mutation=True) or not text_uses_api_key(handler.app.get_chatgpt_auth()):
        return False
    handler.respond_json(HTTPStatus.FORBIDDEN, {
        "error": "AI features on other devices need a connected ChatGPT plan.",
    })
    return True
