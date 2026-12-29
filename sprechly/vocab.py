import hashlib
import json
import math
import os
import re
import tempfile
import uuid
from concurrent.futures import Future
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from sprechly.config import CACHE_DIR, THORSTEN_AUDIO_FORMAT, VOCAB_DECK_CARDS_DIR
from sprechly.file_storage import file_signature, read_stored_text, retry_while_in_use, write_file_atomic
from sprechly.text_processing import clean_multiline_text, clean_text, german_search_pattern
from sprechly import vocab_fsrs


VOCAB_CARD_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{7,127}$")
VOCAB_DECK_VERSION = 1
VOCAB_CONTEXT_LIMIT = 24
VOCAB_REVIEW_AUDIO_CACHE_DIR_NAME = "vocab-review-audio"
_pending_review_audio = {}
_review_audio_lock = Lock()
VOCAB_REVIEW_AUDIO_FORMAT_ALIASES = {
    "mp3": "mp3",
    "mpeg": "mp3",
    "mpga": "mp3",
    "mpg": "mp3",
    "wav": "wav",
    "wave": "wav",
    "x-wav": "wav",
}
VOCAB_REVIEW_AUDIO_CONTENT_TYPES = {
    "aac": "audio/aac",
    "flac": "audio/flac",
    "m4a": "audio/mp4",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "opus": "audio/ogg",
    "wav": "audio/wav",
    "webm": "audio/webm",
}
VOCAB_REVIEW_RATINGS = {"again", "hard", "good", "easy"}
VOCAB_BROWSE_BUCKETS = {"all", "due", "new", "learning", "review"}
VOCAB_SRS_STATES = {"new", "learning", "review", "relearning"}
VOCAB_LEMMA_STRIP_CHARS = "`*_\"' .,;:()[]"
VOCAB_MARKDOWN_LEMMA_RE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?\s*(?:dictionary form|lemma|base form|infinitive)"
    r"\s*(?:\*\*)?\s*[:：]\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
# "## Sentence translation" (optionally with a colon) or a bold
# "**Sentence translation:**" label, whose group holds any inline text.
VOCAB_SENTENCE_TRANSLATION_HEADING_RE = re.compile(
    r"^\s{0,3}#{1,6}\s+sentence translation\s*[:：]?\s*#*\s*$",
    re.IGNORECASE,
)
VOCAB_SENTENCE_TRANSLATION_LABEL_RE = re.compile(
    r"^\s*(?:[-*]\s*)?\*\*\s*sentence translation\s*(?:\*\*\s*[:：]|[:：]\s*\*\*)\s*(.*?)\s*$",
    re.IGNORECASE,
)
# A section ends at the next heading or bold label such as "**Dictionary form:**".
VOCAB_MARKDOWN_SECTION_START_RE = re.compile(
    r"^\s{0,3}#{1,6}\s|^\s*(?:[-*]\s*)?\*\*[^*\n]+(?:\*\*\s*[:：]|[:：]\s*\*\*)"
)
GERMAN_NOUN_ARTICLE_PATTERN = r"(?:der|die|das)"
VOCAB_COMPACT_ARTICLE_PAIR_RE = re.compile(
    rf"^\s*(?P<first>{GERMAN_NOUN_ARTICLE_PATTERN})\s*/\s*"
    rf"(?P<second>{GERMAN_NOUN_ARTICLE_PATTERN})\s+(?P<noun>.+?)\s*$",
    re.IGNORECASE,
)


def _clean_response_copy(text):
    return str(text or "").strip()


def utc_now():
    return datetime.now(timezone.utc)


def utc_now_iso():
    return utc_now().isoformat()


def normalize_vocab_lemma(value):
    cleaned = clean_text(value)
    if not cleaned:
        return ""

    cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", cleaned)
    article_pair = normalize_vocab_article_pair_lemma(cleaned)
    if article_pair:
        return article_pair

    cleaned = re.split(r"\s+[–—-]\s+|[;,|/]", cleaned, maxsplit=1)[0]
    cleaned = cleaned.strip(VOCAB_LEMMA_STRIP_CHARS)
    return clean_text(cleaned)


def normalize_vocab_article_pair_lemma(value):
    cleaned = clean_text(value)
    if not cleaned:
        return ""

    candidate = re.split(r"\s+[–—-]\s+|[;,|]", cleaned, maxsplit=1)[0]
    candidate = candidate.strip(VOCAB_LEMMA_STRIP_CHARS)
    if not candidate:
        return ""

    compact_match = VOCAB_COMPACT_ARTICLE_PAIR_RE.fullmatch(candidate)
    if compact_match:
        noun = clean_text(compact_match.group("noun")).strip(VOCAB_LEMMA_STRIP_CHARS)
        if noun:
            return clean_text(
                f"{compact_match.group('first').casefold()} / "
                f"{compact_match.group('second').casefold()} {noun}"
            )

    return ""


def without_empty_sentence_translation(markdown):
    """Drops every "Sentence translation" section the model left without a translation."""
    source = str(markdown or "")
    lines = source.split("\n")
    kept_lines = []
    index = 0
    removed = False
    while index < len(lines):
        line = lines[index]
        label_match = VOCAB_SENTENCE_TRANSLATION_LABEL_RE.match(line)
        if not (VOCAB_SENTENCE_TRANSLATION_HEADING_RE.match(line) or label_match):
            kept_lines.append(line)
            index += 1
            continue
        section_end = next(
            (
                end
                for end in range(index + 1, len(lines))
                if VOCAB_MARKDOWN_SECTION_START_RE.match(lines[end])
            ),
            len(lines),
        )
        has_inline_text = bool(label_match and label_match.group(1))
        if has_inline_text or any(body.strip() for body in lines[index + 1:section_end]):
            kept_lines.extend(lines[index:section_end])
        else:
            removed = True
        index = section_end
    if not removed:
        return source
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept_lines)).strip()


def lemma_from_meaning_markdown(markdown):
    match = VOCAB_MARKDOWN_LEMMA_RE.search(clean_multiline_text(markdown))
    if not match:
        return ""
    return normalize_vocab_lemma(match.group(1))


def default_vocab_srs_state(created_at, now_iso_fn=None):
    return {
        "status": "new",
        "due_at": _clean_response_copy(created_at) or (now_iso_fn or utc_now_iso)(),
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
    normalized = clean_text(word)
    if not normalized:
        raise RuntimeError("Vocabulary word is required.")
    return normalized


def normalize_vocab_review_audio_text(text):
    normalized = clean_text(text)
    if not normalized:
        raise RuntimeError("Vocabulary review sentence is required.")
    return normalized


def normalize_vocab_review_audio_voice(voice):
    normalized = clean_text(voice).lower()
    if not normalized:
        raise RuntimeError("Vocabulary review voice is required.")
    return normalized


def vocab_review_audio_cache_key(text, voice):
    payload = {
        "text": normalize_vocab_review_audio_text(text),
        "voice": normalize_vocab_review_audio_voice(voice),
    }
    serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def normalize_vocab_review_audio_format(audio_format=THORSTEN_AUDIO_FORMAT):
    normalized = clean_text(audio_format).lower()
    if "/" in normalized:
        normalized = normalized.rsplit("/", 1)[-1]
    if ";" in normalized:
        normalized = normalized.split(";", 1)[0].strip()
    normalized = normalized.lstrip(".")
    normalized = VOCAB_REVIEW_AUDIO_FORMAT_ALIASES.get(normalized, normalized)
    if normalized and len(normalized) <= 7 and normalized.isalnum():
        return normalized
    return "wav"


def vocab_review_audio_content_type(audio_format=THORSTEN_AUDIO_FORMAT):
    normalized = normalize_vocab_review_audio_format(audio_format)
    return VOCAB_REVIEW_AUDIO_CONTENT_TYPES.get(normalized, f"audio/{normalized}")


def vocab_review_audio_cache_path(text, voice, cache_dir=CACHE_DIR, audio_format=THORSTEN_AUDIO_FORMAT):
    extension = normalize_vocab_review_audio_format(audio_format)
    return (
        Path(cache_dir)
        / VOCAB_REVIEW_AUDIO_CACHE_DIR_NAME
        / f"{vocab_review_audio_cache_key(text, voice)}.{extension}"
    )


def write_vocab_review_audio_cache(audio, target_path):
    if not isinstance(audio, (bytes, bytearray)) or not audio:
        raise RuntimeError("TTS did not return audio.")

    path = Path(target_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_file_atomic(path, bytes(audio))
    return path


def request_vocab_review_audio(
    text,
    voice,
    cache_dir=CACHE_DIR,
    request_audio_fn=None,
    audio_format=THORSTEN_AUDIO_FORMAT,
    write_cache_fn=None,
):
    normalized_text = normalize_vocab_review_audio_text(text)
    normalized_voice = normalize_vocab_review_audio_voice(voice)
    audio_path = vocab_review_audio_cache_path(
        normalized_text,
        normalized_voice,
        cache_dir=cache_dir,
        audio_format=audio_format,
    )
    # Share the result even if the recording can't be written to disk.
    future = Future()
    with _review_audio_lock:
        pending = _pending_review_audio.setdefault(audio_path, future)
    if pending is not future:
        return pending.result()

    try:
        audio = _load_or_generate_review_audio(
            audio_path, normalized_text, normalized_voice, request_audio_fn, write_cache_fn,
        )
        future.set_result(audio)
        return audio
    except BaseException as exc:
        future.set_exception(exc)
        raise
    finally:
        with _review_audio_lock:
            del _pending_review_audio[audio_path]


def read_vocab_review_audio_cache(audio_path):
    try:
        audio = audio_path.read_bytes()
        if not audio:
            raise RuntimeError("The cached sentence audio is empty. Choose another voice or restore the cached file.")
        return audio
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise RuntimeError("Could not read the cached sentence audio.") from exc


def _load_or_generate_review_audio(audio_path, text, voice, request_audio_fn, write_cache_fn=None):
    audio = read_vocab_review_audio_cache(audio_path)
    if audio is not None:
        return audio
    if request_audio_fn is None:
        raise RuntimeError("TTS is not configured.")

    audio = request_audio_fn(text, voice=voice)
    try:
        (write_cache_fn or write_vocab_review_audio_cache)(audio, audio_path)
    except OSError:
        # A cache failure must not discard audio the learner already paid for.
        pass
    return bytes(audio)


def vocab_source_fields(item):
    return {
        field: value
        for field in ("source_slug", "source_meaning_key")
        if (value := clean_text(item.get(field)))
    }


def vocab_context_key(context, source_title):
    return context.casefold(), source_title.casefold()


def normalize_vocab_context_items(items, allow_empty=False, now_iso_fn=None):
    if not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary contexts payload was invalid.")

    contexts = []
    seen = set()
    now_iso = now_iso_fn or utc_now_iso

    for item in items:
        if not isinstance(item, dict):
            continue

        context = clean_text(item.get("context"))
        source_title = clean_text(item.get("source_title"))
        meaning_markdown = clean_multiline_text(item.get("meaning_markdown"))
        surface_word = clean_text(item.get("surface_word"))
        context_hidden = bool(item.get("context_hidden"))
        saved_at = _clean_response_copy(item.get("saved_at")) or now_iso()
        if not context and not (context_hidden and meaning_markdown):
            continue

        dedupe_key = vocab_context_key(context, source_title)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        contexts.append(
            {
                "context": context,
                "source_title": source_title,
                **vocab_source_fields(item),
                "meaning_markdown": meaning_markdown,
                "surface_word": surface_word,
                "context_hidden": context_hidden,
                "saved_at": saved_at,
            }
        )
        if len(contexts) >= VOCAB_CONTEXT_LIMIT:
            break

    if contexts:
        return contexts
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary contexts payload was invalid.")


def normalize_vocab_review_history(items, allow_empty=False, now_iso_fn=None):
    if not isinstance(items, list):
        if allow_empty and items is None:
            return []
        raise RuntimeError("Vocabulary review history payload was invalid.")

    history = []
    now_iso = now_iso_fn or utc_now_iso
    for item in items:
        if not isinstance(item, dict):
            raise RuntimeError("Vocabulary review history entry was invalid.")
        rating = clean_text(item.get("rating")).lower()
        if rating and rating not in VOCAB_REVIEW_RATINGS:
            raise RuntimeError("Vocabulary review history rating was invalid.")
        raw_interval = item.get("interval_days", 0)
        try:
            interval = float(raw_interval)
        except (TypeError, ValueError, OverflowError) as exc:
            raise RuntimeError("Vocabulary review history interval was invalid.") from exc
        if isinstance(raw_interval, bool) or not math.isfinite(interval) or interval < 0:
            raise RuntimeError("Vocabulary review history interval was invalid.")
        history.append(
            {
                "reviewed_at": _clean_response_copy(item.get("reviewed_at")) or now_iso(),
                "rating": rating,
                "from_status": clean_text(item.get("from_status")).lower(),
                "to_status": clean_text(item.get("to_status")).lower(),
                "due_at": _clean_response_copy(item.get("due_at")),
                "interval_days": interval,
            }
        )

    if history:
        return history
    if allow_empty:
        return []
    raise RuntimeError("Vocabulary review history payload was invalid.")


def normalize_vocab_srs_state(value, created_at, now_iso_fn=None):
    defaults = default_vocab_srs_state(created_at, now_iso_fn=now_iso_fn)
    if not isinstance(value, dict):
        return defaults

    status = clean_text(value.get("status")).lower() or defaults["status"]
    if status not in VOCAB_SRS_STATES:
        status = defaults["status"]

    try:
        interval_days = float(value.get("interval_days") or 0)
    except (TypeError, ValueError):
        interval_days = 0
    if not math.isfinite(interval_days):
        raise RuntimeError("Vocabulary review interval was invalid.")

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

    normalized = {
        "status": status,
        "due_at": _clean_response_copy(value.get("due_at")) or defaults["due_at"],
        "interval_days": max(0, round(interval_days, 2)),
        "ease": min(3.0, max(1.3, round(ease, 2))),
        "step_index": max(0, step_index),
        "review_count": max(0, review_count),
        "lapse_count": max(0, lapse_count),
        "last_reviewed_at": _clean_response_copy(value.get("last_reviewed_at")),
        "last_rating": rating,
    }
    if "fsrs" in value:
        normalized["fsrs"] = vocab_fsrs.normalize_fsrs_state(value["fsrs"])
    return normalized


def default_vocab_card(word, surface_word, card_id="", now_iso_fn=None):
    now = (now_iso_fn or utc_now_iso)()
    normalized_word = clean_text(word)
    display_word = clean_text(surface_word) or normalized_word
    return {
        "id": normalize_vocab_card_id(card_id),
        "key": normalize_vocab_deck_key(normalized_word or display_word),
        "word": normalized_word or display_word,
        "surface_word": display_word or normalized_word,
        "contexts": [],
        "saved_count": 0,
        "created_at": now,
        "updated_at": now,
        "srs": default_vocab_srs_state(now, now_iso_fn=now_iso_fn),
        "review_history": [],
    }


def merge_vocab_context_item(existing_context, incoming_context, now_iso_fn=None):
    existing = existing_context if isinstance(existing_context, dict) else {}
    incoming = incoming_context if isinstance(incoming_context, dict) else {}

    existing_saved_at = _clean_response_copy(existing.get("saved_at"))
    incoming_saved_at = _clean_response_copy(incoming.get("saved_at"))
    latest_saved_at = existing_saved_at or incoming_saved_at or (now_iso_fn or utc_now_iso)()
    if incoming_saved_at and incoming_saved_at > latest_saved_at:
        latest_saved_at = incoming_saved_at

    source = vocab_source_fields(existing)
    if incoming.get("source_slug") and incoming["source_slug"] != existing.get("source_slug"):
        source.clear()
    source.update(vocab_source_fields(incoming))
    return {
        "context": clean_text(incoming.get("context") or existing.get("context")),
        "source_title": clean_text(incoming.get("source_title") or existing.get("source_title")),
        **source,
        "meaning_markdown": clean_multiline_text(
            incoming.get("meaning_markdown") or existing.get("meaning_markdown")
        ),
        "surface_word": clean_text(incoming.get("surface_word") or existing.get("surface_word")),
        "context_hidden": bool(incoming.get("context_hidden") or existing.get("context_hidden")),
        "saved_at": latest_saved_at,
    }


def normalize_vocab_card(value, fallback_id="", now_iso_fn=None):
    if not isinstance(value, dict):
        raise RuntimeError("Vocabulary card payload was invalid.")

    normalized_word = clean_text(value.get("word"))
    stored_key = clean_text(value.get("key"))
    surface_word = clean_text(value.get("surface_word") or normalized_word or stored_key)
    identity_word = normalized_word or stored_key or surface_word
    if fallback_id and not vocab_card_id_is_valid(fallback_id):
        # A legacy filename must identify the same card on every read, even before its first save.
        fallback_id = hashlib.sha256(os.fsencode(fallback_id)).hexdigest()[:32]
    card = default_vocab_card(identity_word, surface_word, card_id=fallback_id, now_iso_fn=now_iso_fn)

    card["id"] = normalize_vocab_card_id(value.get("id"), fallback=card["id"])
    card["key"] = normalize_vocab_deck_key(card["word"] or identity_word)
    card["word"] = normalized_word or card["word"]
    card["surface_word"] = surface_word or card["surface_word"]
    card["contexts"] = normalize_vocab_context_items(value.get("contexts"), allow_empty=True, now_iso_fn=now_iso_fn)
    card["created_at"] = _clean_response_copy(value.get("created_at")) or card["created_at"]
    card["updated_at"] = _clean_response_copy(value.get("updated_at")) or card["created_at"]
    card["srs"] = normalize_vocab_srs_state(value.get("srs"), card["created_at"], now_iso_fn=now_iso_fn)
    card["review_history"] = normalize_vocab_review_history(
        value.get("review_history"),
        allow_empty=True,
        now_iso_fn=now_iso_fn,
    )

    try:
        saved_count = int(value.get("saved_count") or len(card["contexts"]) or 0)
    except (TypeError, ValueError):
        saved_count = len(card["contexts"])
    card["saved_count"] = max(saved_count, len(card["contexts"]))

    return card


def default_vocab_deck_store(now_iso_fn=None):
    now = (now_iso_fn or utc_now_iso)()
    return {
        "version": VOCAB_DECK_VERSION,
        "created_at": now,
        "updated_at": now,
        "cards": {},
    }


def vocab_deck_card_filename(card_id):
    return f"{normalize_vocab_card_id(card_id)}.json"


def vocab_deck_card_path(card_id, cards_dir=VOCAB_DECK_CARDS_DIR):
    return cards_dir / vocab_deck_card_filename(card_id)


def iter_vocab_deck_card_paths(cards_dir=VOCAB_DECK_CARDS_DIR):
    return sorted(cards_dir.glob("*.json"))


def read_vocab_deck_card_payload(path):
    try:
        payload = json.loads(read_stored_text(path))
    except (OSError, ValueError, RecursionError) as exc:
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}")
    return payload


def _stored_card_date(value):
    parsed = parse_iso_datetime(value)
    if value and parsed is None:
        raise ValueError("Invalid vocabulary date")
    return parsed


def _normalize_stored_vocab_card(payload, path, now_iso_fn):
    try:
        card = normalize_vocab_card(payload, fallback_id=path.stem, now_iso_fn=now_iso_fn)
        # A legacy card needs the same review version on every read until its first save.
        if not (_clean_response_copy(payload.get("updated_at")) or _clean_response_copy(payload.get("created_at"))):
            card["updated_at"] = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        # Summary dates must also be representable in the learner's time zone.
        _stored_card_date(card["created_at"]).astimezone()
        _stored_card_date(card["updated_at"])
        srs = card["srs"]
        due = _stored_card_date(srs["due_at"]) or utc_now()
        last_review = _stored_card_date(srs["last_reviewed_at"])
        for entry in card["review_history"]:
            _stored_card_date(entry["reviewed_at"])
            _stored_card_date(entry["due_at"])
        for context in card["contexts"]:
            _stored_card_date(context["saved_at"])
        if srs["status"] != "new" and not srs.get("fsrs") and last_review is None:
            # Legacy FSRS initialization needs to count back from the due date.
            interval = timedelta(days=max(1, srs["interval_days"]))
            if interval > due - datetime.min.replace(tzinfo=timezone.utc):
                raise RuntimeError("Vocabulary review interval was out of range.")
        return card
    except (RuntimeError, ValueError, TypeError, OverflowError, OSError) as exc:
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc


def load_vocab_deck_card_from_path(path, now_iso_fn=None):
    return _normalize_stored_vocab_card(read_vocab_deck_card_payload(path), path, now_iso_fn)


# The server serializes deck reads and writes under VOCAB_DECK_LOCK.
_card_cache = {}
_review_undo = {}


def clear_deck_session():
    _card_cache.clear()
    _review_undo.clear()


def _read_deck_card(path, now_iso_fn):
    try:
        signature = file_signature(path)
    except OSError as exc:
        raise RuntimeError(f"Saved vocabulary card file is invalid: {path.name}") from exc
    cached = _card_cache.get(path)
    if cached and cached[0] == signature:
        _, card, needs_id = cached
    else:
        payload = read_vocab_deck_card_payload(path)
        card = _normalize_stored_vocab_card(payload, path, now_iso_fn)
        needs_id = not vocab_card_id_is_valid(payload.get("id"))
        # Legacy entries with missing timestamps get their defaults from the caller's clock.
        contexts = payload.get("contexts")
        if (_clean_response_copy(payload.get("created_at"))
                and isinstance(contexts, list)
                and all(isinstance(c, dict) and _clean_response_copy(c.get("saved_at")) for c in contexts)
                and all(_clean_response_copy(r.get("reviewed_at")) for r in payload.get("review_history") or [])):
            _card_cache[path] = (signature, card, needs_id)

    # Callers may edit any part of the returned store.
    srs = card["srs"].copy()
    if "fsrs" in srs:
        srs["fsrs"] = srs["fsrs"].copy()
    return {
        **card,
        "srs": srs,
        "contexts": [c.copy() for c in card["contexts"]],
        "review_history": [r.copy() for r in card["review_history"]],
    }, needs_id


def save_vocab_deck_card(card, cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, *, path=None):
    normalized = normalize_vocab_card(card, now_iso_fn=now_iso_fn)
    cards_dir.mkdir(parents=True, exist_ok=True)
    if path is None:
        path = vocab_deck_card_path(normalized["id"], cards_dir=cards_dir)
    write_file_atomic(path, json.dumps(normalized, ensure_ascii=False, indent=2))
    return normalized


def backup_vocab_card_file(path):
    """Keep the original bytes once, before ID repair or FSRS migration."""
    backup_dir = path.parent.parent / "fsrs-backup-v1"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / path.name
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=backup_dir, suffix=".tmp", delete=False) as handle:
            handle.write(path.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
            temp_path = Path(handle.name)
        # Linking is atomic and cannot overwrite an earlier backup.
        try:
            os.link(temp_path, backup_path)
        except FileExistsError:
            pass
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def load_vocab_deck_store(cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, *, sources=None):
    cards = {}

    paths = iter_vocab_deck_card_paths(cards_dir=cards_dir)
    current_paths = set(paths)
    for stale_path in _card_cache.keys() - current_paths:
        _card_cache.pop(stale_path, None)
    for stale_path in _review_undo.keys() - current_paths:
        del _review_undo[stale_path]
    for path in paths:
        card, needs_id = _read_deck_card(path, now_iso_fn)

        key = card["key"]
        previous = cards.get(key)
        if previous and parse_iso_datetime(previous["updated_at"]) >= parse_iso_datetime(card["updated_at"]):
            continue

        cards[key] = card
        if sources is not None:
            sources[key] = (path, needs_id)

    if cards:
        # Stored cards already have both dates filled in and validated.
        created_at = min((card["created_at"] for card in cards.values()), key=parse_iso_datetime)
        updated_at = max((card["updated_at"] for card in cards.values()), key=parse_iso_datetime)
    else:
        created_at = updated_at = (now_iso_fn or utc_now_iso)()

    return {
        "version": VOCAB_DECK_VERSION,
        "created_at": created_at,
        "updated_at": updated_at,
        "cards": cards,
    }


def parse_iso_datetime(value, fallback=None):
    candidate = _clean_response_copy(value)
    if not candidate:
        return fallback

    try:
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return fallback

    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def vocab_card_due_at(card, utc_now_fn=None):
    return (
        parse_iso_datetime(card.get("srs", {}).get("due_at"))
        or parse_iso_datetime(card.get("created_at"))
        or (utc_now_fn or utc_now)()
    )


def vocab_card_bucket(card):
    status = card.get("srs", {}).get("status")
    if status == "new":
        return "new"
    if status in {"learning", "relearning"}:
        return "learning"
    return "review"


def vocab_card_is_due(card, now=None, utc_now_fn=None):
    current_time = now or (utc_now_fn or utc_now)()
    return vocab_card_due_at(card, utc_now_fn=utc_now_fn) <= current_time


def merge_vocab_contexts(existing_contexts, incoming_context, now_iso_fn=None):
    contexts = normalize_vocab_context_items(existing_contexts, allow_empty=True, now_iso_fn=now_iso_fn)
    incoming = normalize_vocab_context_items([incoming_context], allow_empty=True, now_iso_fn=now_iso_fn)
    if incoming:
        latest = incoming[0]
        key = vocab_context_key(latest["context"], latest["source_title"])
        for index, item in enumerate(contexts):
            if vocab_context_key(item["context"], item["source_title"]) == key:
                latest = merge_vocab_context_item(contexts.pop(index), latest, now_iso_fn=now_iso_fn)
                break
        contexts.insert(0, latest)
    contexts.sort(key=lambda item: item["saved_at"], reverse=True)
    return contexts[:VOCAB_CONTEXT_LIMIT]


def find_vocab_card_for_surface_context(cards, selected_word, surface_word, context, now_iso_fn=None):
    normalized_selected_word = clean_text(selected_word).casefold()
    normalized_surface_word = clean_text(surface_word).casefold()
    normalized_context = clean_text(context).casefold()
    if not normalized_context:
        return None

    surface_candidates = {
        value
        for value in (normalized_selected_word, normalized_surface_word)
        if value
    }
    if not surface_candidates:
        return None

    for card in cards:
        normalized_card = normalize_vocab_card(card, now_iso_fn=now_iso_fn)
        if clean_text(normalized_card.get("word")).casefold() in surface_candidates:
            return normalized_card
        if clean_text(normalized_card.get("surface_word")).casefold() in surface_candidates:
            for item in normalized_card.get("contexts") or []:
                if clean_text(item.get("context")).casefold() == normalized_context:
                    return normalized_card
        for item in normalized_card.get("contexts") or []:
            context_surface = clean_text(item.get("surface_word")).casefold()
            if (
                clean_text(item.get("context")).casefold() == normalized_context
                and context_surface in surface_candidates
            ):
                return normalized_card

    return None


def serialize_vocab_card(card, utc_now_fn=None):
    return _serialize_normalized_card(normalize_vocab_card(card), utc_now_fn=utc_now_fn)


def _serialize_normalized_card(normalized, utc_now_fn=None, *, include_review_delays=True):
    now = (utc_now_fn or utc_now)()
    review_delays = vocab_fsrs.review_delays_seconds(normalized, now) if include_review_delays else {}
    return {
        "id": normalized["id"],
        "key": normalized["key"],
        "word": normalized["word"],
        "surface_word": normalized["surface_word"],
        "contexts": [dict(context) for context in normalized["contexts"]],
        "saved_count": normalized["saved_count"],
        "created_at": normalized["created_at"],
        "updated_at": normalized["updated_at"],
        "bucket": vocab_card_bucket(normalized),
        "is_due": vocab_card_is_due(normalized, now=now, utc_now_fn=utc_now_fn),
        "srs": normalized["srs"],
        "review_delays_seconds": review_delays,
    }


def vocab_card_sort_key(card, utc_now_fn=None):
    due = vocab_card_due_at(card, utc_now_fn=utc_now_fn)
    return (
        0 if due <= (utc_now_fn or utc_now)() else 1,
        vocab_card_bucket(card),
        due.isoformat(),
        card.get("word", "").casefold(),
    )


def vocab_card_added_on(card):
    """The calendar day a card was saved on, or None if unknown.

    Cards are stamped in UTC, but a day means a day on somebody's wall
    clock, so the stamp is read back in the local timezone of the process
    serving it - the same clock the stats module counts days by, which
    keeps the vocab warning and the daily goal agreeing about when today
    began. Sprechly runs its server beside its browser, so that is the
    reader's own timezone; hosting the two in different zones would slide
    the boundary by the offset between them.
    """
    created_at = parse_iso_datetime(card.get("created_at"))
    if created_at is None:
        return None
    return created_at.astimezone().date()


def build_vocab_deck_summary(cards, utc_now_fn=None):
    now = (utc_now_fn or utc_now)()
    today = now.astimezone().date()
    next_due = None
    summary = {
        "counted_on": today.isoformat(),
        "total": 0,
        "due": 0,
        "new": 0,
        "learning": 0,
        "review": 0,
        "added_today": 0,
    }

    for card in cards:
        summary["total"] += 1
        bucket = vocab_card_bucket(card)
        if bucket in summary:
            summary[bucket] += 1
        due_at = vocab_card_due_at(card, utc_now_fn=utc_now_fn)
        if due_at <= now:
            summary["due"] += 1
        elif next_due is None or due_at < next_due:
            next_due = due_at
        if vocab_card_added_on(card) == today:
            summary["added_today"] += 1

    summary["next_due_at"] = next_due.isoformat() if next_due else ""
    return summary


def vocab_card_matches_pattern(card, pattern):
    haystack = [
        card.get("word"),
        card.get("surface_word"),
    ]
    for context in card.get("contexts") or []:
        haystack.append(context.get("context"))
        haystack.append(context.get("source_title"))
        haystack.append(context.get("meaning_markdown"))

    # split handles runs of whitespace in long Markdown meanings without a regex per word.
    return bool(pattern.search(" ".join(" ".join(str(value or "").split()) for value in haystack)))


def vocab_card_in_bucket(card, bucket, now=None, utc_now_fn=None):
    if bucket == "all":
        return True
    if bucket == "due":
        return vocab_card_is_due(card, now=now, utc_now_fn=utc_now_fn)
    return vocab_card_bucket(card) == bucket


def _vocab_card_results(cards_dir, now_iso_fn, utc_now_fn, *, bucket, query="", limit=None, include_review_delays=True):
    store = load_vocab_deck_store(cards_dir=cards_dir, now_iso_fn=now_iso_fn)
    cards = store["cards"].values()
    now = (utc_now_fn or utc_now)()

    # A card can become due mid-request. Keep the summary, queue and labels in sync.
    def request_time():
        return now

    pattern = german_search_pattern(query) if query else None
    visible = [] if limit == 0 else [
        card for card in cards
        if vocab_card_in_bucket(card, bucket, now=now, utc_now_fn=request_time)
        and (not pattern or vocab_card_matches_pattern(card, pattern))
    ]
    visible.sort(key=lambda card: vocab_card_sort_key(card, utc_now_fn=request_time))
    if limit is not None:
        del visible[limit:]

    return {
        "summary": build_vocab_deck_summary(cards, utc_now_fn=request_time),
        "cards": [
            _serialize_normalized_card(card, utc_now_fn=request_time, include_review_delays=include_review_delays)
            for card in visible
        ],
        "updated_at": store.get("updated_at") or (now_iso_fn or utc_now_iso)(),
    }


def list_vocab_cards(query="", bucket="all", cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, utc_now_fn=None,
                     *, include_review_delays=True, summary_only=False):
    normalized_bucket = clean_text(bucket).lower() or "all"
    if normalized_bucket not in VOCAB_BROWSE_BUCKETS:
        raise RuntimeError("Vocabulary filter must be one of all, due, new, learning, or review.")

    result = _vocab_card_results(
        cards_dir, now_iso_fn, utc_now_fn,
        bucket=normalized_bucket, query=query, include_review_delays=include_review_delays,
        limit=0 if summary_only else None,
    )
    return {**result, "query": clean_text(query), "bucket": normalized_bucket}


def due_vocab_cards(limit=20, cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, utc_now_fn=None):
    requested_limit = clean_text(limit).lower()
    if requested_limit == "all":
        max_cards = None
    else:
        try:
            max_cards = max(1, min(int(limit), 100))
        except (TypeError, ValueError):
            max_cards = 20

    result = _vocab_card_results(cards_dir, now_iso_fn, utc_now_fn, bucket="due", limit=max_cards)
    return {**result, "limit": max_cards if max_cards is not None else len(result["cards"])}


def save_vocab_card(
    word,
    surface_word,
    context,
    *args,
    source_title="",
    meaning_markdown="",
    cards_dir=VOCAB_DECK_CARDS_DIR,
    now_iso_fn=None,
    utc_now_fn=None,
    context_hidden=False,
    source_slug="",
    source_meaning_key="",
):
    positional_values = args
    if positional_values and isinstance(positional_values[0], bool):
        if context_hidden is not False:
            raise TypeError("save_vocab_card() got multiple values for argument 'context_hidden'")
        context_hidden = positional_values[0]
        positional_values = positional_values[1:]

    fields = [
        ("source_title", source_title, ""),
        ("meaning_markdown", meaning_markdown, ""),
        ("cards_dir", cards_dir, VOCAB_DECK_CARDS_DIR),
        ("now_iso_fn", now_iso_fn, None),
        ("utc_now_fn", utc_now_fn, None),
    ]
    if len(positional_values) > len(fields):
        raise TypeError("save_vocab_card() received too many positional arguments")
    for index, value in enumerate(positional_values):
        name, current_value, default_value = fields[index]
        if current_value != default_value:
            raise TypeError(f"save_vocab_card() got multiple values for argument '{name}'")
        if name == "source_title":
            source_title = value
        elif name == "meaning_markdown":
            meaning_markdown = value
        elif name == "cards_dir":
            cards_dir = value
        elif name == "now_iso_fn":
            now_iso_fn = value
        elif name == "utc_now_fn":
            utc_now_fn = value

    selected_word = clean_text(word)
    normalized_surface_word = clean_text(surface_word) or selected_word
    normalized_context = clean_text(context)
    normalized_source_title = clean_text(source_title)
    normalized_meaning_markdown = without_empty_sentence_translation(clean_multiline_text(meaning_markdown))
    if not selected_word:
        raise RuntimeError("Vocabulary word is required.")
    if not normalized_context and not (context_hidden and normalized_meaning_markdown):
        raise RuntimeError("Vocabulary context is required.")

    explicit_lemma = lemma_from_meaning_markdown(normalized_meaning_markdown)
    incoming_context = {
        "context": normalized_context,
        "source_title": normalized_source_title,
        "source_slug": source_slug,
        "source_meaning_key": source_meaning_key,
        "meaning_markdown": normalized_meaning_markdown,
        "surface_word": normalized_surface_word,
        "context_hidden": bool(context_hidden),
        "saved_at": (now_iso_fn or utc_now_iso)(),
    }

    sources = {}
    store = load_vocab_deck_store(cards_dir=cards_dir, now_iso_fn=now_iso_fn, sources=sources)
    matched_card = None
    if explicit_lemma:
        normalized_word = explicit_lemma
    else:
        matched_card = find_vocab_card_for_surface_context(
            store["cards"].values(),
            selected_word,
            normalized_surface_word,
            normalized_context,
            now_iso_fn=now_iso_fn,
        )
        normalized_word = clean_text(matched_card.get("word")) if matched_card else selected_word
    key = normalize_vocab_deck_key(normalized_word)
    existing_card = store["cards"].get(key) or matched_card or default_vocab_card(
        normalized_word,
        normalized_surface_word,
        now_iso_fn=now_iso_fn,
    )
    card = normalize_vocab_card(existing_card, now_iso_fn=now_iso_fn)
    card["word"] = normalized_word
    card["surface_word"] = card["surface_word"] or normalized_surface_word
    card["contexts"] = merge_vocab_contexts(card["contexts"], incoming_context, now_iso_fn=now_iso_fn)
    card["saved_count"] = max(int(card.get("saved_count") or 0) + 1, len(card["contexts"]))
    card["updated_at"] = (now_iso_fn or utc_now_iso)()
    path, needs_id = sources.get(key, (None, False))
    if needs_id:
        backup_vocab_card_file(path)
    saved_card = save_vocab_deck_card(card, cards_dir=cards_dir, now_iso_fn=now_iso_fn, path=path)
    store["cards"][key] = saved_card

    return {
        "card": _serialize_normalized_card(saved_card, utc_now_fn=utc_now_fn),
        "summary": build_vocab_deck_summary(store["cards"].values(), utc_now_fn=utc_now_fn),
    }


def schedule_reviewed_vocab_card(card, rating, now_iso_fn=None, utc_now_fn=None):
    normalized = normalize_vocab_card(card, now_iso_fn=now_iso_fn)
    normalized_rating = clean_text(rating).lower()
    if normalized_rating not in VOCAB_REVIEW_RATINGS:
        raise RuntimeError("Vocabulary rating must be one of again, hard, good, or easy.")

    now = (utc_now_fn or utc_now)()
    now_iso = now.isoformat()
    srs = normalize_vocab_srs_state(normalized.get("srs"), normalized["created_at"], now_iso_fn=now_iso_fn)
    previous_status = srs["status"]
    next_schedule = vocab_fsrs.schedule_card(normalized, normalized_rating, now)

    if normalized_rating == "again" and previous_status == "review":
        srs["lapse_count"] = int(srs.get("lapse_count") or 0) + 1

    srs.update(
        {
            **next_schedule,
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
        "to_status": srs["status"],
        "due_at": srs["due_at"],
        "interval_days": srs["interval_days"],
    }
    normalized["review_history"] = [history_entry] + normalize_vocab_review_history(
        normalized.get("review_history"),
        allow_empty=True,
        now_iso_fn=now_iso_fn,
    )
    return normalized


def submit_vocab_review(card_key, rating="", cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, utc_now_fn=None,
                        *, undo_token=None, expected_updated_at=None):
    normalized_key = normalize_vocab_deck_key(card_key)
    sources = {}
    store = load_vocab_deck_store(cards_dir=cards_dir, now_iso_fn=now_iso_fn, sources=sources)
    card = store["cards"].get(normalized_key)
    if expected_updated_at is not None and (not card or card["updated_at"] != expected_updated_at):
        return None
    if not card:
        raise RuntimeError("Vocabulary card not found.")
    path, needs_id = sources[normalized_key]
    if undo_token is not None:
        undo = _review_undo.get(path)
        if (rating or not undo or undo_token != undo["token"] or card["id"] != undo["id"]
                or card["srs"] != undo["rated_srs"] or card["review_history"][:1] != [undo["entry"]]):
            raise RuntimeError("That rating can no longer be undone.")
        # Keep any examples added since the rating, even from another tab.
        updated_card = {
            **card, "srs": undo["previous_srs"], "review_history": card["review_history"][1:],
            "updated_at": (utc_now_fn or utc_now)().isoformat(),
        }
    else:
        updated_card = schedule_reviewed_vocab_card(card, rating, now_iso_fn=now_iso_fn, utc_now_fn=utc_now_fn)
        if needs_id or not card["srs"].get("fsrs"):
            backup_vocab_card_file(path)
    saved_card = save_vocab_deck_card(updated_card, cards_dir=cards_dir, now_iso_fn=now_iso_fn, path=path)
    store["cards"][normalized_key] = saved_card

    if undo_token is None:
        _review_undo[path] = {
            "token": uuid.uuid4().hex, "id": saved_card["id"], "previous_srs": card["srs"],
            "rated_srs": saved_card["srs"], "entry": saved_card["review_history"][0],
        }
    else:
        del _review_undo[path]
    return {
        "undo_token": _review_undo[path]["token"] if undo_token is None else None,
        "card": _serialize_normalized_card(saved_card, utc_now_fn=utc_now_fn),
        "summary": build_vocab_deck_summary(store["cards"].values(), utc_now_fn=utc_now_fn),
    }


def delete_vocab_card(card_key, cards_dir=VOCAB_DECK_CARDS_DIR, now_iso_fn=None, utc_now_fn=None):
    if not clean_text(card_key):
        raise RuntimeError("Choose a vocabulary card to delete.")
    normalized_key = normalize_vocab_deck_key(card_key)

    matching_cards = []
    matching_paths = []
    for path in iter_vocab_deck_card_paths(cards_dir=cards_dir):
        card, _ = _read_deck_card(path, now_iso_fn)
        if card["key"] == normalized_key:
            matching_cards.append(card)
            matching_paths.append(path)

    if not matching_paths:
        raise RuntimeError("Vocabulary card not found.")

    normalized = max(
        matching_cards,
        key=lambda card: parse_iso_datetime(
            card.get("updated_at"),
            fallback=parse_iso_datetime(card.get("created_at"), fallback=utc_now()),
        ) or utc_now(),
    )

    for path in matching_paths:
        try:
            retry_while_in_use(lambda: path.unlink(missing_ok=True))
        except OSError as exc:
            raise RuntimeError("Could not delete vocabulary card.") from exc

    remaining_store = load_vocab_deck_store(cards_dir=cards_dir, now_iso_fn=now_iso_fn)
    return {
        "ok": True,
        "key": normalized_key,
        "card": _serialize_normalized_card(normalized, utc_now_fn=utc_now_fn),
        "summary": build_vocab_deck_summary(remaining_store["cards"].values(), utc_now_fn=utc_now_fn),
    }
