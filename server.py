import hashlib
import json
import os
import re
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
SPEECH_CACHE_DIR = ROOT / ".cache" / "speech"
LIBRARY_DIR = ROOT / "library"
SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
LIBRARY_DIR.mkdir(parents=True, exist_ok=True)

RESPONSES_API_URL = "https://api.openai.com/v1/responses"
SPEECH_API_URL = "https://api.openai.com/v1/audio/speech"
TEXT_MODEL = "gpt-5-nano"
VOICE_MODEL = "gpt-4o-mini-tts"
DEFAULT_VOICE_NAME = "alloy"
SUPPORTED_VOICE_OPTIONS = [
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "fable",
    "nova",
    "onyx",
    "sage",
    "shimmer",
    "verse",
    "marin",
    "cedar",
]
VOICE_PREVIEW_TEMPLATE = "Hallo, Ich bin {voice_name}"
DEFAULT_VOICE_INSTRUCTIONS = (
    "Speak in clear, standard German with natural pronunciation. "
    "Use a slightly slower pace than normal conversation. "
    "Articulate each word distinctly so learners can repeat the sentence while shadowing. "
    "Maintain natural rhythm and intonation."
)
SPEECH_FORMAT = "mp3"
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+|\n+")
WHITESPACE_RE = re.compile(r"\s+")
JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


def clean_text(text):
    return WHITESPACE_RE.sub(" ", str(text or "").strip())


def clean_instructions(text):
    return str(text or "").strip()


def split_sentences(text):
    cleaned = clean_text(text)
    if not cleaned:
        return []

    parts = [segment.strip() for segment in SENTENCE_SPLIT_RE.split(cleaned)]
    sentences = []

    for part in parts:
        if not part:
            continue
        if len(part) > 320:
            fragments = [
                fragment.strip()
                for fragment in re.split(r"(?<=,|;|:)\s+", part)
                if fragment.strip()
            ]
            if len(fragments) > 1:
                sentences.extend(fragments)
                continue
        sentences.append(part)

    return sentences


def slugify_title(title):
    base = re.sub(r"[^a-z0-9]+", "-", clean_text(title).lower()).strip("-")
    return base or "practice"


def saved_item_path(slug):
    return LIBRARY_DIR / f"{slug}.json"


def speech_cache_key(text):
    payload = {
        "text": clean_text(text),
        "voice": DEFAULT_VOICE_NAME,
        "model": VOICE_MODEL,
        "instructions": DEFAULT_VOICE_INSTRUCTIONS,
        "format": SPEECH_FORMAT,
    }
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def speech_cache_path(text):
    return SPEECH_CACHE_DIR / f"{speech_cache_key(text)}.{SPEECH_FORMAT}"


def speech_cache_url(text):
    return f"/.cache/speech/{quote(speech_cache_path(text).name)}"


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


def post_json(url, payload):
    api_key = require_api_key()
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
        with urlopen(request) as response:
            return response.read()
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail or "OpenAI request failed.") from exc
    except URLError as exc:
        raise RuntimeError("Could not reach the OpenAI API.") from exc


def call_responses_json(system_prompt, user_prompt):
    payload = {
        "model": TEXT_MODEL,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = post_json(RESPONSES_API_URL, payload)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = read_response_text(response_payload)
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
    return extract_json_object(text)


def fetch_tts_audio(text):
    payload = {
        "model": VOICE_MODEL,
        "input": clean_text(text),
        "voice": DEFAULT_VOICE_NAME,
        "response_format": SPEECH_FORMAT,
        "instructions": DEFAULT_VOICE_INSTRUCTIONS,
    }
    return post_json(SPEECH_API_URL, payload)


def normalize_voice_name(voice):
    candidate = clean_text(voice).lower()
    if candidate in SUPPORTED_VOICE_OPTIONS:
        return candidate
    return DEFAULT_VOICE_NAME


def voice_preview_text(voice):
    selected_voice = normalize_voice_name(voice)
    return VOICE_PREVIEW_TEMPLATE.format(voice_name=selected_voice)


def resolve_voice_instructions(instructions=None):
    candidate = clean_instructions(instructions)
    return candidate or DEFAULT_VOICE_INSTRUCTIONS


def ensure_cached_audio(text, voice=None, instructions=None):
    text = clean_text(text)
    if not text:
        raise RuntimeError("Missing text for speech generation.")

    selected_voice = normalize_voice_name(voice)
    selected_instructions = resolve_voice_instructions(instructions)
    payload = {
        "text": text,
        "voice": selected_voice,
        "model": VOICE_MODEL,
        "instructions": selected_instructions,
        "format": SPEECH_FORMAT,
    }
    cache_key = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    cache_path = SPEECH_CACHE_DIR / f"{cache_key}.{SPEECH_FORMAT}"
    if not cache_path.exists():
        request_payload = {
            "model": VOICE_MODEL,
            "input": text,
            "voice": selected_voice,
            "response_format": SPEECH_FORMAT,
            "instructions": selected_instructions,
        }
        cache_path.write_bytes(post_json(SPEECH_API_URL, request_payload))
    return f"/.cache/speech/{quote(cache_path.name)}"


def build_voice_preview_urls():
    return {
        voice: ensure_cached_audio(voice_preview_text(voice), voice=voice)
        for voice in SUPPORTED_VOICE_OPTIONS
    }


def translate_sentences(sentences):
    if not sentences:
        return []

    system_prompt = (
        "You translate German into natural English for language learners. "
        "Return JSON only."
    )
    user_prompt = json.dumps(
        {
            "task": "Translate each German sentence into natural English. Keep the same order.",
            "sentences": sentences,
            "output_format": {"translations": ["English sentence 1", "English sentence 2"]},
        },
        ensure_ascii=False,
    )
    payload = call_responses_json(system_prompt, user_prompt)
    translations = payload.get("translations")
    if not isinstance(translations, list) or len(translations) != len(sentences):
        raise RuntimeError("Translation response did not match the sentence count.")
    return [clean_text(item) for item in translations]


def build_lines_with_audio(german_sentences, english_sentences, voice=None, instructions=None):
    lines = []
    for index, (german, english) in enumerate(zip(german_sentences, english_sentences), start=1):
        lines.append(
            {
                "id": index,
                "german": clean_text(german),
                "english": clean_text(english),
                "audio_url": ensure_cached_audio(german, voice=voice, instructions=instructions),
            }
        )
    return lines


def derive_title(title, sentences):
    title = clean_text(title)
    if title:
        return title
    preview = clean_text(" ".join(sentences[:2]))
    words = preview.split()
    return " ".join(words[:6]) or "German Practice"


def save_practice_item(title, lines, source_type, voice, instructions=None):
    slug = slugify_title(title)
    now = datetime.now(timezone.utc).isoformat()
    resolved_instructions = resolve_voice_instructions(instructions)
    item = {
        "slug": slug,
        "title": clean_text(title),
        "source_type": source_type,
        "voice": normalize_voice_name(voice),
        "prompt": resolved_instructions,
        "created_at": now,
        "updated_at": now,
        "line_count": len(lines),
        "content": "\n".join(line["german"] for line in lines),
        "lines": lines,
    }

    path = saved_item_path(slug)
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        item["created_at"] = existing.get("created_at", now)

    path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    return item


def create_item_from_text(title, text, voice, instructions=None):
    german_sentences = split_sentences(text)
    if not german_sentences:
        raise RuntimeError("Paste some German text first.")

    english_sentences = translate_sentences(german_sentences)
    resolved_title = derive_title(title, german_sentences)
    selected_voice = normalize_voice_name(voice)
    resolved_instructions = resolve_voice_instructions(instructions)
    lines = build_lines_with_audio(
        german_sentences,
        english_sentences,
        voice=selected_voice,
        instructions=resolved_instructions,
    )
    return save_practice_item(
        resolved_title,
        lines,
        "manual",
        voice=selected_voice,
        instructions=resolved_instructions,
    )


def load_saved_item(slug):
    path = saved_item_path(slug)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def list_saved_items():
    items = []
    for path in sorted(LIBRARY_DIR.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        items.append(
            {
                "slug": payload.get("slug") or path.stem,
                "title": payload.get("title") or path.stem,
                "line_count": int(payload.get("line_count") or len(payload.get("lines") or [])),
                "updated_at": payload.get("updated_at") or payload.get("created_at") or "",
                "source_type": payload.get("source_type") or "manual",
            }
        )
    items.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
    return items


class SprechlyHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        if self.path == "/api/status":
            self.handle_status_request()
            return
        if self.path == "/api/voice-previews":
            self.handle_voice_previews_request()
            return
        if self.path == "/api/library/list":
            self.handle_library_list_request()
            return

        super().do_GET()

    def do_POST(self):
        if self.path == "/api/library/from-text":
            self.handle_text_create_request()
            return
        if self.path == "/api/library/load":
            self.handle_library_load_request()
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    def read_json_body(self):
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)

        try:
            return json.loads(raw_body), None
        except json.JSONDecodeError:
            return None, {"error": "Invalid JSON body."}

    def handle_status_request(self):
        api_key_present = bool(os.environ.get("OPENAI_API_KEY", "").strip())
        payload = {
            "ready": True,
            "api_key_present": api_key_present,
            "cache_dir": str(SPEECH_CACHE_DIR),
            "library_dir": str(LIBRARY_DIR),
            "saved_count": len(list_saved_items()),
            "voice_options": SUPPORTED_VOICE_OPTIONS,
            "default_voice": DEFAULT_VOICE_NAME,
            "default_voice_prompt": DEFAULT_VOICE_INSTRUCTIONS,
        }
        if not api_key_present:
            payload["warning"] = "OPENAI_API_KEY is not set. You can still load saved practice."
        self.respond_json(HTTPStatus.OK, payload)

    def handle_library_list_request(self):
        self.respond_json(HTTPStatus.OK, {"items": list_saved_items()})

    def handle_voice_previews_request(self):
        try:
            preview_urls = build_voice_preview_urls()
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(
            HTTPStatus.OK,
            {
                "preview_text_template": VOICE_PREVIEW_TEMPLATE,
                "preview_urls": preview_urls,
            },
        )

    def handle_text_create_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = create_item_from_text(
                title=str(payload.get("title") or ""),
                text=str(payload.get("text") or ""),
                voice=str(payload.get("voice") or DEFAULT_VOICE_NAME),
                instructions=str(payload.get("prompt") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_load_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = load_saved_item(str(payload.get("slug") or ""))
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def respond_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), SprechlyHandler)
    print(f"Serving Sprechly on http://127.0.0.1:{port}")
    print(f"Speech cache directory: {SPEECH_CACHE_DIR}")
    print(f"Library directory: {LIBRARY_DIR}")
    server.serve_forever()


if __name__ == "__main__":
    main()
