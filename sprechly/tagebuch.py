import json
import re
from datetime import datetime, timezone

from sprechly.config import TAGEBUCH_ENTRIES_DIR
from sprechly.file_storage import read_stored_text, retry_while_in_use, write_file_atomic


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PREVIEW_LENGTH = 120
TAGEBUCH_ENTRY_VERSION = 1
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
HINT_GROUPS = ("words", "connectors", "phrases", "grammar")
SURROGATE_RE = re.compile(r"[\ud800-\udfff]")
# Older entries without a topic open as TOPICS[0] in the writing editor.
DAILY_DIARY = {
    "title": "Daily Diary", "level": "", "tags": ["Daily Diary"],
    "task": "Was ist heute passiert? Wie hast du dich dabei gefühlt?",
}


def read_owned_speech_item(path, date_key):
    """Fail closed when a diary audio path belongs to another library item."""
    if not path.parent.exists():
        return None
    try:
        payload = json.loads(read_stored_text(path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        payload = None
    if not isinstance(payload, dict) or payload.get("tagebuch_date") != date_key:
        raise ValueError("Cannot create diary audio: its storage path is occupied by another library item.")
    return payload


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def normalize_tagebuch_date(value):
    candidate = str(value or "").strip()
    if not DATE_RE.fullmatch(candidate):
        raise RuntimeError("Tagebuch date must use YYYY-MM-DD.")

    try:
        return datetime.strptime(candidate, "%Y-%m-%d").date().isoformat()
    except ValueError as exc:
        raise RuntimeError("Tagebuch date must use YYYY-MM-DD.") from exc


def normalize_tagebuch_text(value):
    return str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def feedback_fields(markdown):
    """Split the tutor's Markdown like tagebuchCorrectionFromMarkdown in the editor."""
    raw = normalize_tagebuch_text(markdown)
    if not raw:
        raise RuntimeError("The feedback reply was empty. Try again.")
    headings = {
        "korrigierter text": "corrected_text",
        "bessere version": "better_text",
        "anmerkungen": "notes_markdown",
    }
    sections = {}
    current = None
    for line in raw.split("\n"):
        match = re.fullmatch(r"\s{0,3}#{1,6}\s+(.+)", line)
        name = " ".join(match[1].rstrip().rstrip("#").lower().split()) if match else ""
        if name in headings:
            key = headings[name]
            current = None if key in sections else sections.setdefault(key, [])
        elif current is not None:
            current.append(line)
    return {
        "raw_response": raw,
        "corrected_text": "\n".join(sections.get("corrected_text", [])).strip(),
        "better_text": "\n".join(sections.get("better_text", [])).strip(),
        "notes_markdown": "\n".join(sections.get("notes_markdown", [])).strip() if sections else raw,
    }


def writing_key(value):
    # Older diary entries use their date alone. Each new attempt has its own suffix.
    key = str(value or "").strip()
    if normalize_tagebuch_date(key[:10]) != key[:10]:
        raise RuntimeError("Invalid writing ID.")
    if len(key) != 10 and not re.fullmatch(r"-[a-f0-9]{16}", key[10:]):
        raise RuntimeError("Invalid writing ID.")
    return key


def normalize_topic(topic):
    if not isinstance(topic, dict):
        raise RuntimeError("Invalid writing topic.")
    result = {}
    for key, limit in (("title", 120), ("task", 2000), ("english", 2000), ("level", 2)):
        value = topic.get(key, "")
        if not isinstance(value, str) or len(value.strip()) > limit:
            raise RuntimeError(f"Invalid {key}. Use up to {limit} characters.")
        result[key] = value.strip()
    if not result["title"] or (result["level"] and result["level"] not in LEVELS):
        raise RuntimeError("Use a title and a valid writing level.")
    tags = topic.get("tags", [])
    if not isinstance(tags, list):
        raise RuntimeError("Tags must be a list.")
    unique = {}
    for tag in tags:
        if not isinstance(tag, str) or "," in tag:
            raise RuntimeError("Tags must be text without commas.")
        # Trim long tags instead of refusing them, so a tag can never block saving the writing.
        tag = tag.strip()[:50].strip()
        if tag:
            unique.setdefault(tag.casefold(), tag)
    result["tags"] = list(unique.values())
    return result


def _topics_path(entries_dir):
    return entries_dir / "topics" / "saved.json"


def _write_topics(entries_dir, topics):
    path = _topics_path(entries_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_file_atomic(path, json.dumps({"topics": topics}, ensure_ascii=False, indent=2))


def writing_topics(entries_dir, new_topic=None):
    path = _topics_path(entries_dir)
    topics = []
    if path.exists():
        saved = read_tagebuch_entry_payload(path).get("topics")
        if not isinstance(saved, list):
            raise RuntimeError("Could not read saved writing topics.")
        topics = [normalize_topic(topic) for topic in saved]
    if new_topic is not None:
        topic = normalize_topic(new_topic)
        if "previous" in new_topic:
            previous = normalize_topic(new_topic["previous"])
            if previous not in topics:
                raise RuntimeError("This topic has changed. Reopen My topics before editing it again.")
            if topic == previous:
                return topics
            if topic in topics:
                raise RuntimeError("Another saved topic already has these details.")
            topics[topics.index(previous)] = topic
        elif topic not in topics:
            topics.insert(0, topic)
        else:
            return topics
        _write_topics(entries_dir, topics)
    return topics


def delete_writing_topic(entries_dir, topic):
    topics = writing_topics(entries_dir)
    topic = normalize_topic(topic)
    if topic not in topics:
        raise RuntimeError("This topic has changed. Reopen My topics before deleting it.")
    topics.remove(topic)
    _write_topics(entries_dir, topics)
    return topics


def missing_topic_translation(topic, entries_dir):
    if not topic or topic["english"]:
        return ""
    try:
        saved = writing_topics(entries_dir)
    except RuntimeError:
        # A damaged topic collection must not block opening existing writing.
        return ""
    matches = [item for item in saved if all(item[key] == topic[key] for key in ("title", "task", "level"))]
    return matches[0]["english"] if len(matches) == 1 else ""


def generate_writing_topic(category, level, call_responses_json, language=None):
    if (not isinstance(category, str) or not 1 <= len(category.strip()) <= 50
            or "," in category or level not in LEVELS):
        raise ValueError("Choose a category and a CEFR level.")
    german = language == "de"
    data = call_responses_json(
        "Create one fresh, realistic German writing exercise for the specified category and CEFR level. "
        "Give a concrete situation, audience and points to cover. Do not write a sample answer. "
        + ("Use Swiss spelling: always ss, never ß. "
           "Return only a JSON object with two strings: title (short German title), task (instructions in German)."
           if german else
           "Return only a JSON object with three strings: title (short English title), "
           "task (instructions in German), english (English translation of the instructions)."),
        f"Category: {category.strip()}\nCEFR: {level}",
    )
    try:
        topic = normalize_topic({**data, "level": level, "tags": [category.strip()]})
        if topic["task"] and (german or topic["english"]):
            return topic
    except (TypeError, RuntimeError):
        pass
    raise RuntimeError("The generated exercise was incomplete. Try generating another.")


def normalize_hints(value):
    """Keep the usable hints; None when nothing is left. Bad hints never block saving a writing."""
    result = {}
    for group in HINT_GROUPS:
        items = value.get(group) if isinstance(value, dict) else None
        result[group] = [
            {"german": item["german"].strip()[:200], "note": item["note"].strip()[:200]}
            for item in (items if isinstance(items, list) else [])
            if isinstance(item, dict) and isinstance(item.get("note"), str)
            and isinstance(item.get("german"), str) and item["german"].strip()
            and not SURROGATE_RE.search(item["german"]) and not SURROGATE_RE.search(item["note"])
        ][:8]
    return result if any(result.values()) else None


def generate_writing_hints(topic, call_responses_json, language=None):
    try:
        topic = normalize_topic(topic)
    except RuntimeError as exc:
        raise ValueError(str(exc)) from exc
    german = language == "de"
    data = call_responses_json(
        "Help a German learner write their own text for the given exercise. Suggest useful German for this "
        "exact task, at the learner's CEFR level and in the right register (formal or informal). "
        "Do not write a sample answer, and do not give full sentences that solve the task. "
        "Return only a JSON object with four arrays: words (6 nouns, verbs or adjectives; nouns with article "
        "and plural ending, such as 'die Gefahr, -en'), connectors (4), phrases (4 sentence starters or fixed "
        "expressions, with … for the part the learner fills in), grammar (2 structures this task needs, such as "
        "'seit + Präsens'). Each array item is an object with two strings: german, and note. "
        + ("The note explains the meaning in simple German in at most 6 words, without English and with Swiss "
           "spelling (ss, never ß); for connectors that send the verb to the end, add ', Verb am Ende'"
           if german else
           "The note is an English meaning of at most 5 words; for connectors that send the verb to the end, add "
           "' · verb at the end'")
        + "; for grammar, the note is a German example of at most 6 words instead.",
        f"Title: {topic['title']}\nCEFR: {topic['level'] or 'not given, aim for A2 to B1'}\n"
        f"Type: {', '.join(topic['tags'])}\nTask: {topic['task'] or topic['title']}",
    )
    hints = normalize_hints(data)
    if not hints:
        raise RuntimeError("The reply had no usable hints. Try again.")
    return hints


def tagebuch_entry_path(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR):
    return entries_dir / f"{writing_key(date_key)}.json"


def iter_tagebuch_entry_paths(entries_dir=TAGEBUCH_ENTRIES_DIR):
    if not entries_dir.exists():
        return []
    return sorted(entries_dir.glob("*.json"))


def read_tagebuch_entry_payload(path):
    # A file that cannot be read or decoded is treated as invalid like bad
    # JSON, so one damaged file cannot take the whole list down with it.
    try:
        payload = json.loads(read_stored_text(path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Saved Tagebuch entry file is invalid: {path.name}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"Saved Tagebuch entry file is invalid: {path.name}")
    return payload


def normalize_tagebuch_entry(payload, fallback_date=None, now_iso_fn=None):
    if not isinstance(payload, dict):
        raise RuntimeError("Tagebuch entry must be an object.")

    now_iso = now_iso_fn or utc_now_iso
    key = writing_key(payload.get("id", payload.get("date") or fallback_date))
    date_key = normalize_tagebuch_date(payload.get("date") or key[:10])
    if key[:10] != date_key or (fallback_date and key != fallback_date):
        raise RuntimeError("Writing ID does not match the entry.")
    metadata = {}
    if key != date_key:
        metadata["id"] = key
    if "topic" in payload:
        metadata["topic"] = normalize_topic(payload["topic"])
    hints = normalize_hints(payload.get("topic_hints"))
    if hints:
        metadata["topic_hints"] = hints
    entry_text = normalize_tagebuch_text(payload.get("entry_text"))
    if not entry_text:
        raise RuntimeError("Write something before saving the entry.")

    created_at = str(payload.get("created_at") or "").strip() or now_iso()
    updated_at = str(payload.get("updated_at") or "").strip() or created_at

    return {
        **metadata,
        "version": TAGEBUCH_ENTRY_VERSION,
        "date": date_key,
        "entry_text": entry_text,
        "corrected_text": normalize_tagebuch_text(payload.get("corrected_text")),
        "better_text": normalize_tagebuch_text(payload.get("better_text")),
        "notes_markdown": normalize_tagebuch_text(payload.get("notes_markdown")),
        "raw_response": normalize_tagebuch_text(payload.get("raw_response")),
        "created_at": created_at,
        "updated_at": updated_at,
    }


def load_tagebuch_entry(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR, now_iso_fn=None):
    path = tagebuch_entry_path(date_key, entries_dir=entries_dir)
    if not path.exists():
        return None

    payload = read_tagebuch_entry_payload(path)
    return normalize_tagebuch_entry(payload, fallback_date=path.stem, now_iso_fn=now_iso_fn)


def same_hint_task(first, second):
    first = first or DAILY_DIARY
    second = second or DAILY_DIARY
    return (all(first[key] == second[key] for key in ("title", "task", "level"))
            and sorted(first["tags"]) == sorted(second["tags"]))


def save_tagebuch_entry(payload, entries_dir=TAGEBUCH_ENTRIES_DIR, now_iso_fn=None):
    now_iso = now_iso_fn or utc_now_iso
    if isinstance(payload, dict) and payload.get("hints_only") is True:
        topic = normalize_topic(payload.get("topic"))
        hints = normalize_hints(payload.get("topic_hints"))
        if not hints:
            raise RuntimeError("No usable writing hints.")
        path = tagebuch_entry_path(payload.get("date"), entries_dir)
        if not path.exists():
            return None
        stored = read_tagebuch_entry_payload(path)
        current = normalize_tagebuch_entry(stored, fallback_date=path.stem, now_iso_fn=now_iso)
        if not same_hint_task(current.get("topic"), topic):
            return None
        # Hints must not change the writing version used by in-flight feedback.
        stored["topic_hints"] = hints
        write_file_atomic(path, json.dumps(stored, ensure_ascii=False, indent=2))
        return {**current, "topic_hints": hints}

    normalized = normalize_tagebuch_entry(payload, now_iso_fn=now_iso)

    key = normalized.get("id", normalized["date"])
    existing = load_tagebuch_entry(key, entries_dir=entries_dir, now_iso_fn=now_iso)
    if existing:
        # Restoring a kept draft must not replace a version its page has not seen.
        if "expected_updated_at" in payload and payload["expected_updated_at"] != existing["updated_at"]:
            return None
        normalized["created_at"] = existing["created_at"]
        # A page without the hints, such as another tab, must not remove them.
        if "topic_hints" in existing and same_hint_task(existing.get("topic"), normalized.get("topic")):
            normalized.setdefault("topic_hints", existing["topic_hints"])
    normalized["updated_at"] = now_iso()

    entries_dir.mkdir(parents=True, exist_ok=True)
    path = tagebuch_entry_path(key, entries_dir=entries_dir)
    write_file_atomic(path, json.dumps(normalized, ensure_ascii=False, indent=2))
    return normalized


def tagebuch_entry_summary(entry):
    entry_text = entry.get("entry_text") or ""
    preview = " ".join(entry_text.split())
    if len(preview) > PREVIEW_LENGTH:
        preview = f"{preview[:PREVIEW_LENGTH].rstrip()}..."

    return {
        "id": entry.get("id", entry["date"]),
        "date": entry["date"],
        "topic": entry.get("topic", {"title": "Daily Diary", "tags": ["Daily Diary"]}),
        "created_at": entry["created_at"],
        "updated_at": entry.get("updated_at") or "",
        "has_correction": bool(
            entry.get("corrected_text") or entry.get("better_text") or entry.get("notes_markdown")
        ),
        "word_count": len(entry_text.split()),
        "preview": preview,
        "search_text": " ".join(
            part
            for part in (entry_text, entry.get("corrected_text") or "", entry.get("better_text") or "", entry.get("notes_markdown"))
            if part
        ),
    }


def list_tagebuch_entries(entries_dir=TAGEBUCH_ENTRIES_DIR, now_iso_fn=None, speech_voice_fn=None):
    summaries = []
    for path in iter_tagebuch_entry_paths(entries_dir=entries_dir):
        try:
            payload = read_tagebuch_entry_payload(path)
            entry = normalize_tagebuch_entry(payload, fallback_date=path.stem, now_iso_fn=now_iso_fn)
        except RuntimeError:
            continue
        summary = tagebuch_entry_summary(entry)
        if speech_voice_fn:
            summary["speech_voice"] = speech_voice_fn(entry)
        summaries.append(summary)

    summaries.sort(key=lambda summary: (summary["date"], summary["created_at"]), reverse=True)
    return summaries


def delete_tagebuch_entry(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR):
    path = tagebuch_entry_path(date_key, entries_dir=entries_dir)
    if not path.exists():
        return False

    retry_while_in_use(path.unlink)
    return True
