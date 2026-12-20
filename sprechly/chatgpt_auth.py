"""Native ChatGPT plan authorization for this local app.

OAuth credentials stay in a protected server-side file. Only account labels,
connection state and model names are exposed to the browser.
"""

import base64
import copy
import functools
import hashlib
import json
import math
import os
import secrets
import time
import uuid
from contextlib import contextmanager
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

import jwt

from sprechly.config import SETTINGS_LOCATION
from sprechly.file_storage import read_stored_text, write_file_atomic


ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
AUTHORIZE_URL = f"{ISSUER}/api/accounts/authorize"
TOKEN_URL = f"{ISSUER}/api/accounts/oauth/token"
DISCOVERY_URL = f"{ISSUER}/.well-known/openid-configuration"
PLAN_SCOPE = "chatgpt.tokens.use.direct"
SCOPES = f"openid profile email offline_access resource.invoke {PLAN_SCOPE}"
CALLBACK_PATH = "/auth/chatgpt/callback"
COOKIE_NAME = "sprechly_chatgpt_signin"
LOGIN_TTL = 600


def numeric_date(value):
    """A JWT time: a finite number of seconds, never a string, bool or Infinity."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError
    return value


class ChatGPTAuthError(RuntimeError):
    pass


@contextmanager
def credential_lock(directory):
    """Serialize rotating refresh tokens across threads and app processes."""
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (directory / "session.lock").open("a+b") as handle:
        os.chmod(handle.name, 0o600)
        if os.name == "nt":
            import msvcrt

            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


class ChatGPTAuth:
    def __init__(self, directory, *, urlopen_fn=None):
        self.directory = Path(directory)
        self.path = self.directory / "accounts.json"
        self.urlopen = urlopen_fn or urlopen
        # Serializes credential writes and token refresh (with credential_lock
        # across processes). status() never takes it, so a slow refresh or
        # sign-in exchange does not stall status polling.
        self.lock = RLock()
        # Guards in-memory sign-in state and the model cache; never held
        # across network I/O.
        self.state_lock = RLock()
        self.pending = {}
        self.login_error = ""
        self.models_cache = {}
        self.discovery_cache = None
        self.jwks_cache = None
        self.jwks_saved_at = 0
        # (file signature, parsed data) of the last accounts.json read.
        self.load_cache = None

    def _load(self):
        try:
            # Writes are atomic replaces, so an unchanged signature means
            # unchanged contents; skip re-parsing on every AI request.
            stat = self.path.stat()
            signature = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
            cached = self.load_cache
            if cached is not None and cached[0] == signature:
                return copy.deepcopy(cached[1])
            data = json.loads(read_stored_text(self.path))
            if (
                data.get("version") != 1
                or not isinstance(data.get("accounts"), dict)
                or not isinstance(data.get("active_account_id"), str)
                or not isinstance(data.get("host_id"), str)
                or not isinstance(data.get("unverified_client_id", ""), str)
                or any(not isinstance(account, dict) or not isinstance(account.get("label"), str)
                       for account in data["accounts"].values())
            ):
                raise ValueError
            self.load_cache = (signature, copy.deepcopy(data))
            return data
        except FileNotFoundError:
            return {"version": 1, "host_id": "", "active_account_id": "", "accounts": {}}
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            raise ChatGPTAuthError("Could not read the saved ChatGPT connection.") from exc

    def _save(self, data):
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_file_atomic(self.path, json.dumps(data, indent=2) + "\n")
        os.chmod(self.path, 0o600)
        stat = self.path.stat()
        self.load_cache = ((stat.st_mtime_ns, stat.st_size, stat.st_ino), copy.deepcopy(data))

    def _prune_pending(self):
        # A callback mid-exchange finishes or fails on its own.
        expired = [key for key, tx in self.pending.items()
                   if tx["expires_at"] <= time.time() and not tx.get("exchanging")]
        for key in expired:
            del self.pending[key]
        if expired:
            self.login_error = "ChatGPT sign-in expired. Please try again."

    @staticmethod
    def _account_ready(account):
        return bool(account.get("id_token")) and PLAN_SCOPE in account.get("scopes", []) and bool(account.get("access_token"))

    def status(self):
        # Read credentials inside the same state_lock section as pending: a
        # callback saves its credentials before it drops its pending entry
        # (under state_lock), so seeing pending=False guarantees the saved
        # result is visible. This is a local file read, never network I/O.
        with self.state_lock:
            data = self._load()
            account_id = data["active_account_id"]
            account = data["accounts"].get(account_id, {})
            connected = bool(account.get("id_token"))
            self._prune_pending()
            models = self.models_cache.get(account_id, [])
            pending = bool(self.pending)
            error = self.login_error
        return {
            "connected": connected,
            "plan_enabled": connected and PLAN_SCOPE in account.get("scopes", []),
            "ready": self._account_ready(account),
            "active_account_id": account_id,
            "accounts": [
                {"id": key, "label": value["label"], "connected": bool(value.get("id_token"))}
                for key, value in data["accounts"].items()
            ],
            "model": account.get("model", ""),
            "models": models,
            "pending": pending,
            "error": error,
        }

    def start_login(self, port, account_id=""):
        with self.lock, credential_lock(self.directory):
            data = self._load()
            if account_id and account_id not in data["accounts"]:
                raise ValueError("Choose a saved ChatGPT account or add a new one.")
            account = data["accounts"].get(account_id, {})
            registered_client_id = account.get("client_id") or data.get("unverified_client_id", "")
            if not data["host_id"]:
                data["host_id"] = f"urn:uuid:{uuid.uuid4()}"
                self._save(data)
            verifier = secrets.token_urlsafe(64)
            state = secrets.token_urlsafe(32)
            nonce = secrets.token_urlsafe(32)
            ticket = secrets.token_urlsafe(32)
            redirect_uri = f"http://127.0.0.1:{int(port)}{CALLBACK_PATH}"
            params = {
                "client_id": registered_client_id or "dynamic_agent_client",
                "ext_agent_host_id": data["host_id"],
                "response_type": "code",
                "redirect_uri": redirect_uri,
                "scope": SCOPES,
                "resource": RESOURCE,
                "state": state,
                "nonce": nonce,
                "code_challenge_method": "S256",
                "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("="),
            }
            if account:
                if account.get("id_token"):
                    params["id_token_hint"] = account["id_token"]
                if account.get("email"):
                    params["login_hint"] = account["email"]
                if PLAN_SCOPE not in account.get("scopes", []):
                    params["prompt"] = "consent"
            elif not registered_client_id:
                params["agent_name_hint"] = "Sprechly"
            # One pending attempt per app instance; retrying invalidates the old one.
            with self.state_lock:
                self.pending = {state: {
                    "ticket": ticket, "cookie": secrets.token_urlsafe(32),
                    "account_id": account_id, "client_id": registered_client_id,
                    "verifier": verifier, "nonce": nonce, "redirect_uri": redirect_uri,
                    "expires_at": time.time() + LOGIN_TTL,
                    "authorize_url": f"{AUTHORIZE_URL}?{urlencode(params)}",
                }}
                self.login_error = ""
            return {"sign_in_url": f"http://127.0.0.1:{int(port)}/auth/chatgpt/authorize?{urlencode({'ticket': ticket})}"}

    def authorize(self, ticket):
        with self.state_lock:
            self._prune_pending()
            for tx in self.pending.values():
                if ticket and secrets.compare_digest(tx["ticket"], ticket):
                    tx["ticket"] = ""
                    return tx["authorize_url"], tx["cookie"]
        raise ChatGPTAuthError("This sign-in link expired. Start again from Sprechly.")

    def complete_login(self, query, cookie):
        with self.state_lock:
            self._prune_pending()
            state = query.get("state", "")
            tx = self.pending.get(state)
            if (not tx or not cookie or not secrets.compare_digest(tx["cookie"], cookie)
                    or tx["ticket"] or tx.get("exchanging")):
                raise ChatGPTAuthError("ChatGPT sign-in could not be verified. Start again from Sprechly.")
            # Keep the attempt pending (so status polls keep waiting) but make
            # it single-use. It is removed in the finally block below.
            tx["exchanging"] = True

        def current():
            with self.state_lock:
                return self.pending.get(state) is tx

        try:
            if query.get("error"):
                raise ChatGPTAuthError("ChatGPT sign-in was cancelled. You can try again from Sprechly.")
            code = query.get("code", "")
            client_id = query.get("client_id") or tx["client_id"]
            if not code or not client_id or client_id == "dynamic_agent_client":
                raise ChatGPTAuthError("ChatGPT registration did not complete. Please try again.")
            if tx["client_id"] and client_id != tx["client_id"]:
                raise ChatGPTAuthError("ChatGPT returned a different account registration. Please try again.")
            if not tx["account_id"]:
                # Registration precedes token exchange. Keep the issued ID
                # for retries without trusting or activating an identity.
                with self.lock, credential_lock(self.directory):
                    data = self._load()
                    data["unverified_client_id"] = client_id
                    self._save(data)
            # The code exchange and identity check run without self.lock so
            # AI requests on the current account are not held up.
            tokens = self._form(TOKEN_URL, {
                "grant_type": "authorization_code", "code": code,
                "client_id": client_id, "code_verifier": tx["verifier"],
                "redirect_uri": tx["redirect_uri"], "resource": RESOURCE,
            })
            claims = self._validate_identity(tokens.get("id_token", ""), client_id, tx["nonce"], tokens["clock_offset"])
            with self.lock, credential_lock(self.directory):
                # Disconnect and a newer sign-in both drop this attempt under
                # self.lock; never let a superseded callback restore access.
                if not current():
                    raise ChatGPTAuthError("This ChatGPT sign-in was cancelled or replaced. Start again from Sprechly if needed.")
                data = self._load()
                previous = data["accounts"].get(tx["account_id"], {})
                if previous and (claims["sub"] != previous.get("subject") or claims["iss"] != previous.get("issuer")):
                    # A signed-in account must stay the same person (for
                    # example when allowing plan access). After a disconnect,
                    # signing in again may use another ChatGPT account, which
                    # is saved as its own account on the same registration.
                    if previous.get("id_token"):
                        raise ChatGPTAuthError("The signed-in ChatGPT account does not match the selected account.")
                    previous = {}
                account_id = hashlib.sha256(f"{claims['iss']}\0{claims['sub']}\0{client_id}".encode()).hexdigest()[:24]
                previous = previous or data["accounts"].get(account_id, {})
                account = {
                    "issuer": claims["iss"], "subject": claims["sub"], "client_id": client_id,
                    "email": str(claims.get("email") or ""),
                    "label": f"{claims.get('email') or claims.get('name') or 'ChatGPT account'} · {client_id[-6:]}",
                    "model": previous.get("model", ""),
                }
                self._store_tokens(account, tokens)
                data["accounts"][account_id] = account
                data["active_account_id"] = account_id
                if data.get("unverified_client_id") == client_id:
                    data.pop("unverified_client_id")
                self._save(data)
            with self.state_lock:
                self.models_cache.pop(account_id, None)
                self.login_error = ""
        except (ChatGPTAuthError, ValueError) as exc:
            self._set_login_error(state, tx, str(exc))
            raise
        except OSError as exc:
            message = "Could not save the ChatGPT connection. Please check your data directory and try again."
            self._set_login_error(state, tx, message)
            raise ChatGPTAuthError(message) from exc
        except Exception as exc:
            # Never end a sign-in silently: the poll stops once it is gone.
            message = "ChatGPT sign-in failed unexpectedly. Please try again."
            self._set_login_error(state, tx, message)
            raise ChatGPTAuthError(message) from exc
        finally:
            with self.state_lock:
                if self.pending.get(state) is tx:
                    del self.pending[state]
        return self.status()

    def _set_login_error(self, state, tx, message):
        # A cancelled or replaced attempt must not overwrite the newer state.
        with self.state_lock:
            if self.pending.get(state) is tx:
                self.login_error = message

    def _request_json(self, request):
        with self.urlopen(request, timeout=30) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ChatGPTAuthError("ChatGPT returned an invalid response.")
            payload = json.loads(raw) if raw else {}
            if not isinstance(payload, dict):
                raise ValueError
            # Only POST replies: a cached GET reply carries an old date.
            if request.get_method() == "POST":
                payload["clock_offset"] = self._clock_offset(response)
            return payload

    @staticmethod
    def _clock_offset(response):
        """Seconds OpenAI's clock is ahead of this computer's, which may be wrong."""
        try:
            return parsedate_to_datetime(response.headers["Date"]).timestamp() - time.time()
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            return 0

    def _form(self, url, fields, *, expect_json=True):
        request = Request(url, data=urlencode(fields).encode("utf-8"), headers={
            "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        }, method="POST")
        try:
            if not expect_json:
                # RFC 7009 revocation: any 200 is success, whatever the body.
                with self.urlopen(request, timeout=30) as response:
                    response.read(64 * 1024)
                return {}
            return self._request_json(request)
        except HTTPError as exc:
            # Error bodies may contain credentials or reflect request fields.
            if exc.code in {400, 401, 403}:
                raise ChatGPTAuthError("ChatGPT authorization expired or was declined. Please sign in again.") from None
            raise ChatGPTAuthError("ChatGPT sign-in is temporarily unavailable. Please try again.") from None
        except (OSError, URLError, ValueError) as exc:
            raise ChatGPTAuthError("Could not reach ChatGPT sign-in. Please try again.") from exc

    def _discovery(self):
        if self.discovery_cache is None:
            data = self._request_json(Request(DISCOVERY_URL))
            if data.get("issuer") != ISSUER:
                raise ChatGPTAuthError("ChatGPT identity configuration could not be verified.")
            self.discovery_cache = data
        return self.discovery_cache

    @staticmethod
    def _auth_endpoint(url):
        parsed = urlparse(str(url or ""))
        if parsed.scheme != "https" or parsed.netloc != "auth.openai.com":
            raise ChatGPTAuthError("ChatGPT identity configuration could not be verified.")
        return url

    def _validate_identity(self, token, client_id, nonce=None, clock_offset=0):
        try:
            discovery = self._discovery()
            header = jwt.get_unverified_header(token)
            algorithm = header.get("alg")
            if algorithm not in {"RS256", "ES256"} or not header.get("kid"):
                raise ValueError
            if self.jwks_cache is None or time.time() - self.jwks_saved_at > 3600 or not any(k.get("kid") == header["kid"] for k in self.jwks_cache.get("keys", [])):
                self.jwks_cache = self._request_json(Request(self._auth_endpoint(discovery.get("jwks_uri"))))
                self.jwks_saved_at = time.time()
            key_data = next(k for k in self.jwks_cache.get("keys", []) if k.get("kid") == header["kid"])
            if key_data.get("use", "sig") != "sig" or key_data.get("alg", algorithm) != algorithm:
                raise ValueError
            key = jwt.PyJWK.from_dict(key_data, algorithm=algorithm).key
            claims = jwt.decode(token, key, algorithms=[algorithm], audience=client_id, issuer=ISSUER,
                                options={"require": ["sub", "exp", "iat", "iss", "aud"],
                                         "verify_exp": False, "verify_iat": False, "verify_nbf": False})
            # PyJWT can only compare with this computer's clock, so check the times here.
            now = time.time() + clock_offset
            iat, exp, nbf = (numeric_date(claims.get(name, 0)) for name in ("iat", "exp", "nbf"))
            if not (iat <= now + 60 and nbf <= now + 60 and exp > now - 60):
                raise ValueError
            if not isinstance(claims["sub"], str) or not claims["sub"]:
                raise ValueError
            if nonce is not None and claims.get("nonce") != nonce:
                raise ValueError
            if claims.get("azp", client_id) != client_id:
                raise ValueError
            if isinstance(claims.get("aud"), list) and len(claims["aud"]) > 1 and claims.get("azp") != client_id:
                raise ValueError
            return claims
        except (jwt.PyJWTError, OSError, URLError, ValueError, TypeError, KeyError, StopIteration,
                OverflowError) as exc:
            raise ChatGPTAuthError("ChatGPT identity could not be verified. Please sign in again.") from exc

    @staticmethod
    def _store_tokens(account, tokens):
        if "scope" in tokens:
            account["scopes"] = str(tokens["scope"]).split()
        else:
            account.setdefault("scopes", [])
        for key in ("access_token", "refresh_token", "id_token"):
            if key in tokens:
                if not isinstance(tokens[key], str) or not tokens[key]:
                    raise ChatGPTAuthError("ChatGPT returned an invalid connection. Please sign in again.")
                account[key] = tokens[key]
        if PLAN_SCOPE in account["scopes"]:
            if not account.get("access_token") or not account.get("refresh_token") or str(tokens.get("token_type", "Bearer")).lower() != "bearer":
                raise ChatGPTAuthError("ChatGPT did not return plan access. Please sign in again.")
        try:
            lifetime = int(tokens.get("expires_in", 3600))
            if lifetime <= 0 or lifetime > 365 * 86400:
                raise ValueError
        except (TypeError, ValueError, OverflowError) as exc:
            raise ChatGPTAuthError("ChatGPT returned an invalid token lifetime.") from exc
        account["expires_at"] = time.time() + lifetime

    def access_token(self, rejected_token=None, expected_account_id=None):
        return self._access_token(rejected_token, expected_account_id)[0]

    def _access_token(self, rejected_token=None, expected_account_id=None):
        """Return (token, loaded accounts data), refreshing when needed."""
        with self.lock, credential_lock(self.directory):
            data = self._load()
            if expected_account_id is not None and data["active_account_id"] != expected_account_id:
                raise ChatGPTAuthError("The ChatGPT account changed during this request. Please try again.")
            account = data["accounts"].get(data["active_account_id"], {})
            if not account.get("access_token"):
                raise ChatGPTAuthError(f"Continue with ChatGPT in {SETTINGS_LOCATION} to use AI features.")
            if PLAN_SCOPE not in account.get("scopes", []):
                raise ChatGPTAuthError("Enable ‘Use your ChatGPT plan’ when connecting Sprechly.")
            token = account["access_token"]
            if account.get("expires_at", 0) <= time.time() + 60 or (rejected_token and rejected_token == token):
                try:
                    tokens = self._form(TOKEN_URL, {
                        "grant_type": "refresh_token", "client_id": account["client_id"],
                        "refresh_token": account["refresh_token"], "resource": RESOURCE,
                    })
                except ChatGPTAuthError as exc:
                    cause = exc.__context__
                    if isinstance(cause, HTTPError) and cause.code in {400, 401, 403}:
                        self._clear_tokens(account)
                        self._save(data)
                    raise
                if not isinstance(tokens.get("access_token"), str) or not tokens["access_token"]:
                    raise ChatGPTAuthError("ChatGPT did not renew access. Please sign in again.")
                # The server has already rotated the refresh token, so persist
                # the new one before anything below can fail (for example a
                # transient JWKS fetch error); otherwise the account is lost.
                if isinstance(tokens.get("refresh_token"), str) and tokens["refresh_token"]:
                    account["refresh_token"] = tokens["refresh_token"]
                    self._save(data)
                if tokens.get("id_token"):
                    claims = self._validate_identity(
                        tokens["id_token"], account["client_id"], clock_offset=tokens["clock_offset"],
                    )
                    if claims["sub"] != account["subject"]:
                        self._clear_tokens(account)
                        self._save(data)
                        raise ChatGPTAuthError("ChatGPT refreshed a different account. Please sign in again.")
                self._store_tokens(account, tokens)
                self._save(data)
                if PLAN_SCOPE not in account["scopes"]:
                    raise ChatGPTAuthError(f"ChatGPT plan access was removed. Choose Allow plan access in {SETTINGS_LOCATION}.")
            return account["access_token"], data

    def _models(self, refresh=False):
        """Return (models, accounts data, token) from one credential read.

        No lock is held during the model fetch; access_token serializes any
        token refresh it needs.
        """
        token, data = self._access_token()
        account_id = data["active_account_id"]
        with self.state_lock:
            models = None if refresh else self.models_cache.get(account_id)
        if models is None:
            for attempt in range(2):
                try:
                    payload = self._request_json(Request(f"{RESOURCE}/models", headers={"Authorization": f"Bearer {token}"}))
                    break
                except HTTPError as exc:
                    if exc.code == 401 and attempt == 0:
                        token = self.access_token(rejected_token=token, expected_account_id=account_id)
                        continue
                    raise ChatGPTAuthError("Could not load your ChatGPT models. Try reconnecting.") from None
                except (OSError, URLError, ValueError) as exc:
                    raise ChatGPTAuthError("Could not load your ChatGPT models. Please try again.") from exc
            models = [
                {"slug": str(m["slug"]), "display_name": str(m.get("display_name") or m["slug"])}
                for m in payload.get("models", [])
                if isinstance(m, dict) and m.get("visibility") == "list" and m.get("slug")
            ]
            if not models:
                raise ChatGPTAuthError("No models are available for this ChatGPT account.")
            with self.state_lock:
                self.models_cache[account_id] = models
        return models, data, token

    @staticmethod
    def _pick_model(data, models):
        selected = data["accounts"][data["active_account_id"]].get("model")
        return selected if any(m["slug"] == selected for m in models) else models[0]["slug"]

    def models(self, refresh=False):
        return self._models(refresh)[0]

    def selected_model(self):
        models, data, _ = self._models()
        return self._pick_model(data, models)

    def models_with_selection(self, refresh=False):
        models, data, _ = self._models(refresh)
        return {"models": models, "model": self._pick_model(data, models)}

    def request_credentials(self):
        models, data, token = self._models()
        account_id = data["active_account_id"]
        model = self._pick_model(data, models)
        # Another process may have switched accounts during the model fetch.
        self.check_request_account(account_id)
        return account_id, token, model

    def _load_for_account(self, account_id):
        data = self._load()
        account = data["accounts"].get(account_id, {})
        if data["active_account_id"] != account_id or not self._account_ready(account):
            raise ChatGPTAuthError("The ChatGPT account changed during this request. Please try again.")
        return data

    def check_request_account(self, account_id):
        self._load_for_account(account_id)

    def refresh_request_token(self, account_id, token):
        # expected_account_id makes access_token fail if the account changed.
        return self.access_token(rejected_token=token, expected_account_id=account_id)

    def set_model(self, model):
        models, catalog_data, _ = self._models()
        account_id = catalog_data["active_account_id"]
        if not any(m["slug"] == model for m in models):
            raise ValueError("Choose a model available to your ChatGPT account.")
        with self.lock, credential_lock(self.directory):
            data = self._load_for_account(account_id)
            data["accounts"][account_id]["model"] = model
            self._save(data)
        return self.status()

    @staticmethod
    def _clear_tokens(account):
        for key in ("access_token", "refresh_token", "id_token", "expires_at", "scopes"):
            account.pop(key, None)

    def cancel_login(self):
        """Drop a pending sign-in, keeping the current account as it is."""
        # Under self.lock, like disconnect, so a callback that is exchanging
        # tokens cannot commit after this cancel.
        with self.lock, credential_lock(self.directory):
            with self.state_lock:
                self.pending.clear()
                self.login_error = ""
        return self.status()

    def disconnect(self):
        with self.lock, credential_lock(self.directory):
            # Cancel any sign-in first, under self.lock, so a callback that is
            # exchanging tokens cannot commit after this disconnect.
            with self.state_lock:
                self.pending.clear()
                self.login_error = ""
            data = self._load()
            account = data["accounts"].get(data["active_account_id"], {})
            refresh_token = account.get("refresh_token", "")
            client_id = account.get("client_id", "")
            self._clear_tokens(account)
            if data["active_account_id"]:
                data["accounts"][data["active_account_id"]] = account
            self._save(data)
        with self.state_lock:
            self.models_cache.clear()
        # Revoke after the local sign-out, outside the locks, so a slow
        # authorization server does not hold up AI requests or other processes.
        warning = self._revoke_refresh_token(refresh_token, client_id) if refresh_token else ""
        return {**self.status(), "warning": warning}

    def _revoke_refresh_token(self, refresh_token, client_id):
        for attempt in range(2):
            try:
                endpoint = self._auth_endpoint(self._discovery().get("revocation_endpoint"))
                self._form(endpoint, {"token": refresh_token, "token_type_hint": "refresh_token", "client_id": client_id}, expect_json=False)
                return ""
            except (ChatGPTAuthError, OSError, URLError, ValueError):
                if attempt == 0:
                    time.sleep(0.2)
        return "Signed out locally. Remote revocation was not confirmed; disconnect Sprechly in ChatGPT Settings > Security and login."


@functools.lru_cache(maxsize=4)
def shared_chatgpt_auth(directory):
    """One ChatGPTAuth per credential directory, so caches and locks are shared."""
    return ChatGPTAuth(directory)
