import re
from urllib.parse import quote, unquote, urlparse

from sprechly.config import DEFAULT_VOICE_NAME, LIBRARY_DIR, SPEECH_FORMAT, SUPPORTED_VOICE_OPTIONS
from sprechly.text_processing import clean_multiline_text, clean_text


LIBRARY_TAG_KEY_RE = re.compile(r"[_\W]+", re.UNICODE)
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
        if not slug or slug in {".", ".."} or not filename:
            return None
        return saved_item_audio_path(slug, filename, library_dir=library_dir)

    return None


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
