import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from sprechly.log_receipts import receipt_fields

from sprechly.config import (
    DEFAULT_VOICE_INSTRUCTIONS,
    DEFAULT_VOICE_NAME,
    LIBRARY_DIR,
    SPEECH_FORMAT,
    SUPPORTED_VOICE_OPTIONS,
)
from sprechly.text_processing import (
    clean_instructions,
    clean_multiline_text,
    clean_text,
    normalize_speaker_slot,
    normalize_translation_text,
    slugify_title,
)
from sprechly.speech_words import clear_resolved_speech_marks, resolve_speech_words, speech_script_for_item


LIBRARY_TAG_KEY_RE = re.compile(r"[_\W]+", re.UNICODE)
LIBRARY_WORD_RE = re.compile(r"[^\W_]+(?:[’'][^\W_]+)?", re.UNICODE)
LIBRARY_FORMAT_LABELS = {
    "conversation": "Conversation",
    "podcast": "Podcast",
    "grammar": "Grammar",
    "news": "News",
    "story": "Story",
    "interview": "Interview",
}


def saved_item_dir(slug, library_dir=LIBRARY_DIR):
    return library_dir / slug


def saved_item_path(slug, library_dir=LIBRARY_DIR):
    return saved_item_dir(slug, library_dir=library_dir) / "item.json"


def saved_item_audio_dir(slug, library_dir=LIBRARY_DIR):
    return saved_item_dir(slug, library_dir=library_dir) / "audio"


def saved_item_audio_filename(index, speech_format=SPEECH_FORMAT):
    return f"{index:03d}.{speech_format}"


def saved_item_audio_path(slug, filename, library_dir=LIBRARY_DIR):
    return saved_item_audio_dir(slug, library_dir=library_dir) / filename


def saved_item_audio_url(slug, filename):
    return f"/library/{quote(slug)}/audio/{quote(filename)}"


def saved_item_video_url(slug, filename):
    return f"/library/{quote(slug)}/video/{quote(filename)}"


def store_saved_item_video(slug, source_path, library_dir=LIBRARY_DIR):
    source_path = Path(source_path)
    extension = source_path.suffix.lower()
    if extension not in {".mp4", ".webm"}:
        raise ValueError("Unsupported downloaded video format.")
    filename = f"source{extension}"
    destination = saved_item_dir(slug, library_dir=library_dir) / "video" / filename
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(source_path, destination)
    except OSError:
        destination.unlink(missing_ok=True)
        raise
    return saved_item_video_url(slug, filename)


def saved_item_exists(slug, library_dir=LIBRARY_DIR):
    return saved_item_dir(slug, library_dir=library_dir).exists()


def audio_storage_path_from_url(audio_url, library_dir=LIBRARY_DIR):
    parsed = urlparse(clean_text(audio_url))
    parsed_path = unquote(parsed.path or "")
    if not parsed_path:
        return None

    segments = [segment for segment in parsed_path.split("/") if segment]
    if len(segments) == 4 and segments[0] == "library" and segments[2] == "audio":
        slug = clean_text(segments[1])
        filename = segments[3]
        if (
            not slug
            or slug in {".", ".."}
            or "/" in slug
            or "\\" in slug
            or ":" in slug
            or not filename
            or filename in {".", ".."}
            or "/" in filename
            or "\\" in filename
            or ":" in filename
        ):
            return None
        return saved_item_audio_path(slug, filename, library_dir=library_dir)

    return None


def saved_item_audio_version(audio_url, library_dir=LIBRARY_DIR):
    audio_path = audio_storage_path_from_url(audio_url, library_dir=library_dir)
    if audio_path is None:
        return ""
    try:
        stat = audio_path.stat()
    except OSError:
        return ""
    # The inode catches a file replaced by rename or copy even when it keeps
    # the same size and an equal or preserved modification time.
    return f"{stat.st_mtime_ns:x}-{stat.st_size:x}-{stat.st_ino:x}"


def attach_saved_item_audio_versions(item, library_dir=LIBRARY_DIR):
    # Versions each line's audio by its file, so item edits that leave the
    # audio alone keep its URL stable. Library media is served no-store, so
    # this is about the player's src and range cache, not the HTTP cache.
    versions = {}
    for line in item.get("lines") or []:
        audio_url = line.get("audio_url")
        if audio_url not in versions:
            versions[audio_url] = saved_item_audio_version(audio_url, library_dir=library_dir)
        version = versions[audio_url]
        if version:
            line["audio_version"] = version
        else:
            line.pop("audio_version", None)
    return item


def validated_saved_delete_slug(slug):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Choose a saved practice to delete.")
    if candidate in {".", ".."} or "/" in candidate or "\\" in candidate:
        raise RuntimeError("Saved practice slug is invalid.")
    return candidate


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


def build_library_tag_catalog(items):
    catalog = {}
    for item in items:
        for tag in normalize_library_tags(item.get("tags")):
            key = library_tag_key(tag)
            if key and key not in catalog:
                catalog[key] = tag
    return catalog


def canonicalize_library_tags(value, catalog=None):
    raw_tags = normalize_library_tags(value)
    catalog_map = dict(catalog) if catalog is not None else {}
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


def coerce_non_negative_float_default(value, default=0.0):
    try:
        return max(0.0, float(value))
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


def count_german_words(text):
    return len(LIBRARY_WORD_RE.findall(clean_text(text)))


def saved_item_word_count(lines):
    if not isinstance(lines, list):
        return 0
    return sum(count_german_words(line.get("german")) for line in lines if isinstance(line, dict))


def normalize_library_voice_name(
    voice,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
):
    candidate = clean_text(voice).lower()
    if candidate in supported_voice_options:
        return candidate
    return default_voice


def resolve_library_voice_instructions(instructions=None, default_instructions=DEFAULT_VOICE_INSTRUCTIONS):
    candidate = clean_instructions(instructions)
    return candidate or default_instructions


def default_utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def normalize_saved_item_scalar_metadata(
    raw,
    slug_hint="",
    now_iso_fn=None,
    normalize_voice_name_fn=None,
    normalize_secondary_voice_name_fn=None,
    resolve_voice_instructions_fn=None,
):
    payload = raw if isinstance(raw, dict) else {}
    now_iso = now_iso_fn or default_utc_now_iso
    normalize_voice = normalize_voice_name_fn or normalize_library_voice_name
    normalize_secondary = normalize_secondary_voice_name_fn or normalize_secondary_voice_name
    resolve_instructions = resolve_voice_instructions_fn or resolve_library_voice_instructions

    slug = clean_text(payload.get("slug")) or clean_text(slug_hint) or slugify_title(payload.get("title"))
    title = clean_text(payload.get("title")) or slug.replace("-", " ").strip() or "Practice"
    source_type = clean_text(payload.get("source_type")) or "manual"
    created_at = clean_text(payload.get("created_at")) or now_iso()
    updated_at = clean_text(payload.get("updated_at")) or created_at
    primary_voice = normalize_voice(payload.get("voice") or DEFAULT_VOICE_NAME)
    conversation_enabled = coerce_bool_default(payload.get("conversation_enabled"), False)

    return {
        "slug": slug,
        "title": title,
        "source_type": source_type,
        "source": clean_text(payload.get("source")),
        "favorite": coerce_bool_default(payload.get("favorite"), False),
        "voice": primary_voice,
        "secondary_voice": normalize_secondary(payload.get("secondary_voice"), primary_voice)
        if conversation_enabled else "",
        "conversation_enabled": conversation_enabled,
        "prompt": resolve_instructions(payload.get("prompt")),
        "created_at": created_at,
        "updated_at": updated_at,
        "last_practiced_at": clean_text(payload.get("last_practiced_at")),
        "practice_count": coerce_non_negative_int_default(payload.get("practice_count"), 0),
        "practice_seconds": coerce_non_negative_int_default(payload.get("practice_seconds"), 0),
        "content": clean_multiline_text(payload.get("content")),
    }


def normalize_saved_item(
    payload,
    slug_hint="",
    tag_catalog=None,
    now_iso_fn=None,
    normalize_voice_name_fn=None,
    normalize_secondary_voice_name_fn=None,
    resolve_voice_instructions_fn=None,
    normalize_line_speech_meanings_fn=None,
    *,
    summary_only=False,
):
    raw = payload if isinstance(payload, dict) else {}
    lines = raw.get("lines")
    if not isinstance(lines, list):
        lines = []
    normalize_meanings = normalize_line_speech_meanings_fn or normalize_line_speech_meanings
    resolve_words = not summary_only or any(isinstance(line, dict) and line.get("speech_marks") for line in lines)
    if summary_only:
        # A listing needs the transcript for counts, but never its playback timings.
        fields = ("id", "german", "audio_url", "voice", "speaker_slot")
        if resolve_words:
            fields += ("speech_marks", "speech_meanings")
        lines = [{key: line[key] for key in fields if key in line} for line in lines if isinstance(line, dict)]

    metadata = normalize_saved_item_scalar_metadata(
        raw,
        slug_hint=slug_hint,
        now_iso_fn=now_iso_fn,
        normalize_voice_name_fn=normalize_voice_name_fn,
        normalize_secondary_voice_name_fn=normalize_secondary_voice_name_fn,
        resolve_voice_instructions_fn=resolve_voice_instructions_fn,
    )
    content = metadata["content"]
    if not content and lines and resolve_words:
        content = saved_item_content_fallback(
            lines,
            source_type=metadata["source_type"],
            conversation_enabled=metadata["conversation_enabled"],
        )

    normalized_lines = normalize_saved_item_lines(
        lines,
        default_voice=metadata["voice"],
        preserve_german_format=metadata["source_type"] == "speech",
        normalize_voice_name_fn=normalize_voice_name_fn,
        normalize_line_speech_meanings_fn=normalize_meanings,
    )
    speaker_voices = normalize_saved_item_speaker_voices(
        raw.get("speaker_voices"),
        normalize_voice_name_fn=normalize_voice_name_fn,
    )
    has_audio = any(clean_text(line.get("audio_url")) for line in normalized_lines)
    computed_word_count = saved_item_word_count(normalized_lines)

    merged_tags = merge_library_tags(
        tags=raw.get("tags"),
        topics=raw.get("topics"),
        format_label=raw.get("format_label"),
        format_key=raw.get("format_key"),
        legacy_type=raw.get("type"),
    )
    tags = (
        canonicalize_library_tags(merged_tags, catalog=tag_catalog)
        if tag_catalog is not None
        else merged_tags
    )

    normalized_item = {
        "slug": metadata["slug"],
        "title": metadata["title"],
        "source_type": metadata["source_type"],
        "source": metadata["source"],
        "tags": tags,
        "favorite": metadata["favorite"],
        "voice": metadata["voice"],
        "secondary_voice": metadata["secondary_voice"],
        "conversation_enabled": metadata["conversation_enabled"],
        "prompt": metadata["prompt"],
        "created_at": metadata["created_at"],
        "updated_at": metadata["updated_at"],
        "last_practiced_at": metadata["last_practiced_at"],
        "practice_count": metadata["practice_count"],
        "practice_seconds": metadata["practice_seconds"],
        **receipt_fields(raw),
        "line_count": coerce_non_negative_int_default(raw.get("line_count"), len(normalized_lines)),
        "word_count": computed_word_count
        if normalized_lines else coerce_non_negative_int_default(raw.get("word_count"), 0),
        "has_audio": has_audio,
        "content": content,
        "lines": normalized_lines,
    }
    audio_provider = clean_text(raw.get("audio_provider"))
    if audio_provider:
        normalized_item["audio_provider"] = audio_provider
    source_kind = clean_text(raw.get("source_kind"))
    if source_kind:
        normalized_item["source_kind"] = source_kind
    youtube_video_id = clean_text(raw.get("youtube_video_id"))
    if youtube_video_id:
        normalized_item["youtube_video_id"] = youtube_video_id
    youtube_url = clean_text(raw.get("youtube_url"))
    if youtube_url:
        normalized_item["youtube_url"] = youtube_url
    for field in ("video_url", "video_download_error"):
        value = clean_text(raw.get(field))
        if value:
            normalized_item[field] = value
    transcript_language_code = clean_text(raw.get("transcript_language_code"))
    if transcript_language_code:
        normalized_item["transcript_language_code"] = transcript_language_code
    transcript_kind = clean_text(raw.get("transcript_kind"))
    if transcript_kind:
        normalized_item["transcript_kind"] = transcript_kind
    english_transcript_kind = clean_text(raw.get("english_transcript_kind"))
    if english_transcript_kind:
        normalized_item["english_transcript_kind"] = english_transcript_kind
    if speaker_voices:
        normalized_item["speaker_voices"] = speaker_voices
    # Audio made from a Tagebuch entry is stored like any practice but is
    # kept out of the library; the day it belongs to marks it.
    tagebuch_date = clean_text(raw.get("tagebuch_date"))
    if tagebuch_date:
        normalized_item["tagebuch_date"] = tagebuch_date
    normalized_item["pending_meaning_count"] = 0
    if resolve_words:
        word_state = resolve_speech_words(normalized_lines, script=speech_script_for_item(normalized_item))
        normalized_item["pending_meaning_count"] = len(word_state["pending"])
        if not summary_only:
            normalized_item["speech_word_state"] = word_state
    return normalized_item


def saved_item_content_fallback(lines, source_type="", conversation_enabled=False):
    if not isinstance(lines, list):
        return ""

    is_speech = clean_text(source_type) == "speech"
    include_speakers = coerce_bool_default(conversation_enabled, False)
    fallback_lines = []
    for line in lines:
        if not isinstance(line, dict):
            continue
        german = clean_multiline_text(line.get("german")) if is_speech else clean_text(line.get("german"))
        if not german:
            continue
        speaker_name = clean_text(line.get("speaker_name"))
        if include_speakers and speaker_name:
            fallback_lines.append(f"{speaker_name}: {german}")
        else:
            fallback_lines.append(german)
    return "\n".join(fallback_lines)


def normalize_secondary_voice_name(
    secondary_voice,
    primary_voice=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
):
    voice_options = list(supported_voice_options or [])
    selected_primary = clean_text(primary_voice).lower()
    if selected_primary not in voice_options:
        selected_primary = default_voice

    candidate = clean_text(secondary_voice).lower()
    if candidate in voice_options and candidate != selected_primary:
        return candidate
    for option in voice_options:
        if option != selected_primary:
            return option
    return selected_primary


def normalize_saved_item_speaker_voices(items, normalize_voice_name_fn=None):
    if not isinstance(items, list):
        return []

    normalize_voice = normalize_voice_name_fn or normalize_library_voice_name
    normalized = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = clean_text(item.get("name") or item.get("speaker_name"))
        raw_voice = clean_text(item.get("voice")).lower()
        voice = normalize_voice(raw_voice) if raw_voice else ""
        if not name and not voice:
            continue
        speaker = {}
        if name:
            speaker["name"] = name
        if voice:
            speaker["voice"] = voice
        normalized.append(speaker)
    return normalized


def normalize_line_speech_meanings(
    items,
    normalize_vocab_lemma_fn=None,
    lemma_from_meaning_markdown_fn=None,
    clean_response_copy_fn=None,
    utc_now_iso_fn=None,
):
    if not isinstance(items, list):
        return []

    normalize_lemma = normalize_vocab_lemma_fn or clean_text
    lemma_from_markdown = lemma_from_meaning_markdown_fn or (lambda value: "")
    clean_copy = clean_response_copy_fn or (lambda value: str(value or "").strip())
    now_iso = utc_now_iso_fn or (lambda: "")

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
        lemma = normalize_lemma(item.get("lemma")) or lemma_from_markdown(meaning_markdown)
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
                "updated_at": clean_copy(item.get("updated_at")) or now_iso(),
            }
        )

    meanings.sort(key=lambda item: (item.get("updated_at") or "", item.get("key") or ""), reverse=True)
    return meanings


def normalize_line_speech_marks(items, utc_now_iso_fn=None):
    if not isinstance(items, list):
        return []

    now_iso = utc_now_iso_fn or (lambda: "")
    marks = []
    seen = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        key = clean_text(item.get("key"))
        context = clean_text(item.get("context"))
        if not key or not context:
            continue
        dedupe_key = key.casefold()
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        word = clean_text(item.get("word"))
        marks.append(
            {
                "key": key,
                "token_index": clean_text(item.get("token_index")),
                "occurrence_index": clean_text(item.get("occurrence_index")),
                "word": word,
                "surface_word": clean_text(item.get("surface_word")) or word,
                "context": context,
                "marked_at": clean_text(item.get("marked_at")) or now_iso(),
            }
        )

    marks.sort(key=lambda item: (item.get("marked_at") or "", item.get("key") or ""), reverse=True)
    return marks


def normalize_line_word_timings(items):
    if not isinstance(items, list):
        return []

    timings = []
    seen = set()
    for fallback_index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        word_index = coerce_non_negative_int_default(item.get("word_index"), fallback_index)
        if word_index in seen:
            continue
        start = coerce_non_negative_float_default(item.get("start"), 0.0)
        end = coerce_non_negative_float_default(item.get("end"), start)
        if end < start:
            end = start
        timing = {
            "word_index": word_index,
            "start": round(start, 3),
            "end": round(end, 3),
        }
        word = clean_text(item.get("word"))
        if word:
            timing["word"] = word
        timings.append(timing)
        seen.add(word_index)
    timings.sort(key=lambda item: item["word_index"])
    return timings


def normalize_line_english_snippets(items):
    if not isinstance(items, list):
        return []

    snippets = []
    for item in items:
        if not isinstance(item, dict):
            continue
        text = clean_text(item.get("text"))
        if not text:
            continue
        start = coerce_non_negative_float_default(item.get("start"), 0.0)
        end = coerce_non_negative_float_default(item.get("end"), start)
        if end < start:
            end = start
        snippets.append({"start": round(start, 3), "end": round(end, 3), "text": text})
    snippets.sort(key=lambda item: item["start"])
    return snippets


def normalize_line_speech_conversation_turns(items):
    if not isinstance(items, list):
        return []

    turns = []
    for item in items:
        if not isinstance(item, dict):
            continue
        start_char_index = coerce_non_negative_int_default(item.get("start_char_index"), 0)
        end_char_index = coerce_non_negative_int_default(item.get("end_char_index"), 0)
        start_word_index = coerce_non_negative_int_default(item.get("start_word_index"), 0)
        end_word_index = coerce_non_negative_int_default(item.get("end_word_index"), 0)
        if end_char_index <= start_char_index or end_word_index <= start_word_index:
            continue
        turn = {
            "start_char_index": start_char_index,
            "end_char_index": end_char_index,
            "start_word_index": start_word_index,
            "end_word_index": end_word_index,
        }
        speaker_slot = normalize_speaker_slot(item.get("speaker_slot"))
        if speaker_slot is not None:
            turn["speaker_slot"] = speaker_slot
        speaker_name = clean_text(item.get("speaker_name") or item.get("speaker"))
        if speaker_name:
            turn["speaker_name"] = speaker_name
        turns.append(turn)
    turns.sort(key=lambda item: (item["start_char_index"], item["end_char_index"]))
    return turns


def normalize_saved_item_lines(
    lines,
    default_voice=None,
    preserve_german_format=False,
    normalize_voice_name_fn=None,
    normalize_line_speech_meanings_fn=None,
):
    normalize_voice = normalize_voice_name_fn or normalize_library_voice_name

    normalized_lines = []
    for index, line in enumerate(lines or [], start=1):
        if not isinstance(line, dict):
            continue

        german = clean_multiline_text(line.get("german")) if preserve_german_format else clean_text(line.get("german"))
        normalized_line = {
            "id": coerce_non_negative_int_default(line.get("id"), index),
            "german": german,
            "english": normalize_translation_text(line.get("english")),
            "audio_url": clean_text(line.get("audio_url")),
            "voice": normalize_voice(line.get("voice") or default_voice),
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
        audio_filename = clean_text(line.get("audio_filename"))
        if audio_filename:
            normalized_line["audio_filename"] = audio_filename
        if any(key in line for key in ("audio_start", "audio_end", "audio_duration")):
            audio_start = coerce_non_negative_float_default(line.get("audio_start"), 0.0)
            audio_end = coerce_non_negative_float_default(line.get("audio_end"), audio_start)
            if audio_end < audio_start:
                audio_end = audio_start
            normalized_line["audio_start"] = round(audio_start, 3)
            normalized_line["audio_end"] = round(audio_end, 3)
            normalized_line["audio_duration"] = round(
                coerce_non_negative_float_default(line.get("audio_duration"), audio_end - audio_start),
                3,
            )
        word_timings = normalize_line_word_timings(line.get("word_timings"))
        if word_timings:
            normalized_line["word_timings"] = word_timings
        english_snippets = normalize_line_english_snippets(line.get("english_snippets"))
        if english_snippets:
            normalized_line["english_snippets"] = english_snippets
        speech_conversation_turns = normalize_line_speech_conversation_turns(
            line.get("speech_conversation_turns")
        )
        if speech_conversation_turns:
            normalized_line["speech_conversation_turns"] = speech_conversation_turns
        note_markdown = clean_multiline_text(line.get("note_markdown"))
        if note_markdown:
            normalized_line["note_markdown"] = note_markdown
        if normalize_line_speech_meanings_fn is not None:
            speech_meanings = normalize_line_speech_meanings_fn(line.get("speech_meanings"))
            if speech_meanings:
                normalized_line["speech_meanings"] = speech_meanings
        speech_marks = normalize_line_speech_marks(line.get("speech_marks"))
        if speech_marks:
            normalized_line["speech_marks"] = speech_marks
        normalized_lines.append(normalized_line)
    return normalized_lines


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
