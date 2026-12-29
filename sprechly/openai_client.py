import base64
import io
import json
import re
import time
import wave
from contextvars import ContextVar
from http.client import HTTPException
from socket import timeout as SocketTimeout
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException
from websockets.sync.client import connect as speech_connect

from sprechly.api_keys import anthropic_key, openai_key
from sprechly.config import (
    ANTHROPIC_API_VERSION,
    ANTHROPIC_MAX_TOKENS,
    ANTHROPIC_MESSAGES_URL,
    RESPONSES_API_TIMEOUT_SECONDS,
    RESPONSES_API_URL,
    SETTINGS_LOCATION,
    SPEECH_API_TIMEOUT_SECONDS,
    TEXT_MODEL,
)
from sprechly.text_processing import clean_multiline_text


JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)
allow_billed_text = ContextVar("allow_billed_text", default=True)
# restrict_text_billing gives each request a holder; its first text call fixes the provider.
text_provider_pin = ContextVar("text_provider_pin", default=None)
PROVIDER_CHANGED_MESSAGE = ("The AI provider changed while this request was running. "
                            "Check AI & voice in Sprechly settings, then try again.")


def require_api_key():
    api_key = openai_key.api_key()
    if not api_key:
        raise RuntimeError(f"No OpenAI API key is set. Add one in {SETTINGS_LOCATION} under AI & voice.")
    return api_key


def text_key_provider(connected, key_status=None):
    """The key that pays for AI text: "api_key" (OpenAI), "anthropic_key", or "" for none."""
    if connected is not False:
        return ""
    if openai_key.text_ready(key_status):
        return "api_key"
    return "anthropic_key" if anthropic_key.text_ready(key_status) else ""


def text_uses_api_key(chatgpt_auth):
    try:
        connected = chatgpt_auth.status().get("connected")
    except (RuntimeError, OSError):
        return ""
    return text_key_provider(connected)


def pin_text_provider(provider):
    """Fix the provider the learner confirmed, so a change fails before anything is charged.
    Without a confirmed provider, only the ChatGPT plan may be used."""
    pin = text_provider_pin.get()
    if pin is not None:
        pin["provider"] = provider if provider in ("chatgpt", "api_key", "anthropic_key") else "chatgpt"


def read_response_text(payload):
    if payload.get("output_text"):
        return payload["output_text"]

    chunks = []
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and content.get("text"):
                chunks.append(content["text"])
    return "\n".join(chunks).strip()


class InvalidModelJSONError(RuntimeError):
    """The model replied, but not with a JSON object we could read."""


def extract_json_object(text):
    candidate = text.strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        match = JSON_BLOCK_RE.search(candidate)
        if not match:
            raise InvalidModelJSONError("Model response was not valid JSON.")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise InvalidModelJSONError("Model response was not valid JSON.") from exc


def post_json(url, payload, timeout_seconds=None, require_api_key_fn=None, urlopen_fn=None,
              chatgpt_auth=None):
    if url == RESPONSES_API_URL:
        if chatgpt_auth is None:
            from sprechly.chatgpt_auth import shared_chatgpt_auth
            from sprechly.config import CHATGPT_AUTH_DIR

            chatgpt_auth = shared_chatgpt_auth(str(CHATGPT_AUTH_DIR))
        uses_key = text_uses_api_key(chatgpt_auth)
        if uses_key and not allow_billed_text.get():
            raise RuntimeError("AI features on other devices need a connected ChatGPT plan.")
        provider = uses_key or "chatgpt"
        pin = text_provider_pin.get()
        if pin is not None and pin.setdefault("provider", provider) != provider:
            raise RuntimeError(PROVIDER_CHANGED_MESSAGE)
        if not uses_key:
            return post_chatgpt_response(payload, chatgpt_auth, timeout_seconds, urlopen_fn)
        if provider == "anthropic_key":
            return post_anthropic_message(payload, chatgpt_auth, timeout_seconds, urlopen_fn)
        payload = {**payload, "model": payload.get("model") or TEXT_MODEL, "stream": False}
    require_key = require_api_key_fn or require_api_key
    opener = urlopen_fn or urlopen
    api_key = require_key()
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    # Sign-in or key settings can change while preparing a billed request.
    if url == RESPONSES_API_URL and (
        text_uses_api_key(chatgpt_auth) != "api_key" or openai_key.api_key() != api_key
    ):
        raise RuntimeError(PROVIDER_CHANGED_MESSAGE)

    try:
        if timeout_seconds is None:
            response_context = opener(request)
        else:
            response_context = opener(request, timeout=timeout_seconds)
        with response_context as response:
            raw = response.read()
        if url == RESPONSES_API_URL:
            try:
                result = json.loads(raw)
            except ValueError as exc:
                raise RuntimeError("OpenAI returned an invalid response.") from exc
            if not isinstance(result, dict) or result.get("status") != "completed":
                raise RuntimeError("OpenAI did not complete the request. Please try again.")
        return raw
    except SocketTimeout as exc:
        raise RuntimeError("OpenAI request timed out.") from exc
    except HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace").strip()
        except (OSError, HTTPException):
            detail = ""
        raise RuntimeError(openai_api_error(exc.code, detail, api_key)) from exc
    except URLError as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, SocketTimeout):
            raise RuntimeError("OpenAI request timed out.") from exc
        raise RuntimeError("Could not reach the OpenAI API.") from exc
    except (OSError, HTTPException) as exc:
        # A cut-off reply (IncompleteRead, reset). Not retried: it may already be billed.
        raise RuntimeError("The connection to OpenAI was interrupted. Please try again.") from exc


SPEECH_SAMPLE_RATE = 24000


def request_speech(url, payload, timeout_seconds=None, require_api_key_fn=None, connect_fn=None):
    """Make one billed request and wrap the completed PCM audio in a WAV file."""
    api_key = (require_api_key_fn or require_api_key)()
    audio = _speak(url, payload, api_key, timeout_seconds or SPEECH_API_TIMEOUT_SECONDS,
                   connect_fn or speech_connect)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SPEECH_SAMPLE_RATE)
        wav.writeframes(audio)
    return output.getvalue()


def _speech_error(error, api_key):
    error = error if isinstance(error, dict) else {}
    status = 401 if error.get("code") == "invalid_api_key" else 0
    if status or error.get("message") or error.get("code") == "insufficient_quota":
        return RuntimeError(openai_api_error(status, json.dumps({"error": error}), api_key))
    return RuntimeError("OpenAI did not complete the audio. Please try again.")


def _speak(url, payload, api_key, timeout_seconds, connect_fn):
    deadline = time.monotonic() + timeout_seconds
    request = {
        "conversation": "none",
        "output_modalities": ["audio"],
        "instructions": payload["instructions"],
        "audio": {"output": {
            "format": {"type": "audio/pcm", "rate": SPEECH_SAMPLE_RATE},
            "voice": payload["voice"],
        }},
        "input": [{
            "type": "message", "role": "user",
            "content": [{"type": "input_text", "text": f"<text>{payload['input']}</text>"}],
        }],
    }
    audio = bytearray()
    try:
        with connect_fn(
            f"{url}?model={payload['model']}",
            additional_headers={"Authorization": f"Bearer {api_key}"},
            open_timeout=timeout_seconds,
        ) as connection:
            connection.send(json.dumps({"type": "response.create", "response": request}))
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                event = json.loads(connection.recv(timeout=remaining))
                kind = event["type"]
                if not isinstance(kind, str):
                    raise ValueError
                if kind == "response.output_audio.delta":
                    audio += base64.b64decode(event["delta"], validate=True)
                elif kind == "error":
                    raise _speech_error(event.get("error"), api_key)
                elif kind == "response.done":
                    response = event["response"]
                    if response["status"] != "completed":
                        details = response.get("status_details") or {}
                        if not isinstance(details, dict):
                            raise ValueError
                        raise _speech_error(details.get("error"), api_key)
                    break
    except TimeoutError as exc:
        raise RuntimeError("OpenAI request timed out.") from exc
    except ImportError as exc:
        raise RuntimeError(
            "OpenAI speech needs python-socks for your SOCKS proxy. Choose Local TTS or change the proxy."
        ) from exc
    except InvalidStatus as exc:
        detail = (exc.response.body or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(openai_api_error(exc.response.status_code, detail, api_key)) from exc
    except ConnectionClosed as exc:
        # A refused key or empty account closes an open connection, e.g. "invalid_request_error.invalid_api_key".
        code = (exc.rcvd.reason if exc.rcvd else "").rpartition(".")[2]
        if code in {"invalid_api_key", "insufficient_quota"}:
            raise _speech_error({"code": code}, api_key) from exc
        raise RuntimeError("The connection to OpenAI was interrupted. Please try again.") from exc
    except WebSocketException as exc:
        raise RuntimeError("The connection to OpenAI was interrupted. Please try again.") from exc
    except OSError as exc:
        raise RuntimeError("Could not reach the OpenAI API.") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("OpenAI returned an invalid response.") from exc
    if not audio:
        raise RuntimeError("OpenAI returned no audio. Please try again.")
    if len(audio) % 2:
        raise RuntimeError("OpenAI returned an incomplete audio sample. Please try again.")
    return audio


def openai_api_error(status, detail, api_key):
    """A message the learner can act on for a failed API-key request."""
    try:
        error = json.loads(detail).get("error") or {}
    except (ValueError, AttributeError):
        error = {}
    if not isinstance(error, dict):
        error = {}
    if status == 401:
        openai_key.mark_rejected(api_key)
        if openai_key.api_key_source() == "environment":
            return ("OpenAI did not accept the key in OPENAI_API_KEY. Set a new one and restart Sprechly, "
                    "or choose Local TTS.")
        return (f"OpenAI did not accept your API key. Replace it in {SETTINGS_LOCATION} under AI & voice, "
                "or choose Local TTS.")
    if "insufficient_quota" in {error.get("code"), error.get("type")}:
        return "Your OpenAI account has no credit left. Add credit with OpenAI, or choose Local TTS."
    return str(error.get("message") or "").strip() or detail or "OpenAI request failed."


def chatgpt_response_error(code):
    if code in {"subscription_sharing_usage_limit_exceeded", "rate_limit_exceeded"}:
        return "Your ChatGPT usage limit was reached. Review your allowance in ChatGPT Settings > Usage."
    if code == "subscription_sharing_usage_unavailable":
        return "ChatGPT plan usage is unavailable. Review Sprechly’s access in ChatGPT Settings > Usage."
    if code in {"insufficient_permissions", "invalid_api_key", "invalid_token"}:
        return f"ChatGPT access expired or was removed. Continue with ChatGPT in {SETTINGS_LOCATION}."
    return f"ChatGPT could not complete this request. Try again or choose another model in {SETTINGS_LOCATION}."


def read_chatgpt_stream(response):
    """Only publish output after a successful terminal Responses event."""
    data_lines = []
    deltas = []

    def consume_event():
        if not data_lines:
            return None
        raw = "\n".join(data_lines)
        data_lines.clear()
        if raw == "[DONE]":
            return None
        try:
            event = json.loads(raw)
            if not isinstance(event, dict):
                raise ValueError
        except (TypeError, ValueError) as exc:
            raise RuntimeError("ChatGPT returned an invalid response stream.") from exc
        event_type = event.get("type")
        if event_type in {"error", "response.failed", "response.incomplete"}:
            error = event.get("error") or (event.get("response") or {}).get("error") or event
            raise RuntimeError(chatgpt_response_error(error.get("code") if isinstance(error, dict) else ""))
        if event_type == "response.output_text.delta":
            deltas.append(str(event.get("delta") or ""))
        if event_type == "response.completed":
            completed = event.get("response") or {}
            if completed.get("status") != "completed":
                raise RuntimeError("ChatGPT did not complete the request. Please try again.")
            if not read_response_text(completed) and deltas:
                completed["output_text"] = "".join(deltas)
            return json.dumps(completed).encode("utf-8")
        return None

    while True:
        line = response.readline(2 * 1024 * 1024 + 1)
        if len(line) > 2 * 1024 * 1024:
            raise RuntimeError("ChatGPT returned an invalid response stream.")
        if not line:
            completed = consume_event()
            if completed is not None:
                return completed
            break
        try:
            text = line.decode("utf-8").rstrip("\r\n")
        except UnicodeDecodeError as exc:
            raise RuntimeError("ChatGPT returned an invalid response stream.") from exc
        if not text:
            completed = consume_event()
            if completed is not None:
                return completed
        elif text.startswith("data:"):
            data_lines.append(text[5:].lstrip(" "))
    raise RuntimeError("ChatGPT’s response was interrupted. No result was saved; please try again.")


def post_chatgpt_response(payload, auth, timeout_seconds=None, urlopen_fn=None):
    opener = urlopen_fn or urlopen
    account_id, token, model = auth.request_credentials()
    request_payload = {**payload, "model": model, "store": False, "stream": True}
    for attempt in range(2):
        request = Request(RESPONSES_API_URL, data=json.dumps(request_payload).encode("utf-8"), headers={
            "Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "text/event-stream",
        }, method="POST")
        try:
            with opener(request, timeout=timeout_seconds or RESPONSES_API_TIMEOUT_SECONDS) as response:
                result = read_chatgpt_stream(response)
                auth.check_request_account(account_id)
                return result
        except HTTPError as exc:
            if exc.code == 401 and attempt == 0:
                token = auth.refresh_request_token(account_id, token)
                continue
            try:
                error = json.loads(exc.read(64 * 1024)).get("error") or {}
                code = error.get("code") if isinstance(error, dict) else ""
            except (ValueError, AttributeError, OSError, HTTPException):
                code = ""
            if exc.code == 429 and not code:
                code = "rate_limit_exceeded"
            raise RuntimeError(chatgpt_response_error(code)) from None
        except SocketTimeout as exc:
            raise RuntimeError("ChatGPT request timed out. Please try again.") from exc
        except (OSError, URLError, HTTPException) as exc:
            raise RuntimeError("Could not reach ChatGPT. Please try again.") from exc


def anthropic_api_error(status, detail, api_key):
    """A message the learner can act on for a failed Anthropic request."""
    try:
        error = json.loads(detail).get("error") or {}
        kind, message = error.get("type"), str(error.get("message") or "").strip()
    except (ValueError, AttributeError):
        kind, message = "", ""
    if status == 401:
        anthropic_key.mark_rejected(api_key)
        if anthropic_key.api_key_source() == "environment":
            return "Anthropic did not accept the key in ANTHROPIC_API_KEY. Set a new one and restart Sprechly."
        return f"Anthropic did not accept your API key. Replace it in {SETTINGS_LOCATION} under AI & voice."
    if kind == "billing_error":
        return "Your Anthropic account has a billing problem or no credit left. Check it in the Claude Console."
    if kind == "overloaded_error":
        return "Claude is overloaded right now. Please try again in a moment."
    return message or "Anthropic request failed."


def post_anthropic_message(payload, chatgpt_auth, timeout_seconds=None, urlopen_fn=None):
    """Send a Responses text payload to Claude and return the reply in the Responses shape."""
    opener = urlopen_fn or urlopen
    api_key = anthropic_key.api_key()
    # No model-specific options, so every current and future model accepts the request.
    message = {
        "model": anthropic_key.text_model(urlopen_fn=opener),
        "max_tokens": ANTHROPIC_MAX_TOKENS,
        "system": payload.get("instructions") or "",
        "messages": [
            {"role": item["role"], "content": "\n".join(part["text"] for part in item["content"])}
            for item in payload.get("input", [])
        ],
    }
    for attempt in range(2):
        request = Request(ANTHROPIC_MESSAGES_URL, data=json.dumps(message).encode("utf-8"), headers={
            "x-api-key": api_key, "anthropic-version": ANTHROPIC_API_VERSION, "Content-Type": "application/json",
        }, method="POST")
        # Both model discovery and a 404 refresh can outlast the learner's consent.
        if text_uses_api_key(chatgpt_auth) != "anthropic_key" or anthropic_key.api_key() != api_key:
            raise RuntimeError(PROVIDER_CHANGED_MESSAGE)
        try:
            with opener(request, timeout=timeout_seconds or RESPONSES_API_TIMEOUT_SECONDS) as response:
                result = json.loads(response.read())
            break
        except HTTPError as exc:
            if exc.code == 404 and attempt == 0:
                # The model was retired since the list was read. Nothing was billed, so use its successor.
                model = anthropic_key.text_model(refresh=True, urlopen_fn=opener)
                if model != message["model"]:
                    message["model"] = model
                    continue
            try:
                detail = exc.read().decode("utf-8", errors="replace")
            except (OSError, HTTPException):
                detail = ""
            raise RuntimeError(anthropic_api_error(exc.code, detail, api_key)) from exc
        except ValueError as exc:
            raise RuntimeError("Anthropic returned an invalid response.") from exc
        except SocketTimeout as exc:
            raise RuntimeError("Anthropic request timed out.") from exc
        except URLError as exc:
            if isinstance(exc.reason, SocketTimeout):
                raise RuntimeError("Anthropic request timed out.") from exc
            raise RuntimeError("Could not reach the Anthropic API.") from exc
        except (OSError, HTTPException) as exc:
            # A cut-off reply. Not retried: it may already be billed.
            raise RuntimeError("The connection to Anthropic was interrupted. Please try again.") from exc
    stop_reason = result.get("stop_reason") if isinstance(result, dict) else None
    if stop_reason == "refusal":
        raise RuntimeError("Claude declined this request. Try a different wording or text.")
    if stop_reason == "max_tokens":
        raise RuntimeError("Claude’s reply was too long and got cut off. Try a shorter text.")
    if stop_reason != "end_turn":
        raise RuntimeError("Anthropic did not complete the request. Please try again.")
    blocks = result.get("content")
    if not isinstance(blocks, list) or any(
        not isinstance(block, dict) or not isinstance(block.get("type"), str)
        or (block["type"] == "text" and not isinstance(block.get("text"), str))
        for block in blocks
    ):
        raise RuntimeError("Anthropic returned an invalid response.")
    text = "".join(block["text"] for block in blocks if block["type"] == "text")
    return json.dumps({"status": "completed", "output_text": text}).encode("utf-8")


def call_responses_json(
    system_prompt,
    user_prompt,
    text_model=TEXT_MODEL,
    responses_api_url=RESPONSES_API_URL,
    timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS,
    post_json_fn=None,
    read_response_text_fn=None,
    extract_json_object_fn=None,
):
    payload = {
        "model": text_model,
        "instructions": system_prompt,
        "store": False,
        "stream": True,
        "input": [
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = (post_json_fn or post_json)(responses_api_url, payload, timeout_seconds=timeout_seconds)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = (read_response_text_fn or read_response_text)(response_payload)
    if not text:
        # A completed but empty reply is an unusable model reply, like bad
        # JSON, so callers that retry those retry this too.
        raise InvalidModelJSONError("The AI returned an empty response.")
    return (extract_json_object_fn or extract_json_object)(text)


def call_responses_text(
    system_prompt,
    user_prompt,
    text_model=TEXT_MODEL,
    responses_api_url=RESPONSES_API_URL,
    timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS,
    post_json_fn=None,
    read_response_text_fn=None,
    clean_multiline_text_fn=None,
):
    payload = {
        "model": text_model,
        "instructions": system_prompt,
        "store": False,
        "stream": True,
        "input": [
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = (post_json_fn or post_json)(responses_api_url, payload, timeout_seconds=timeout_seconds)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = (read_response_text_fn or read_response_text)(response_payload)
    if not text:
        raise RuntimeError("The AI returned an empty response.")
    cleaner = clean_multiline_text_fn or clean_multiline_text
    return cleaner(text)


def generate_tagebuch_feedback_markdown(prompt, call_responses_text_fn=None):
    """The tutor's reply to the Tagebuch prompt, as Markdown with its three headings."""
    prompt_text = clean_multiline_text(prompt)
    if not prompt_text:
        raise ValueError("Write something before asking for feedback.")
    system_prompt = (
        "You are a German tutor correcting a learner's German writing, such as a diary entry or letter. "
        "Follow the learner's prompt exactly and return Markdown only. "
        "Do not wrap the response in a code fence."
    )
    answer = (call_responses_text_fn or call_responses_text)(system_prompt, prompt_text)
    if not answer:
        raise RuntimeError("The feedback reply was empty. Try again.")
    return answer


def generate_vocab_meaning_markdown(
    prompt,
    call_responses_text_fn=None,
    system_prompt=None,
):
    prompt_text = clean_multiline_text(prompt)
    if not prompt_text:
        raise ValueError("Meaning prompt is required.")

    resolved_system_prompt = system_prompt or (
        "You are a German tutor helping an English-speaking learner. "
        "Follow the learner's prompt exactly and return Markdown only. "
        "Do not wrap the response in a code fence."
    )
    answer = (call_responses_text_fn or call_responses_text)(resolved_system_prompt, prompt_text)
    if not answer:
        raise RuntimeError("Vocabulary meaning response was invalid.")
    return answer
