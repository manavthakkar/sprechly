"""The OpenAI API key for optional OpenAI TTS and opt-in AI text.

OPENAI_API_KEY in the environment wins; otherwise a key saved from Settings is
used. The saved file is private to the user and the key never goes back to the page.
"""

import hashlib
import json
import os
from socket import timeout as SocketTimeout
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sprechly import config
from sprechly.file_storage import read_stored_text, retry_while_in_use, write_file_atomic

MODELS_URL = "https://api.openai.com/v1/models"
MAX_KEY_LENGTH = 512
# Hash of a key OpenAI turned down since this server started; only that key is flagged.
_rejected_key_hash = ""


def _hash(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def mark_rejected(key):
    global _rejected_key_hash
    _rejected_key_hash = _hash(key) if key else ""


def text_enabled(key):
    """Consent belongs to this key, including when it comes from the environment."""
    if not key:
        return False
    try:
        return config.OPENAI_KEY_PATH.with_name("text_key.sha256").read_text(encoding="ascii").strip() == _hash(key)
    except (OSError, UnicodeError):
        return False


def set_text_enabled(enabled):
    if not isinstance(enabled, bool):
        raise ValueError("Choose whether to use your API key for AI features.")
    path = config.OPENAI_KEY_PATH.with_name("text_key.sha256")
    if not enabled:
        retry_while_in_use(lambda: path.unlink(missing_ok=True))
        return
    key = api_key()
    if not key or _hash(key) == _rejected_key_hash:
        raise ValueError("Set a valid OpenAI API key before using it for AI features.")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    write_file_atomic(path, _hash(key) + "\n")


def key_status():
    """What the page may know about the key: never the key itself."""
    key = api_key()
    source = api_key_source()
    return {
        "api_key_present": bool(key),
        "api_key_source": source,
        "api_key_rejected": bool(key) and _hash(key) == _rejected_key_hash,
        "api_key_text_enabled": text_enabled(key),
        # The last characters tell keys apart without revealing them.
        "api_key_hint": key[-4:] if len(key) >= 12 else "",
    }


def saved_api_key():
    try:
        data = json.loads(read_stored_text(config.OPENAI_KEY_PATH))
    except (OSError, ValueError):
        return ""
    return str(data.get("api_key") or "").strip() if isinstance(data, dict) else ""


def api_key_source():
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "environment"
    return "saved" if saved_api_key() else ""


def api_key():
    return os.environ.get("OPENAI_API_KEY", "").strip() or saved_api_key()


def check_api_key(key, *, urlopen_fn=urlopen):
    """Raises ValueError if OpenAI rejects the key; listing models costs nothing.

    Only 401 means a bad key: a restricted key may lack the model-list
    permission (403) and still be allowed to make speech.
    """
    request = Request(MODELS_URL, headers={"Authorization": f"Bearer {key}"})
    try:
        with urlopen_fn(request, timeout=20) as response:
            response.read()
    except HTTPError as exc:
        if exc.code == 401:
            raise ValueError("OpenAI did not accept this API key.") from exc
        if exc.code == 403:
            return
        raise RuntimeError("Could not check the key with OpenAI. Please try again.") from exc
    except (URLError, SocketTimeout, OSError) as exc:
        raise RuntimeError("Could not reach OpenAI to check the key. Please try again.") from exc


def save_api_key(key, *, urlopen_fn=urlopen):
    key = str(key or "").strip()
    if not key or len(key) > MAX_KEY_LENGTH or any(ch.isspace() for ch in key):
        raise ValueError("Paste an OpenAI API key.")
    check_api_key(key, urlopen_fn=urlopen_fn)
    if _rejected_key_hash == _hash(key):
        mark_rejected("")
    path = config.OPENAI_KEY_PATH
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # mkstemp creates the file 0600, so the key is never readable by others.
    write_file_atomic(path, json.dumps({"api_key": key}) + "\n")


def remove_api_key():
    if api_key_source() != "environment":
        set_text_enabled(False)
    try:
        retry_while_in_use(config.OPENAI_KEY_PATH.unlink)
    except FileNotFoundError:
        pass
