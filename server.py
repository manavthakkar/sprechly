import calendar
import csv
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import uuid
from socket import timeout as SocketTimeout
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / ".cache"
VOCAB_CACHE_DIR = CACHE_DIR / "vocab"
VOICE_PREVIEW_DIR = ROOT / "assets" / "voice-previews"
LIBRARY_DIR = ROOT / "library"
APP_DATA_DIR = ROOT / ".data"
STATS_PATH = APP_DATA_DIR / "stats.json"
VOCAB_DECK_DIR = APP_DATA_DIR / "vocab_deck"
VOCAB_DECK_CARDS_DIR = VOCAB_DECK_DIR / "cards"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
VOCAB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
VOCAB_DECK_CARDS_DIR.mkdir(parents=True, exist_ok=True)
STATS_LOCK = Lock()
VOCAB_CACHE_LOCK = Lock()
VOCAB_DECK_LOCK = Lock()

RESPONSES_API_URL = "https://api.openai.com/v1/responses"
SPEECH_API_URL = "https://api.openai.com/v1/audio/speech"
TEXT_MODEL = "gpt-5-nano"
VOICE_MODEL = "gpt-4o-mini-tts"
RESPONSES_API_TIMEOUT_SECONDS = 120
DEFAULT_VOICE_NAME = "alloy"
TRANSLATION_BATCH_SIZE = 10
TRANSLATION_MAX_ATTEMPTS = 2
GRAMMAR_ANNOTATION_BATCH_SIZE = 8
GRAMMAR_ANNOTATION_MAX_ATTEMPTS = 2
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
SENTENCE_SPLIT_RE = re.compile(
    r"(?:(?<=[!?…])|(?<=[!?…][\"'\)\]»”“’])|(?<!\d\.)(?<=\.)|(?<!\d\.)(?<=\.[\"'\)\]»”“’]))\s+|\n+"
)
SPEAKER_PREFIX_RE = re.compile(r"^\s*([^:\n：]+?)\s*[:：]\s*(.*)$")
ORDERED_LIST_ITEM_RE = re.compile(r"^(\d+)([.)])\s+(.*\S.*)$")
ORDERED_LIST_INTRO_ITEM_RE = re.compile(r"^(.*?:)\s+(\d+[.)]\s+.+)$")
INLINE_WHITESPACE_RE = re.compile(r"[^\S\n]+")
UPPERCASE_TOKEN_RE = re.compile(r"^[A-ZÄÖÜ]{2,}$")
WHITESPACE_RE = re.compile(r"\s+")
JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)
GRAMMAR_TOKEN_RE = re.compile(
    r"\d+(?:[.,:/-]\d+)*|[^\W\d_]+(?:[-’'][^\W\d_]+)*|[^\s]",
    re.UNICODE,
)
GRAMMAR_WORD_TOKEN_RE = re.compile(r"^[^\W\d_]+(?:[-’'][^\W\d_]+)*$", re.UNICODE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_RE = re.compile(r"^\d{4}$")
LIBRARY_TAG_KEY_RE = re.compile(r"[_\W]+", re.UNICODE)
VOCAB_CARD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{7,127}$")
WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
VOCAB_CACHE_VERSION = 10
VOCAB_DETAIL_OPTIONS = {"usage", "grammar"}
VOCAB_DECK_VERSION = 1
VOCAB_ASK_HISTORY_LIMIT = 24
VOCAB_REVIEW_RATINGS = {"again", "hard", "good", "easy"}
VOCAB_BROWSE_BUCKETS = {"all", "due", "new", "learning", "review"}
VOCAB_SRS_STATES = {"new", "learning", "review", "relearning"}
VOCAB_LEARNING_STEP_MINUTES = [1, 10]
VOCAB_MARKDOWN_LEMMA_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?\s*(?:dictionary form|lemma|base form|infinitive)"
    r"\s*(?:\*\*)?\s*[:：]\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
GRAMMAR_HIGHLIGHT_TYPES = {"noun_gender"}
GRAMMAR_GENDER_VALUES = {"masculine", "feminine", "neuter", "plural"}
ORDINAL_NON_LIST_FIRST_WORDS = {
    "januar",
    "februar",
    "märz",
    "maerz",
    "april",
    "mai",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "dezember",
    "bundesliga",
    "liga",
    "klasse",
    "stock",
    "kapitel",
    "artikel",
    "abschnitt",
    "teil",
    "akt",
    "advent",
    "weltkrieg",
}


def utc_now():
    return datetime.now(timezone.utc)


def utc_now_iso():
    return utc_now().isoformat()


def clean_text(text):
    return WHITESPACE_RE.sub(" ", str(text or "").strip())


def clean_multiline_text(text):
    value = str(text or "")
    if not value.strip():
        return ""
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def clean_instructions(text):
    return str(text or "").strip()


def tokenize_grammar_line(text):
    return GRAMMAR_TOKEN_RE.findall(str(text or ""))


def empty_line_annotations():
    return {
        "tokens": [],
        "highlights": [],
    }


def is_grammar_word_token(token):
    return bool(GRAMMAR_WORD_TOKEN_RE.fullmatch(str(token or "")))


def sort_annotation_highlights(highlights):
    return sorted(
        highlights,
        key=lambda item: (
            int(item.get("token_index", -1)),
            0 if item.get("type") == "noun_gender" else 1,
            clean_text(item.get("surface")),
        ),
    )


def resolved_line_annotations(value, german_text, preserve_empty=False):
    if not isinstance(value, dict):
        return None

    normalized = normalize_line_annotations(value, german_text, allow_empty=True)
    if not normalized:
        return empty_line_annotations() if preserve_empty else None
    if normalized["highlights"]:
        return normalized
    return empty_line_annotations() if preserve_empty else None


def normalize_line_annotation_highlight(value, tokens):
    if not isinstance(value, dict):
        return None

    highlight_type = clean_text(value.get("type"))
    if highlight_type not in GRAMMAR_HIGHLIGHT_TYPES:
        return None

    try:
        token_index = int(value.get("token_index"))
    except (TypeError, ValueError):
        return None
    if token_index < 0 or token_index >= len(tokens):
        return None

    token_text = tokens[token_index]
    normalized = {
        "type": highlight_type,
        "token_index": token_index,
        "surface": clean_text(value.get("surface")) or token_text,
    }

    group_id = clean_text(value.get("group_id"))
    if group_id:
        normalized["group_id"] = group_id

    if highlight_type == "noun_gender":
        gender = clean_text(value.get("gender")).casefold()
        if gender not in GRAMMAR_GENDER_VALUES:
            return None
        normalized["gender"] = gender
        article = clean_text(value.get("article"))
        if article:
            normalized["article"] = article
        return normalized

    return None


def normalize_line_annotations(value, german_text, allow_empty=False):
    tokens = tokenize_grammar_line(german_text)
    if not isinstance(value, dict):
        return empty_line_annotations() if allow_empty else None

    candidate_tokens = value.get("tokens")
    if isinstance(candidate_tokens, list):
        provided_tokens = [
            str(token)
            for token in candidate_tokens
            if str(token or "") and not str(token).isspace()
        ]
        if provided_tokens != tokens:
            return empty_line_annotations() if allow_empty else None

    raw_highlights = value.get("highlights")
    if not isinstance(raw_highlights, list):
        return empty_line_annotations() if allow_empty else None

    normalized_highlights = []
    seen = set()
    for item in raw_highlights:
        normalized = normalize_line_annotation_highlight(item, tokens)
        if not normalized:
            continue
        dedupe_key = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        normalized_highlights.append(normalized)

    if normalized_highlights:
        return {
            "tokens": tokens,
            "highlights": sort_annotation_highlights(normalized_highlights),
        }

    return empty_line_annotations() if allow_empty else None


def annotation_batch_items(lines):
    items = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        try:
            line_id = int(line.get("id"))
        except (TypeError, ValueError):
            continue
        german = clean_text(line.get("german"))
        if not german:
            continue
        items.append(
            {
                "id": line_id,
                "german": german,
                "tokens": tokenize_grammar_line(german),
            }
        )
    return items


def normalized_annotation_payload(payload, batch_items):
    if isinstance(payload, list):
        annotations = payload
    elif isinstance(payload, dict):
        annotations = payload.get("annotations")
    else:
        raise RuntimeError("Grammar annotations must be a JSON object or annotations array.")

    if not isinstance(annotations, list):
        raise RuntimeError("Grammar annotations must include an annotations array.")

    expected_ids = [item["id"] for item in batch_items]
    item_by_id = {item["id"]: item for item in batch_items}
    normalized_by_id = {}

    for item in annotations:
        if not isinstance(item, dict):
            raise RuntimeError("Grammar annotations were invalid.")
        try:
            item_id = int(item.get("id"))
        except (TypeError, ValueError) as exc:
            raise RuntimeError("Grammar annotations must use numeric line ids.") from exc
        if item_id not in item_by_id or item_id in normalized_by_id:
            raise RuntimeError("Grammar annotations must include every line id exactly once.")
        if not isinstance(item.get("highlights"), list):
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")

        normalized = normalize_line_annotations(
            {
                "tokens": item_by_id[item_id]["tokens"],
                "highlights": item.get("highlights"),
            },
            item_by_id[item_id]["german"],
            allow_empty=True,
        )
        if normalized is None:
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")
        if item.get("highlights") and not normalized["highlights"]:
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")

        resolved = resolved_line_annotations(
            normalized,
            item_by_id[item_id]["german"],
            preserve_empty=True,
        )
        normalized_by_id[item_id] = resolved if resolved is not None else normalized

    if len(normalized_by_id) != len(batch_items):
        raise RuntimeError("Grammar annotations must include every line id exactly once.")

    ordered = []
    for item_id in expected_ids:
        ordered.append(normalized_by_id[item_id])
    return ordered


def parse_annotation_import_payload(value):
    candidate = str(value or "").strip()
    if not candidate:
        raise RuntimeError("Paste the annotation JSON first.")
    try:
        return extract_json_object(candidate)
    except RuntimeError as exc:
        raise RuntimeError("Pasted grammar annotations were not valid JSON.") from exc


def ordered_list_item_looks_non_list(text):
    words = clean_text(text).split()
    if not words:
        return False

    first_word = words[0].strip(".,;:!?()[]{}\"'").casefold()
    if first_word in ORDINAL_NON_LIST_FIRST_WORDS:
        return True

    raw_first_word = words[0].strip(".,;:!?()[]{}\"'")
    return bool(raw_first_word and UPPERCASE_TOKEN_RE.fullmatch(raw_first_word))


def split_sentences(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        return []

    normalized = INLINE_WHITESPACE_RE.sub(" ", cleaned)
    parts = []
    for segment in SENTENCE_SPLIT_RE.split(normalized):
        part = segment.strip()
        if not part:
            continue
        intro_match = ORDERED_LIST_INTRO_ITEM_RE.fullmatch(part)
        if intro_match:
            parts.append(intro_match.group(1).strip())
            parts.append(intro_match.group(2).strip())
            continue
        parts.append(part)

    def append_sentence(sentences, part):
        part = part.strip()
        if not part:
            return
        if len(part) > 320:
            fragments = [
                fragment.strip()
                for fragment in re.split(r"(?<=,|;|:)\s+", part)
                if fragment.strip()
            ]
            if len(fragments) > 1:
                sentences.extend(fragments)
                return
        sentences.append(part)

    sentences = []
    index = 0
    while index < len(parts):
        ordered_item = ORDERED_LIST_ITEM_RE.fullmatch(parts[index])
        if not ordered_item:
            append_sentence(sentences, parts[index])
            index += 1
            continue

        run_texts = []
        run_delimiters = []
        expected_number = int(ordered_item.group(1))
        cursor = index

        while cursor < len(parts):
            candidate = ORDERED_LIST_ITEM_RE.fullmatch(parts[cursor])
            if not candidate or int(candidate.group(1)) != expected_number:
                break
            run_delimiters.append(candidate.group(2))
            run_texts.append(candidate.group(3).strip())
            expected_number += 1
            cursor += 1

        previous_part = parts[index - 1] if index > 0 else ""
        should_strip_run = (
            len(run_texts) >= 3
            or previous_part.endswith(":")
            or any(delimiter == ")" for delimiter in run_delimiters)
            or "\n" in cleaned
            or (
                len(run_texts) >= 2
                and not any(ordered_list_item_looks_non_list(item_text) for item_text in run_texts)
            )
        )

        if should_strip_run and len(run_texts) >= 2:
            for item_text in run_texts:
                append_sentence(sentences, item_text)
            index = cursor
            continue

        append_sentence(sentences, parts[index])
        index += 1

    return sentences


def preview_lines_from_text(text, line_texts=None):
    german_sentences = normalize_line_text_items(line_texts)
    if german_sentences is None:
        german_sentences = split_sentences(text)
    if not german_sentences:
        raise ValueError("Paste German text first.")

    return {
        "line_count": len(german_sentences),
        "lines": [{"text": sentence} for sentence in german_sentences],
    }


def normalize_speaker_slot(value):
    try:
        candidate = int(value)
    except (TypeError, ValueError):
        return None
    return candidate if candidate in {0, 1} else None


def parse_conversation_turns(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        raise ValueError("Paste German text first.")

    turns = []
    speaker_slots = {}
    speaker_order = []

    for line_number, raw_line in enumerate(cleaned.split("\n"), start=1):
        candidate = raw_line.strip()
        if not candidate:
            continue

        match = SPEAKER_PREFIX_RE.fullmatch(raw_line)
        if not match:
            raise ValueError(f"Conversation line {line_number} must use 'Speaker: text'.")

        speaker_label = clean_text(match.group(1))
        utterance = clean_text(match.group(2))
        if not utterance:
            raise ValueError(f"Conversation line {line_number} needs text after the speaker name.")

        speaker_key = speaker_label.casefold()
        if speaker_key not in speaker_slots:
            if len(speaker_slots) >= 2:
                raise ValueError("Conversation mode supports exactly 2 speakers.")
            speaker_slots[speaker_key] = len(speaker_slots)
            speaker_order.append(speaker_label)

        turns.append(
            {
                "german": utterance,
                "speaker_slot": speaker_slots[speaker_key],
            }
        )

    if not turns:
        raise ValueError("Paste German text first.")
    if len(speaker_slots) < 2:
        raise ValueError("Conversation mode needs exactly 2 speakers.")

    return {
        "turns": turns,
        "speakers": speaker_order,
    }


def preview_line_items_from_text(text, conversation_enabled=False, line_texts=None):
    if coerce_bool_default(conversation_enabled, False):
        parsed = parse_conversation_turns(text)
        return {
            "line_count": len(parsed["turns"]),
            "lines": [
                {
                    "text": turn["german"],
                    "speaker_slot": turn["speaker_slot"],
                    "speaker_name": parsed["speakers"][turn["speaker_slot"]],
                }
                for turn in parsed["turns"]
            ],
        }
    return preview_lines_from_text(text, line_texts=line_texts)


def slugify_title(title):
    base = re.sub(r"[^a-z0-9]+", "-", clean_text(title).lower()).strip("-")
    return base or "practice"


def saved_item_dir(slug):
    return LIBRARY_DIR / slug


def saved_item_path(slug):
    return saved_item_dir(slug) / "item.json"

def saved_item_audio_dir(slug):
    return saved_item_dir(slug) / "audio"


def saved_item_audio_filename(index):
    return f"{index:03d}.{SPEECH_FORMAT}"


def saved_item_audio_path(slug, filename):
    return saved_item_audio_dir(slug) / filename


def saved_item_audio_url(slug, filename):
    return f"/library/{quote(slug)}/audio/{quote(filename)}"


def saved_item_exists(slug):
    return saved_item_dir(slug).exists()


def speech_request_payload(text, voice=None, instructions=None):
    normalized_text = clean_text(text)
    if not normalized_text:
        raise RuntimeError("Missing text for speech generation.")

    selected_voice = normalize_voice_name(voice)
    selected_instructions = resolve_voice_instructions(instructions)
    return {
        "text": normalized_text,
        "voice": selected_voice,
        "model": VOICE_MODEL,
        "instructions": selected_instructions,
        "format": SPEECH_FORMAT,
    }


def allocate_saved_item_identity(title):
    base_title = clean_text(title) or "Practice"
    existing_titles = {
        clean_text(item.get("title")).casefold()
        for item in load_saved_library_entries()
        if clean_text(item.get("title"))
    }

    suffix = 0
    while True:
        candidate_title = base_title if suffix == 0 else f"{base_title} - {suffix}"
        candidate_slug = slugify_title(candidate_title)
        if candidate_title.casefold() not in existing_titles and not saved_item_exists(candidate_slug):
            return candidate_title, candidate_slug
        suffix += 1


def validated_saved_delete_slug(slug):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Choose a saved practice to delete.")
    if candidate in {".", ".."} or "/" in candidate or "\\" in candidate:
        raise RuntimeError("Saved practice slug is invalid.")
    return candidate


LIBRARY_FORMAT_LABELS = {
    "conversation": "Conversation",
    "podcast": "Podcast",
    "grammar": "Grammar",
    "news": "News",
    "story": "Story",
    "interview": "Interview",
}


def library_tag_key(tag):
    candidate = clean_text(tag).casefold()
    if not candidate:
        return ""
    return LIBRARY_TAG_KEY_RE.sub("", candidate)


def normalize_library_tags(value):
    if isinstance(value, list):
        raw_items = value
    elif isinstance(value, str):
        raw_items = re.split(r"[,\n]", value)
    else:
        raw_items = []

    topics = []
    seen = set()
    for item in raw_items:
        tag = clean_text(item)
        if not tag:
            continue
        key = library_tag_key(tag)
        if not key or key in seen:
            continue
        seen.add(key)
        topics.append(tag)
    return topics


def load_saved_library_entries():
    items = []
    for path in sorted(LIBRARY_DIR.glob("*/item.json")):
        try:
            payload = normalize_saved_item(
                json.loads(path.read_text(encoding="utf-8")),
                slug_hint=path.parent.name,
            )
        except json.JSONDecodeError:
            continue
        items.append(payload)
    items.sort(key=lambda item: item.get("updated_at") or item.get("created_at") or "", reverse=True)
    return items


def build_library_tag_catalog(items):
    catalog = {}
    for item in items:
        for tag in normalize_library_tags(item.get("tags")):
            key = library_tag_key(tag)
            if key and key not in catalog:
                catalog[key] = tag
    return catalog


def library_tag_catalog():
    return build_library_tag_catalog(load_saved_library_entries())


def canonicalize_library_tags(value, catalog=None):
    raw_tags = normalize_library_tags(value)
    catalog_map = dict(catalog) if catalog is not None else library_tag_catalog()
    tags = []
    seen = set()
    for tag in raw_tags:
        key = library_tag_key(tag)
        if not key or key in seen:
            continue
        seen.add(key)
        tags.append(catalog_map.get(key) or tag)
    return tags


def coerce_non_negative_int_default(value, default=0):
    try:
        return max(0, int(round(float(value))))
    except (TypeError, ValueError):
        return default


def coerce_bool_default(value, default=False):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        candidate = value.strip().lower()
        if candidate in {"true", "1", "yes", "on"}:
            return True
        if candidate in {"false", "0", "no", "off", ""}:
            return False
    return default


def legacy_library_tag(format_label="", format_key="", legacy_type=""):
    explicit = clean_text(format_label)
    if explicit and explicit.casefold() not in {"other", "uncategorized"}:
        return explicit

    legacy_value = clean_text(format_key) or clean_text(legacy_type)
    lowered = legacy_value.lower()
    if not legacy_value or lowered in {"other", "uncategorized"}:
        return ""
    if lowered in LIBRARY_FORMAT_LABELS:
        return LIBRARY_FORMAT_LABELS[lowered]
    return legacy_value


def merge_library_tags(tags=None, topics=None, format_label="", format_key="", legacy_type=""):
    merged = []
    if isinstance(tags, list):
        merged.extend(tags)
    elif isinstance(tags, str):
        merged.append(tags)
    if isinstance(topics, list):
        merged.extend(topics)
    elif isinstance(topics, str):
        merged.append(topics)
    migrated_format_tag = legacy_library_tag(
        format_label=format_label,
        format_key=format_key,
        legacy_type=legacy_type,
    )
    if migrated_format_tag:
        merged.append(migrated_format_tag)
    return normalize_library_tags(merged)


def normalize_secondary_voice_name(secondary_voice, primary_voice=None):
    selected_primary = normalize_voice_name(primary_voice)
    candidate = clean_text(secondary_voice).lower()
    if candidate in SUPPORTED_VOICE_OPTIONS and candidate != selected_primary:
        return candidate
    for option in SUPPORTED_VOICE_OPTIONS:
        if option != selected_primary:
            return option
    return selected_primary


def normalize_saved_item_lines(lines, default_voice=None, preserve_german_format=False):
    normalized_lines = []
    for index, line in enumerate(lines or [], start=1):
        if not isinstance(line, dict):
            continue

        german = clean_multiline_text(line.get("german")) if preserve_german_format else clean_text(line.get("german"))
        normalized_line = {
            "id": coerce_non_negative_int_default(line.get("id"), index),
            "german": german,
            "english": clean_text(line.get("english")),
            "audio_url": clean_text(line.get("audio_url")),
            "voice": normalize_voice_name(line.get("voice") or default_voice),
        }
        speaker_slot = normalize_speaker_slot(line.get("speaker_slot"))
        if speaker_slot is not None:
            normalized_line["speaker_slot"] = speaker_slot
        speaker_name = clean_text(line.get("speaker_name"))
        if speaker_name:
            normalized_line["speaker_name"] = speaker_name
        staged_audio_path = str(line.get("staged_audio_path") or "").strip()
        if staged_audio_path:
            normalized_line["staged_audio_path"] = staged_audio_path
        annotations = resolved_line_annotations(
            line.get("annotations"),
            german,
            preserve_empty="annotations" in line,
        )
        if annotations is not None:
            normalized_line["annotations"] = annotations
        note_markdown = clean_multiline_text(line.get("note_markdown"))
        if note_markdown:
            normalized_line["note_markdown"] = note_markdown
        speech_meanings = normalize_line_speech_meanings(line.get("speech_meanings"))
        if speech_meanings:
            normalized_line["speech_meanings"] = speech_meanings
        normalized_lines.append(normalized_line)
    return normalized_lines


def normalize_line_speech_meanings(items):
    if not isinstance(items, list):
        return []

    meanings = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        key = clean_text(item.get("key"))
        meaning_markdown = clean_multiline_text(item.get("meaning_markdown"))
        context = clean_text(item.get("context"))
        if not key or not meaning_markdown or not context:
            continue
        dedupe_key = key.casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        token_index = clean_text(item.get("token_index"))
        occurrence_index = clean_text(item.get("occurrence_index"))
        word = clean_text(item.get("word"))
        surface_word = clean_text(item.get("surface_word")) or word
        lemma = normalize_vocab_lemma(item.get("lemma")) or lemma_from_meaning_markdown(meaning_markdown)
        meanings.append(
            {
                "key": key,
                "token_index": token_index,
                "occurrence_index": occurrence_index,
                "word": word,
                "surface_word": surface_word,
                "context": context,
                "lemma": lemma,
                "meaning_markdown": meaning_markdown,
                "updated_at": clean_response_copy(item.get("updated_at")) or utc_now_iso(),
            }
        )

    meanings.sort(key=lambda item: (item.get("updated_at") or "", item.get("key") or ""), reverse=True)
    return meanings


def normalize_saved_item(payload, slug_hint="", tag_catalog=None):
    raw = payload if isinstance(payload, dict) else {}
    lines = raw.get("lines")
    if not isinstance(lines, list):
        lines = []

    slug = clean_text(raw.get("slug")) or clean_text(slug_hint) or slugify_title(raw.get("title"))
    title = clean_text(raw.get("title")) or slug.replace("-", " ").strip() or "Practice"
    source_type = clean_text(raw.get("source_type")) or "manual"
    source = clean_text(raw.get("source"))
    created_at = clean_text(raw.get("created_at")) or utc_now_iso()
    updated_at = clean_text(raw.get("updated_at")) or created_at
    primary_voice = normalize_voice_name(raw.get("voice") or DEFAULT_VOICE_NAME)
    conversation_enabled = coerce_bool_default(raw.get("conversation_enabled"), False)
    content = clean_multiline_text(raw.get("content"))
    if not content and lines:
        fallback_lines = []
        for line in lines:
            if not isinstance(line, dict):
                continue
            german = clean_multiline_text(line.get("german")) if source_type == "speech" else clean_text(line.get("german"))
            if not german:
                continue
            speaker_name = clean_text(line.get("speaker_name"))
            if conversation_enabled and speaker_name:
                fallback_lines.append(f"{speaker_name}: {german}")
            else:
                fallback_lines.append(german)
        content = "\n".join(fallback_lines)
    normalized_lines = normalize_saved_item_lines(
        lines,
        default_voice=primary_voice,
        preserve_german_format=source_type == "speech",
    )
    has_audio = any(clean_text(line.get("audio_url")) for line in normalized_lines)

    return {
        "slug": slug,
        "title": title,
        "source_type": source_type,
        "source": source,
        "tags": canonicalize_library_tags(
            merge_library_tags(
                tags=raw.get("tags"),
                topics=raw.get("topics"),
                format_label=raw.get("format_label"),
                format_key=raw.get("format_key"),
                legacy_type=raw.get("type"),
            ),
            catalog=tag_catalog,
        ) if tag_catalog is not None else merge_library_tags(
            tags=raw.get("tags"),
            topics=raw.get("topics"),
            format_label=raw.get("format_label"),
            format_key=raw.get("format_key"),
            legacy_type=raw.get("type"),
        ),
        "favorite": coerce_bool_default(raw.get("favorite"), False),
        "voice": primary_voice,
        "secondary_voice": normalize_secondary_voice_name(raw.get("secondary_voice"), primary_voice)
        if conversation_enabled else "",
        "conversation_enabled": conversation_enabled,
        "prompt": resolve_voice_instructions(raw.get("prompt")),
        "created_at": created_at,
        "updated_at": updated_at,
        "last_practiced_at": clean_text(raw.get("last_practiced_at")),
        "practice_count": coerce_non_negative_int_default(raw.get("practice_count"), 0),
        "line_count": coerce_non_negative_int_default(raw.get("line_count"), len(normalized_lines)),
        "has_audio": has_audio,
        "content": content,
        "lines": normalized_lines,
    }


def audio_storage_path_from_url(audio_url):
    parsed = urlparse(clean_text(audio_url))
    parsed_path = unquote(parsed.path or "")
    if not parsed_path:
        return None

    segments = [segment for segment in parsed_path.split("/") if segment]
    if len(segments) == 4 and segments[0] == "library" and segments[2] == "audio":
        slug = clean_text(segments[1])
        filename = segments[3]
        if not slug or slug in {".", ".."} or not filename:
            return None
        return saved_item_audio_path(slug, filename)

    return None


def localize_saved_item_lines(slug, lines, default_voice=None, instructions=None):
    localized_lines = []
    keep_filenames = set()
    audio_dir = saved_item_audio_dir(slug)

    for index, line in enumerate(lines or [], start=1):
        if not isinstance(line, dict):
            continue

        localized = dict(line)
        staged_audio_path = str(localized.pop("staged_audio_path", "") or "").strip()
        filename = saved_item_audio_filename(index)
        target_path = saved_item_audio_path(slug, filename)
        source_path = Path(staged_audio_path) if staged_audio_path else audio_storage_path_from_url(localized.get("audio_url"))
        selected_voice = normalize_voice_name(localized.get("voice") or default_voice)
        localized["voice"] = selected_voice

        if source_path is not None and source_path.exists():
            audio_dir.mkdir(parents=True, exist_ok=True)
            if source_path.resolve() != target_path.resolve():
                if staged_audio_path:
                    shutil.move(str(source_path), str(target_path))
                else:
                    shutil.copyfile(source_path, target_path)
            localized["audio_url"] = saved_item_audio_url(slug, filename)
            keep_filenames.add(filename)
        elif target_path.exists():
            localized["audio_url"] = saved_item_audio_url(slug, filename)
            keep_filenames.add(filename)

        localized_lines.append(localized)

    if audio_dir.exists():
        for path in audio_dir.iterdir():
            if not path.is_file() or path.name in keep_filenames:
                continue
            path.unlink()
        try:
            audio_dir.rmdir()
        except OSError:
            pass

    return localized_lines


def write_saved_item(item):
    normalized = normalize_saved_item(item, slug_hint=item.get("slug") if isinstance(item, dict) else "")
    normalized["tags"] = canonicalize_library_tags(normalized.get("tags"))
    normalized["lines"] = localize_saved_item_lines(
        normalized["slug"],
        normalized.get("lines"),
        default_voice=normalized.get("voice"),
        instructions=normalized.get("prompt"),
    )
    normalized["line_count"] = len(normalized["lines"])
    path = saved_item_path(normalized["slug"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    return normalized


def default_stats_store():
    now = utc_now_iso()
    return {
        "version": 1,
        "created_at": now,
        "updated_at": now,
        "daily": {},
    }


def load_stats_store():
    if not STATS_PATH.exists():
        return default_stats_store()

    try:
        payload = json.loads(STATS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("Stats data is invalid.") from exc

    daily = payload.get("daily")
    if not isinstance(daily, dict):
        payload["daily"] = {}
    return payload


def save_stats_store(payload):
    payload["updated_at"] = utc_now_iso()
    STATS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_stats_date(value):
    candidate = str(value or "").strip()
    if not DATE_RE.fullmatch(candidate):
        raise RuntimeError("Stats date must use YYYY-MM-DD.")

    try:
        return datetime.strptime(candidate, "%Y-%m-%d").date()
    except ValueError as exc:
        raise RuntimeError("Stats date must use YYYY-MM-DD.") from exc


def coerce_non_negative_int(value, field_name):
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"{field_name} must be numeric.") from exc

    if number < 0:
        raise RuntimeError(f"{field_name} cannot be negative.")
    return number


def merge_stats_log(date_value, speaking_seconds, session_increment=0):
    with STATS_LOCK:
        store = load_stats_store()
        date_key = normalize_stats_date(date_value).isoformat()
        now = utc_now_iso()
        daily = store.setdefault("daily", {})
        bucket = daily.get(date_key) or {
            "date": date_key,
            "speaking_seconds": 0,
            "session_count": 0,
            "updated_at": now,
        }

        bucket["speaking_seconds"] = int(bucket.get("speaking_seconds") or 0) + speaking_seconds
        bucket["session_count"] = int(bucket.get("session_count") or 0) + session_increment
        bucket.pop("completed_windows", None)
        bucket["updated_at"] = now
        daily[date_key] = bucket
        save_stats_store(store)
        return bucket


def date_bucket_map(store):
    buckets = {}
    for key, value in (store.get("daily") or {}).items():
        if not isinstance(value, dict):
            continue
        try:
            bucket_date = normalize_stats_date(value.get("date") or key)
        except RuntimeError:
            continue
        buckets[bucket_date] = {
            "date": bucket_date.isoformat(),
            "speaking_seconds": int(value.get("speaking_seconds") or 0),
            "session_count": int(value.get("session_count") or 0),
        }
    return buckets


def normalize_stats_year(value, fallback_year):
    if value in {None, ""}:
        return fallback_year

    candidate = str(value).strip()
    if not YEAR_RE.fullmatch(candidate):
        raise RuntimeError("Stats year must use YYYY.")

    year = int(candidate)
    if year < 2000 or year > 2100:
        raise RuntimeError("Stats year is out of range.")
    return year


def normalize_stats_month(value, fallback_month):
    if value in {None, ""}:
        return fallback_month

    candidate = str(value).strip()
    if not candidate.isdigit():
        raise RuntimeError("Stats month must use MM.")

    month = int(candidate)
    if month < 1 or month > 12:
        raise RuntimeError("Stats month is out of range.")
    return month


def resolve_stats_today(value=None):
    if value in {None, ""}:
        return datetime.now().date()
    return normalize_stats_date(value)


def bucket_for_date(buckets_by_date, bucket_date):
    bucket = buckets_by_date.get(bucket_date)
    if bucket:
        return bucket
    return {
        "date": bucket_date.isoformat(),
        "speaking_seconds": 0,
        "session_count": 0,
    }


def build_relative_day_bucket(buckets_by_date, bucket_date, today):
    bucket = bucket_for_date(buckets_by_date, bucket_date)
    return {
        "date": bucket_date.isoformat(),
        "speaking_seconds": int(bucket["speaking_seconds"]),
        "session_count": int(bucket["session_count"]),
        "is_today": bucket_date == today,
    }


def iso_week_start(day):
    return day - timedelta(days=day.weekday())


def stats_available_years(buckets_by_date, current_year, selected_year):
    years = {current_year, selected_year}
    years.update(bucket_date.year for bucket_date in buckets_by_date)
    return sorted(years, reverse=True)


def streak_lengths(buckets_by_date, today, threshold_seconds=600):
    current = 0
    probe = today
    today_bucket = buckets_by_date.get(today)

    # An unfinished day should not break an existing streak.
    if not today_bucket or today_bucket["speaking_seconds"] < threshold_seconds:
        probe = today - timedelta(days=1)

    while True:
        bucket = buckets_by_date.get(probe)
        if not bucket or bucket["speaking_seconds"] < threshold_seconds:
            break
        current += 1
        probe -= timedelta(days=1)

    longest = 0
    running = 0
    for bucket_date in sorted(buckets_by_date):
        bucket = buckets_by_date[bucket_date]
        qualifies = bucket["speaking_seconds"] >= threshold_seconds
        previous_date = bucket_date - timedelta(days=1)
        if qualifies:
            if running and previous_date in buckets_by_date and buckets_by_date[previous_date]["speaking_seconds"] >= threshold_seconds:
                running += 1
            else:
                running = 1
            longest = max(longest, running)
        else:
            running = 0

    return current, longest


def build_week_period(buckets_by_date, today):
    start = iso_week_start(today)
    days = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for offset in range(7):
        bucket_date = start + timedelta(days=offset)
        bucket = bucket_for_date(buckets_by_date, bucket_date)
        day_seconds = int(bucket["speaking_seconds"])
        speaking_seconds += day_seconds
        session_count += int(bucket["session_count"])
        if day_seconds > 0:
            active_days += 1

        days.append(
            {
                "date": bucket_date.isoformat(),
                "label": WEEKDAY_LABELS[bucket_date.weekday()],
                "short_label": WEEKDAY_LABELS[bucket_date.weekday()][0],
                "speaking_seconds": day_seconds,
                "session_count": int(bucket["session_count"]),
                "is_today": bucket_date == today,
                "in_future": bucket_date > today,
            }
        )

    return {
        "label": f"Week of {calendar.month_abbr[start.month]} {start.day}",
        "start_date": start.isoformat(),
        "end_date": (start + timedelta(days=6)).isoformat(),
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "days": days,
    }


def build_month_period(buckets_by_date, year, month, today):
    period_start = datetime(year, month, 1).date()
    days_in_month = calendar.monthrange(year, month)[1]
    days = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for day_number in range(1, days_in_month + 1):
        bucket_date = period_start.replace(day=day_number)
        bucket = bucket_for_date(buckets_by_date, bucket_date)
        day_seconds = int(bucket["speaking_seconds"])
        speaking_seconds += day_seconds
        session_count += int(bucket["session_count"])
        if day_seconds > 0:
            active_days += 1

        days.append(
            {
                "date": bucket_date.isoformat(),
                "label": str(day_number),
                "short_label": str(day_number),
                "speaking_seconds": day_seconds,
                "session_count": int(bucket["session_count"]),
                "is_today": bucket_date == today,
                "in_future": bucket_date > today,
            }
        )

    return {
        "label": f"{calendar.month_name[month]} {year}",
        "year": year,
        "month": month,
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "days": days,
    }


def build_year_period(buckets_by_date, year, today):
    months = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for month in range(1, 13):
        days_in_month = calendar.monthrange(year, month)[1]
        month_seconds = 0
        month_active_days = 0
        month_sessions = 0

        for day_number in range(1, days_in_month + 1):
            bucket_date = datetime(year, month, day_number).date()
            bucket = bucket_for_date(buckets_by_date, bucket_date)
            day_seconds = int(bucket["speaking_seconds"])
            month_seconds += day_seconds
            month_sessions += int(bucket["session_count"])
            if day_seconds > 0:
                month_active_days += 1

        speaking_seconds += month_seconds
        active_days += month_active_days
        session_count += month_sessions
        months.append(
            {
                "month": month,
                "label": calendar.month_name[month],
                "short_label": calendar.month_abbr[month],
                "speaking_seconds": month_seconds,
                "active_days": month_active_days,
                "session_count": month_sessions,
                "is_current_month": year == today.year and month == today.month,
                "in_future": year > today.year or (year == today.year and month > today.month),
            }
        )

    return {
        "year": year,
        "label": str(year),
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "months": months,
    }


def build_year_heatmap(buckets_by_date, year, today, streak_threshold_seconds=600):
    year_start = datetime(year, 1, 1).date()
    year_end = datetime(year, 12, 31).date()
    grid_start = iso_week_start(year_start)
    grid_end = year_end + timedelta(days=6 - year_end.weekday())
    days = []
    cursor = grid_start

    while cursor <= grid_end:
        bucket = bucket_for_date(buckets_by_date, cursor) if cursor.year == year else None
        speaking_seconds = int(bucket["speaking_seconds"]) if bucket else 0
        days.append(
            {
                "date": cursor.isoformat(),
                "week_index": (cursor - grid_start).days // 7,
                "weekday_index": cursor.weekday(),
                "day_of_month": cursor.day,
                "month": cursor.month,
                "speaking_seconds": speaking_seconds,
                "session_count": int(bucket["session_count"]) if bucket else 0,
                "qualifies_for_streak": speaking_seconds >= streak_threshold_seconds,
                "active": speaking_seconds > 0,
                "in_year": cursor.year == year,
                "is_today": cursor == today,
            }
        )
        cursor += timedelta(days=1)

    month_labels = []
    for month in range(1, 13):
        first_day = datetime(year, month, 1).date()
        month_labels.append(
            {
                "label": calendar.month_abbr[month],
                "week_index": (first_day - grid_start).days // 7,
            }
        )

    return {
        "year": year,
        "week_count": ((grid_end - grid_start).days + 1) // 7,
        "month_labels": month_labels,
        "days": days,
    }


def build_stats_summary(selected_year=None, selected_month=None, today_value=None):
    with STATS_LOCK:
        store = load_stats_store()
    buckets_by_date = date_bucket_map(store)
    today = resolve_stats_today(today_value)
    selected_year = normalize_stats_year(selected_year, today.year)
    selected_month = normalize_stats_month(selected_month, today.month)
    available_years = stats_available_years(buckets_by_date, today.year, selected_year)
    streak_threshold_seconds = 600
    current_streak, longest_streak = streak_lengths(
        buckets_by_date,
        today,
        threshold_seconds=streak_threshold_seconds,
    )

    total_speaking_seconds = sum(bucket["speaking_seconds"] for bucket in buckets_by_date.values())
    total_sessions = sum(bucket["session_count"] for bucket in buckets_by_date.values())
    active_days = sum(1 for bucket in buckets_by_date.values() if bucket["speaking_seconds"] > 0)

    return {
        "selected_year": selected_year,
        "available_years": available_years,
        "total_speaking_seconds": total_speaking_seconds,
        "total_sessions": total_sessions,
        "active_days": active_days,
        "relative_days": {
            "today": build_relative_day_bucket(buckets_by_date, today, today),
            "yesterday": build_relative_day_bucket(
                buckets_by_date,
                today - timedelta(days=1),
                today,
            ),
        },
        "periods": {
            "week": build_week_period(buckets_by_date, today),
            "month": build_month_period(buckets_by_date, selected_year, selected_month, today),
            "year": build_year_period(buckets_by_date, selected_year, today),
        },
        "streaks": {
            "threshold_seconds": streak_threshold_seconds,
            "current_days": current_streak,
            "longest_days": longest_streak,
        },
        "heatmap": build_year_heatmap(
            buckets_by_date,
            selected_year,
            today,
            streak_threshold_seconds=streak_threshold_seconds,
        ),
        "updated_at": store.get("updated_at") or utc_now_iso(),
    }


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


def post_json(url, payload, timeout_seconds=None):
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
        if timeout_seconds is None:
            response_context = urlopen(request)
        else:
            response_context = urlopen(request, timeout=timeout_seconds)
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


def call_responses_json(system_prompt, user_prompt):
    payload = {
        "model": TEXT_MODEL,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = post_json(RESPONSES_API_URL, payload, timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = read_response_text(response_payload)
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
    return extract_json_object(text)


def call_responses_text(system_prompt, user_prompt):
    payload = {
        "model": TEXT_MODEL,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
            {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
        ],
    }
    raw = post_json(RESPONSES_API_URL, payload, timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS)
    response_payload = json.loads(raw.decode("utf-8", errors="replace"))
    text = read_response_text(response_payload)
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
    return clean_multiline_text(text)


def clean_response_copy(text):
    return str(text or "").strip()


def normalize_vocab_lemma(value):
    cleaned = clean_text(value)
    if not cleaned:
        return ""

    cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", cleaned)
    cleaned = re.split(r"\s+[–—-]\s+|[;,|/]", cleaned, maxsplit=1)[0]
    cleaned = cleaned.strip("`*_\"' .,;:()[]")
    return clean_text(cleaned)


def lemma_from_meaning_markdown(markdown):
    match = VOCAB_MARKDOWN_LEMMA_RE.search(clean_multiline_text(markdown))
    if not match:
        return ""
    return normalize_vocab_lemma(match.group(1))


def vocab_cache_key(word, context):
    payload = {
        "version": VOCAB_CACHE_VERSION,
        "word": clean_text(word),
        "context": clean_text(context),
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def vocab_cache_path(word, context):
    return VOCAB_CACHE_DIR / f"{vocab_cache_key(word, context)}.json"


def split_vocab_copy_items(text):
    cleaned = clean_response_copy(text)
    if not cleaned:
        return []

    parts = re.split(r"\n+|;|\s\|\s", cleaned)
    values = []

    for part in parts:
        value = clean_response_copy(re.sub(r"^[\-\u2022*\d.)\s]+", "", part))
        if value:
            values.append(value)

    return values or [cleaned]


def normalize_vocab_copy_list(items, allow_empty=False, limit=6):
    if isinstance(items, str):
        items = split_vocab_copy_items(items)
    elif not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary meanings response was invalid.")

    values = []
    seen = set()

    for item in items:
        value = clean_response_copy(item)
        if not value:
            continue
        dedupe_key = value.casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        values.append(value)
        if len(values) >= limit:
            break

    if values:
        return values
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary meanings response was invalid.")


def empty_vocab_usage_detail():
    return {
        "lemma": "",
        "context_meaning": "",
        "other_meanings": [],
        "noun_info": {},
        "examples": [],
    }


def empty_vocab_grammar():
    return {
        "part_of_speech": "",
        "grammar_explanation": "",
        "form_groups": [],
    }


def normalize_vocab_ask_item(value, allow_empty=False):
    if not isinstance(value, dict):
        if allow_empty:
            return None
        raise RuntimeError("Vocabulary Ask history payload was invalid.")

    question = clean_multiline_text(value.get("question"))
    answer = clean_multiline_text(value.get("answer"))
    if not question or not answer:
        if allow_empty:
            return None
        raise RuntimeError("Vocabulary Ask history payload was invalid.")

    ask_id = clean_text(value.get("id")).lower() or uuid.uuid4().hex
    saved_at = clean_response_copy(value.get("saved_at")) or utc_now_iso()
    return {
        "id": ask_id,
        "question": question,
        "answer": answer,
        "saved_at": saved_at,
    }


def normalize_vocab_ask_history(items, allow_empty=False, limit=VOCAB_ASK_HISTORY_LIMIT):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary Ask history payload was invalid.")

    history = []
    seen_ids = set()

    for item in items:
        normalized = normalize_vocab_ask_item(item, allow_empty=True)
        if not normalized:
            continue

        ask_id = normalized["id"]
        if ask_id in seen_ids:
            continue
        seen_ids.add(ask_id)
        history.append(normalized)

    history.sort(
        key=lambda item: (item.get("saved_at") or "", item.get("id") or ""),
        reverse=True,
    )

    if history:
        return history[:limit]
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary Ask history payload was invalid.")


def merge_vocab_ask_history(existing_history, incoming_history, limit=VOCAB_ASK_HISTORY_LIMIT):
    return normalize_vocab_ask_history(
        list(existing_history or []) + list(incoming_history or []),
        allow_empty=True,
        limit=limit,
    )


def normalize_vocab_example_items(items, allow_empty=False):
    if isinstance(items, dict):
        items = [items]
    elif not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary usage response was invalid.")

    examples = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        german = clean_text(item.get("german"))
        english = clean_text(item.get("english"))
        tense = clean_text(item.get("tense")) or "Usage"
        if not german or not english:
            continue
        dedupe_key = f"{german}\n{english}\n{tense}".casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        examples.append({"german": german, "english": english, "tense": tense})
        if len(examples) >= 5:
            break

    if examples:
        return examples
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary usage response was invalid.")


def empty_vocab_noun_info():
    return {
        "lemma": "",
        "article": "",
        "gender": "",
        "plural": "",
    }


def normalize_vocab_noun_info(value, allow_empty=False):
    if value is None:
        if allow_empty:
            return empty_vocab_noun_info()
        raise RuntimeError("Vocabulary usage response was invalid.")

    if not isinstance(value, dict):
        if allow_empty:
            return empty_vocab_noun_info()
        raise RuntimeError("Vocabulary usage response was invalid.")

    noun_info = {
        "lemma": clean_text(value.get("lemma")),
        "article": clean_text(value.get("article")),
        "gender": clean_text(value.get("gender")),
        "plural": clean_text(value.get("plural")),
    }
    if any(noun_info.values()):
        return noun_info
    if allow_empty:
        return empty_vocab_noun_info()
    raise RuntimeError("Vocabulary usage response was invalid.")


def normalize_vocab_form_items(items, allow_empty=False):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary grammar response was invalid.")

    forms = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        label = clean_text(item.get("label"))
        value = clean_text(item.get("value"))
        if not label or not value:
            continue
        dedupe_key = f"{label}\n{value}".casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        forms.append({"label": label, "value": value})
        if len(forms) >= 16:
            break

    if forms:
        return forms
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary grammar response was invalid.")


def normalize_vocab_form_groups(items, allow_empty=False):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary grammar response was invalid.")

    groups = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        title = clean_text(item.get("title"))
        forms = normalize_vocab_form_items(item.get("forms"), allow_empty=True)
        if not title or not forms:
            continue
        dedupe_key = title.casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        groups.append({"title": title, "forms": forms})
        if len(groups) >= 8:
            break

    if groups:
        return groups
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary grammar response was invalid.")


def normalize_vocab_usage_detail(value, allow_empty=False):
    if not isinstance(value, dict):
        if allow_empty:
            return empty_vocab_usage_detail()
        raise RuntimeError("Vocabulary usage response was invalid.")

    noun_info = normalize_vocab_noun_info(value.get("noun_info"), allow_empty=True)
    details = {
        "lemma": normalize_vocab_lemma(value.get("lemma")) or normalize_vocab_lemma(noun_info.get("lemma")),
        "context_meaning": clean_response_copy(value.get("context_meaning")),
        "other_meanings": normalize_vocab_copy_list(
            value.get("other_meanings"), allow_empty=True
        ),
        "noun_info": noun_info,
        "examples": normalize_vocab_example_items(value.get("examples"), allow_empty=True),
    }
    if details["examples"]:
        return details
    if allow_empty:
        if (
            details["lemma"]
            or details["context_meaning"]
            or details["other_meanings"]
            or any(details["noun_info"].values())
        ):
            return details
        return empty_vocab_usage_detail()
    raise RuntimeError("Vocabulary usage response was invalid.")


def normalize_vocab_grammar(value, allow_empty=False):
    if not isinstance(value, dict):
        if allow_empty:
            return empty_vocab_grammar()
        raise RuntimeError("Vocabulary grammar response was invalid.")

    grammar = {
        "part_of_speech": clean_response_copy(value.get("part_of_speech")),
        "grammar_explanation": clean_response_copy(value.get("grammar_explanation")),
        "form_groups": normalize_vocab_form_groups(value.get("form_groups"), allow_empty=True),
    }
    if (
        grammar["part_of_speech"]
        or grammar["grammar_explanation"]
        or grammar["form_groups"]
    ):
        return grammar
    if allow_empty:
        return empty_vocab_grammar()
    raise RuntimeError("Vocabulary grammar response was invalid.")


def default_vocab_entry(word, surface_word, context):
    now = utc_now_iso()
    return {
        "version": VOCAB_CACHE_VERSION,
        "word": clean_text(word),
        "surface_word": clean_text(surface_word) or clean_text(word),
        "context": clean_text(context),
        "usage": empty_vocab_usage_detail(),
        "grammar": empty_vocab_grammar(),
        "ask_history": [],
        "created_at": now,
        "updated_at": now,
    }


def load_vocab_entry(word, surface_word, context):
    defaults = default_vocab_entry(word, surface_word, context)
    path = vocab_cache_path(defaults["word"], defaults["context"])

    if not path.exists():
        return defaults

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return defaults

    if payload.get("version") != VOCAB_CACHE_VERSION:
        return defaults

    entry = {**defaults, **payload}
    entry["word"] = clean_text(entry.get("word") or defaults["word"])
    entry["surface_word"] = clean_text(entry.get("surface_word") or defaults["surface_word"])
    entry["context"] = clean_text(entry.get("context") or defaults["context"])
    entry["usage"] = normalize_vocab_usage_detail(entry.get("usage"), allow_empty=True)
    entry["grammar"] = normalize_vocab_grammar(entry.get("grammar"), allow_empty=True)
    entry["ask_history"] = normalize_vocab_ask_history(entry.get("ask_history"), allow_empty=True)
    entry["created_at"] = clean_response_copy(entry.get("created_at")) or defaults["created_at"]
    entry["updated_at"] = clean_response_copy(entry.get("updated_at")) or entry["created_at"]
    return entry


def save_vocab_entry(entry):
    payload = {
        "version": VOCAB_CACHE_VERSION,
        "word": clean_text(entry.get("word")),
        "surface_word": clean_text(entry.get("surface_word") or entry.get("word")),
        "context": clean_text(entry.get("context")),
        "usage": normalize_vocab_usage_detail(entry.get("usage"), allow_empty=True),
        "grammar": normalize_vocab_grammar(entry.get("grammar"), allow_empty=True),
        "ask_history": normalize_vocab_ask_history(entry.get("ask_history"), allow_empty=True),
        "created_at": clean_response_copy(entry.get("created_at")) or utc_now_iso(),
        "updated_at": utc_now_iso(),
    }
    path = vocab_cache_path(payload["word"], payload["context"])
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def vocab_detail_present(entry, detail):
    if detail == "usage":
        usage = normalize_vocab_usage_detail(entry.get("usage"), allow_empty=True)
        return bool(usage["examples"])
    if detail == "grammar":
        grammar = normalize_vocab_grammar(entry.get("grammar"), allow_empty=True)
        return bool(
            grammar["part_of_speech"]
            or grammar["grammar_explanation"]
            or grammar["form_groups"]
        )
    return False


def vocab_prompt(detail, word, context):
    system_prompt = (
        "You are a German tutor helping an English-speaking learner. "
        "Return JSON only."
    )

    if detail == "usage":
        payload = {
            "instruction": (
                f"Give the dictionary form of the target German word {word} as it is used in this "
                f"sentence: {context}. Return it as top-level lemma. For verbs, lemma must be the "
                f"infinitive, for example gesagt -> sagen and läuft -> laufen. For nouns, lemma must "
                f"be the singular dictionary form without the article; put the article in noun_info. "
                f"For adjectives, use the positive base form, for example kleinen -> klein. For "
                f"reflexive verbs, include sich when it is part of the dictionary form. Also give a "
                f"concise English meaning of {word} in this exact sentence and provide other meanings "
                f"of {word} if they exist. Then give up to 5 distinct example sentences using the "
                f"lemma or a natural inflected form, with English translations, "
                f"and use different tenses where natural. Each example must describe a clearly different "
                f"real-world situation. Do not merely rewrite the same sentence idea in different tenses. "
                f"Vary the subject, setting, nouns, verbs, and sentence structure. Avoid reusing the same "
                f"non-target noun or scenario across most examples. If the target word is a noun as used "
                f"in this sentence, also return noun_info with lemma, article, gender, and plural. If the "
                f"word is not a noun here, return noun_info as an empty object. Return JSON only with keys "
                f"lemma, context_meaning, other_meanings, noun_info, and examples. other_meanings must be an "
                f"array. noun_info must be an object. examples must be an array of objects with german, "
                f"english, and tense. If tense variation is limited, still provide a short tense label for "
                f"each example."
            ),
            "output_format": {
                "lemma": "sagen",
                "context_meaning": "Short English meaning in this sentence.",
                "other_meanings": ["Other common English meanings of the word, if any."],
                "noun_info": {
                    "lemma": "Haus",
                    "article": "das",
                    "gender": "neuter",
                    "plural": "Häuser",
                },
                "examples": [
                    {
                        "german": "German example sentence",
                        "english": "English translation",
                        "tense": "Present / Perfekt / Prateritum / Future / Imperative / etc.",
                    }
                ]
            },
        }
    elif detail == "grammar":
        payload = {
            "instruction": (
                f"Please explain the grammar of the word {word} in this sentence: {context}. "
                f"Include conjugations and different tenses if available. If the word is not a verb, "
                f"return the relevant forms instead. Return JSON only with part_of_speech, "
                f"grammar_explanation, and form_groups. Do not include meanings or translations. "
                f"form_groups must be an array of sections separated by tense or grammatical category. "
                f"Each form_groups item must have a title and a forms array, and each forms item must "
                f"have label and value. For verbs, use this order when available: Prasens, "
                f"Prateritum, Perfekt, Plusquamperfekt, Futur I, Futur II, Konjunktiv I, "
                f"Konjunktiv II."
            ),
            "output_format": {
                "part_of_speech": "Verb / Noun / Adjective / Adverb / Preposition / etc.",
                "grammar_explanation": "Short English grammar explanation.",
                "form_groups": [
                    {
                        "title": "Prasens",
                        "forms": [
                            {"label": "ich", "value": "form"},
                            {"label": "du", "value": "form"},
                        ],
                    },
                    {
                        "title": "Perfekt",
                        "forms": [
                            {"label": "ich", "value": "form"},
                        ],
                    },
                ],
            },
        }
    else:
        raise RuntimeError("Unsupported vocabulary detail.")

    return system_prompt, json.dumps(payload, ensure_ascii=False)


def generate_vocab_detail(word, context, detail):
    system_prompt, user_prompt = vocab_prompt(detail, word, context)
    payload = call_responses_json(system_prompt, user_prompt)

    if detail == "usage":
        return normalize_vocab_usage_detail(payload)
    if detail == "grammar":
        return normalize_vocab_grammar(payload)
    raise RuntimeError("Unsupported vocabulary detail.")


def vocab_ask_prompt(word, context, question):
    system_prompt = (
        "You are a German tutor helping an English-speaking learner. "
        "Answer clearly and concisely. Return JSON only."
    )
    payload = {
        "instruction": (
            f"The learner selected the target word {word} in this German sentence: {context}. "
            f"They asked this question about the word in this sentence: {question}. "
            f"Answer in plain English, focused on this exact sentence context. "
            f"If helpful, include a very short German example or contrast, but stay concise. "
            f"Return JSON only with the key answer."
        ),
        "output_format": {
            "answer": "Concise English answer about the target word in this sentence."
        },
    }
    return system_prompt, json.dumps(payload, ensure_ascii=False)


def generate_vocab_ask_answer(word, context, question):
    system_prompt, user_prompt = vocab_ask_prompt(word, context, question)
    payload = call_responses_json(system_prompt, user_prompt)
    answer = clean_multiline_text(payload.get("answer"))
    if not answer:
        raise RuntimeError("Vocabulary Ask response was invalid.")
    return answer


def generate_vocab_meaning_markdown(prompt):
    system_prompt = (
        "You are a German tutor helping an English-speaking learner. "
        "Follow the learner's prompt exactly and return Markdown only. "
        "Do not wrap the response in a code fence."
    )
    answer = call_responses_text(system_prompt, prompt)
    if not answer:
        raise RuntimeError("Vocabulary meaning response was invalid.")
    return answer


def create_vocab_meaning(word, surface_word, context, prompt):
    normalized_word = clean_text(word)
    normalized_context = clean_text(context)
    normalized_surface_word = clean_text(surface_word) or normalized_word
    normalized_prompt = clean_multiline_text(prompt)
    if not normalized_word:
        raise ValueError("Vocabulary word is required.")
    if not normalized_context:
        raise ValueError("Vocabulary context is required.")
    if not normalized_prompt:
        raise ValueError("Meaning prompt is required.")

    meaning_markdown = generate_vocab_meaning_markdown(normalized_prompt)

    return {
        "word": normalized_word,
        "surface_word": normalized_surface_word,
        "context": normalized_context,
        "lemma": lemma_from_meaning_markdown(meaning_markdown),
        "meaning_markdown": meaning_markdown,
    }


def serialize_vocab_entry(entry, cached):
    payload = {
        "word": entry["word"],
        "surface_word": entry["surface_word"],
        "context": entry["context"],
        "cached": cached,
        "ask_history": normalize_vocab_ask_history(entry.get("ask_history"), allow_empty=True),
    }

    for field in ("usage", "grammar"):
        if vocab_detail_present(entry, field):
            payload[field] = entry[field]

    return payload


def lookup_vocab(word, surface_word, context, detail):
    if detail not in VOCAB_DETAIL_OPTIONS:
        raise ValueError("Vocabulary detail must be one of usage or grammar.")

    normalized_word = clean_text(word)
    normalized_context = clean_text(context)
    normalized_surface_word = clean_text(surface_word) or normalized_word
    if not normalized_word:
        raise ValueError("Vocabulary word is required.")
    if not normalized_context:
        raise ValueError("Vocabulary context is required.")

    with VOCAB_CACHE_LOCK:
        cached_entry = load_vocab_entry(normalized_word, normalized_surface_word, normalized_context)
        if vocab_detail_present(cached_entry, detail):
            return serialize_vocab_entry(cached_entry, cached=True)

    value = generate_vocab_detail(normalized_word, normalized_context, detail)

    with VOCAB_CACHE_LOCK:
        entry = load_vocab_entry(normalized_word, normalized_surface_word, normalized_context)
        if vocab_detail_present(entry, detail):
            return serialize_vocab_entry(entry, cached=True)
        entry["surface_word"] = normalized_surface_word
        entry[detail] = value
        saved_entry = save_vocab_entry(entry)
        return serialize_vocab_entry(saved_entry, cached=False)


def ask_vocab(word, surface_word, context, question):
    normalized_word = clean_text(word)
    normalized_context = clean_text(context)
    normalized_surface_word = clean_text(surface_word) or normalized_word
    normalized_question = clean_multiline_text(question)
    if not normalized_word:
        raise ValueError("Vocabulary word is required.")
    if not normalized_context:
        raise ValueError("Vocabulary context is required.")
    if not normalized_question:
        raise ValueError("Ask a question about this sentence.")

    answer = generate_vocab_ask_answer(normalized_word, normalized_context, normalized_question)
    ask_item = {
        "id": uuid.uuid4().hex,
        "question": normalized_question,
        "answer": answer,
        "saved_at": utc_now_iso(),
    }

    with VOCAB_CACHE_LOCK:
        entry = load_vocab_entry(normalized_word, normalized_surface_word, normalized_context)
        entry["surface_word"] = normalized_surface_word
        entry["ask_history"] = merge_vocab_ask_history(entry.get("ask_history"), [ask_item])
        saved_entry = save_vocab_entry(entry)

    return {
        **serialize_vocab_entry(saved_entry, cached=False),
        "latest_ask_id": ask_item["id"],
    }


def discard_vocab_ask(word, surface_word, context, ask_id):
    normalized_word = clean_text(word)
    normalized_context = clean_text(context)
    normalized_surface_word = clean_text(surface_word) or normalized_word
    normalized_ask_id = clean_text(ask_id).lower()
    if not normalized_word:
        raise ValueError("Vocabulary word is required.")
    if not normalized_context:
        raise ValueError("Vocabulary context is required.")
    if not normalized_ask_id:
        raise ValueError("Ask entry is required.")

    with VOCAB_CACHE_LOCK:
        entry = load_vocab_entry(normalized_word, normalized_surface_word, normalized_context)
        history = normalize_vocab_ask_history(entry.get("ask_history"), allow_empty=True)
        next_history = [item for item in history if item.get("id") != normalized_ask_id]
        if len(next_history) == len(history):
            raise ValueError("Ask entry not found.")

        entry["surface_word"] = normalized_surface_word
        entry["ask_history"] = next_history
        saved_entry = save_vocab_entry(entry)

    return serialize_vocab_entry(saved_entry, cached=False)


def default_vocab_srs_state(created_at):
    return {
        "status": "new",
        "due_at": clean_response_copy(created_at) or utc_now_iso(),
        "interval_days": 0,
        "ease": 2.5,
        "step_index": 0,
        "review_count": 0,
        "lapse_count": 0,
        "last_reviewed_at": "",
        "last_rating": "",
    }


def vocab_card_id_is_valid(value):
    candidate = clean_text(value).lower()
    return bool(candidate) and bool(VOCAB_CARD_ID_RE.fullmatch(candidate))


def new_vocab_card_id():
    return uuid.uuid4().hex


def normalize_vocab_card_id(value, fallback=""):
    candidate = clean_text(value).lower()
    if candidate and VOCAB_CARD_ID_RE.fullmatch(candidate):
        return candidate

    fallback_candidate = clean_text(fallback).lower()
    if fallback_candidate and VOCAB_CARD_ID_RE.fullmatch(fallback_candidate):
        return fallback_candidate

    return new_vocab_card_id()


def normalize_vocab_deck_key(word):
    # Preserve case-sensitive distinctions like Sie/sie and Morgen/morgen.
    normalized = clean_text(word)
    if not normalized:
        raise RuntimeError("Vocabulary word is required.")
    return normalized


def normalize_vocab_context_items(items, allow_empty=False):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary contexts payload was invalid.")

    contexts = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue

        context = clean_text(item.get("context"))
        source_title = clean_text(item.get("source_title"))
        context_meaning = clean_response_copy(item.get("context_meaning"))
        meaning_markdown = clean_multiline_text(item.get("meaning_markdown"))
        surface_word = clean_text(item.get("surface_word"))
        saved_at = clean_response_copy(item.get("saved_at")) or utc_now_iso()
        if not context:
            continue

        dedupe_key = f"{context}\n{source_title}".casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        contexts.append(
            {
                "context": context,
                "source_title": source_title,
                "context_meaning": context_meaning,
                "meaning_markdown": meaning_markdown,
                "surface_word": surface_word,
                "saved_at": saved_at,
                "ask_history": normalize_vocab_ask_history(
                    item.get("ask_history"),
                    allow_empty=True,
                ),
            }
        )
        if len(contexts) >= 24:
            break

    if contexts:
        return contexts
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary contexts payload was invalid.")


def normalize_vocab_review_history(items, allow_empty=False):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary review history payload was invalid.")

    history = []
    for item in items:
        if not isinstance(item, dict):
            continue
        rating = clean_text(item.get("rating")).lower()
        if rating and rating not in VOCAB_REVIEW_RATINGS:
            continue
        history.append(
            {
                "reviewed_at": clean_response_copy(item.get("reviewed_at")) or utc_now_iso(),
                "rating": rating,
                "from_status": clean_text(item.get("from_status")).lower(),
                "to_status": clean_text(item.get("to_status")).lower(),
                "due_at": clean_response_copy(item.get("due_at")),
                "interval_days": float(item.get("interval_days") or 0),
            }
        )
        if len(history) >= 60:
            break

    if history:
        return history
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary review history payload was invalid.")


def normalize_vocab_srs_state(value, created_at):
    defaults = default_vocab_srs_state(created_at)
    if not isinstance(value, dict):
        return defaults

    status = clean_text(value.get("status")).lower() or defaults["status"]
    if status not in VOCAB_SRS_STATES:
        status = defaults["status"]

    try:
        interval_days = float(value.get("interval_days") or 0)
    except (TypeError, ValueError):
        interval_days = 0

    try:
        ease = float(value.get("ease") or defaults["ease"])
    except (TypeError, ValueError):
        ease = defaults["ease"]

    try:
        step_index = int(value.get("step_index") or 0)
    except (TypeError, ValueError):
        step_index = 0

    try:
        review_count = int(value.get("review_count") or 0)
    except (TypeError, ValueError):
        review_count = 0

    try:
        lapse_count = int(value.get("lapse_count") or 0)
    except (TypeError, ValueError):
        lapse_count = 0

    rating = clean_text(value.get("last_rating")).lower()
    if rating and rating not in VOCAB_REVIEW_RATINGS:
        rating = ""

    return {
        "status": status,
        "due_at": clean_response_copy(value.get("due_at")) or defaults["due_at"],
        "interval_days": max(0, round(interval_days, 2)),
        "ease": min(3.0, max(1.3, round(ease, 2))),
        "step_index": max(0, step_index),
        "review_count": max(0, review_count),
        "lapse_count": max(0, lapse_count),
        "last_reviewed_at": clean_response_copy(value.get("last_reviewed_at")),
        "last_rating": rating,
    }


def default_vocab_card(word, surface_word, card_id=""):
    now = utc_now_iso()
    normalized_word = clean_text(word)
    display_word = clean_text(surface_word) or normalized_word
    return {
        "id": normalize_vocab_card_id(card_id),
        "key": normalize_vocab_deck_key(normalized_word or display_word),
        "word": normalized_word or display_word,
        "surface_word": display_word or normalized_word,
        "usage": empty_vocab_usage_detail(),
        "grammar": empty_vocab_grammar(),
        "contexts": [],
        "saved_count": 0,
        "created_at": now,
        "updated_at": now,
        "srs": default_vocab_srs_state(now),
        "review_history": [],
    }


def merge_vocab_examples(existing_examples, incoming_examples, limit=12):
    merged = []
    seen = set()

    for item in list(existing_examples or []) + list(incoming_examples or []):
        if not isinstance(item, dict):
            continue
        german = clean_text(item.get("german"))
        english = clean_text(item.get("english"))
        tense = clean_text(item.get("tense")) or "Usage"
        if not german or not english:
            continue
        dedupe_key = f"{german}\n{english}\n{tense}".casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        merged.append({"german": german, "english": english, "tense": tense})
        if len(merged) >= limit:
            break

    return merged


def merge_vocab_form_groups(existing_groups, incoming_groups):
    merged = []
    seen = {}

    for group in list(existing_groups or []) + list(incoming_groups or []):
        if not isinstance(group, dict):
            continue
        title = clean_text(group.get("title"))
        forms = normalize_vocab_form_items(group.get("forms"), allow_empty=True)
        if not title or not forms:
            continue

        dedupe_key = title.casefold()
        if dedupe_key not in seen:
            next_group = {"title": title, "forms": []}
            merged.append(next_group)
            seen[dedupe_key] = next_group

        existing_group = seen[dedupe_key]
        existing_group["forms"] = normalize_vocab_form_items(
            existing_group["forms"] + forms,
            allow_empty=True,
        )

    return merged


def merge_vocab_usage(existing_usage, incoming_usage):
    existing = normalize_vocab_usage_detail(existing_usage, allow_empty=True)
    incoming = normalize_vocab_usage_detail(incoming_usage, allow_empty=True)

    merged_other_meanings = normalize_vocab_copy_list(
        existing["other_meanings"] + incoming["other_meanings"],
        allow_empty=True,
        limit=12,
    )

    noun_info = {
        "lemma": existing["noun_info"].get("lemma") or incoming["noun_info"].get("lemma") or "",
        "article": existing["noun_info"].get("article") or incoming["noun_info"].get("article") or "",
        "gender": existing["noun_info"].get("gender") or incoming["noun_info"].get("gender") or "",
        "plural": existing["noun_info"].get("plural") or incoming["noun_info"].get("plural") or "",
    }

    return {
        "lemma": existing.get("lemma") or incoming.get("lemma") or noun_info.get("lemma", ""),
        "context_meaning": existing["context_meaning"] or incoming["context_meaning"],
        "other_meanings": merged_other_meanings,
        "noun_info": noun_info,
        "examples": merge_vocab_examples(existing["examples"], incoming["examples"]),
    }


def merge_vocab_grammar(existing_grammar, incoming_grammar):
    existing = normalize_vocab_grammar(existing_grammar, allow_empty=True)
    incoming = normalize_vocab_grammar(incoming_grammar, allow_empty=True)

    return {
        "part_of_speech": existing["part_of_speech"] or incoming["part_of_speech"],
        "grammar_explanation": existing["grammar_explanation"] or incoming["grammar_explanation"],
        "form_groups": merge_vocab_form_groups(existing["form_groups"], incoming["form_groups"]),
    }


def merge_vocab_context_item(existing_context, incoming_context):
    existing = existing_context if isinstance(existing_context, dict) else {}
    incoming = incoming_context if isinstance(incoming_context, dict) else {}

    existing_saved_at = clean_response_copy(existing.get("saved_at"))
    incoming_saved_at = clean_response_copy(incoming.get("saved_at"))
    latest_saved_at = existing_saved_at or incoming_saved_at or utc_now_iso()
    if incoming_saved_at and incoming_saved_at > latest_saved_at:
        latest_saved_at = incoming_saved_at

    return {
        "context": clean_text(existing.get("context") or incoming.get("context")),
        "source_title": clean_text(incoming.get("source_title") or existing.get("source_title")),
        "context_meaning": clean_response_copy(
            incoming.get("context_meaning") or existing.get("context_meaning")
        ),
        "meaning_markdown": clean_multiline_text(
            incoming.get("meaning_markdown") or existing.get("meaning_markdown")
        ),
        "surface_word": clean_text(incoming.get("surface_word") or existing.get("surface_word")),
        "saved_at": latest_saved_at,
        "ask_history": merge_vocab_ask_history(
            existing.get("ask_history"),
            incoming.get("ask_history"),
        ),
    }


def normalize_vocab_card(value, fallback_id=""):
    if not isinstance(value, dict):
        raise RuntimeError("Vocabulary card payload was invalid.")

    normalized_word = clean_text(value.get("word"))
    stored_key = clean_text(value.get("key"))
    surface_word = clean_text(value.get("surface_word") or normalized_word or stored_key)
    identity_word = normalized_word or stored_key or surface_word
    card = default_vocab_card(identity_word, surface_word, card_id=fallback_id)

    card["id"] = normalize_vocab_card_id(value.get("id"), fallback=card["id"])
    card["key"] = normalize_vocab_deck_key(card["word"] or identity_word)
    card["word"] = normalized_word or card["word"]
    card["surface_word"] = surface_word or card["surface_word"]
    card["usage"] = normalize_vocab_usage_detail(value.get("usage"), allow_empty=True)
    card["grammar"] = normalize_vocab_grammar(value.get("grammar"), allow_empty=True)
    card["contexts"] = normalize_vocab_context_items(value.get("contexts"), allow_empty=True)
    card["created_at"] = clean_response_copy(value.get("created_at")) or card["created_at"]
    card["updated_at"] = clean_response_copy(value.get("updated_at")) or card["created_at"]
    card["srs"] = normalize_vocab_srs_state(value.get("srs"), card["created_at"])
    card["review_history"] = normalize_vocab_review_history(
        value.get("review_history"),
        allow_empty=True,
    )

    try:
        saved_count = int(value.get("saved_count") or len(card["contexts"]) or 0)
    except (TypeError, ValueError):
        saved_count = len(card["contexts"])
    card["saved_count"] = max(saved_count, len(card["contexts"]))

    return card


def default_vocab_deck_store():
    now = utc_now_iso()
    return {
        "version": VOCAB_DECK_VERSION,
        "created_at": now,
        "updated_at": now,
        "cards": {},
    }


def vocab_deck_card_filename(card_id):
    return f"{normalize_vocab_card_id(card_id)}.json"


def vocab_deck_card_path(card_id):
    return VOCAB_DECK_CARDS_DIR / vocab_deck_card_filename(card_id)


def iter_vocab_deck_card_paths():
    return sorted(VOCAB_DECK_CARDS_DIR.glob("*.json"))


def read_vocab_deck_card_payload(path):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}")
    return payload


def load_vocab_deck_card_from_path(path):
    try:
        payload = read_vocab_deck_card_payload(path)
        return normalize_vocab_card(payload, fallback_id=path.stem)
    except RuntimeError as exc:
        if str(exc).startswith("Saved vocabulary card file is invalid:"):
            raise
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc


def save_vocab_deck_card(card):
    normalized = normalize_vocab_card(card)
    VOCAB_DECK_CARDS_DIR.mkdir(parents=True, exist_ok=True)
    path = vocab_deck_card_path(normalized["id"])
    body = json.dumps(normalized, ensure_ascii=False, indent=2)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=VOCAB_DECK_CARDS_DIR,
            prefix=f"{path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(body)
            handle.flush()
            os.fsync(handle.fileno())
            temp_path = Path(handle.name)
        os.replace(temp_path, path)
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
    return normalized


def load_vocab_deck_store():
    cards = {}

    for path in iter_vocab_deck_card_paths():
        payload = read_vocab_deck_card_payload(path)
        try:
            card = normalize_vocab_card(payload, fallback_id=path.stem)
        except RuntimeError as exc:
            raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc

        if not vocab_card_id_is_valid(payload.get("id")):
            save_vocab_deck_card(card)

        key = card["key"]
        previous = cards.get(key)
        if previous:
            previous_updated_at = parse_iso_datetime(
                previous.get("updated_at"),
                fallback=parse_iso_datetime(previous.get("created_at"), fallback=utc_now()),
            ) or utc_now()
            next_updated_at = parse_iso_datetime(
                card.get("updated_at"),
                fallback=parse_iso_datetime(card.get("created_at"), fallback=utc_now()),
            ) or utc_now()
            if previous_updated_at >= next_updated_at:
                continue

        cards[key] = card

    created_at = utc_now_iso()
    updated_at = created_at
    if cards:
        created_card = min(
            cards.values(),
            key=lambda card: parse_iso_datetime(
                card.get("created_at"),
                fallback=parse_iso_datetime(card.get("updated_at"), fallback=utc_now()),
            ) or utc_now(),
        )
        updated_card = max(
            cards.values(),
            key=lambda card: parse_iso_datetime(
                card.get("updated_at"),
                fallback=parse_iso_datetime(card.get("created_at"), fallback=utc_now()),
            ) or utc_now(),
        )
        created_at = clean_response_copy(created_card.get("created_at")) or created_at
        updated_at = (
            clean_response_copy(updated_card.get("updated_at"))
            or clean_response_copy(updated_card.get("created_at"))
            or updated_at
        )

    return {
        "version": VOCAB_DECK_VERSION,
        "created_at": created_at,
        "updated_at": updated_at,
        "cards": cards,
    }


def parse_iso_datetime(value, fallback=None):
    candidate = clean_response_copy(value)
    if not candidate:
        return fallback

    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return fallback

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def vocab_card_due_at(card):
    fallback = parse_iso_datetime(card.get("created_at"), fallback=utc_now())
    return parse_iso_datetime(card.get("srs", {}).get("due_at"), fallback=fallback) or fallback


def vocab_card_bucket(card):
    status = card.get("srs", {}).get("status")
    if status == "new":
        return "new"
    if status in {"learning", "relearning"}:
        return "learning"
    return "review"


def vocab_card_is_due(card, now=None):
    current_time = now or utc_now()
    return vocab_card_due_at(card) <= current_time


def merge_vocab_contexts(existing_contexts, incoming_context):
    contexts = normalize_vocab_context_items(existing_contexts, allow_empty=True)
    incoming_items = [incoming_context] if incoming_context else []

    merged = {}
    for item in contexts + incoming_items:
        if not isinstance(item, dict):
            continue
        context = clean_text(item.get("context"))
        source_title = clean_text(item.get("source_title"))
        if not context:
            continue

        key = f"{context}\n{source_title.casefold()}"
        if key in merged:
            merged[key] = merge_vocab_context_item(merged[key], item)
        else:
            merged[key] = merge_vocab_context_item({}, item)

    return sorted(
        normalize_vocab_context_items(list(merged.values()), allow_empty=True),
        key=lambda item: (item.get("saved_at") or "", item.get("context") or ""),
        reverse=True,
    )


def serialize_vocab_card(card):
    normalized = normalize_vocab_card(card)
    return {
        "id": normalized["id"],
        "key": normalized["key"],
        "word": normalized["word"],
        "surface_word": normalized["surface_word"],
        "usage": normalized["usage"],
        "grammar": normalized["grammar"],
        "contexts": [
            {
                "context": context.get("context", ""),
                "source_title": context.get("source_title", ""),
                "context_meaning": context.get("context_meaning", ""),
                "meaning_markdown": context.get("meaning_markdown", ""),
                "surface_word": context.get("surface_word", ""),
                "saved_at": context.get("saved_at", ""),
            }
            for context in normalized["contexts"]
        ],
        "saved_count": normalized["saved_count"],
        "created_at": normalized["created_at"],
        "updated_at": normalized["updated_at"],
        "bucket": vocab_card_bucket(normalized),
        "is_due": vocab_card_is_due(normalized),
        "srs": normalized["srs"],
    }


def vocab_card_sort_key(card):
    return (
        0 if vocab_card_is_due(card) else 1,
        vocab_card_bucket(card),
        vocab_card_due_at(card).isoformat(),
        card.get("word", "").casefold(),
    )


def build_vocab_deck_summary(cards):
    now = utc_now()
    summary = {
        "total": 0,
        "due": 0,
        "new": 0,
        "learning": 0,
        "review": 0,
    }

    for card in cards:
        summary["total"] += 1
        bucket = vocab_card_bucket(card)
        if bucket in summary:
            summary[bucket] += 1
        if vocab_card_is_due(card, now=now):
            summary["due"] += 1

    return summary


def vocab_card_matches_query(card, query):
    normalized_query = clean_text(query).casefold()
    if not normalized_query:
        return True

    haystack = [
        card.get("word"),
        card.get("surface_word"),
        card.get("usage", {}).get("lemma"),
        card.get("usage", {}).get("noun_info", {}).get("lemma"),
        card.get("usage", {}).get("context_meaning"),
        card.get("grammar", {}).get("part_of_speech"),
        card.get("grammar", {}).get("grammar_explanation"),
    ]
    haystack.extend(card.get("usage", {}).get("other_meanings") or [])
    for example in card.get("usage", {}).get("examples") or []:
        haystack.append(example.get("german"))
        haystack.append(example.get("english"))
    for context in card.get("contexts") or []:
        haystack.append(context.get("context"))
        haystack.append(context.get("source_title"))
        haystack.append(context.get("meaning_markdown"))

    return normalized_query in " ".join(clean_text(value) for value in haystack).casefold()


def vocab_card_in_bucket(card, bucket, now=None):
    if bucket == "all":
        return True
    if bucket == "due":
        return vocab_card_is_due(card, now=now)
    return vocab_card_bucket(card) == bucket


def list_vocab_cards(query="", bucket="all"):
    normalized_bucket = clean_text(bucket).lower() or "all"
    if normalized_bucket not in VOCAB_BROWSE_BUCKETS:
        raise RuntimeError("Vocabulary filter must be one of all, due, new, learning, or review.")

    with VOCAB_DECK_LOCK:
        store = load_vocab_deck_store()

    cards = [normalize_vocab_card(card) for card in store["cards"].values()]
    summary = build_vocab_deck_summary(cards)
    now = utc_now()
    visible_cards = [
        serialize_vocab_card(card)
        for card in sorted(cards, key=vocab_card_sort_key)
        if vocab_card_in_bucket(card, normalized_bucket, now=now)
        and vocab_card_matches_query(card, query)
    ]

    return {
        "summary": summary,
        "cards": visible_cards,
        "query": clean_text(query),
        "bucket": normalized_bucket,
        "updated_at": store.get("updated_at") or utc_now_iso(),
    }


def due_vocab_cards(limit=20):
    try:
        max_cards = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        max_cards = 20

    with VOCAB_DECK_LOCK:
        store = load_vocab_deck_store()

    cards = [normalize_vocab_card(card) for card in store["cards"].values()]
    due_cards = [
        serialize_vocab_card(card)
        for card in sorted(cards, key=vocab_card_sort_key)
        if vocab_card_is_due(card)
    ][:max_cards]

    return {
        "summary": build_vocab_deck_summary(cards),
        "cards": due_cards,
        "limit": max_cards,
        "updated_at": store.get("updated_at") or utc_now_iso(),
    }


def save_vocab_card(
    word,
    surface_word,
    context,
    source_title="",
    usage=None,
    grammar=None,
    meaning_markdown="",
):
    selected_word = clean_text(word)
    normalized_surface_word = clean_text(surface_word) or selected_word
    normalized_context = clean_text(context)
    normalized_source_title = clean_text(source_title)
    if not selected_word:
        raise RuntimeError("Vocabulary word is required.")
    if not normalized_context:
        raise RuntimeError("Vocabulary context is required.")

    incoming_usage = normalize_vocab_usage_detail(usage, allow_empty=True)
    incoming_grammar = normalize_vocab_grammar(grammar, allow_empty=True)
    normalized_meaning_markdown = clean_multiline_text(meaning_markdown)
    normalized_word = (
        incoming_usage.get("lemma")
        or lemma_from_meaning_markdown(normalized_meaning_markdown)
        or selected_word
    )
    incoming_context = {
        "context": normalized_context,
        "source_title": normalized_source_title,
        "context_meaning": incoming_usage.get("context_meaning", ""),
        "meaning_markdown": normalized_meaning_markdown,
        "surface_word": normalized_surface_word,
        "saved_at": utc_now_iso(),
    }

    with VOCAB_DECK_LOCK:
        store = load_vocab_deck_store()
        key = normalize_vocab_deck_key(normalized_word)
        existing_card = store["cards"].get(key) or default_vocab_card(
            normalized_word,
            normalized_surface_word,
        )
        card = normalize_vocab_card(existing_card)
        card["word"] = normalized_word
        card["surface_word"] = card["surface_word"] or normalized_surface_word
        card["usage"] = merge_vocab_usage(card["usage"], incoming_usage)
        card["grammar"] = merge_vocab_grammar(card["grammar"], incoming_grammar)
        card["contexts"] = merge_vocab_contexts(card["contexts"], incoming_context)
        for context_item in card["contexts"]:
            context_item["ask_history"] = []
        card["saved_count"] = max(int(card.get("saved_count") or 0) + 1, len(card["contexts"]))
        card["updated_at"] = utc_now_iso()
        saved_card = save_vocab_deck_card(card)
        store["cards"][key] = saved_card

    return {
        "card": serialize_vocab_card(saved_card),
        "summary": build_vocab_deck_summary(list(store["cards"].values())),
    }


def schedule_reviewed_vocab_card(card, rating):
    normalized = normalize_vocab_card(card)
    normalized_rating = clean_text(rating).lower()
    if normalized_rating not in VOCAB_REVIEW_RATINGS:
        raise RuntimeError("Vocabulary rating must be one of again, hard, good, or easy.")

    now = utc_now()
    now_iso = now.isoformat()
    srs = normalize_vocab_srs_state(normalized.get("srs"), normalized["created_at"])
    previous_status = srs["status"]
    base_interval = max(1.0, float(srs.get("interval_days") or 1.0))
    ease = min(3.0, max(1.3, float(srs.get("ease") or 2.5)))
    step_index = max(0, int(srs.get("step_index") or 0))

    next_status = previous_status
    next_interval_days = 0
    next_step_index = 0
    next_due = now

    if previous_status in {"new", "learning", "relearning"}:
        learning_status = "relearning" if previous_status == "relearning" else "learning"

        if normalized_rating == "again":
            next_status = learning_status
            next_step_index = 0
            next_due = now + timedelta(minutes=VOCAB_LEARNING_STEP_MINUTES[0])
        elif normalized_rating == "hard":
            next_status = learning_status
            next_step_index = min(step_index + 1, len(VOCAB_LEARNING_STEP_MINUTES) - 1)
            next_due = now + timedelta(minutes=VOCAB_LEARNING_STEP_MINUTES[next_step_index])
        elif normalized_rating == "good":
            if step_index >= len(VOCAB_LEARNING_STEP_MINUTES) - 1:
                next_status = "review"
                next_interval_days = 1
                next_due = now + timedelta(days=next_interval_days)
            else:
                next_status = learning_status
                next_step_index = step_index + 1
                next_due = now + timedelta(minutes=VOCAB_LEARNING_STEP_MINUTES[next_step_index])
        else:
            next_status = "review"
            next_interval_days = 4
            next_due = now + timedelta(days=next_interval_days)
            ease = min(3.0, ease + 0.15)
    else:
        if normalized_rating == "again":
            next_status = "relearning"
            next_step_index = 0
            next_interval_days = round(max(1.0, base_interval * 0.5), 2)
            next_due = now + timedelta(minutes=VOCAB_LEARNING_STEP_MINUTES[0])
            ease = max(1.3, ease - 0.2)
        elif normalized_rating == "hard":
            next_status = "review"
            next_interval_days = round(max(1.0, base_interval * 1.2), 2)
            next_due = now + timedelta(days=next_interval_days)
            ease = max(1.3, ease - 0.05)
        elif normalized_rating == "good":
            next_status = "review"
            next_interval_days = round(max(1.0, base_interval * ease), 2)
            next_due = now + timedelta(days=next_interval_days)
        else:
            next_status = "review"
            next_interval_days = round(max(1.0, base_interval * ease * 1.35), 2)
            next_due = now + timedelta(days=next_interval_days)
            ease = min(3.0, ease + 0.15)

    if normalized_rating == "again" and previous_status == "review":
        srs["lapse_count"] = int(srs.get("lapse_count") or 0) + 1

    srs.update(
        {
            "status": next_status,
            "due_at": next_due.isoformat(),
            "interval_days": next_interval_days,
            "ease": round(ease, 2),
            "step_index": next_step_index,
            "review_count": int(srs.get("review_count") or 0) + 1,
            "last_reviewed_at": now_iso,
            "last_rating": normalized_rating,
            "lapse_count": int(srs.get("lapse_count") or 0),
        }
    )

    normalized["srs"] = srs
    normalized["updated_at"] = now_iso
    history_entry = {
        "reviewed_at": now_iso,
        "rating": normalized_rating,
        "from_status": previous_status,
        "to_status": next_status,
        "due_at": next_due.isoformat(),
        "interval_days": next_interval_days,
    }
    normalized["review_history"] = [history_entry] + normalize_vocab_review_history(
        normalized.get("review_history"),
        allow_empty=True,
    )
    normalized["review_history"] = normalized["review_history"][:60]
    return normalized


def submit_vocab_review(card_key, rating):
    normalized_key = normalize_vocab_deck_key(card_key)
    with VOCAB_DECK_LOCK:
        store = load_vocab_deck_store()
        card = store["cards"].get(normalized_key)
        if not card:
            raise RuntimeError("Vocabulary card not found.")
        updated_card = schedule_reviewed_vocab_card(card, rating)
        saved_card = save_vocab_deck_card(updated_card)
        store["cards"][normalized_key] = saved_card

    cards = [normalize_vocab_card(value) for value in store["cards"].values()]
    return {
        "card": serialize_vocab_card(saved_card),
        "summary": build_vocab_deck_summary(cards),
    }


def export_vocab_cards_csv():
    with VOCAB_DECK_LOCK:
        store = load_vocab_deck_store()

    cards = [
        normalize_vocab_card(card)
        for card in sorted(store["cards"].values(), key=vocab_card_sort_key)
    ]

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "german",
            "display_word",
            "english_meanings",
            "context_meaning",
            "meaning_markdown",
            "part_of_speech",
            "grammar_explanation",
            "noun_article",
            "noun_gender",
            "noun_plural",
            "examples_german",
            "examples_english",
            "source_contexts",
            "source_titles",
            "saved_count",
            "created_at",
            "updated_at",
        ]
    )

    for card in cards:
        usage = normalize_vocab_usage_detail(card.get("usage"), allow_empty=True)
        grammar = normalize_vocab_grammar(card.get("grammar"), allow_empty=True)
        contexts = normalize_vocab_context_items(card.get("contexts"), allow_empty=True)
        writer.writerow(
            [
                card.get("word", ""),
                card.get("surface_word", ""),
                " | ".join(usage.get("other_meanings") or []),
                usage.get("context_meaning", ""),
                " || ".join(context.get("meaning_markdown", "") for context in contexts),
                grammar.get("part_of_speech", ""),
                grammar.get("grammar_explanation", ""),
                usage.get("noun_info", {}).get("article", ""),
                usage.get("noun_info", {}).get("gender", ""),
                usage.get("noun_info", {}).get("plural", ""),
                " || ".join(example.get("german", "") for example in usage.get("examples") or []),
                " || ".join(example.get("english", "") for example in usage.get("examples") or []),
                " || ".join(context.get("context", "") for context in contexts),
                " | ".join(
                    title
                    for title in dict.fromkeys(
                        context.get("source_title", "") for context in contexts if context.get("source_title")
                    )
                ),
                int(card.get("saved_count") or len(contexts)),
                card.get("created_at", ""),
                card.get("updated_at", ""),
            ]
        )

    filename = f"sprechly-vocab-{datetime.now().date().isoformat()}.csv"
    return buffer.getvalue().encode("utf-8"), filename


def request_tts_audio(text, voice=None, instructions=None):
    payload = speech_request_payload(text, voice=voice, instructions=instructions)
    payload = {
        "model": VOICE_MODEL,
        "input": payload["text"],
        "voice": payload["voice"],
        "response_format": SPEECH_FORMAT,
        "instructions": payload["instructions"],
    }
    return post_json(SPEECH_API_URL, payload)


def normalize_voice_name(voice):
    candidate = clean_text(voice).lower()
    if candidate in SUPPORTED_VOICE_OPTIONS:
        return candidate
    return DEFAULT_VOICE_NAME


def voice_preview_asset_filename(voice):
    return f"{normalize_voice_name(voice)}.{SPEECH_FORMAT}"


def voice_preview_asset_path(voice):
    return VOICE_PREVIEW_DIR / voice_preview_asset_filename(voice)


def voice_preview_asset_url(voice):
    return f"/assets/voice-previews/{quote(voice_preview_asset_filename(voice))}"


def resolve_voice_instructions(instructions=None):
    candidate = clean_instructions(instructions)
    return candidate or DEFAULT_VOICE_INSTRUCTIONS


def build_voice_preview_urls():
    preview_urls = {}
    for voice in SUPPORTED_VOICE_OPTIONS:
        path = voice_preview_asset_path(voice)
        if not path.exists():
            raise RuntimeError(f"Voice preview asset is missing: {path.name}")
        preview_urls[voice] = voice_preview_asset_url(voice)
    return preview_urls


def translate_sentences(sentences):
    if not sentences:
        return []

    system_prompt = (
        "You translate German into natural English for language learners. "
        "Return JSON only. Preserve one output item per input item. "
        "Do not merge, split, omit, or reorder items."
    )

    def parse_translation_batch(payload, batch_items):
        if isinstance(payload, list):
            translations = payload
        elif isinstance(payload, dict):
            translations = payload.get("translations")
        else:
            return None
        if not isinstance(translations, list):
            return None

        expected_ids = [item["id"] for item in batch_items]
        translated_by_id = {}
        for item in translations:
            if not isinstance(item, dict):
                return None
            try:
                item_id = int(item.get("id"))
            except (TypeError, ValueError):
                return None
            if item_id not in expected_ids or item_id in translated_by_id:
                return None

            english = clean_text(item.get("english"))
            if not english:
                return None
            translated_by_id[item_id] = english

        if len(translated_by_id) != len(batch_items):
            return None
        return [translated_by_id[item_id] for item_id in expected_ids]

    def translate_batch(batch_sentences, start_index):
        batch_items = [
            {"id": start_index + offset, "german": sentence}
            for offset, sentence in enumerate(batch_sentences)
        ]

        for attempt in range(TRANSLATION_MAX_ATTEMPTS):
            user_prompt = json.dumps(
                {
                    "task": "Translate each German sentence into natural English. Keep the same order.",
                    "requirements": [
                        f"Return exactly {len(batch_items)} translations.",
                        "Include every id exactly once.",
                        "Keep each translation aligned to the matching German sentence.",
                    ],
                    "items": batch_items,
                    "output_format": {
                        "translations": [
                            {"id": batch_items[0]["id"], "english": "English sentence"}
                        ]
                    },
                    "retry_reason": (
                        "The previous response did not preserve the required item count or ids."
                        if attempt > 0 else ""
                    ),
                },
                ensure_ascii=False,
            )
            payload = call_responses_json(system_prompt, user_prompt)
            translations = parse_translation_batch(payload, batch_items)
            if translations is not None:
                return translations

        if len(batch_items) == 1:
            raise RuntimeError("Translation response did not match the sentence count.")

        recovered = []
        for offset, sentence in enumerate(batch_sentences):
            recovered.extend(translate_batch([sentence], start_index + offset))
        return recovered

    translated = []
    for index in range(0, len(sentences), TRANSLATION_BATCH_SIZE):
        batch = sentences[index:index + TRANSLATION_BATCH_SIZE]
        translated.extend(translate_batch(batch, index + 1))
    return translated


def annotate_practice_lines(sentences):
    if not sentences:
        return []

    system_prompt = (
        "You are a German tutor preparing inline grammar hints for a learner. "
        "Return JSON only. Preserve one output item per input item. "
        "Do not merge, split, omit, or reorder items."
    )

    def parse_annotation_batch(payload, batch_items):
        if isinstance(payload, list):
            annotations = payload
        elif isinstance(payload, dict):
            annotations = payload.get("annotations")
        else:
            return None
        if not isinstance(annotations, list):
            return None

        expected_ids = [item["id"] for item in batch_items]
        item_by_id = {item["id"]: item for item in batch_items}
        normalized_by_id = {}

        for item in annotations:
            if not isinstance(item, dict):
                return None
            try:
                item_id = int(item.get("id"))
            except (TypeError, ValueError):
                return None
            if item_id not in item_by_id or item_id in normalized_by_id:
                return None
            if not isinstance(item.get("highlights"), list):
                return None

            normalized = normalize_line_annotations(
                {
                    "tokens": item_by_id[item_id]["tokens"],
                    "highlights": item.get("highlights"),
                },
                item_by_id[item_id]["german"],
                allow_empty=True,
            )
            if normalized is None:
                return None
            if item.get("highlights") and not normalized["highlights"]:
                return None
            normalized_by_id[item_id] = resolved_line_annotations(
                normalized,
                item_by_id[item_id]["german"],
                preserve_empty=True,
            ) or normalized

        if len(normalized_by_id) != len(batch_items):
            return None

        ordered = []
        for item_id in expected_ids:
            ordered.append(normalized_by_id[item_id])
        return ordered

    def annotate_batch(batch_sentences, start_index):
        batch_items = [
            {
                "id": start_index + offset,
                "german": sentence,
                "tokens": tokenize_grammar_line(sentence),
            }
            for offset, sentence in enumerate(batch_sentences)
        ]

        for attempt in range(GRAMMAR_ANNOTATION_MAX_ATTEMPTS):
            user_prompt = json.dumps(
                {
                    "task": (
                        "Annotate each German practice line for inline grammar highlighting. "
                        "Use only the provided token indexes."
                    ),
                    "requirements": [
                        f"Return exactly {len(batch_items)} annotation items.",
                        "Include every id exactly once.",
                        "Use only the provided token indexes.",
                        (
                            "Use noun_gender only for visible noun phrase tokens whose gender is clear in"
                            " context. Highlight the noun itself and also any article or determiner token"
                            " in the same phrase that visibly marks the same gender."
                        ),
                        (
                            "Use only noun_gender highlights. Allowed gender values are masculine,"
                            " feminine, neuter, and plural."
                        ),
                        (
                            "For plural noun phrases, use gender plural for the noun itself and any"
                            " article or determiner token in the same phrase that clearly marks plural."
                        ),
                        "If a line has no valid noun highlights, return an empty highlights array.",
                    ],
                    "items": batch_items,
                    "output_format": {
                        "annotations": [
                            {
                                "id": 1,
                                "highlights": [
                                    {
                                        "type": "noun_gender",
                                        "token_index": 0,
                                        "gender": "plural",
                                        "surface": "Die",
                                    },
                                    {
                                        "type": "noun_gender",
                                        "token_index": 1,
                                        "gender": "plural",
                                        "surface": "Kinder",
                                    },
                                ],
                            }
                        ]
                    },
                    "retry_reason": (
                        "The previous response did not preserve the required ids or valid token indexes."
                        if attempt > 0 else ""
                    ),
                },
                ensure_ascii=False,
            )

            try:
                payload = call_responses_json(system_prompt, user_prompt)
            except RuntimeError:
                if len(batch_items) == 1:
                    return [None]
                break

            annotations = parse_annotation_batch(payload, batch_items)
            if annotations is not None:
                return annotations

        if len(batch_items) == 1:
            return [None]

        recovered = []
        for offset, sentence in enumerate(batch_sentences):
            recovered.extend(annotate_batch([sentence], start_index + offset))
        return recovered

    annotated = []
    for index in range(0, len(sentences), GRAMMAR_ANNOTATION_BATCH_SIZE):
        batch = sentences[index:index + GRAMMAR_ANNOTATION_BATCH_SIZE]
        annotated.extend(annotate_batch(batch, index + 1))
    return annotated


def build_lines_with_staged_audio(
    line_blueprints,
    slug,
    staging_audio_dir,
    instructions=None,
):
    lines = []
    staging_audio_dir.mkdir(parents=True, exist_ok=True)

    for index, blueprint in enumerate(line_blueprints, start=1):
        if not isinstance(blueprint, dict):
            continue

        german = clean_text(blueprint.get("german"))
        english = clean_text(blueprint.get("english"))
        selected_voice = normalize_voice_name(blueprint.get("voice"))
        filename = saved_item_audio_filename(index)
        staged_audio_path = staging_audio_dir / filename
        staged_audio_path.write_bytes(request_tts_audio(german, voice=selected_voice, instructions=instructions))
        line = {
            "id": index,
            "german": german,
            "english": english,
            "voice": selected_voice,
            "audio_url": saved_item_audio_url(slug, filename),
            "staged_audio_path": str(staged_audio_path),
        }
        annotations = resolved_line_annotations(
            blueprint.get("annotations"),
            german,
            preserve_empty="annotations" in blueprint,
        )
        if annotations is not None:
            line["annotations"] = annotations
        speaker_slot = normalize_speaker_slot(blueprint.get("speaker_slot"))
        if speaker_slot is not None:
            line["speaker_slot"] = speaker_slot
        speaker_name = clean_text(blueprint.get("speaker_name"))
        if speaker_name:
            line["speaker_name"] = speaker_name
        lines.append(line)
    return lines


def derive_title(title, sentences):
    title = clean_text(title)
    if title:
        return title
    preview = clean_text(" ".join(sentences[:2]))
    words = preview.split()
    return " ".join(words[:6]) or "German Practice"


def normalize_line_text_items(items):
    if items is None:
        return None
    if not isinstance(items, list):
        raise ValueError("Line preview payload was invalid.")

    normalized = []
    for item in items:
        text = clean_text(item)
        if not text:
            continue
        normalized.append(text)

    if not normalized:
        raise ValueError("Line preview payload was invalid.")
    return normalized


def build_line_blueprints_from_text(
    text,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    line_texts=None,
):
    selected_voice = normalize_voice_name(voice)
    if coerce_bool_default(conversation_enabled, False):
        parsed = parse_conversation_turns(text)
        selected_secondary_voice = normalize_secondary_voice_name(secondary_voice, selected_voice)
        if selected_voice == selected_secondary_voice:
            raise ValueError("Choose two different voices for conversation mode.")

        line_blueprints = []
        for turn in parsed["turns"]:
            speaker_slot = normalize_speaker_slot(turn.get("speaker_slot")) or 0
            line_blueprints.append(
                {
                    "german": turn["german"],
                    "voice": selected_voice if speaker_slot == 0 else selected_secondary_voice,
                    "speaker_slot": speaker_slot,
                    "speaker_name": parsed["speakers"][speaker_slot],
                }
            )
        return {
            "line_blueprints": line_blueprints,
            "content": clean_multiline_text(text),
            "secondary_voice": selected_secondary_voice,
            "conversation_enabled": True,
        }

    explicit_lines = normalize_line_text_items(line_texts)
    german_sentences = explicit_lines if explicit_lines is not None else split_sentences(text)
    if not german_sentences:
        raise ValueError("Paste German text first.")

    return {
        "line_blueprints": [{"german": sentence, "voice": selected_voice} for sentence in german_sentences],
        "content": text,
        "secondary_voice": "",
        "conversation_enabled": False,
    }


def save_practice_item(
    title,
    lines,
    source_type,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    instructions=None,
    tags=None,
    content=None,
    source=None,
):
    slug = slugify_title(title)
    now = utc_now_iso()
    resolved_instructions = resolve_voice_instructions(instructions)
    preserved_content = clean_multiline_text(content)
    if not preserved_content:
        preserved_content = "\n".join(line["german"] for line in lines)
    item = {
        "slug": slug,
        "title": clean_text(title),
        "source_type": source_type,
        "source": clean_text(source),
        "tags": normalize_library_tags(tags),
        "favorite": False,
        "voice": normalize_voice_name(voice),
        "secondary_voice": normalize_secondary_voice_name(secondary_voice, voice)
        if coerce_bool_default(conversation_enabled, False) else "",
        "conversation_enabled": coerce_bool_default(conversation_enabled, False),
        "prompt": resolved_instructions,
        "created_at": now,
        "updated_at": now,
        "last_practiced_at": "",
        "practice_count": 0,
        "line_count": len(lines),
        "content": preserved_content,
        "lines": lines,
    }

    path = saved_item_path(slug)
    if path.exists():
        existing = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=slug)
        item["created_at"] = existing.get("created_at", now)
        if tags is None:
            item["tags"] = normalize_library_tags(existing.get("tags"))
        if source is None:
            item["source"] = clean_text(existing.get("source"))
        item["favorite"] = coerce_bool_default(existing.get("favorite"), False)
        item["last_practiced_at"] = existing.get("last_practiced_at") or ""
        item["practice_count"] = coerce_non_negative_int_default(existing.get("practice_count"), 0)

    return write_saved_item(item)


def create_item_from_text(
    title,
    text,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    instructions=None,
    tags=None,
    source=None,
    line_texts=None,
):
    selected_voice = normalize_voice_name(voice)
    resolved_input = build_line_blueprints_from_text(
        text,
        selected_voice,
        secondary_voice=secondary_voice,
        conversation_enabled=conversation_enabled,
        line_texts=line_texts,
    )
    line_blueprints = resolved_input["line_blueprints"]
    german_sentences = [line["german"] for line in line_blueprints]
    english_sentences = translate_sentences(german_sentences)
    for blueprint, english in zip(line_blueprints, english_sentences):
        blueprint["english"] = english

    requested_title = derive_title(title, german_sentences)
    resolved_title, slug = allocate_saved_item_identity(requested_title)
    resolved_instructions = resolve_voice_instructions(instructions)
    with tempfile.TemporaryDirectory(prefix=f"sprechly-{slug}-", dir=str(CACHE_DIR)) as staging_dir:
        lines = build_lines_with_staged_audio(
            line_blueprints,
            slug,
            Path(staging_dir) / "audio",
            instructions=resolved_instructions,
        )
        return save_practice_item(
            resolved_title,
            lines,
            "manual",
            voice=selected_voice,
            secondary_voice=resolved_input["secondary_voice"],
            conversation_enabled=resolved_input["conversation_enabled"],
            instructions=resolved_instructions,
            tags=tags,
            content=resolved_input["content"],
            source=source,
        )


def create_speech_text_item(title, text, tags=None, source=None):
    script = clean_multiline_text(text)
    if not clean_text(title):
        raise ValueError("Add a title first.")
    if not script:
        raise ValueError("Paste German text first.")

    resolved_title, _slug = allocate_saved_item_identity(clean_text(title))
    lines = [
        {
            "id": 1,
            "german": script,
            "english": "",
            "audio_url": "",
            "voice": "",
        }
    ]
    return save_practice_item(
        resolved_title,
        lines,
        "speech",
        voice=DEFAULT_VOICE_NAME,
        tags=tags,
        content=script,
        source=source,
    )


def load_saved_item(slug):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice not found.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")
    return normalize_saved_item(
        json.loads(path.read_text(encoding="utf-8")),
        slug_hint=candidate,
        tag_catalog=library_tag_catalog(),
    )


def delete_saved_item(slug):
    candidate = validated_saved_delete_slug(slug)

    item_dir = saved_item_dir(candidate)
    if not item_dir.exists():
        raise RuntimeError("Saved practice not found.")

    audio_dir = saved_item_audio_dir(candidate)
    deleted_audio_count = 0
    if audio_dir.exists():
        deleted_audio_count = sum(1 for path in audio_dir.iterdir() if path.is_file())

    if item_dir.exists():
        try:
            shutil.rmtree(item_dir)
        except OSError as exc:
            raise RuntimeError("Could not delete the saved practice.") from exc

    return {
        "ok": True,
        "slug": candidate,
        "deleted_audio_count": deleted_audio_count,
    }


def list_saved_items():
    items = []
    entries = load_saved_library_entries()
    catalog = build_library_tag_catalog(entries)
    for payload in entries:
        items.append(
            {
                "slug": payload.get("slug") or "",
                "title": payload.get("title") or "",
                "line_count": int(payload.get("line_count") or len(payload.get("lines") or [])),
                "updated_at": payload.get("updated_at") or payload.get("created_at") or "",
                "source_type": payload.get("source_type") or "manual",
                "source": clean_text(payload.get("source")),
                "tags": canonicalize_library_tags(payload.get("tags"), catalog=catalog),
                "has_audio": coerce_bool_default(payload.get("has_audio"), False),
                "favorite": coerce_bool_default(payload.get("favorite"), False),
                "created_at": payload.get("created_at") or "",
                "last_practiced_at": payload.get("last_practiced_at") or "",
                "practice_count": coerce_non_negative_int_default(payload.get("practice_count"), 0),
            }
        )
    return items


def mark_saved_item_practiced(slug):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    item = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=candidate)
    item["last_practiced_at"] = utc_now_iso()
    item["practice_count"] = coerce_non_negative_int_default(item.get("practice_count"), 0) + 1
    return write_saved_item(item)


def update_saved_item_metadata(slug, tags=None, favorite=None, source=None):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    item = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=candidate)
    if tags is not None:
        item["tags"] = normalize_library_tags(tags)
    if source is not None:
        item["source"] = clean_text(source)
    if favorite is not None:
        item["favorite"] = coerce_bool_default(favorite, item.get("favorite", False))
    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


def update_saved_item_line_note(slug, line_id, note_markdown):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    try:
        resolved_line_id = int(line_id)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Saved practice line is invalid.") from exc
    if resolved_line_id < 0:
        raise RuntimeError("Saved practice line is invalid.")

    item = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=candidate)
    target_line = None
    for line in item.get("lines", []):
        if coerce_non_negative_int_default(line.get("id"), 0) == resolved_line_id:
            target_line = line
            break

    if target_line is None:
        raise RuntimeError("Saved practice line not found.")

    cleaned_note = clean_multiline_text(note_markdown)
    if cleaned_note:
        target_line["note_markdown"] = cleaned_note
    else:
        target_line.pop("note_markdown", None)

    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


def speech_meaning_storage_key(line_id, token_index, surface_word, context):
    return json.dumps(
        [
            coerce_non_negative_int_default(line_id, 0),
            clean_text(token_index),
            clean_text(surface_word),
            clean_text(context),
        ],
        ensure_ascii=False,
    )


def update_saved_item_speech_meaning(
    slug,
    line_id,
    key="",
    token_index="",
    occurrence_index="",
    word="",
    surface_word="",
    context="",
    lemma="",
    meaning_markdown="",
):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    try:
        resolved_line_id = int(line_id)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Saved practice line is invalid.") from exc
    if resolved_line_id < 0:
        raise RuntimeError("Saved practice line is invalid.")

    normalized_context = clean_text(context)
    normalized_surface_word = clean_text(surface_word) or clean_text(word)
    normalized_key = clean_text(key) or speech_meaning_storage_key(
        resolved_line_id,
        token_index,
        normalized_surface_word,
        normalized_context,
    )
    if not normalized_key:
        raise RuntimeError("Speech meaning key is required.")

    item = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=candidate)
    target_line = None
    for line in item.get("lines", []):
        if coerce_non_negative_int_default(line.get("id"), 0) == resolved_line_id:
            target_line = line
            break

    if target_line is None:
        raise RuntimeError("Saved practice line not found.")

    meanings = [
        meaning
        for meaning in normalize_line_speech_meanings(target_line.get("speech_meanings"))
        if clean_text(meaning.get("key")).casefold() != normalized_key.casefold()
    ]

    cleaned_meaning = clean_multiline_text(meaning_markdown)
    if cleaned_meaning:
        meanings.insert(
            0,
            {
                "key": normalized_key,
                "token_index": clean_text(token_index),
                "occurrence_index": clean_text(occurrence_index),
                "word": clean_text(word),
                "surface_word": normalized_surface_word,
                "context": normalized_context,
                "lemma": normalize_vocab_lemma(lemma) or lemma_from_meaning_markdown(cleaned_meaning),
                "meaning_markdown": cleaned_meaning,
                "updated_at": utc_now_iso(),
            },
        )

    if meanings:
        target_line["speech_meanings"] = meanings
    else:
        target_line.pop("speech_meanings", None)

    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


def speech_script_from_saved_item(item):
    content = clean_multiline_text(item.get("content"))
    source_type = clean_text(item.get("source_type")).casefold()
    if source_type == "speech" and content:
        return content

    script_lines = []
    for line in item.get("lines", []):
        if not isinstance(line, dict):
            continue
        german = clean_multiline_text(line.get("german")) if source_type == "speech" else clean_text(line.get("german"))
        if german:
            script_lines.append(german)
    return "\n".join(script_lines) or content


def speech_annotation_batch_items(item):
    script = speech_script_from_saved_item(item)
    tokens = tokenize_grammar_line(script)
    if not script or not tokens:
        return []
    return [
        {
            "id": 1,
            "german": script,
            "tokens": tokens,
        }
    ]


def split_speech_annotation_by_source_line(lines, speech_annotation):
    source_items = annotation_batch_items(lines)
    if not source_items:
        raise RuntimeError("Saved practice has no lines to annotate.")

    speech_tokens = list(speech_annotation.get("tokens") or [])
    source_tokens = []
    for item in source_items:
        source_tokens.extend(item["tokens"])
    if source_tokens != speech_tokens:
        raise RuntimeError("Speech grammar annotations could not be mapped to saved lines.")

    highlights_by_line_id = {item["id"]: [] for item in source_items}
    ranges = []
    token_offset = 0
    for item in source_items:
        token_count = len(item["tokens"])
        ranges.append((item, token_offset, token_offset + token_count))
        token_offset += token_count

    for highlight in speech_annotation.get("highlights", []):
        try:
            token_index = int(highlight.get("token_index"))
        except (TypeError, ValueError):
            continue
        for item, start, end in ranges:
            if start <= token_index < end:
                localized = dict(highlight)
                localized["token_index"] = token_index - start
                highlights_by_line_id[item["id"]].append(localized)
                break

    annotations_by_id = {}
    for item in source_items:
        annotations_by_id[item["id"]] = resolved_line_annotations(
            {
                "tokens": item["tokens"],
                "highlights": highlights_by_line_id[item["id"]],
            },
            item["german"],
            preserve_empty=True,
        )
    return annotations_by_id


def update_saved_item_annotations_from_import(slug, annotation_text, speech_mode=False):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    payload = parse_annotation_import_payload(annotation_text)
    item = normalize_saved_item(json.loads(path.read_text(encoding="utf-8")), slug_hint=candidate)
    batch_items = speech_annotation_batch_items(item) if speech_mode else annotation_batch_items(item.get("lines"))
    if not batch_items:
        raise RuntimeError("Saved practice has no lines to annotate.")

    ordered_annotations = normalized_annotation_payload(payload, batch_items)
    if speech_mode:
        annotations_by_id = split_speech_annotation_by_source_line(
            item.get("lines"),
            ordered_annotations[0],
        )
    else:
        annotations_by_id = {
            batch_item["id"]: annotation
            for batch_item, annotation in zip(batch_items, ordered_annotations)
        }

    for line in item.get("lines", []):
        line_id = coerce_non_negative_int_default(line.get("id"), 0)
        line.pop("annotations", None)
        annotation = annotations_by_id.get(line_id)
        if annotation is not None:
            line["annotations"] = annotation

    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


class SprechlyHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)

        if route == "/api/status":
            self.handle_status_request()
            return
        if route == "/api/stats/summary":
            self.handle_stats_summary_request(query)
            return
        if route == "/api/voice-previews":
            self.handle_voice_previews_request()
            return
        if route == "/api/library/list":
            self.handle_library_list_request()
            return
        if route == "/api/vocab/deck":
            self.handle_vocab_deck_request(query)
            return
        if route == "/api/vocab/review":
            self.handle_vocab_review_queue_request(query)
            return
        if route == "/api/vocab/export":
            self.handle_vocab_export_request()
            return

        if route.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
            return

        self.path = route
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/stats/log":
            self.handle_stats_log_request()
            return
        if self.path == "/api/library/preview-lines":
            self.handle_library_preview_lines_request()
            return
        if self.path == "/api/library/from-text":
            self.handle_text_create_request()
            return
        if self.path == "/api/library/speech-text":
            self.handle_speech_text_create_request()
            return
        if self.path == "/api/library/load":
            self.handle_library_load_request()
            return
        if self.path == "/api/library/update":
            self.handle_library_update_request()
            return
        if self.path == "/api/library/line-note":
            self.handle_library_line_note_request()
            return
        if self.path == "/api/library/speech-meaning":
            self.handle_library_speech_meaning_request()
            return
        if self.path == "/api/library/annotations/import":
            self.handle_library_annotation_import_request()
            return
        if self.path == "/api/library/delete":
            self.handle_library_delete_request()
            return
        if self.path == "/api/library/practice":
            self.handle_library_practice_request()
            return
        if self.path == "/api/vocab/lookup":
            self.handle_vocab_lookup_request()
            return
        if self.path == "/api/vocab/ask":
            self.handle_vocab_ask_request()
            return
        if self.path == "/api/vocab/meaning":
            self.handle_vocab_meaning_request()
            return
        if self.path == "/api/vocab/ask/discard":
            self.handle_vocab_ask_discard_request()
            return
        if self.path == "/api/vocab/save":
            self.handle_vocab_save_request()
            return
        if self.path == "/api/vocab/review":
            self.handle_vocab_review_submit_request()
            return

        if self.path.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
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
            "cache_dir": str(CACHE_DIR),
            "voice_preview_dir": str(VOICE_PREVIEW_DIR),
            "library_dir": str(LIBRARY_DIR),
            "stats_path": str(STATS_PATH),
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

    def handle_stats_summary_request(self, query):
        try:
            selected_year = None
            selected_month = None
            today_value = None
            if query.get("year"):
                selected_year = query["year"][0]
            if query.get("month"):
                selected_month = query["month"][0]
            if query.get("today"):
                today_value = query["today"][0]
            payload = build_stats_summary(
                selected_year=selected_year,
                selected_month=selected_month,
                today_value=today_value,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_stats_log_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            date_value = payload.get("date")
            speaking_seconds = coerce_non_negative_int(payload.get("speaking_seconds"), "speaking_seconds")
            session_increment = coerce_non_negative_int(payload.get("session_increment", 0), "session_increment")
            bucket = merge_stats_log(
                date_value,
                speaking_seconds=speaking_seconds,
                session_increment=session_increment,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, {"ok": True, "bucket": bucket})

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

    def handle_library_preview_lines_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            preview = preview_line_items_from_text(
                str(payload.get("text") or ""),
                conversation_enabled=payload.get("conversation_enabled"),
                line_texts=payload.get("line_texts"),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, preview)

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
                secondary_voice=str(payload.get("secondary_voice") or ""),
                conversation_enabled=payload.get("conversation_enabled"),
                instructions=str(payload.get("prompt") or ""),
                source=payload.get("source") if "source" in payload else None,
                line_texts=payload.get("line_texts"),
                tags=merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_speech_text_create_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = create_speech_text_item(
                title=str(payload.get("title") or ""),
                text=str(payload.get("text") or ""),
                source=payload.get("source") if "source" in payload else None,
                tags=merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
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

    def handle_library_update_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = update_saved_item_metadata(
                slug=str(payload.get("slug") or ""),
                tags=merge_library_tags(
                    tags=payload.get("tags"),
                    topics=payload.get("topics"),
                    format_label=payload.get("format_label"),
                    format_key=payload.get("format_key"),
                    legacy_type=payload.get("type"),
                ) if any(
                    key in payload for key in ("tags", "topics", "format_label", "format_key", "type")
                ) else None,
                favorite=payload.get("favorite"),
                source=payload.get("source") if "source" in payload else None,
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_line_note_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = update_saved_item_line_note(
                slug=str(payload.get("slug") or ""),
                line_id=payload.get("line_id"),
                note_markdown=payload.get("note_markdown"),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_speech_meaning_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = update_saved_item_speech_meaning(
                slug=str(payload.get("slug") or ""),
                line_id=payload.get("line_id"),
                key=str(payload.get("key") or ""),
                token_index=str(payload.get("token_index") or ""),
                occurrence_index=str(payload.get("occurrence_index") or ""),
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                lemma=str(payload.get("lemma") or ""),
                meaning_markdown=str(payload.get("meaning_markdown") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_annotation_import_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = update_saved_item_annotations_from_import(
                slug=str(payload.get("slug") or ""),
                annotation_text=payload.get("annotation_text"),
                speech_mode=coerce_bool_default(payload.get("speech_mode"), False),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_library_delete_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        slug = str(payload.get("slug") or "")
        if not clean_text(slug):
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Choose a saved practice to delete."})
            return

        try:
            payload = delete_saved_item(slug)
        except RuntimeError as exc:
            status = HTTPStatus.BAD_REQUEST if str(exc) == "Saved practice slug is invalid." else HTTPStatus.NOT_FOUND
            self.respond_json(status, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_library_practice_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = mark_saved_item_practiced(str(payload.get("slug") or ""))
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(
            HTTPStatus.OK,
            {
                "ok": True,
                "slug": item["slug"],
                "last_practiced_at": item["last_practiced_at"],
                "practice_count": item["practice_count"],
            },
        )

    def handle_vocab_lookup_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = lookup_vocab(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                detail=str(payload.get("detail") or "").strip().lower(),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_ask_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = ask_vocab(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                question=str(payload.get("question") or ""),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_meaning_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = create_vocab_meaning(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                prompt=str(payload.get("prompt") or ""),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_ask_discard_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = discard_vocab_ask(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                ask_id=str(payload.get("ask_id") or ""),
            )
        except ValueError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_deck_request(self, query):
        try:
            payload = list_vocab_cards(
                query=query.get("q", [""])[0],
                bucket=query.get("bucket", ["all"])[0],
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, payload)

    def handle_vocab_review_queue_request(self, query):
        payload = due_vocab_cards(limit=query.get("limit", ["20"])[0])
        self.respond_json(HTTPStatus.OK, payload)

    def handle_vocab_export_request(self):
        try:
            body, filename = export_vocab_cards_csv()
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_bytes(
            HTTPStatus.OK,
            body,
            "text/csv; charset=utf-8",
            extra_headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def handle_vocab_save_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = save_vocab_card(
                word=str(payload.get("word") or ""),
                surface_word=str(payload.get("surface_word") or ""),
                context=str(payload.get("context") or ""),
                source_title=str(payload.get("source_title") or ""),
                usage=payload.get("usage"),
                grammar=payload.get("grammar"),
                meaning_markdown=str(payload.get("meaning_markdown") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def handle_vocab_review_submit_request(self):
        payload, parse_error = self.read_json_body()
        if parse_error:
            self.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
            return

        try:
            item = submit_vocab_review(
                card_key=str(payload.get("card_key") or ""),
                rating=str(payload.get("rating") or ""),
            )
        except RuntimeError as exc:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self.respond_json(HTTPStatus.OK, item)

    def respond_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.respond_bytes(status, body, "application/json")

    def respond_bytes(self, status, body, content_type, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), SprechlyHandler)
    print(f"Serving Sprechly on http://127.0.0.1:{port}")
    print(f"Voice preview directory: {VOICE_PREVIEW_DIR}")
    print(f"Vocabulary cache directory: {VOCAB_CACHE_DIR}")
    print(f"Library directory: {LIBRARY_DIR}")
    server.serve_forever()


if __name__ == "__main__":
    main()
