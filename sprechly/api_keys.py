"""The learner's own API keys: OpenAI (TTS and opt-in AI text) and Anthropic (opt-in AI text).

A key in the environment wins; otherwise a key saved from Settings is used. The saved
file is private to the user and the key never goes back to the page.
"""

import hashlib
import json
import os
import re
from http.client import HTTPException
from threading import Lock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sprechly import config
from sprechly.file_storage import read_stored_text, retry_while_in_use, write_file_atomic

MAX_KEY_LENGTH = 512
# Only one key may pay for AI text, so switching one on and the other off is one step.
_text_lock = Lock()


def _unlink(path):
    retry_while_in_use(lambda: path.unlink(missing_ok=True))


class ApiKey:
    def __init__(self, name, env, status_prefix, path, models_url, headers):
        self.name = name
        self.env = env
        self.status_prefix = status_prefix
        self._path = path  # a function, so a changed config path is used at once
        self.models_url = models_url
        self.headers = headers
        self.other = None
        # Hash of a key the provider turned down since this server started; only that key is flagged.
        self._rejected_key_hash = ""

    @property
    def text_path(self):
        return self._path().with_name("text_key.sha256")

    @staticmethod
    def _hash(key):
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def mark_rejected(self, key):
        self._rejected_key_hash = self._hash(key) if key else ""

    def text_enabled(self, key):
        """Consent belongs to this key, including when it comes from the environment."""
        if not key:
            return False
        try:
            return self.text_path.read_text(encoding="ascii").strip() == self._hash(key)
        except (OSError, UnicodeError):
            return False

    def set_text_enabled(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("Choose whether to use your API key for AI features.")
        with _text_lock:
            if not enabled:
                _unlink(self.text_path)
                return
            key = self.api_key()
            if not key or self._hash(key) == self._rejected_key_hash:
                raise ValueError(f"Set a valid {self.name} API key before using it for AI features.")
            # The other key first: a failure in between leaves neither one paying.
            _unlink(self.other.text_path)
            self.text_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            write_file_atomic(self.text_path, self._hash(key) + "\n")

    def key_status(self):
        """What the page may know about the key: never the key itself."""
        key = self.api_key()
        status = {
            "present": bool(key),
            "source": self.api_key_source(),
            "rejected": bool(key) and self._hash(key) == self._rejected_key_hash,
            "text_enabled": self.text_enabled(key),
            # The last characters tell keys apart without revealing them.
            "hint": key[-4:] if len(key) >= 12 else "",
        }
        return {f"{self.status_prefix}_{field}": value for field, value in status.items()}

    def text_ready(self, status=None):
        status = status or self.key_status()
        return (status[f"{self.status_prefix}_present"] and status[f"{self.status_prefix}_text_enabled"]
                and not status[f"{self.status_prefix}_rejected"])

    def saved_api_key(self):
        try:
            data = json.loads(read_stored_text(self._path()))
        except (OSError, ValueError):
            return ""
        return str(data.get("api_key") or "").strip() if isinstance(data, dict) else ""

    def api_key_source(self):
        if os.environ.get(self.env, "").strip():
            return "environment"
        return "saved" if self.saved_api_key() else ""

    def api_key(self):
        return os.environ.get(self.env, "").strip() or self.saved_api_key()

    def check_api_key(self, key, *, urlopen_fn=urlopen):
        """Raises ValueError if the provider rejects the key; listing models costs nothing.

        Only 401 means a bad key: a restricted key may lack the model-list
        permission (403) and still be allowed to make speech or text.
        """
        request = Request(self.models_url, headers=self.headers(key))
        try:
            with urlopen_fn(request, timeout=20) as response:
                return response.read()
        except HTTPError as exc:
            if exc.code == 401:
                raise ValueError(f"{self.name} did not accept this API key.") from exc
            if exc.code == 403:
                return b""
            raise RuntimeError(f"Could not check the key with {self.name}. Please try again.") from exc
        except (OSError, HTTPException) as exc:
            raise RuntimeError(f"Could not reach {self.name} to check the key. Please try again.") from exc

    def save_api_key(self, key, *, urlopen_fn=urlopen):
        key = str(key or "").strip()
        if not key or len(key) > MAX_KEY_LENGTH or any(ch.isspace() for ch in key):
            raise ValueError(f"Paste an {self.name} API key.")
        self.check_api_key(key, urlopen_fn=urlopen_fn)
        if self._rejected_key_hash == self._hash(key):
            self.mark_rejected("")
        path = self._path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # mkstemp creates the file 0600, so the key is never readable by others.
        write_file_atomic(path, json.dumps({"api_key": key}) + "\n")

    def remove_api_key(self):
        if self.api_key_source() != "environment":
            self.set_text_enabled(False)
        try:
            retry_while_in_use(self._path().unlink)
        except FileNotFoundError:
            pass


def model_family(model):
    """The kind of a Claude model, such as "sonnet" in claude-sonnet-5-6."""
    match = re.search(r"[a-z]{3,}", model.removeprefix("claude-"))
    return match.group() if match else ""


class AnthropicKey(ApiKey):
    """Also remembers the Claude model. An empty choice is automatic: the newest Sonnet."""

    _models = ("", [])  # the hash of the key they were listed for, and the models

    @property
    def model_path(self):
        return self._path().with_name("model.txt")

    def models(self, *, refresh=False, urlopen_fn=urlopen):
        """The models this key may use, newest first. Empty if Anthropic does not list them."""
        key = self.api_key()
        if not key:
            return []
        listed_for, models = self._models
        if refresh or listed_for != self._hash(key):
            try:
                raw = self.check_api_key(key, urlopen_fn=urlopen_fn)
            except ValueError:
                self.mark_rejected(key)
                raise
            try:
                data = json.loads(raw)["data"] if raw else []
                if not isinstance(data, list) or any(
                    not isinstance(item.get("id"), str) or not item["id"] for item in data
                ):
                    raise ValueError
                models = [
                    {"id": item["id"], "name": item.get("display_name") or item["id"]}
                    for item in sorted(data, key=lambda item: item.get("created_at") or "", reverse=True)
                ]
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise RuntimeError("Could not read the list of Claude models. Please try again.") from exc
            self._models = (self._hash(key), models)
        return models

    def chosen_model(self):
        try:
            return self.model_path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            return ""

    def choose_model(self, model):
        if model == "":
            _unlink(self.model_path)
            return
        if model not in [item["id"] for item in self.models()]:
            raise ValueError("Choose one of the listed Claude models.")
        self.model_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_file_atomic(self.model_path, model + "\n")

    def text_model(self, *, refresh=False, urlopen_fn=urlopen):
        """The chosen model while it is offered, else the newest of its kind, else the newest Sonnet."""
        chosen = self.chosen_model()
        try:
            ids = [item["id"] for item in self.models(refresh=refresh, urlopen_fn=urlopen_fn)]
        except ValueError as exc:
            raise RuntimeError(str(exc)) from exc
        except RuntimeError:
            ids = []
        if not ids or chosen in ids:
            return chosen or config.ANTHROPIC_TEXT_MODEL
        for family in (model_family(chosen), "sonnet"):
            for model in ids:
                if family and model_family(model) == family:
                    return model
        return ids[0]


openai_key = ApiKey(
    "OpenAI", "OPENAI_API_KEY", "api_key", lambda: config.OPENAI_KEY_PATH,
    "https://api.openai.com/v1/models", lambda key: {"Authorization": f"Bearer {key}"},
)
anthropic_key = AnthropicKey(
    "Anthropic", "ANTHROPIC_API_KEY", "anthropic_key", lambda: config.ANTHROPIC_KEY_PATH,
    "https://api.anthropic.com/v1/models?limit=1000",
    lambda key: {"x-api-key": key, "anthropic-version": config.ANTHROPIC_API_VERSION},
)
openai_key.other, anthropic_key.other = anthropic_key, openai_key
