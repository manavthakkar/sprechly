import json
import os
import re
from socket import timeout as SocketTimeout
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sprechly.config import RESPONSES_API_TIMEOUT_SECONDS, RESPONSES_API_URL, TEXT_MODEL
from sprechly.text_processing import clean_multiline_text


JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


def require_api_key():
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    return api_key


def read_response_text(payload):
    if payload.get("output_text"):
        return payload["output_text"]

    chunks = []
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and content.get("text"):
                chunks.append(content["text"])
    return "\n".join(chunks).strip()


def extract_json_object(text):
    candidate = text.strip()
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        match = JSON_BLOCK_RE.search(candidate)
        if not match:
            raise RuntimeError("Model response was not valid JSON.")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise RuntimeError("Model response was not valid JSON.") from exc


def post_json(url, payload, timeout_seconds=None, require_api_key_fn=None, urlopen_fn=None):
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

    try:
        if timeout_seconds is None:
            response_context = opener(request)
        else:
            response_context = opener(request, timeout=timeout_seconds)
        with response_context as response:
            return response.read()
    except SocketTimeout as exc:
        raise RuntimeError("OpenAI request timed out.") from exc
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail or "OpenAI request failed.") from exc
    except URLError as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, SocketTimeout):
            raise RuntimeError("OpenAI request timed out.") from exc
        raise RuntimeError("Could not reach the OpenAI API.") from exc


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
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = (post_json_fn or post_json)(responses_api_url, payload, timeout_seconds=timeout_seconds)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = (read_response_text_fn or read_response_text)(response_payload)
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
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
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = (post_json_fn or post_json)(responses_api_url, payload, timeout_seconds=timeout_seconds)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = (read_response_text_fn or read_response_text)(response_payload)
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
    cleaner = clean_multiline_text_fn or clean_multiline_text
    return cleaner(text)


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
