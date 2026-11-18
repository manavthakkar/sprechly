"""Checks for endpoints that only the local Sprechly app may call."""

import ipaddress
from http import HTTPStatus
from urllib.parse import urlparse

LOCAL_APP_ONLY_MESSAGE = "This action is available only from the local Sprechly app."


def is_local_app_request(handler, *, mutation=False):
    """True when the request comes from this loopback server's own pages.

    A mutation must also be a JSON request that the browser did not mark as
    cross-site, so another page cannot trigger it with a simple form post.
    """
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
        return bool(valid)
    except (ValueError, TypeError, AttributeError):
        return False


def require_local_app_request(handler, *, mutation=False, error_message=LOCAL_APP_ONLY_MESSAGE):
    """Respond 403 and return False unless the request is from the local app."""
    if is_local_app_request(handler, mutation=mutation):
        return True
    handler.respond_json(HTTPStatus.FORBIDDEN, {"error": error_message})
    return False
