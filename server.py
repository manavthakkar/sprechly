import argparse
import atexit
import functools
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
import webbrowser
from contextlib import suppress
from datetime import date, datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Lock, RLock, Thread
from urllib.error import ContentTooShortError, URLError
from urllib.parse import urlparse
from urllib.request import urlopen

from websockets.sync.client import connect as speech_connect

from sprechly import ai_text_generation as ai_text_generation_service
from sprechly import library as library_service
from sprechly import easy_german_import as easy_german_import_service
from sprechly import instance_lock, local_downloads
from sprechly import local_providers as local_provider_service
from sprechly import local_voices as local_voices_service
from sprechly import noun_dictionary as noun_dictionary_service
from sprechly import speaking as speaking_service
from sprechly import speaking_analysis
from sprechly import speech_engine as speech_engine_service
from sprechly import speech_translation as speech_translation_service
from sprechly import openai_client as openai_service
from sprechly.api_keys import openai_key
from sprechly.chatgpt_auth import ChatGPTAuth, shared_chatgpt_auth
from sprechly import tagebuch as tagebuch_service
from sprechly import vocab_basket as vocab_basket_service
from sprechly import tts as tts_service
from sprechly import vocab as vocab_service
from sprechly import youtube_import as youtube_import_service
from sprechly.file_storage import file_signature, read_stored_text, retry_while_in_use, write_file_atomic
from sprechly.log_receipts import previous_receipt, receipt_fields, validate_log_id
from sprechly.phone_access import PhoneAccess
from sprechly.phone_handler import PhoneHandler
from sprechly.http_handler import SprechlyHandler, configure_handler_runtime
from sprechly.config import (
    ASSET_ROOT,
    CACHE_DIR,
    CHATGPT_AUTH_DIR,
    INSTANCE_LOCK_PATH,
    LIBRARY_LOCK_PATH,
    SETTINGS_LOCATION,
    DATA_DIR,
    DEFAULT_THORSTEN_VOICE_OPTIONS,
    DEFAULT_VOICE_INSTRUCTIONS,
    DEFAULT_VOICE_NAME,
    DEFAULT_THORSTEN_VOICE_NAME,
    GERMAN_NOUNS_COMMIT_SHA,
    GERMAN_NOUNS_CSV_PATH,
    GERMAN_NOUNS_CSV_SHA256,
    GERMAN_NOUNS_CSV_URL,
    GERMAN_NOUNS_DB_PATH,
    GERMAN_NOUNS_FORK_URL,
    GERMAN_NOUNS_LICENSE,
    GERMAN_NOUNS_METADATA_PATH,
    GERMAN_NOUNS_UPSTREAM_URL,
    LIBRARY_DIR,
    LIBRETRANSLATE_MANAGED,
    LIBRETRANSLATE_API_KEY,
    LIBRETRANSLATE_API_URL,
    LIBRETRANSLATE_CACHE_DIR,
    LIBRETRANSLATE_CONFIG_DIR,
    LIBRETRANSLATE_DATA_DIR,
    LIBRETRANSLATE_MODELS_DIR,
    LIBRETRANSLATE_TIMEOUT_SECONDS,
    LOCAL_PROVIDERS_DIR,
    RESPONSES_API_TIMEOUT_SECONDS,
    RESPONSES_API_URL,
    RETIRED_VOICE_OPTIONS,
    ROOT,
    SPEECH_API_TIMEOUT_SECONDS,
    SPEECH_API_URL,
    SPEECH_FORMAT,
    SPEAKING_DIR,
    SPEECH_LEAD_IN_PATH,
    SPEECH_MODELS_DIR,
    STATS_PATH,
    SAMPLE_LIBRARY_DIR,
    SUPPORTED_VOICE_OPTIONS,
    TAGEBUCH_ENTRIES_DIR,
    TEXT_MODEL,
    THORSTEN_AUDIO_FORMAT,
    THORSTEN_PIPER_BIN,
    THORSTEN_PIPER_CONFIG,
    THORSTEN_PIPER_MODEL,
    THORSTEN_PIPER_MODEL_HIGH,
    THORSTEN_PIPER_MODEL_LOW,
    THORSTEN_PIPER_MODEL_MEDIUM,
    THORSTEN_TTS_TIMEOUT_SECONDS,
    THORSTEN_TTS_URL,
    THORSTEN_VOICE_OPTIONS,
    TRANSLATION_BATCH_SIZE,
    TRANSLATION_MAX_ATTEMPTS,
    VOCAB_BASKET_PATH,
    VOCAB_DECK_CARDS_DIR,
    VOICE_MODEL,
    VOICE_PREVIEW_DIR,
    VOICE_PREVIEW_FORMAT,
    VOICE_PREVIEW_TEMPLATE,
    ensure_data_directories,
    add_bundled_certificates,
)
from sprechly.stats import (
    add_to_stats_bucket,
    build_month_period,
    build_relative_day_bucket,
    build_week_period,
    build_year_heatmap,
    build_year_period,
    coerce_non_negative_int,
    date_bucket_map,
    merge_carry_over_into_daily,
    normalize_stats_date,
    normalize_stats_month,
    normalize_stats_year,
    resolve_stats_today,
    stats_available_years,
    streak_lengths,
)
from sprechly.text_processing import (
    clean_multiline_text,
    clean_text,
    normalize_speaker_slot,
    normalize_translation_text,
    parse_conversation_turns,
    slugify_title,
    split_sentences,
)

ensure_data_directories()
STATS_LOCK = Lock()
LIBRARY_LOCK = Lock()
# Serializes read-modify-write updates of saved items so concurrent saves don't overwrite each other.
# Lock order, to avoid deadlocks: TAGEBUCH_LOCK, then SAVED_ITEM_UPDATE_LOCK, then LIBRARY_LOCK.
SAVED_ITEM_UPDATE_LOCK = RLock()
AUDIO_REPLACEMENTS_RUNNING = set()
# Slugs with an English translation running, so a second tab cannot start (and pay for) another.
ENGLISH_TRANSLATIONS_RUNNING = set()
# Finished batches of translations that failed, by slug, so a retry does not pay for them again.
# shortcut: kept in memory, save them to disk if they must survive a restart.
ENGLISH_TRANSLATIONS_FINISHED = {}
ENGLISH_TRANSLATIONS_LOCK = Lock()
VOCAB_DECK_LOCK = Lock()
TAGEBUCH_LOCK = RLock()
SPEAKING_LOCK = Lock()
VOCAB_BASKET_LOCK = Lock()
TAGEBUCH_SPEECH_GENERATIONS = {}
# How often each writing was deleted, so a request from before that caches nothing.
TAGEBUCH_SPEECH_DELETIONS = {}
VOCAB_REVIEW_AUDIO_PENDING_LOCK = Lock()
VOCAB_REVIEW_AUDIO_PENDING = set()
LOCAL_DOWNLOAD_LOCK = Lock()
GRAMMAR_DICTIONARY_PROGRESS_LOCK = Lock()
GRAMMAR_DICTIONARY_PROGRESS = {
    "active": False,
    "phase": "",
    "updated_at": "",
}
TEXT_CREATE_PROGRESS_LOCK = Lock()
TEXT_CREATE_PROGRESS = {}
TEXT_CREATE_PROGRESS_MAX_ENTRIES = 40
YOUTUBE_IMPORT_JOBS_LOCK = Lock()
YOUTUBE_IMPORT_JOBS = {}
YOUTUBE_IMPORT_JOBS_MAX_ENTRIES = 40
SAVED_ITEM_RESERVATION_FILENAME = ".import-reservation"
SAVED_ITEM_RESERVATION_TTL_SECONDS = 6 * 60 * 60
LIBRARY_RESERVATION_SESSION_ID = f"{os.getpid()}:{uuid.uuid4().hex}"
DEFAULT_STREAK_GOAL_MINUTES = 10
MIN_STREAK_GOAL_MINUTES = 5
MAX_STREAK_GOAL_MINUTES = 120
STREAK_GOAL_STEP_MINUTES = 5
DEFAULT_STREAK_THRESHOLD_SECONDS = DEFAULT_STREAK_GOAL_MINUTES * 60


def utc_now():
    return datetime.now(timezone.utc)


def utc_now_iso():
    return utc_now().isoformat()


def serialized_saved_item_update(update):
    @functools.wraps(update)
    def locked_update(*args, **kwargs):
        with SAVED_ITEM_UPDATE_LOCK:
            return update(*args, **kwargs)
    return locked_update


def normalize_text_create_progress_id(value):
    operation_id = clean_text(value)
    if not operation_id or len(operation_id) > 120:
        return ""
    if not all(char.isalnum() or char in "-_." for char in operation_id):
        return ""
    return operation_id


def text_create_progress(operation_id):
    progress_id = normalize_text_create_progress_id(operation_id)
    if not progress_id:
        return {
            "operation_id": "",
            "active": False,
            "phase": "",
            "current": 0,
            "total": 0,
            "updated_at": "",
        }

    with TEXT_CREATE_PROGRESS_LOCK:
        progress = dict(TEXT_CREATE_PROGRESS.get(progress_id) or {})

    if not progress:
        return {
            "operation_id": progress_id,
            "active": False,
            "phase": "",
            "current": 0,
            "total": 0,
            "updated_at": "",
        }
    progress["operation_id"] = progress_id
    return progress


def prune_text_create_progress_entries():
    if len(TEXT_CREATE_PROGRESS) <= TEXT_CREATE_PROGRESS_MAX_ENTRIES:
        return

    inactive_ids = [
        operation_id
        for operation_id, progress in TEXT_CREATE_PROGRESS.items()
        if not coerce_bool_default(progress.get("active"), False)
    ]
    inactive_ids.sort(key=lambda operation_id: TEXT_CREATE_PROGRESS[operation_id].get("updated_at", ""))
    for operation_id in inactive_ids[: max(0, len(TEXT_CREATE_PROGRESS) - TEXT_CREATE_PROGRESS_MAX_ENTRIES)]:
        TEXT_CREATE_PROGRESS.pop(operation_id, None)


def update_text_create_progress(operation_id, **payload):
    progress_id = normalize_text_create_progress_id(operation_id)
    if not progress_id:
        return text_create_progress("")

    with TEXT_CREATE_PROGRESS_LOCK:
        previous = dict(TEXT_CREATE_PROGRESS.get(progress_id) or {})
        normalized = {
            "active": coerce_bool_default(payload.get("active"), previous.get("active", True)),
            "phase": clean_text(payload.get("phase", previous.get("phase", ""))),
            "current": coerce_non_negative_int_default(
                payload.get("current", previous.get("current", 0)),
                0,
            ),
            "total": coerce_non_negative_int_default(
                payload.get("total", previous.get("total", 0)),
                0,
            ),
            "updated_at": utc_now_iso(),
        }
        if "error" in payload:
            normalized["error"] = clean_text(payload.get("error"))
        elif "error" in previous:
            normalized["error"] = previous.get("error", "")

        TEXT_CREATE_PROGRESS[progress_id] = normalized
        prune_text_create_progress_entries()

    return text_create_progress(progress_id)


def normalize_youtube_import_operation_id(value):
    return normalize_text_create_progress_id(value)


def youtube_import_status(operation_id):
    progress_id = normalize_youtube_import_operation_id(operation_id)
    if not progress_id:
        return {
            "operation_id": "",
            "active": False,
            "phase": "",
            "current": 0,
            "total": 0,
            "updated_at": "",
        }

    with YOUTUBE_IMPORT_JOBS_LOCK:
        progress = dict(YOUTUBE_IMPORT_JOBS.get(progress_id) or {})

    if not progress:
        return {
            "operation_id": progress_id,
            "active": False,
            "phase": "",
            "current": 0,
            "total": 0,
            "updated_at": "",
        }
    progress["operation_id"] = progress_id
    return progress


def prune_youtube_import_jobs():
    if len(YOUTUBE_IMPORT_JOBS) <= YOUTUBE_IMPORT_JOBS_MAX_ENTRIES:
        return

    inactive_ids = [
        operation_id
        for operation_id, progress in YOUTUBE_IMPORT_JOBS.items()
        if not coerce_bool_default(progress.get("active"), False)
    ]
    inactive_ids.sort(key=lambda operation_id: YOUTUBE_IMPORT_JOBS[operation_id].get("updated_at", ""))
    for operation_id in inactive_ids[: max(0, len(YOUTUBE_IMPORT_JOBS) - YOUTUBE_IMPORT_JOBS_MAX_ENTRIES)]:
        YOUTUBE_IMPORT_JOBS.pop(operation_id, None)


def update_youtube_import_status(operation_id, **payload):
    progress_id = normalize_youtube_import_operation_id(operation_id)
    if not progress_id:
        return youtube_import_status("")

    with YOUTUBE_IMPORT_JOBS_LOCK:
        previous = dict(YOUTUBE_IMPORT_JOBS.get(progress_id) or {})
        normalized = {
            "active": coerce_bool_default(payload.get("active"), previous.get("active", True)),
            "phase": clean_text(payload.get("phase", previous.get("phase", ""))),
            "current": coerce_non_negative_int_default(
                payload.get("current", previous.get("current", 0)),
                0,
            ),
            "total": coerce_non_negative_int_default(
                payload.get("total", previous.get("total", 0)),
                0,
            ),
            "updated_at": utc_now_iso(),
        }
        if "error" in payload:
            normalized["error"] = clean_text(payload.get("error"))
        elif "error" in previous:
            normalized["error"] = previous.get("error", "")
        if "item" in payload and isinstance(payload.get("item"), dict):
            normalized["item"] = payload["item"]
        elif isinstance(previous.get("item"), dict):
            normalized["item"] = previous["item"]

        YOUTUBE_IMPORT_JOBS[progress_id] = normalized
        prune_youtube_import_jobs()

    return youtube_import_status(progress_id)


def start_youtube_import_job(title, youtube_url, tags=None, download_video=False):
    total_steps = 7 if download_video else 6
    operation_id = f"yt-{uuid.uuid4().hex}"
    update_youtube_import_status(
        operation_id,
        active=True,
        phase="queued",
        current=0,
        total=total_steps,
    )

    def update_progress(progress):
        if isinstance(progress, dict):
            update_youtube_import_status(operation_id, **progress)

    def run_import():
        try:
            item = create_youtube_library_item(
                title=title,
                youtube_url=youtube_url,
                tags=tags,
                progress_callback=update_progress,
                download_video=download_video,
            )
        except (ValueError, youtube_import_service.YouTubeImportError, RuntimeError) as exc:
            update_youtube_import_status(
                operation_id,
                active=False,
                phase="error",
                error=str(exc) or "YouTube import failed.",
            )
            return
        except Exception:
            update_youtube_import_status(
                operation_id,
                active=False,
                phase="error",
                error="YouTube import failed unexpectedly.",
            )
            return

        update_youtube_import_status(
            operation_id,
            active=False,
            phase="complete",
            current=total_steps,
            total=total_steps,
            item=item,
        )

    Thread(target=run_import, daemon=True).start()
    return youtube_import_status(operation_id)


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


def preview_line_items_from_text(text, conversation_enabled=False, line_texts=None):
    if coerce_bool_default(conversation_enabled, False):
        parsed = parse_conversation_turns(text)
        lines = []
        for turn in parsed["turns"]:
            line = {"text": turn["german"]}
            speaker_slot = normalize_speaker_slot(turn.get("speaker_slot"))
            if speaker_slot is not None:
                line["speaker_slot"] = speaker_slot
                line["speaker_name"] = parsed["speakers"][speaker_slot]
            lines.append(line)
        return {
            "line_count": len(parsed["turns"]),
            "lines": lines,
        }
    return preview_lines_from_text(text, line_texts=line_texts)


def grammar_dictionary_progress():
    with GRAMMAR_DICTIONARY_PROGRESS_LOCK:
        return dict(GRAMMAR_DICTIONARY_PROGRESS)


def update_grammar_dictionary_progress(**payload):
    normalized = {
        "active": coerce_bool_default(payload.get("active"), True),
        "phase": clean_text(payload.get("phase")),
        "updated_at": utc_now_iso(),
    }
    for key in ("bytes_received", "bytes_total", "row_count", "form_count"):
        if key in payload:
            normalized[key] = coerce_non_negative_int_default(payload.get(key), 0)
    if "percent" in payload and payload.get("percent") is not None:
        try:
            normalized["percent"] = max(0, min(100, int(round(float(payload.get("percent"))))))
        except (TypeError, ValueError):
            pass

    with GRAMMAR_DICTIONARY_PROGRESS_LOCK:
        GRAMMAR_DICTIONARY_PROGRESS.clear()
        GRAMMAR_DICTIONARY_PROGRESS.update(normalized)


def grammar_dictionary_status():
    status = noun_dictionary_service.dictionary_status(
        GERMAN_NOUNS_CSV_PATH,
        GERMAN_NOUNS_DB_PATH,
        GERMAN_NOUNS_METADATA_PATH,
        source_url=GERMAN_NOUNS_CSV_URL,
        fork_url=GERMAN_NOUNS_FORK_URL,
        upstream_url=GERMAN_NOUNS_UPSTREAM_URL,
        license_name=GERMAN_NOUNS_LICENSE,
        commit_sha=GERMAN_NOUNS_COMMIT_SHA,
    )
    status["operation"] = grammar_dictionary_progress()
    return status


def download_grammar_dictionary():
    with LOCAL_DOWNLOAD_LOCK:
        update_grammar_dictionary_progress(active=True, phase="starting")
        try:
            result = noun_dictionary_service.install_dictionary(
                source_url=GERMAN_NOUNS_CSV_URL,
                csv_path=GERMAN_NOUNS_CSV_PATH,
                db_path=GERMAN_NOUNS_DB_PATH,
                metadata_path=GERMAN_NOUNS_METADATA_PATH,
                fork_url=GERMAN_NOUNS_FORK_URL,
                upstream_url=GERMAN_NOUNS_UPSTREAM_URL,
                license_name=GERMAN_NOUNS_LICENSE,
                commit_sha=GERMAN_NOUNS_COMMIT_SHA,
                expected_sha256=GERMAN_NOUNS_CSV_SHA256,
                progress_callback=lambda payload: update_grammar_dictionary_progress(
                    active=True,
                    **payload,
                ),
            )
        except Exception as exc:
            update_grammar_dictionary_progress(active=False, phase="error")
            print(f"Could not install the noun list: {exc}", file=sys.stderr)
            raise RuntimeError(
                "Could not download the noun list. Check your internet connection and free disk space, then try again."
            ) from exc
        update_grammar_dictionary_progress(active=False, phase="complete", percent=100)
        result["operation"] = grammar_dictionary_progress()
        return result


def lookup_grammar_dictionary_lines(lines):
    if not isinstance(lines, list):
        raise RuntimeError("Grammar lookup payload was invalid.")
    return noun_dictionary_service.lookup_lines(lines, GERMAN_NOUNS_DB_PATH)


def saved_item_dir(slug):
    return library_service.saved_item_dir(slug, library_dir=LIBRARY_DIR)


def saved_item_path(slug):
    return library_service.saved_item_path(slug, library_dir=LIBRARY_DIR)


def saved_item_playback_progress_path(slug):
    return saved_item_dir(slug) / "playback-progress.json"


def saved_item_playback_progress_payload(slug):
    path = saved_item_playback_progress_path(slug)
    try:
        payload = json.loads(read_stored_text(path))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def saved_item_playback_progress(slug):
    payload = saved_item_playback_progress_payload(slug)
    if not payload:
        return None
    word_index = coerce_non_negative_int_default(payload.get("word_index"), 0)
    total_words = coerce_non_negative_int_default(payload.get("total_words"), 0)
    if word_index <= 0 or total_words <= 0:
        return None
    return {
        "word_index": min(word_index, max(0, total_words - 1)),
        "total_words": total_words,
        "updated_at": clean_text(payload.get("updated_at")),
    }


def saved_item_audio_dir(slug):
    return library_service.saved_item_audio_dir(slug, library_dir=LIBRARY_DIR)


def saved_item_audio_filename(index):
    return library_service.saved_item_audio_filename(index, speech_format=SPEECH_FORMAT)


def saved_item_audio_filename_with_extension(index, extension):
    suffix = clean_text(extension).lower()
    if suffix and not suffix.startswith("."):
        suffix = f".{suffix}"
    if suffix and len(suffix) <= 8 and suffix[1:].isalnum():
        return f"{index:03d}{suffix}"
    return saved_item_audio_filename(index)


def saved_item_audio_filename_is_safe(filename):
    candidate = clean_text(filename)
    if (
        not candidate
        or candidate in {".", ".."}
        or "/" in candidate
        or "\\" in candidate
        or ":" in candidate
        or Path(candidate).name != candidate
    ):
        return False
    suffix = Path(candidate).suffix
    if not suffix or len(suffix) > 8 or not suffix[1:].isalnum():
        return False
    return all(char.isalnum() or char in "._-" for char in candidate)


def saved_item_audio_filename_for_line(index, line, staged_audio_path=""):
    requested_filename = clean_text(line.get("audio_filename") if isinstance(line, dict) else "")
    if saved_item_audio_filename_is_safe(requested_filename):
        return requested_filename
    audio_url = clean_text(line.get("audio_url") if isinstance(line, dict) else "")
    audio_url_suffix = Path(urlparse(audio_url).path).suffix if audio_url else ""
    return saved_item_audio_filename_with_extension(
        index,
        Path(staged_audio_path).suffix or audio_url_suffix,
    )


def saved_item_audio_path(slug, filename):
    return library_service.saved_item_audio_path(slug, filename, library_dir=LIBRARY_DIR)


def saved_item_audio_url(slug, filename):
    return library_service.saved_item_audio_url(slug, filename)


def saved_item_reservation_marker(slug):
    return saved_item_dir(slug) / SAVED_ITEM_RESERVATION_FILENAME


def parse_saved_item_timestamp(value):
    timestamp = clean_text(value)
    if not timestamp:
        return None
    if timestamp.endswith("Z"):
        timestamp = f"{timestamp[:-1]}+00:00"
    try:
        created_at = datetime.fromisoformat(timestamp)
        if created_at.tzinfo is None:
            return created_at.replace(tzinfo=timezone.utc)
        return created_at.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None


def saved_item_reservation_is_stale(slug):
    marker = saved_item_reservation_marker(slug)
    if not marker.exists() or saved_item_path(slug).exists():
        return False
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    if not isinstance(payload, dict):
        return True
    if clean_text(payload.get("session_id")) == LIBRARY_RESERVATION_SESSION_ID:
        return False
    created_at = parse_saved_item_timestamp(payload.get("created_at"))
    if created_at is None:
        return True
    return utc_now() - created_at > timedelta(seconds=SAVED_ITEM_RESERVATION_TTL_SECONDS)


def saved_item_reservation_directory_is_removable(slug):
    try:
        names = {path.name for path in saved_item_dir(slug).iterdir()}
    except OSError:
        return False
    return names == {SAVED_ITEM_RESERVATION_FILENAME}


def discard_stale_saved_item_reservation_unlocked(slug):
    marker = saved_item_reservation_marker(slug)
    if not marker.exists() or saved_item_path(slug).exists():
        return False
    if not saved_item_reservation_is_stale(slug):
        return False
    if not marker.exists() or saved_item_path(slug).exists():
        return False
    if not saved_item_reservation_directory_is_removable(slug):
        return False
    shutil.rmtree(saved_item_dir(slug), ignore_errors=True)
    return not saved_item_dir(slug).exists()


def discard_stale_saved_item_reservation(slug):
    with LIBRARY_LOCK:
        return discard_stale_saved_item_reservation_unlocked(slug)


def saved_item_exists(slug):
    discard_stale_saved_item_reservation(slug)
    return library_service.saved_item_exists(slug, library_dir=LIBRARY_DIR)


def saved_item_is_hidden(item):
    # Tagebuch audio lives in the library folder but is not a library item.
    return bool(clean_text((item or {}).get("tagebuch_date")))


def tagebuch_speech_slug(date_value):
    return f"tagebuch-{tagebuch_service.writing_key(date_value)}"


def allocate_saved_item_identity(title):
    base_title = clean_text(title) or "Practice"
    existing_titles = {
        clean_text(item.get("title")).casefold()
        for item in load_saved_library_entries()
        if clean_text(item.get("title")) and not saved_item_is_hidden(item)
    }

    suffix = 0
    while True:
        candidate_title = base_title if suffix == 0 else f"{base_title} - {suffix}"
        candidate_slug = slugify_title(candidate_title)
        if candidate_title.casefold() not in existing_titles and not saved_item_exists(candidate_slug):
            return candidate_title, candidate_slug
        suffix += 1


def reserve_saved_item_identity(title):
    base_title = clean_text(title) or "Practice"
    with LIBRARY_LOCK:
        existing_titles = {
            clean_text(item.get("title")).casefold()
            for item in load_saved_library_entries()
            if clean_text(item.get("title")) and not saved_item_is_hidden(item)
        }

        suffix = 0
        while True:
            candidate_title = base_title if suffix == 0 else f"{base_title} - {suffix}"
            candidate_slug = slugify_title(candidate_title)
            if candidate_title.casefold() in existing_titles:
                suffix += 1
                continue

            candidate_dir = saved_item_dir(candidate_slug)
            try:
                candidate_dir.mkdir(parents=True, exist_ok=False)
            except FileExistsError:
                if discard_stale_saved_item_reservation_unlocked(candidate_slug):
                    continue
                suffix += 1
                continue

            try:
                saved_item_reservation_marker(candidate_slug).write_text(
                    json.dumps(
                        {
                            "pid": os.getpid(),
                            "session_id": LIBRARY_RESERVATION_SESSION_ID,
                            "created_at": utc_now_iso(),
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
            except Exception:
                shutil.rmtree(candidate_dir, ignore_errors=True)
                raise
            return candidate_title, candidate_slug


def clear_saved_item_reservation(slug):
    """Remove the reservation marker of an item that is now saved.

    Best effort: callers run this after item.json is written, so a failure
    here must not report the saved item as failed. A leftover marker next to
    item.json is ignored by every reservation check.
    """
    marker = saved_item_reservation_marker(slug)
    with LIBRARY_LOCK:
        try:
            marker.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass


def discard_saved_item_reservation(slug):
    item_dir = saved_item_dir(slug)
    marker = saved_item_reservation_marker(slug)
    with LIBRARY_LOCK:
        if not marker.exists() or saved_item_path(slug).exists():
            return
        shutil.rmtree(item_dir, ignore_errors=True)


def validated_saved_delete_slug(slug):
    return library_service.validated_saved_delete_slug(slug)


LIBRARY_FORMAT_LABELS = library_service.LIBRARY_FORMAT_LABELS


def normalize_library_tags(value):
    return library_service.normalize_library_tags(value)


# The startup warmer and the first page request share one scan.
SAVED_LIBRARY_ENTRY_CACHE = {}
SAVED_LIBRARY_ENTRY_CACHE_LOCK = Lock()


def load_saved_library_entries():
    with SAVED_LIBRARY_ENTRY_CACHE_LOCK:
        return _load_saved_library_entries()


def _load_saved_library_entries():
    items = []
    seen_paths = set()
    for path in sorted(LIBRARY_DIR.glob("*/item.json")):
        cache_key = str(path)
        seen_paths.add(cache_key)
        try:
            signature = file_signature(path)
        except OSError:
            continue
        cached = SAVED_LIBRARY_ENTRY_CACHE.get(cache_key)
        if cached and cached[0] == signature:
            payload = cached[1]
        else:
            try:
                payload = normalize_saved_item(
                    read_saved_item_json(path),
                    slug_hint=path.parent.name,
                    summary_only=True,
                )
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                continue
            SAVED_LIBRARY_ENTRY_CACHE[cache_key] = (signature, payload)
        # Shallow copy so callers can't change the cached entry's top-level fields.
        items.append(dict(payload))
    for stale_key in SAVED_LIBRARY_ENTRY_CACHE.keys() - seen_paths:
        SAVED_LIBRARY_ENTRY_CACHE.pop(stale_key)
    items.sort(key=lambda item: item.get("updated_at") or item.get("created_at") or "", reverse=True)
    return items


def warm_saved_library_entry_cache():
    try:
        load_saved_library_entries()
    except Exception:
        pass


def build_library_tag_catalog(items):
    return library_service.build_library_tag_catalog(items)


def library_tag_catalog():
    return build_library_tag_catalog(load_saved_library_entries())


def canonicalize_library_tags(value, catalog=None):
    catalog_map = dict(catalog) if catalog is not None else library_tag_catalog()
    return library_service.canonicalize_library_tags(value, catalog=catalog_map)


def coerce_non_negative_int_default(value, default=0):
    return library_service.coerce_non_negative_int_default(value, default=default)


def coerce_bool_default(value, default=False):
    return library_service.coerce_bool_default(value, default=default)


def merge_library_tags(tags=None, topics=None, format_label="", format_key="", legacy_type=""):
    return library_service.merge_library_tags(
        tags=tags,
        topics=topics,
        format_label=format_label,
        format_key=format_key,
        legacy_type=legacy_type,
    )


def normalize_secondary_voice_name(secondary_voice, primary_voice=None):
    # In a local conversation both can be the same Thorsten voice.
    local_voices = local_voice_options()
    second_voice = clean_text(secondary_voice).lower()
    if second_voice in local_voices and clean_text(primary_voice).lower() in local_voices:
        return second_voice
    return library_service.normalize_secondary_voice_name(
        secondary_voice,
        primary_voice=primary_voice,
        supported_voice_options=[*SUPPORTED_VOICE_OPTIONS, *RETIRED_VOICE_OPTIONS],
        default_voice=DEFAULT_VOICE_NAME,
    )


def normalize_saved_item_lines(lines, default_voice=None, preserve_german_format=False):
    return library_service.normalize_saved_item_lines(
        lines,
        default_voice=default_voice,
        preserve_german_format=preserve_german_format,
        normalize_voice_name_fn=normalize_saved_voice_name,
        normalize_line_speech_meanings_fn=normalize_line_speech_meanings,
    )


def normalize_line_speech_meanings(items):
    return library_service.normalize_line_speech_meanings(
        items,
        normalize_vocab_lemma_fn=normalize_vocab_lemma,
        lemma_from_meaning_markdown_fn=lemma_from_meaning_markdown,
        clean_response_copy_fn=clean_response_copy,
        utc_now_iso_fn=utc_now_iso,
    )


def read_saved_item_json(path):
    raw = json.loads(read_stored_text(path))
    if not isinstance(raw, dict):
        raise OSError("Invalid library item.")
    if not clean_text(raw.get("created_at")):
        # Legacy items need the same identity in every tab until their first save.
        raw["created_at"] = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
    return raw


def normalize_saved_item(payload, slug_hint="", tag_catalog=None, *, summary_only=False):
    return library_service.normalize_saved_item(
        payload,
        slug_hint=slug_hint,
        tag_catalog=tag_catalog,
        summary_only=summary_only,
        now_iso_fn=utc_now_iso,
        normalize_voice_name_fn=normalize_saved_voice_name,
        normalize_secondary_voice_name_fn=normalize_secondary_voice_name,
        resolve_voice_instructions_fn=resolve_voice_instructions,
        normalize_line_speech_meanings_fn=normalize_line_speech_meanings,
    )


def audio_storage_path_from_url(audio_url):
    return library_service.audio_storage_path_from_url(audio_url, library_dir=LIBRARY_DIR)


def attach_saved_item_audio_versions(item):
    return library_service.attach_saved_item_audio_versions(item, library_dir=LIBRARY_DIR)


def localize_saved_item_lines(slug, lines, default_voice=None, instructions=None, *, new_audio):
    localized_lines = []
    keep_filenames = set()
    audio_dir = saved_item_audio_dir(slug)

    for index, line in enumerate(lines or [], start=1):
        if not isinstance(line, dict):
            continue

        localized = dict(line)
        staged_audio_path = str(localized.pop("staged_audio_path", "") or "").strip()
        filename = saved_item_audio_filename_for_line(index, localized, staged_audio_path=staged_audio_path)
        target_path = saved_item_audio_path(slug, filename)
        source_path = Path(staged_audio_path) if staged_audio_path else audio_storage_path_from_url(localized.get("audio_url"))
        selected_voice = normalize_saved_voice_name(localized.get("voice") or default_voice)
        localized["voice"] = selected_voice

        if staged_audio_path and (source_path is None or not source_path.is_file()):
            raise RuntimeError("Generated audio is missing.")
        if source_path is not None and source_path.exists():
            audio_dir.mkdir(parents=True, exist_ok=True)
            if source_path.resolve() != target_path.resolve():
                # The current item.json must still point to intact audio until its replacement commits.
                if target_path.exists():
                    filename = f"{uuid.uuid4().hex}-{filename}"
                    localized["audio_filename"] = filename
                    target_path = audio_dir / filename
                new_audio.append(target_path)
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

    return localized_lines, keep_filenames


# Serialized so the audio versions returned describe the files this write left.
@serialized_saved_item_update
def write_saved_item(item):
    normalized = normalize_saved_item(item, slug_hint=item.get("slug") if isinstance(item, dict) else "")
    normalized["tags"] = canonicalize_library_tags(normalized.get("tags"))
    path = saved_item_path(normalized["slug"])
    audio_dir = saved_item_audio_dir(normalized["slug"])
    new_item = not path.parent.exists()
    new_audio = []
    try:
        normalized["lines"], keep_filenames = localize_saved_item_lines(
            normalized["slug"], normalized.get("lines"), default_voice=normalized.get("voice"),
            instructions=normalized.get("prompt"), new_audio=new_audio,
        )
        normalized["line_count"] = len(normalized["lines"])
        path.parent.mkdir(parents=True, exist_ok=True)
        stored = {key: value for key, value in normalized.items() if key not in {"speech_word_state", "pending_meaning_count"}}
        write_file_atomic(path, json.dumps(stored, ensure_ascii=False, indent=2))
    except Exception:
        for target in new_audio:
            with suppress(OSError):
                target.unlink()
        if new_item:
            with suppress(OSError):
                audio_dir.rmdir()
            with suppress(OSError):
                path.parent.rmdir()
        raise

    # Cleanup cannot turn a committed save into a failed request.
    with suppress(OSError):
        for target in audio_dir.iterdir():
            if target.is_file() and target.name not in keep_filenames:
                target.unlink()
        audio_dir.rmdir()
    return attach_saved_item_audio_versions(normalized)


def default_stats_store():
    now = utc_now_iso()
    return {
        "version": 1,
        "created_at": now,
        "updated_at": now,
        "streak_threshold_seconds": DEFAULT_STREAK_THRESHOLD_SECONDS,
        "daily": {},
    }


def normalize_streak_goal_minutes(value):
    try:
        if isinstance(value, bool):
            raise ValueError
        numeric_value = float(value)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Streak goal must be numeric.") from exc

    if not numeric_value.is_integer():
        raise RuntimeError("Streak goal must be a whole number of minutes.")

    goal_minutes = int(numeric_value)
    if goal_minutes < MIN_STREAK_GOAL_MINUTES or goal_minutes > MAX_STREAK_GOAL_MINUTES:
        raise RuntimeError(
            f"Streak goal must be between {MIN_STREAK_GOAL_MINUTES} and {MAX_STREAK_GOAL_MINUTES} minutes."
        )
    if goal_minutes % STREAK_GOAL_STEP_MINUTES != 0:
        raise RuntimeError(f"Streak goal must use {STREAK_GOAL_STEP_MINUTES}-minute increments.")
    return goal_minutes


def stats_streak_threshold_seconds(store):
    try:
        threshold_seconds = float(store.get("streak_threshold_seconds"))
    except (AttributeError, TypeError, ValueError):
        return DEFAULT_STREAK_THRESHOLD_SECONDS

    if not threshold_seconds.is_integer() or int(threshold_seconds) % 60 != 0:
        return DEFAULT_STREAK_THRESHOLD_SECONDS

    try:
        goal_minutes = normalize_streak_goal_minutes(int(threshold_seconds) // 60)
    except RuntimeError:
        return DEFAULT_STREAK_THRESHOLD_SECONDS
    return goal_minutes * 60


def load_stats_store():
    try:
        payload = json.loads(read_stored_text(STATS_PATH))
    except FileNotFoundError:
        return default_stats_store()
    except (ValueError, RecursionError) as exc:
        raise OSError("Stats data is invalid.") from exc
    if (not isinstance(payload, dict) or not isinstance(payload.setdefault("daily", {}), dict)
            or any(not isinstance(day, dict) for day in payload["daily"].values())):
        raise OSError("Stats data is invalid.")
    payload["streak_threshold_seconds"] = stats_streak_threshold_seconds(payload)
    return payload


def save_stats_store(payload):
    payload["updated_at"] = utc_now_iso()
    write_file_atomic(STATS_PATH, json.dumps(payload, ensure_ascii=False, indent=2))


def merge_stats_log(date_value, speaking_seconds, session_increment=0, *, log_id=None):
    return record_stats_log(date_value, speaking_seconds, session_increment, log_id, carry_over=False)["bucket"]


def merge_stats_log_with_carry_over(date_value, speaking_seconds, session_increment=0, *, log_id=None):
    """Log late-night practice, finishing the previous day's goal first."""
    return record_stats_log(date_value, speaking_seconds, session_increment, log_id, carry_over=True)


def record_stats_log(date_value, speaking_seconds, session_increment, log_id, *, carry_over):
    log_date = normalize_stats_date(date_value)
    if carry_over and log_date == date.min:
        raise RuntimeError("Stats date has no previous day for carry-over.")
    date_key = log_date.isoformat()
    if log_id is not None:
        validate_log_id(log_id)
    with STATS_LOCK:
        store = load_stats_store()
        daily = store["daily"]
        # Commit the receipt and its original split with the seconds, even if the reply is lost.
        carried = previous_receipt(store, STATS_PATH, log_id) if log_id is not None else None
        if carried is not None:
            return {
                "bucket": daily.get(date_key) or {"date": date_key, "speaking_seconds": 0, "session_count": 0},
                "carried_bucket": daily.get((log_date - timedelta(days=1)).isoformat()) if carried else None,
                "carried_seconds": carried,
            }
        if carry_over:
            result = merge_carry_over_into_daily(
                daily, log_date, speaking_seconds, session_increment, stats_streak_threshold_seconds(store), utc_now_iso(),
            )
        else:
            bucket = add_to_stats_bucket(daily, date_key, speaking_seconds, session_increment, utc_now_iso())
            result = {"bucket": bucket, "carried_bucket": None, "carried_seconds": 0}
        if log_id is not None:
            store["log_receipts"][log_id] = result["carried_seconds"]
        save_stats_store(store)
        return result


def update_stats_streak_goal(goal_minutes):
    normalized_goal_minutes = normalize_streak_goal_minutes(goal_minutes)
    with STATS_LOCK:
        store = load_stats_store()
        store["streak_threshold_seconds"] = normalized_goal_minutes * 60
        save_stats_store(store)
    return normalized_goal_minutes


def list_vocab_basket():
    with VOCAB_BASKET_LOCK:
        return vocab_basket_service.read_basket_items(VOCAB_BASKET_PATH)


def add_vocab_basket_items(words, sentence="", replace_ids=None, sentences=None):
    with VOCAB_BASKET_LOCK:
        return vocab_basket_service.add_basket_items(
            words,
            sentence,
            replace_ids,
            path=VOCAB_BASKET_PATH,
            now_iso_fn=utc_now_iso,
            sentences=sentences,
        )


def delete_vocab_basket_items(item_ids):
    with VOCAB_BASKET_LOCK:
        return vocab_basket_service.delete_basket_items(item_ids, path=VOCAB_BASKET_PATH)


def writing_topics(topic=None):
    with TAGEBUCH_LOCK:
        return tagebuch_service.writing_topics(TAGEBUCH_ENTRIES_DIR, topic)


def delete_writing_topic(topic):
    with TAGEBUCH_LOCK:
        return tagebuch_service.delete_writing_topic(TAGEBUCH_ENTRIES_DIR, topic)


def generate_writing_topic(category, level, language=None):
    return tagebuch_service.generate_writing_topic(category, level, call_responses_json, language)


def generate_writing_hints(topic, language=None):
    return tagebuch_service.generate_writing_hints(topic, call_responses_json, language)


def tagebuch_speech_voice(entry):
    """The voice of the audio made for the writing's current better version, or empty."""
    script = clean_multiline_text(entry.get("better_text"))
    if not script:
        return ""
    try:
        with LIBRARY_LOCK:
            item = saved_tagebuch_speech_item(entry.get("id") or entry["date"], script, summary_only=True)
    except (OSError, RuntimeError, ValueError):
        return ""
    return normalize_saved_voice_name(item["lines"][0].get("voice") or item.get("voice")) if item else ""


def list_tagebuch_entries():
    with TAGEBUCH_LOCK:
        return tagebuch_service.list_tagebuch_entries(
            entries_dir=TAGEBUCH_ENTRIES_DIR,
            now_iso_fn=utc_now_iso,
            speech_voice_fn=tagebuch_speech_voice,
        )


def load_tagebuch_entry(date_value):
    with TAGEBUCH_LOCK:
        entry = tagebuch_service.load_tagebuch_entry(
            date_value,
            entries_dir=TAGEBUCH_ENTRIES_DIR,
            now_iso_fn=utc_now_iso,
        )
        if entry:
            translation = tagebuch_service.missing_topic_translation(entry.get("topic"), TAGEBUCH_ENTRIES_DIR)
            if translation:
                entry["topic_english"] = translation
        return entry


def save_tagebuch_entry(payload):
    with TAGEBUCH_LOCK:
        return tagebuch_service.save_tagebuch_entry(
            payload,
            entries_dir=TAGEBUCH_ENTRIES_DIR,
            now_iso_fn=utc_now_iso,
        )


def delete_tagebuch_entry(date_value, expected_updated_at=None):
    """Whether the writing was deleted, or None if a version other than the expected one is saved."""
    with TAGEBUCH_LOCK:
        if expected_updated_at is not None:
            current = load_tagebuch_entry(date_value)
            if current and current["updated_at"] != expected_updated_at:
                return None
        # Audio first: if it cannot be removed, the writing stays and can be deleted again.
        delete_tagebuch_speech_item(date_value)
        return tagebuch_service.delete_tagebuch_entry(
            date_value,
            entries_dir=TAGEBUCH_ENTRIES_DIR,
        )


def build_stats_summary(selected_year=None, selected_month=None, today_value=None):
    with STATS_LOCK:
        store = load_stats_store()
    buckets_by_date = date_bucket_map(store)
    today = resolve_stats_today(today_value)
    selected_year = normalize_stats_year(selected_year, today.year)
    selected_month = normalize_stats_month(selected_month, today.month)
    available_years = stats_available_years(buckets_by_date, today.year, selected_year)
    streak_threshold_seconds = stats_streak_threshold_seconds(store)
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
    return openai_service.require_api_key()


def _chatgpt_auth_for_directory(directory):
    # Shared with openai_client's fallback so both use one cached instance.
    return shared_chatgpt_auth(directory)


def get_chatgpt_auth():
    return _chatgpt_auth_for_directory(str(CHATGPT_AUTH_DIR))


def read_response_text(payload):
    return openai_service.read_response_text(payload)


def extract_json_object(text):
    return openai_service.extract_json_object(text)


def post_json(url, payload, timeout_seconds=None):
    return openai_service.post_json(
        url,
        payload,
        timeout_seconds=timeout_seconds,
        require_api_key_fn=require_api_key,
        urlopen_fn=urlopen,
        chatgpt_auth=get_chatgpt_auth() if url == RESPONSES_API_URL else None,
    )


def request_speech(url, payload, timeout_seconds=None):
    return openai_service.request_speech(
        url,
        payload,
        timeout_seconds=timeout_seconds,
        require_api_key_fn=require_api_key,
        connect_fn=speech_connect,
    )


def call_responses_json(system_prompt, user_prompt):
    return openai_service.call_responses_json(
        system_prompt,
        user_prompt,
        text_model=TEXT_MODEL,
        responses_api_url=RESPONSES_API_URL,
        timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS,
        post_json_fn=post_json,
        read_response_text_fn=read_response_text,
        extract_json_object_fn=extract_json_object,
    )


def call_responses_text(system_prompt, user_prompt):
    return openai_service.call_responses_text(
        system_prompt,
        user_prompt,
        text_model=TEXT_MODEL,
        responses_api_url=RESPONSES_API_URL,
        timeout_seconds=RESPONSES_API_TIMEOUT_SECONDS,
        post_json_fn=post_json,
        read_response_text_fn=read_response_text,
        clean_multiline_text_fn=clean_multiline_text,
    )


def clean_response_copy(text):
    return str(text or "").strip()


def normalize_vocab_lemma(value):
    return vocab_service.normalize_vocab_lemma(value)


def lemma_from_meaning_markdown(markdown):
    return vocab_service.lemma_from_meaning_markdown(markdown)


def generate_vocab_meaning_markdown(prompt):
    return openai_service.generate_vocab_meaning_markdown(prompt, call_responses_text_fn=call_responses_text)


def create_tagebuch_feedback(prompt, *, date_value=None, updated_at=None):
    """Asks the connected ChatGPT plan for the Tagebuch tutor's reply."""
    if date_value is not None:
        try:
            original = load_tagebuch_entry(date_value)
        except RuntimeError as exc:
            # A bad ID or damaged file is the request's problem, not the AI service's.
            raise ValueError(str(exc)) from exc
        if not original or original["updated_at"] != updated_at:
            raise ValueError("This writing has changed. Reopen it before asking for feedback.")

    # Keep the network wait outside the lock so other attempts can be edited.
    raw_response = openai_service.generate_tagebuch_feedback_markdown(
        clean_multiline_text(prompt),
        call_responses_text_fn=call_responses_text,
    )
    if date_value is None:
        return {"raw_response": raw_response}
    fields = tagebuch_service.feedback_fields(raw_response)
    with TAGEBUCH_LOCK:
        current = load_tagebuch_entry(date_value)
        if not current or current["updated_at"] != updated_at or current["created_at"] != original["created_at"]:
            return {"entry": None}
        saved = save_tagebuch_entry({**current, **fields})
    return {"raw_response": raw_response, "entry": saved}


def speaking_topics():
    with SPEAKING_LOCK:
        return speaking_service.list_topics(SPEAKING_DIR)


def save_speaking_topic(data):
    with SPEAKING_LOCK:
        return speaking_service.save_topic(SPEAKING_DIR, data)


def delete_speaking_topic(topic_id):
    with SPEAKING_LOCK:
        speaking_service.delete_topic(SPEAKING_DIR, topic_id)


def add_speaking_recording(topic_id, audio, content_type, *, seconds, turns):
    with SPEAKING_LOCK:
        return speaking_service.add_recording(
            SPEAKING_DIR, topic_id, audio, content_type, seconds=seconds, turns=turns,
        )


def delete_speaking_recording(topic_id, recording_id):
    with SPEAKING_LOCK:
        speaking_service.delete_recording(SPEAKING_DIR, topic_id, recording_id)


def speaking_audio_path(topic_id, filename):
    return speaking_service.audio_path(SPEAKING_DIR, topic_id, filename)


def speaking_recording(topic_id, recording_id):
    with SPEAKING_LOCK:
        recording = speaking_service.load_recording(SPEAKING_DIR, topic_id, recording_id)
    words = recording.pop("words")
    result = {"recording": recording, "evaluation": None, "prompt": ""}
    if words is not None:
        spoken = {**recording, "words": words}
        result["evaluation"] = speaking_analysis.evaluate(spoken)
        result["prompt"] = speaking_analysis.feedback_prompt(spoken) if words else ""
    return result


def evaluate_speaking_recording(topic_id, recording_id, audio):
    with SPEAKING_LOCK:
        speaking_service.load_recording(SPEAKING_DIR, topic_id, recording_id)
    # Recognition can take a minute, too long to keep the lock.
    result = recognise_speech(audio)
    with SPEAKING_LOCK:
        speaking_service.update_recording(
            SPEAKING_DIR, topic_id, recording_id,
            words=result["words"], model=result["model"], duration_seconds=result["duration_seconds"],
        )
    return speaking_recording(topic_id, recording_id)


def create_speaking_feedback(topic_id, recording_id):
    prompt = speaking_recording(topic_id, recording_id)["prompt"]
    if not prompt:
        raise ValueError("There is no text to look at yet.")
    feedback = call_responses_text(
        "You are a German tutor. The learner spoke freely and speech recognition wrote it down. "
        "Follow the learner's request exactly, answer in simple German and return Markdown only. "
        "Do not wrap the response in a code fence.",
        prompt,
    )
    if not feedback:
        raise RuntimeError("The feedback reply was empty. Try again.")
    with SPEAKING_LOCK:
        speaking_service.update_recording(SPEAKING_DIR, topic_id, recording_id, feedback=feedback)
    return {"feedback": feedback}


def say_speaking_prompt(text):
    normalized = clean_text(text)
    if not normalized or len(normalized) > speaking_service.LONGEST_TEXT:
        raise ValueError("There is nothing to say.")
    audio, _audio_format = request_local_audio(normalized)
    return audio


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


def vocab_deck_card_path(card_id):
    return vocab_service.vocab_deck_card_path(card_id, cards_dir=VOCAB_DECK_CARDS_DIR)


def list_vocab_cards(query="", bucket="all", *, include_review_delays=True, summary_only=False):
    with VOCAB_DECK_LOCK:
        return vocab_service.list_vocab_cards(
            query=query,
            bucket=bucket,
            include_review_delays=include_review_delays,
            summary_only=summary_only,
            cards_dir=VOCAB_DECK_CARDS_DIR,
            now_iso_fn=utc_now_iso,
            utc_now_fn=utc_now,
        )


def due_vocab_cards(limit=20):
    with VOCAB_DECK_LOCK:
        return vocab_service.due_vocab_cards(
            limit=limit,
            cards_dir=VOCAB_DECK_CARDS_DIR,
            now_iso_fn=utc_now_iso,
            utc_now_fn=utc_now,
        )


def request_vocab_review_audio(text, voice=None):
    selected_voice = normalize_local_voice_name(voice)

    def request_review_audio(text_value, voice=None):
        if not local_voice_status(selected_voice)["ready"]:
            raise RuntimeError(f"Download {local_voice_label(selected_voice)} before playing review audio.")
        audio, _audio_format = request_local_audio(text_value, voice=selected_voice)
        return audio

    return vocab_service.request_vocab_review_audio(
        text,
        selected_voice,
        cache_dir=CACHE_DIR,
        request_audio_fn=request_review_audio,
        audio_format=local_audio_format(selected_voice),
    )


def request_cached_openai_audio(text, voice, cache_dir=None, write_cache_fn=None):
    """Return (audio, format), reusing paid MP3s from before the realtime voices."""
    selected_voice = clean_text(voice).lower()
    cache_voice = f"openai-{selected_voice}"
    cache_dir = cache_dir or CACHE_DIR
    legacy_path = vocab_service.vocab_review_audio_cache_path(
        text, cache_voice, cache_dir=cache_dir, audio_format="mp3",
    )
    legacy = vocab_service.read_vocab_review_audio_cache(legacy_path)
    if legacy is not None:
        return legacy, "mp3"
    if selected_voice not in SUPPORTED_VOICE_OPTIONS:
        raise RuntimeError("That OpenAI voice is unavailable. Choose another voice.")
    audio = vocab_service.request_vocab_review_audio(
        text,
        cache_voice,
        cache_dir=cache_dir,
        request_audio_fn=lambda value, voice=None: request_tts_audio(value, voice=selected_voice),
        audio_format=SPEECH_FORMAT,
        write_cache_fn=write_cache_fn,
    )
    return audio, SPEECH_FORMAT


def request_vocab_sentence_audio(text, voice=None, openai_voice=""):
    """Returns (audio, format) for a card sentence. An OpenAI voice is tried
    first; any OpenAI failure falls back to the local voice."""
    openai_error = ""
    if clean_text(openai_voice) and not openai_key.key_status()["api_key_rejected"]:
        try:
            return request_cached_openai_audio(text, openai_voice)
        except RuntimeError as exc:
            if str(exc) == "Vocabulary review sentence is required.":
                raise
            openai_error = str(exc)
    local_voice = normalize_local_voice_name(voice)
    try:
        return request_vocab_review_audio(text, voice=local_voice), local_audio_format(local_voice)
    except RuntimeError as exc:
        if openai_error:
            raise RuntimeError(f"OpenAI TTS failed: {openai_error} {exc}") from exc
        raise


def schedule_vocab_review_audio_generation(text, voice=None):
    normalized_text = clean_text(text)
    if not normalized_text:
        return

    selected_voice = normalize_local_voice_name(voice)
    audio_path = vocab_service.vocab_review_audio_cache_path(
        normalized_text,
        selected_voice,
        cache_dir=CACHE_DIR,
        audio_format=local_audio_format(selected_voice),
    )
    if audio_path.is_file():
        return

    if not local_voice_status(selected_voice)["ready"]:
        return

    pending_key = vocab_service.vocab_review_audio_cache_key(normalized_text, selected_voice)
    with VOCAB_REVIEW_AUDIO_PENDING_LOCK:
        if pending_key in VOCAB_REVIEW_AUDIO_PENDING:
            return
        VOCAB_REVIEW_AUDIO_PENDING.add(pending_key)

    def generate_audio():
        try:
            request_vocab_review_audio(normalized_text, voice=selected_voice)
        except Exception:
            pass
        finally:
            with VOCAB_REVIEW_AUDIO_PENDING_LOCK:
                VOCAB_REVIEW_AUDIO_PENDING.discard(pending_key)

    Thread(target=generate_audio, daemon=True).start()


def save_vocab_card(
    word,
    surface_word,
    context,
    *args,
    source_title="",
    meaning_markdown="",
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

    with VOCAB_DECK_LOCK:
        result = vocab_service.save_vocab_card(
            word,
            surface_word,
            context,
            context_hidden=context_hidden,
            source_title=source_title,
            source_slug=source_slug,
            source_meaning_key=source_meaning_key,
            meaning_markdown=meaning_markdown,
            cards_dir=VOCAB_DECK_CARDS_DIR,
            now_iso_fn=utc_now_iso,
            utc_now_fn=utc_now,
        )

    if not context_hidden:
        try:
            schedule_vocab_review_audio_generation(context)
        except Exception:
            pass

    return result


def submit_vocab_review(card_key, rating="", *, undo_token=None, expected_updated_at=None):
    with VOCAB_DECK_LOCK:
        return vocab_service.submit_vocab_review(
            card_key,
            rating,
            undo_token=undo_token,
            expected_updated_at=expected_updated_at,
            cards_dir=VOCAB_DECK_CARDS_DIR,
            now_iso_fn=utc_now_iso,
            utc_now_fn=utc_now,
        )


def delete_vocab_card(card_key):
    with VOCAB_DECK_LOCK:
        return vocab_service.delete_vocab_card(
            card_key,
            cards_dir=VOCAB_DECK_CARDS_DIR,
            now_iso_fn=utc_now_iso,
            utc_now_fn=utc_now,
        )


def request_tts_audio(text, voice=None, instructions=None):
    return tts_service.request_tts_audio(
        text,
        voice=voice,
        instructions=instructions,
        request_speech_fn=request_speech,
        normalize_voice_name_fn=normalize_voice_name,
        resolve_voice_instructions_fn=resolve_voice_instructions,
        supported_voice_options=SUPPORTED_VOICE_OPTIONS,
        default_voice=DEFAULT_VOICE_NAME,
        default_instructions=DEFAULT_VOICE_INSTRUCTIONS,
        speech_api_url=SPEECH_API_URL,
        timeout_seconds=SPEECH_API_TIMEOUT_SECONDS,
        voice_model=VOICE_MODEL,
    )


TEXT_CREATE_PROVIDER_OPENAI = "openai"
TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE = "thorsten_libretranslate"
THORSTEN_VOICE_NAME = local_provider_service.THORSTEN_VOICE_NAME
THORSTEN_PIPER_MODELS = {
    "thorsten-low": THORSTEN_PIPER_MODEL_LOW,
    "thorsten-medium": THORSTEN_PIPER_MODEL_MEDIUM,
    "thorsten-high": THORSTEN_PIPER_MODEL_HIGH,
}
THORSTEN_PIPER_DOWNLOADS = {
    f"thorsten-{quality}": files for quality, files in local_downloads.THORSTEN_FILES.items()
}
LIBRETRANSLATE_SOURCE_LANGUAGE = "de"
LIBRETRANSLATE_TARGET_LANGUAGE = "en"
LIBRETRANSLATE_TRANSLATION_LABEL = "German to English translation"
LOCAL_PROVIDER_PROGRESS_LOCK = Lock()
LOCAL_PROVIDER_INSTALL_LOCK = Lock()
LOCAL_PROVIDER_PROGRESS = {
    "active": False,
    "phase": "",
    "part": "",
    "voice": "",
    "current": 0,
    "total": 0,
    "percent": None,
    "error": "",
}
LOCAL_LIBRETRANSLATE_PROCESS = None


def local_provider_progress():
    with LOCAL_PROVIDER_PROGRESS_LOCK:
        return dict(LOCAL_PROVIDER_PROGRESS)


def update_local_provider_progress(**payload):
    with LOCAL_PROVIDER_PROGRESS_LOCK:
        LOCAL_PROVIDER_PROGRESS.update(payload)
        if "error" not in payload and payload.get("phase") != "error":
            LOCAL_PROVIDER_PROGRESS["error"] = ""


def thorsten_model_config_path(model_path):
    path = Path(model_path)
    return Path(f"{path}.json")


def piper_config_path_for_model(model_path):
    configured_config = clean_text(THORSTEN_PIPER_CONFIG)
    if configured_config:
        return Path(configured_config)
    return thorsten_model_config_path(model_path)


def thorsten_file_ready(voice, kind, path):
    file = THORSTEN_PIPER_DOWNLOADS[voice][kind]
    # A user-supplied model or config need not match the bundled voice.
    managed = LOCAL_PROVIDERS_DIR / "thorsten" / file["url"].rsplit("/", 1)[-1]
    return local_downloads.file_ready(path, file["sha256"] if path == managed else "")


def thorsten_model_status(voice):
    selected_voice = normalize_thorsten_voice_name_for_setup(voice)
    model_path = Path(THORSTEN_PIPER_MODELS.get(selected_voice) or THORSTEN_PIPER_MODEL)
    config_path = piper_config_path_for_model(model_path)
    model_installed = thorsten_file_ready(selected_voice, "model", model_path)
    config_installed = thorsten_file_ready(selected_voice, "config", config_path)
    piper_available = bool(THORSTEN_TTS_URL) or (
        local_tool_installed("piper-tts") if piper_is_managed() else bool(shutil.which(THORSTEN_PIPER_BIN))
    )
    return {
        "voice": selected_voice,
        "model_path": str(model_path),
        "config_path": str(config_path),
        "installed": bool(THORSTEN_TTS_URL) or (model_installed and config_installed),
        "model_installed": model_installed,
        "config_installed": config_installed,
        "piper_available": piper_available,
        "ready": bool(THORSTEN_TTS_URL) or (model_installed and config_installed and piper_available),
        "size_bytes": model_path.stat().st_size if model_installed else 0,
    }


def supertonic_ready():
    return (
        local_downloads.tool_is_current("sherpa-onnx", LOCAL_PROVIDERS_DIR / "uv-tools")
        and speech_model_ready(local_voices_service.SUPERTONIC_MODEL)
    )


def local_voice_options():
    """Every local voice, because each can be downloaded where it is chosen."""
    return [*local_voices_service.SUPERTONIC_VOICES, *THORSTEN_VOICE_OPTIONS]


def local_voice_status(voice):
    if voice not in local_voices_service.SUPERTONIC_VOICES:
        return thorsten_model_status(voice)
    ready = supertonic_ready()
    return {"voice": voice, "installed": ready, "piper_available": True, "ready": ready}


def local_voice_label(voice):
    if voice in local_voices_service.SUPERTONIC_VOICES:
        return "Supertonic"
    return voice.replace("thorsten-", "Thorsten ").title()


def local_audio_format(voice):
    if voice in local_voices_service.SUPERTONIC_VOICES:
        return local_voices_service.SUPERTONIC_AUDIO_FORMAT
    return THORSTEN_AUDIO_FORMAT


def ready_local_voices():
    return [*(local_voices_service.SUPERTONIC_VOICES if supertonic_ready() else ()), *ready_thorsten_voices()]


def preferred_local_voice():
    """Supertonic, but whoever has only Thorsten or set up an own voice server keeps that."""
    if THORSTEN_TTS_URL or not supertonic_ready() and any(
        thorsten_model_status(voice)["installed"] for voice in THORSTEN_VOICE_OPTIONS
    ):
        return DEFAULT_THORSTEN_VOICE_NAME
    return next(iter(local_voices_service.SUPERTONIC_VOICES))


def default_local_voice():
    voice = preferred_local_voice()
    return voice if voice in local_voices_service.SUPERTONIC_VOICES else default_ready_thorsten_voice()


def directory_size_bytes(path):
    root = Path(path)
    if not root.exists():
        return 0
    total = 0
    for child in root.rglob("*"):
        try:
            if child.is_file():
                total += child.stat().st_size
        except OSError:
            continue
    return total


def installed_argos_translation_package(source_language=LIBRETRANSLATE_SOURCE_LANGUAGE, target_language=LIBRETRANSLATE_TARGET_LANGUAGE):
    return local_downloads.installed_argos_translation_package(
        LIBRETRANSLATE_MODELS_DIR, source_language, target_language,
    )


def libretranslate_base_url():
    parsed = urlparse(LIBRETRANSLATE_API_URL)
    path = parsed.path or ""
    base_path = path[:-len("/translate")] if path.endswith("/translate") else path
    return parsed._replace(path=base_path or "", params="", query="", fragment="").geturl().rstrip("/")


def libretranslate_languages_url():
    return f"{libretranslate_base_url()}/languages"


def local_provider_libretranslate_ready(timeout_seconds=0.75):
    try:
        with urlopen(libretranslate_languages_url(), timeout=timeout_seconds) as response:
            return getattr(response, "status", 200) == 200
    except Exception:
        return False


def libretranslate_translation_status():
    libretranslate_ready = local_provider_libretranslate_ready()
    if not LIBRETRANSLATE_MANAGED:
        return {
            "source": LIBRETRANSLATE_SOURCE_LANGUAGE,
            "target": LIBRETRANSLATE_TARGET_LANGUAGE,
            "label": LIBRETRANSLATE_TRANSLATION_LABEL,
            "managed": False,
            "package_dir": "",
            "installed": libretranslate_ready,
            "ready": libretranslate_ready,
            "libretranslate_ready": libretranslate_ready,
            "download_required": False,
            "size_bytes": 0,
        }

    installed_package = installed_argos_translation_package()
    # Without the sentence model, the first translation would need the internet.
    installed = installed_package is not None and local_downloads.file_ready(
        local_downloads.sentence_model_path(LIBRETRANSLATE_DATA_DIR), local_downloads.SENTENCE_MODEL["sha256"],
    )
    ready = installed and local_tool_installed("libretranslate")
    return {
        "source": LIBRETRANSLATE_SOURCE_LANGUAGE,
        "target": LIBRETRANSLATE_TARGET_LANGUAGE,
        "label": LIBRETRANSLATE_TRANSLATION_LABEL,
        "managed": True,
        "package_dir": str(LIBRETRANSLATE_MODELS_DIR),
        "installed": installed,
        "ready": ready,
        "libretranslate_ready": libretranslate_ready,
        "download_required": not ready,
        "package": installed_package,
        "size_bytes": directory_size_bytes(installed_package["path"]) if installed_package else 0,
    }


def local_tool_installed(package):
    command = local_downloads.tool_command_path(package, LOCAL_PROVIDERS_DIR)
    return local_downloads.tool_is_current(package, LOCAL_PROVIDERS_DIR / "uv-tools") and bool(shutil.which(str(command)))


def piper_is_managed():
    return Path(THORSTEN_PIPER_BIN) == local_downloads.tool_command_path("piper-tts", LOCAL_PROVIDERS_DIR)


def local_provider_status():
    voices = [local_voice_status(voice) for voice in local_voice_options()]
    translation = libretranslate_translation_status()
    downloads = {
        "voice": any(voice["ready"] for voice in voices if voice["voice"] in THORSTEN_VOICE_OPTIONS),
        "translation": translation["ready"],
        local_voices_service.SUPERTONIC_MODEL: supertonic_ready(),
    }
    status = {
        "provider_dir": str(LOCAL_PROVIDERS_DIR),
        "voice_options": [voice["voice"] for voice in voices],
        "default_voice": preferred_local_voice(),
        "voices": voices,
        "selected_voice": preferred_local_voice(),
        "piper_bin": THORSTEN_PIPER_BIN,
        "tts_url": THORSTEN_TTS_URL,
        "libretranslate_url": libretranslate_base_url(),
        "libretranslate_managed": LIBRETRANSLATE_MANAGED,
        "translation": translation,
        "libretranslate_ready": translation["libretranslate_ready"],
        "downloads": downloads,
        "recognition": recognition_status(),
        "operation": local_provider_progress(),
    }
    status["ready"] = any(voice["ready"] for voice in voices) and translation["ready"]
    return status


def normalize_thorsten_voice_name_for_setup(voice):
    candidate = clean_text(voice).lower()
    if candidate == THORSTEN_VOICE_NAME:
        return DEFAULT_THORSTEN_VOICE_NAME
    if candidate in THORSTEN_VOICE_OPTIONS:
        return candidate
    return DEFAULT_THORSTEN_VOICE_NAME


def require_uv_binary():
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("uv is required to install local Thorsten and LibreTranslate providers.")
    return uv


def local_provider_tool_env():
    uv_cache_dir = LOCAL_PROVIDERS_DIR / "uv-cache"
    uv_tool_dir = LOCAL_PROVIDERS_DIR / "uv-tools"
    uv_cache_dir.mkdir(parents=True, exist_ok=True)
    uv_tool_dir.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "UV_CACHE_DIR": str(uv_cache_dir),
        "UV_TOOL_DIR": str(uv_tool_dir),
        "UV_TOOL_BIN_DIR": str(LOCAL_PROVIDERS_DIR / "bin"),
        # The models are installed by Sprechly; nothing looks for others.
        "ARGOS_PACKAGE_INDEX": "http://127.0.0.1:9/",
        "ARGOS_PACKAGES_DIR": str(LIBRETRANSLATE_MODELS_DIR),
        "XDG_DATA_HOME": str(LIBRETRANSLATE_DATA_DIR),
        "XDG_CACHE_HOME": str(LIBRETRANSLATE_CACHE_DIR),
        "XDG_CONFIG_HOME": str(LIBRETRANSLATE_CONFIG_DIR),
    }


def local_provider_download_error(label, detail):
    """Log the technical cause and return an error the setup panel can show."""
    print(f"Could not download {label}: {detail}", file=sys.stderr)
    return RuntimeError(
        f"Could not download {label}. Check your internet connection and free disk space, then try again."
    )


def install_local_tool(package):
    """Install the pinned tool once and return its command. Later calls need
    no internet."""
    command = local_downloads.tool_command_path(package, LOCAL_PROVIDERS_DIR)
    if local_tool_installed(package):
        return str(command)
    label = {
        "piper-tts": "the local voice program", "libretranslate": "the translation program",
    }.get(package, "the speech program")
    try:
        completed = subprocess.run(
            local_downloads.tool_install_command(require_uv_binary(), package),
            cwd=str(ROOT),
            env=local_provider_tool_env(),
            text=True,
            capture_output=True,
            timeout=900,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise local_provider_download_error(label, "timed out after 15 minutes") from exc
    if completed.returncode != 0:
        raise local_provider_download_error(label, (completed.stderr or completed.stdout or "").strip())
    return str(command)


def ensure_piper():
    if piper_is_managed():
        return install_local_tool("piper-tts")
    if shutil.which(THORSTEN_PIPER_BIN):
        return THORSTEN_PIPER_BIN
    raise RuntimeError(f"Thorsten Piper binary was not found: {THORSTEN_PIPER_BIN}")


def download_provider_file(url, target_path, phase, voice, sha256="", backup_url=""):
    def progress(current, total):
        update_local_provider_progress(
            active=True, phase=phase, voice=voice, current=current, total=total,
            percent=round(current / total * 100) if total else None,
        )

    local_downloads.download_file(
        url, target_path, opener=urlopen, sha256=sha256, backup_url=backup_url, progress=progress,
    )


def wait_for_local_libretranslate(timeout_seconds=local_downloads.LIBRETRANSLATE_START_SECONDS):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if local_provider_libretranslate_ready(timeout_seconds=2):
            return
        if LOCAL_LIBRETRANSLATE_PROCESS is not None and LOCAL_LIBRETRANSLATE_PROCESS.poll() is not None:
            break
        time.sleep(1)
    raise RuntimeError(f"LibreTranslate did not become ready at {libretranslate_base_url()}.")


def install_libretranslate_translation_package():
    if not LIBRETRANSLATE_MANAGED:
        return libretranslate_translation_status()
    status = libretranslate_translation_status()
    if status["installed"]:
        return status

    libretranslate_dir = Path(LIBRETRANSLATE_DATA_DIR)
    archive_path = libretranslate_dir / "translation-model.argosmodel"
    downloads = [(local_downloads.SENTENCE_MODEL, local_downloads.sentence_model_path(libretranslate_dir))]
    package_missing = status["package"] is None
    if package_missing:
        downloads.append((local_downloads.TRANSLATION_MODEL, archive_path))
    try:
        for model, target in downloads:
            download_provider_file(
                model["url"], target, "downloading_translation_model", "",
                sha256=model["sha256"], backup_url=model.get("backup_url", ""),
            )
        if package_missing:
            local_downloads.unpack_translation_model(archive_path, LIBRETRANSLATE_MODELS_DIR, libretranslate_dir)
    except local_downloads.DOWNLOAD_ERRORS as exc:
        raise local_provider_download_error(f"the {LIBRETRANSLATE_TRANSLATION_LABEL} model", exc) from exc
    finally:
        archive_path.unlink(missing_ok=True)

    status = libretranslate_translation_status()
    if not status["installed"]:
        raise RuntimeError(f"{LIBRETRANSLATE_TRANSLATION_LABEL} model did not install correctly.")
    return status


def terminate_local_libretranslate_process(timeout_seconds=10):
    global LOCAL_LIBRETRANSLATE_PROCESS
    process = LOCAL_LIBRETRANSLATE_PROCESS
    if process is None:
        return
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        process.kill()
        try:
            process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            pass
    LOCAL_LIBRETRANSLATE_PROCESS = None


def ensure_libretranslate_running():
    global LOCAL_LIBRETRANSLATE_PROCESS
    if local_provider_libretranslate_ready(timeout_seconds=0.75):
        return
    if not LIBRETRANSLATE_MANAGED:
        raise RuntimeError(f"LibreTranslate is not reachable at {libretranslate_base_url()}.")
    status = libretranslate_translation_status()
    if not status["installed"]:
        raise RuntimeError(f"Download the {LIBRETRANSLATE_TRANSLATION_LABEL} model before generating local practice.")
    if not status["ready"]:
        raise RuntimeError("Set up translation in Settings → Downloads before generating local practice.")

    if LOCAL_LIBRETRANSLATE_PROCESS is not None and LOCAL_LIBRETRANSLATE_PROCESS.poll() is None:
        wait_for_local_libretranslate()
        return

    parsed = urlparse(LIBRETRANSLATE_API_URL)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 5000
    command = local_downloads.tool_command_path("libretranslate", LOCAL_PROVIDERS_DIR)
    # Setups from before the pinned downloads still have the full list.
    local_downloads.write_empty_model_list(LIBRETRANSLATE_DATA_DIR)
    process = subprocess.Popen(
        local_downloads.libretranslate_command(command, host, port),
        cwd=str(ROOT),
        env=local_provider_tool_env(),
    )
    LOCAL_LIBRETRANSLATE_PROCESS = process
    try:
        wait_for_local_libretranslate()
    except Exception:
        terminate_local_libretranslate_process()
        raise


atexit.register(terminate_local_libretranslate_process)


def download_thorsten_voice(voice):
    model_path = Path(THORSTEN_PIPER_MODELS[voice])
    targets = {"model": model_path, "config": piper_config_path_for_model(model_path)}
    for kind, target in targets.items():
        if thorsten_file_ready(voice, kind, target):
            continue
        file = THORSTEN_PIPER_DOWNLOADS[voice][kind]
        download_provider_file(
            file["url"], target, f"downloading_{kind}", voice,
            sha256=file["sha256"], backup_url=file.get("backup_url", ""),
        )


def install_local_provider_voice(voice, part=""):
    """Set up the voice and the translation, or only the named part."""
    if part == "voice":
        selected_voice = normalize_thorsten_voice_name_for_setup(voice)
    else:
        selected_voice = normalize_local_voice_name(voice)
    supertonic = selected_voice in local_voices_service.SUPERTONIC_VOICES
    with LOCAL_PROVIDER_INSTALL_LOCK, LOCAL_DOWNLOAD_LOCK:
        try:
            update_local_provider_progress(
                active=True,
                phase="starting",
                part=part or (local_voices_service.SUPERTONIC_MODEL if supertonic else "voice"),
                voice=selected_voice,
                current=0,
                total=0,
                percent=None,
                error="",
            )
            if not part and supertonic:
                install_speech_files(local_voices_service.SUPERTONIC_MODEL)
            elif part != "translation" and not THORSTEN_TTS_URL:
                ensure_piper()
                try:
                    download_thorsten_voice(selected_voice)
                except local_downloads.DOWNLOAD_ERRORS as exc:
                    error = local_provider_download_error(local_voice_label(selected_voice), exc)
                    fallback = local_downloads.FALLBACK_VOICE
                    # Only Settings > Downloads, where nobody picked a quality.
                    if (
                        part != "voice" or selected_voice == fallback
                        or not isinstance(exc, local_downloads.NETWORK_ERRORS)
                        or fallback not in THORSTEN_VOICE_OPTIONS or THORSTEN_PIPER_CONFIG
                        # A configured model path can serve every quality.
                        or THORSTEN_PIPER_MODELS[fallback] == THORSTEN_PIPER_MODELS[selected_voice]
                    ):
                        raise error from exc
                    try:
                        download_thorsten_voice(fallback)
                    except local_downloads.DOWNLOAD_ERRORS as fallback_exc:
                        raise error from fallback_exc
                    selected_voice = fallback
            if part != "voice":
                update_local_provider_progress(phase="starting", part="translation", percent=None)
                install_libretranslate_translation_package()
                update_local_provider_progress(phase="starting_libretranslate", current=0, total=0, percent=None)
                if LIBRETRANSLATE_MANAGED:
                    # A LibreTranslate that is already running may not be the installed one.
                    install_local_tool("libretranslate")
                if not part or not LIBRETRANSLATE_MANAGED:
                    ensure_libretranslate_running()
            update_local_provider_progress(
                active=False,
                phase="complete",
                voice=selected_voice,
                current=1,
                total=1,
                percent=100,
                error="",
            )
            return local_provider_status()
        except Exception as exc:
            update_local_provider_progress(
                active=False,
                phase="error",
                voice=selected_voice,
                error=str(exc),
            )
            raise


SPEECH_ENGINE = speech_engine_service.SpeechEngine(lambda: speech_engine_service.worker_command(
    local_downloads.tool_python_path("sherpa-onnx", LOCAL_PROVIDERS_DIR / "uv-tools"),
))
atexit.register(SPEECH_ENGINE.close)


def speech_model_ready(name):
    return local_downloads.speech_model_ready(SPEECH_MODELS_DIR / name, name)


def recognition_choice_path():
    return SPEECH_MODELS_DIR / "recognition.txt"


def recognition_status():
    program = local_downloads.tool_is_current("sherpa-onnx", LOCAL_PROVIDERS_DIR / "uv-tools")
    installed = [name for name in local_downloads.RECOGNITION_MODELS if program and speech_model_ready(name)]
    try:
        chosen = clean_text(read_stored_text(recognition_choice_path()))
    except OSError:
        chosen = ""
    return {"installed": installed, "model": chosen if chosen in installed else next(iter(installed), "")}


def install_speech_part(name):
    """A recogniser, which is then the chosen one, or the Supertonic voices. Both run in the same program."""
    with LOCAL_PROVIDER_INSTALL_LOCK, LOCAL_DOWNLOAD_LOCK:
        update_local_provider_progress(
            active=True, phase="starting", part=name, voice="", current=0, total=0, percent=None, error="",
        )
        try:
            install_speech_files(name)
            if name in local_downloads.RECOGNITION_MODELS:
                SPEECH_MODELS_DIR.mkdir(parents=True, exist_ok=True)
                write_file_atomic(recognition_choice_path(), name)
            update_local_provider_progress(active=False, phase="complete", current=1, total=1, percent=100)
            return local_provider_status()
        except Exception as exc:
            update_local_provider_progress(active=False, phase="error", error=str(exc))
            raise


def install_speech_files(name):
    install_local_tool("sherpa-onnx")
    if not speech_model_ready(name):
        install_speech_model(name)


def install_speech_model(name):
    model = local_downloads.SPEECH_MODELS[name]
    archive = SPEECH_MODELS_DIR / f"{name}.tar.bz2"
    try:
        download_provider_file(model["url"], archive, "downloading_model", "", sha256=model["sha256"])
        update_local_provider_progress(phase="unpacking", percent=None)
        # A running worker keeps the old files open, which Windows does not let go.
        SPEECH_ENGINE.close()
        local_downloads.unpack_speech_model(archive, SPEECH_MODELS_DIR / name, name)
    except (*local_downloads.DOWNLOAD_ERRORS, EOFError, tarfile.TarError) as exc:
        label = "speech recognition model" if name in local_downloads.RECOGNITION_MODELS else "Supertonic voices"
        raise local_provider_download_error(f"the {label}", exc) from exc
    finally:
        archive.unlink(missing_ok=True)


def recogniser_files(model):
    # The small model only knows German and needs no lead-in.
    return {"folder": SPEECH_MODELS_DIR / model, "lead_in": SPEECH_LEAD_IN_PATH if model == "parakeet-v3" else None}


def recognise_speech(file, expected=""):
    model = recognition_status()["model"]
    if not model:
        raise ValueError("Set up speech recognition in Settings → Downloads first.")
    result = speech_engine_service.recognise(SPEECH_ENGINE, file, expected=clean_text(expected), **recogniser_files(model))
    return {**result, "model": model}


def ensure_local_voice_ready(voice):
    selected_voice = normalize_local_voice_name(voice)
    if not local_voice_status(selected_voice)["ready"]:
        raise ValueError(f"Download {local_voice_label(selected_voice)} before generating local audio.")


def ensure_local_provider_ready(voice):
    ensure_local_voice_ready(voice)
    translation_status = libretranslate_translation_status()
    if not translation_status["ready"]:
        if translation_status["managed"]:
            if translation_status["installed"]:
                raise ValueError("Set up translation in Settings → Downloads before generating local practice.")
            raise ValueError(f"Download the {LIBRETRANSLATE_TRANSLATION_LABEL} model before generating local practice.")
        raise ValueError(f"LibreTranslate is not reachable at {libretranslate_base_url()}.")
    # An on-demand start is part of generation, not a new setup operation.
    with LOCAL_PROVIDER_INSTALL_LOCK:
        ensure_libretranslate_running()


def normalize_text_create_provider(provider):
    candidate = clean_text(provider).lower().replace("-", "_")
    if candidate in {
        TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE,
        "thorsten",
        "thorsten_libre",
        "thorsten_libretranslate",
        "local",
    }:
        return TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
    return TEXT_CREATE_PROVIDER_OPENAI


def normalize_saved_voice_name(voice):
    candidate = clean_text(voice).lower()
    if candidate in local_voices_service.SUPERTONIC_VOICES:
        return candidate
    if candidate == THORSTEN_VOICE_NAME:
        return normalize_thorsten_voice_name(candidate)
    if candidate in THORSTEN_VOICE_OPTIONS:
        return normalize_thorsten_voice_name(candidate)
    if candidate in DEFAULT_THORSTEN_VOICE_OPTIONS:
        return normalize_thorsten_voice_name(candidate)
    if candidate in RETIRED_VOICE_OPTIONS:
        return candidate
    return normalize_voice_name(voice)


def normalize_thorsten_voice_name(voice):
    return local_provider_service.normalize_thorsten_voice_name(
        voice,
        voice_options=THORSTEN_VOICE_OPTIONS,
        default_voice=DEFAULT_THORSTEN_VOICE_NAME,
    )


def normalize_local_voice_name(voice):
    """The default local voice stands in for any other name."""
    candidate = clean_text(voice).lower()
    if candidate == THORSTEN_VOICE_NAME:
        return normalize_thorsten_voice_name(candidate)
    return candidate if candidate in local_voice_options() else default_local_voice()


def request_local_audio(text, voice=None, instructions=None):
    """Returns (audio, format)."""
    selected_voice = normalize_local_voice_name(voice)
    if selected_voice not in local_voices_service.SUPERTONIC_VOICES:
        return request_thorsten_audio(text, voice=selected_voice, instructions=instructions), THORSTEN_AUDIO_FORMAT
    if not supertonic_ready():
        raise RuntimeError("Set up Supertonic in Settings under Downloads first.")
    recogniser = recognition_status()["model"]
    audio = local_voices_service.speak(
        SPEECH_ENGINE, text, selected_voice,
        folder=SPEECH_MODELS_DIR / local_voices_service.SUPERTONIC_MODEL,
        check=speech_engine_service.recogniser_request(**recogniser_files(recogniser)) if recogniser else None,
    )
    return audio, local_audio_format(selected_voice)


def request_thorsten_audio(text, voice=None, instructions=None):
    if not THORSTEN_TTS_URL and piper_is_managed() and not local_tool_installed("piper-tts"):
        raise RuntimeError("Set up the voice in Settings → Downloads before generating local audio.")
    return local_provider_service.request_thorsten_audio(
        text,
        voice=voice,
        tts_url=THORSTEN_TTS_URL,
        piper_model=THORSTEN_PIPER_MODEL,
        piper_models=THORSTEN_PIPER_MODELS,
        piper_bin=THORSTEN_PIPER_BIN,
        piper_config=THORSTEN_PIPER_CONFIG,
        timeout_seconds=THORSTEN_TTS_TIMEOUT_SECONDS,
        voice_options=THORSTEN_VOICE_OPTIONS,
        default_voice=DEFAULT_THORSTEN_VOICE_NAME,
        urlopen_fn=urlopen,
    )


def normalize_voice_name(voice):
    if clean_text(voice).lower() in RETIRED_VOICE_OPTIONS:
        raise ValueError("That OpenAI voice has been retired. Reload the page and choose another voice.")
    return tts_service.normalize_voice_name(
        voice,
        supported_voice_options=SUPPORTED_VOICE_OPTIONS,
        default_voice=DEFAULT_VOICE_NAME,
    )


def voice_preview_asset_filename(voice):
    return tts_service.voice_preview_asset_filename(
        voice,
        speech_format=VOICE_PREVIEW_FORMAT,
        normalize_voice_name_fn=normalize_voice_name,
        supported_voice_options=SUPPORTED_VOICE_OPTIONS,
        default_voice=DEFAULT_VOICE_NAME,
    )


def resolve_voice_instructions(instructions=None):
    return tts_service.resolve_voice_instructions(
        instructions,
        default_instructions=DEFAULT_VOICE_INSTRUCTIONS,
    )


def build_voice_preview_urls():
    return tts_service.build_voice_preview_urls(
        supported_voice_options=SUPPORTED_VOICE_OPTIONS,
        voice_preview_dir=VOICE_PREVIEW_DIR,
        speech_format=VOICE_PREVIEW_FORMAT,
        normalize_voice_name_fn=normalize_voice_name,
        default_voice=DEFAULT_VOICE_NAME,
    )


def notify_text_create_translation_progress(progress_callback, current, total):
    if progress_callback:
        progress_callback({
            "active": True,
            "phase": "translating",
            "current": current,
            "total": total,
        })


def translate_sentences(sentences, progress_callback=None, speech_transcript=False, finished=None, kinds=None):
    if not sentences:
        return []

    system_prompt = (
        "You translate German into natural English for language learners. "
        "Return JSON only. Preserve one output item per input item. "
        "Do not merge, split, omit, or reorder items."
    )
    transcript_requirements = []
    if speech_transcript:
        system_prompt += (
            " The German comes from an automatic speech-recognition transcript and may contain misheard words, "
            "missing spaces, or wrong punctuation. Translate what the speaker most plausibly said, using the "
            "surrounding sentences as context."
        )
        transcript_requirements = [
            "Fix obvious speech-recognition errors silently; do not mention them in the translation.",
            "If an item is only noise with no recoverable meaning, return an empty string for it.",
        ]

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

            english = normalize_translation_text(item.get("english"))
            # Transcripts may mark a noise item with an explicit empty string; a missing or null
            # value is still a malformed response that gets retried.
            if not english and not (speech_transcript and item.get("english") == ""):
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
                        *transcript_requirements,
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
                provider = (openai_service.text_provider_pin.get() or {}).get("provider")
                kind = "anthropic" if provider == "anthropic_key" else "openai"
                return [(text, kind) for text in translations]

        if len(batch_items) == 1:
            raise RuntimeError("Translation response did not match the sentence count.")

        return []

    finished = {} if finished is None else finished
    translated = []
    total = len(sentences)
    for index in range(0, len(sentences), TRANSLATION_BATCH_SIZE):
        batch = tuple(sentences[index:index + TRANSLATION_BATCH_SIZE])
        if batch not in finished:
            finished[batch] = translate_batch(batch, index + 1)
        results = finished[batch]
        # A malformed batch falls back to single requests. Keep each success before the next call.
        while len(results) < len(batch):
            offset = len(results)
            results.extend(translate_batch([batch[offset]], index + offset + 1))
        for text, kind in results:
            translated.append(text)
            if kinds is not None and text:
                kinds.add(kind)
        notify_text_create_translation_progress(progress_callback, len(translated), total)
    return translated


def translate_sentences_with_libretranslate(sentences, progress_callback=None):
    translated = []
    total = len(sentences or [])
    for sentence in sentences or []:
        translated.extend(
            local_provider_service.translate_sentences_with_libretranslate(
                [sentence],
                api_url=LIBRETRANSLATE_API_URL,
                api_key=LIBRETRANSLATE_API_KEY,
                timeout_seconds=LIBRETRANSLATE_TIMEOUT_SECONDS,
                urlopen_fn=urlopen,
            )
        )
        notify_text_create_translation_progress(progress_callback, min(len(translated), total), total)
    return translated


def translate_sentences_for_provider(sentences, provider=TEXT_CREATE_PROVIDER_OPENAI, progress_callback=None):
    translate_kwargs = {}
    if progress_callback:
        translate_kwargs["progress_callback"] = progress_callback
    if normalize_text_create_provider(provider) == TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE:
        return translate_sentences_with_libretranslate(sentences, **translate_kwargs)
    return translate_sentences(sentences, **translate_kwargs)


def build_lines_with_staged_audio(
    line_blueprints,
    slug,
    staging_audio_dir,
    instructions=None,
    progress_callback=None,
    audio_request_fn=None,
    audio_extension=None,
    voice_normalize_fn=None,
):
    lines = []
    staging_audio_dir.mkdir(parents=True, exist_ok=True)
    try:
        total = len(line_blueprints)
    except TypeError:
        total = 0

    for index, blueprint in enumerate(line_blueprints, start=1):
        if not isinstance(blueprint, dict):
            continue

        german = clean_text(blueprint.get("german"))
        english = normalize_translation_text(blueprint.get("english"))
        normalize_line_voice = voice_normalize_fn or normalize_voice_name
        selected_voice = normalize_line_voice(blueprint.get("voice"))
        request_audio = audio_request_fn or request_tts_audio
        audio = request_audio(german, voice=selected_voice, instructions=instructions)
        extension = audio_extension
        if isinstance(audio, tuple):
            audio, extension = audio
        filename = saved_item_audio_filename_with_extension(index, extension)
        staged_audio_path = staging_audio_dir / filename
        staged_audio_path.write_bytes(audio)
        line = {
            "id": index,
            "german": german,
            "english": english,
            "voice": selected_voice,
            "audio_url": saved_item_audio_url(slug, filename),
            "staged_audio_path": str(staged_audio_path),
        }
        speaker_slot = normalize_speaker_slot(blueprint.get("speaker_slot"))
        if speaker_slot is not None:
            line["speaker_slot"] = speaker_slot
        speaker_name = clean_text(blueprint.get("speaker_name"))
        if speaker_name:
            line["speaker_name"] = speaker_name
        lines.append(line)
        if progress_callback:
            progress_callback({
                "active": True,
                "phase": "generating_audio",
                "current": len(lines),
                "total": total,
            })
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


def fallback_conversation_speaker_voice(index, narrator_voice, used_voices=None):
    selected_narrator_voice = normalize_voice_name(narrator_voice)
    used = set(used_voices or [])
    voice_options = list(SUPPORTED_VOICE_OPTIONS or [])
    for option in voice_options:
        if option != selected_narrator_voice and option not in used:
            return option
    for option in voice_options:
        if option != selected_narrator_voice:
            return option
    return selected_narrator_voice


def normalize_conversation_speaker_configs(conversation_speakers, narrator_voice, secondary_voice=None):
    selected_narrator_voice = normalize_voice_name(narrator_voice)
    configs = []
    used_voices = set()

    if isinstance(conversation_speakers, list) and conversation_speakers:
        for index, item in enumerate(conversation_speakers):
            payload = item if isinstance(item, dict) else {}
            name = clean_text(payload.get("name") or payload.get("speaker_name"))
            raw_voice = clean_text(payload.get("voice")).lower()
            voice = normalize_voice_name(raw_voice) if raw_voice else fallback_conversation_speaker_voice(
                index,
                selected_narrator_voice,
                used_voices,
            )
            configs.append({"name": name, "voice": voice})
            used_voices.add(voice)
        return configs

    selected_secondary_voice = normalize_secondary_voice_name(secondary_voice, selected_narrator_voice)
    return [
        {"name": "", "voice": selected_narrator_voice},
        {"name": "", "voice": selected_secondary_voice},
    ]


def resolve_parsed_conversation_speakers(parsed_speakers, speaker_configs):
    resolved = []
    configs = list(speaker_configs or [])
    configs_by_name = {}
    unnamed_config_indexes = []
    for index, config in enumerate(configs):
        name_key = clean_text(config.get("name")).casefold()
        if name_key and name_key not in configs_by_name:
            configs_by_name[name_key] = index
        elif not name_key:
            unnamed_config_indexes.append(index)

    matched_config_indexes = set()
    exact_match_indexes = {}
    for index, speaker_name in enumerate(parsed_speakers or []):
        config_index = configs_by_name.get(clean_text(speaker_name).casefold())
        if config_index is None:
            continue
        exact_match_indexes[index] = config_index
        matched_config_indexes.add(config_index)

    fallback_config_indexes = [
        index
        for index in unnamed_config_indexes
        if index not in matched_config_indexes
    ]

    for index, speaker_name in enumerate(parsed_speakers or []):
        config_index = exact_match_indexes.get(index)
        if config_index is None and fallback_config_indexes:
            config_index = fallback_config_indexes.pop(0)
        config = configs[config_index] if config_index is not None else None
        if config is None:
            raise ValueError("Add a voice for each speaker in the conversation.")
        resolved.append(
            {
                "name": clean_text(speaker_name) or clean_text(config.get("name")),
                "voice": normalize_voice_name(config.get("voice")),
            }
        )

    return resolved


def build_line_blueprints_from_text(
    text,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    line_texts=None,
    conversation_speakers=None,
):
    selected_voice = normalize_voice_name(voice)
    if coerce_bool_default(conversation_enabled, False):
        parsed = parse_conversation_turns(text)
        speaker_configs = normalize_conversation_speaker_configs(
            conversation_speakers,
            selected_voice,
            secondary_voice=secondary_voice,
        )
        resolved_speakers = resolve_parsed_conversation_speakers(parsed["speakers"], speaker_configs)
        secondary_speaker_voice = resolved_speakers[1]["voice"] if len(resolved_speakers) > 1 else ""

        line_blueprints = []
        for turn in parsed["turns"]:
            speaker_slot = normalize_speaker_slot(turn.get("speaker_slot"))
            blueprint = {
                "german": turn["german"],
                "voice": selected_voice,
            }
            if speaker_slot is not None:
                speaker = resolved_speakers[speaker_slot]
                blueprint["voice"] = speaker["voice"]
                blueprint["speaker_slot"] = speaker_slot
                blueprint["speaker_name"] = speaker["name"]
            line_blueprints.append(blueprint)
        return {
            "line_blueprints": line_blueprints,
            "content": clean_multiline_text(text),
            "secondary_voice": secondary_speaker_voice,
            "speaker_voices": resolved_speakers,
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
        "speaker_voices": [],
        "conversation_enabled": False,
    }


def local_conversation_speakers(speakers, asked_speakers, main_voice):
    """With Supertonic everyone gets an own voice. Thorsten alone reads all roles."""
    names = [speaker["name"] for speaker in speakers]
    voices = [main_voice] * len(names)
    if supertonic_ready():
        voices = local_voices_service.speaker_voices(names, asked_speakers, main_voice, ready_local_voices())
    return [{"name": name, "voice": voice} for name, voice in zip(names, voices)]


def save_practice_item(
    title,
    lines,
    source_type,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    speaker_voices=None,
    instructions=None,
    tags=None,
    content=None,
    source=None,
    audio_provider=None,
    normalize_voice_name_fn=None,
    slug=None,
    tagebuch_date=None,
):
    slug = clean_text(slug) or slugify_title(title)
    now = utc_now_iso()
    resolved_instructions = resolve_voice_instructions(instructions)
    preserved_content = clean_multiline_text(content)
    if not preserved_content:
        preserved_content = "\n".join(line["german"] for line in lines)
    normalize_item_voice = normalize_voice_name_fn or normalize_voice_name
    item = {
        "slug": slug,
        "title": clean_text(title),
        "source_type": source_type,
        "source": clean_text(source),
        "tags": normalize_library_tags(tags),
        "favorite": False,
        "voice": normalize_item_voice(voice),
        "secondary_voice": normalize_secondary_voice_name(secondary_voice, voice)
        if coerce_bool_default(conversation_enabled, False) else "",
        "conversation_enabled": coerce_bool_default(conversation_enabled, False),
        "speaker_voices": speaker_voices if coerce_bool_default(conversation_enabled, False) else [],
        "prompt": resolved_instructions,
        "created_at": now,
        "updated_at": now,
        "last_practiced_at": "",
        "practice_count": 0,
        "practice_seconds": 0,
        "line_count": len(lines),
        "word_count": library_service.saved_item_word_count(lines),
        "content": preserved_content,
        "lines": lines,
    }
    resolved_audio_provider = clean_text(audio_provider)
    if resolved_audio_provider:
        item["audio_provider"] = resolved_audio_provider
    resolved_tagebuch_date = clean_text(tagebuch_date)
    if resolved_tagebuch_date:
        item["tagebuch_date"] = resolved_tagebuch_date

    path = saved_item_path(slug)
    if path.exists():
        existing = normalize_saved_item(read_saved_item_json(path), slug_hint=slug)
        item["created_at"] = existing.get("created_at", now)
        if tags is None:
            item["tags"] = normalize_library_tags(existing.get("tags"))
        if source is None:
            item["source"] = clean_text(existing.get("source"))
        item["favorite"] = coerce_bool_default(existing.get("favorite"), False)
        item["last_practiced_at"] = existing.get("last_practiced_at") or ""
        item["practice_count"] = coerce_non_negative_int_default(existing.get("practice_count"), 0)
        item["practice_seconds"] = coerce_non_negative_int_default(existing.get("practice_seconds"), 0)
        item.update(receipt_fields(existing))

    return write_saved_item(item)


def replacement_audio_generation_target(replace_slug):
    candidate = clean_text(replace_slug)
    if not candidate:
        return None
    if candidate in {".", ".."} or "/" in candidate or "\\" in candidate:
        raise ValueError("Saved speech text is invalid.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise ValueError("Saved speech text not found.")

    item = normalize_saved_item(read_saved_item_json(path), slug_hint=candidate)
    if clean_text(item.get("source_type")).lower() != "speech":
        raise ValueError("Only speech-mode texts can be replaced with generated audio.")
    if any(clean_text(line.get("audio_url")) for line in item.get("lines") or [] if isinstance(line, dict)):
        raise ValueError("Audio is already available for this text.")
    if not clean_multiline_text(item.get("content")) and not item.get("lines"):
        raise ValueError("Saved speech text has no text to generate.")
    return item


def speech_word_entries_safe_for_replacement(item, script, field, normalize_entries):
    script_text = clean_text(script)
    if not script_text:
        return []

    entries = []
    seen = set()
    for line in item.get("lines") or []:
        if not isinstance(line, dict):
            continue
        for entry in normalize_entries(line.get(field)):
            key = clean_text(entry.get("key"))
            context = clean_text(entry.get("context"))
            if not key or not context or key.casefold() in seen:
                continue
            if context not in script_text:
                continue
            seen.add(key.casefold())
            entries.append(entry)
    return entries


def speech_meanings_safe_for_replacement(item, script):
    return speech_word_entries_safe_for_replacement(
        item, script, "speech_meanings", normalize_line_speech_meanings
    )


def speech_meaning_matches_replacement_line(meaning, line):
    context = clean_text(meaning.get("context"))
    line_text = clean_text(line.get("german"))
    if not context or not line_text:
        return False
    if context == line_text or context in line_text:
        return True

    surface = clean_text(meaning.get("surface_word") or meaning.get("word")).casefold()
    return bool(
        surface
        and line_text in context
        and any(token.casefold() == surface for token in library_service.LIBRARY_WORD_RE.findall(line_text))
    )


def attach_speech_meanings_to_replacement_lines(existing, lines, script):
    if not lines:
        return

    # Marks ride along with meanings so a regenerated script keeps both.
    for field, normalize_entries in (
        ("speech_meanings", normalize_line_speech_meanings),
        ("speech_marks", library_service.normalize_line_speech_marks),
    ):
        for entry in speech_word_entries_safe_for_replacement(existing, script, field, normalize_entries):
            target_line = next(
                (line for line in lines if speech_meaning_matches_replacement_line(entry, line)),
                lines[0] if len(lines) == 1 else None,
            )
            if target_line is None:
                continue

            existing_entries = normalize_entries(target_line.get(field))
            existing_keys = {
                clean_text(existing_entry.get("key")).casefold()
                for existing_entry in existing_entries
            }
            entry_key = clean_text(entry.get("key")).casefold()
            if entry_key and entry_key not in existing_keys:
                target_line[field] = existing_entries + [entry]


@serialized_saved_item_update
def save_replacement_practice_item(
    existing,
    title,
    lines,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    speaker_voices=None,
    instructions=None,
    tags=None,
    content=None,
    source=None,
    audio_provider=None,
    normalize_voice_name_fn=None,
    script=None,
):
    # The slug can be reused while audio is being made. Keep edits made since the job started.
    original = existing
    existing = replacement_audio_generation_target(original["slug"])
    if existing["created_at"] != original["created_at"] or existing["content"] != original["content"]:
        raise ValueError("The saved text changed during audio generation. Reopen it and try again.")
    if existing["title"] != original["title"]:
        title = existing["title"]
    if existing["tags"] != original["tags"]:
        tags = existing["tags"]
    if existing["source"] != original["source"]:
        source = existing["source"]
    if script is not None:
        attach_speech_meanings_to_replacement_lines(existing, lines, script)
    now = utc_now_iso()
    resolved_instructions = resolve_voice_instructions(instructions)
    preserved_content = clean_multiline_text(content)
    if not preserved_content:
        preserved_content = "\n".join(line["german"] for line in lines)
    normalize_item_voice = normalize_voice_name_fn or normalize_voice_name

    item = {
        "slug": existing["slug"],
        "title": clean_text(title) or existing.get("title") or "Practice",
        "source_type": "manual",
        "source": clean_text(source) if source is not None else clean_text(existing.get("source")),
        "tags": normalize_library_tags(tags) if tags is not None else normalize_library_tags(existing.get("tags")),
        "favorite": coerce_bool_default(existing.get("favorite"), False),
        "voice": normalize_item_voice(voice),
        "secondary_voice": normalize_secondary_voice_name(secondary_voice, voice)
        if coerce_bool_default(conversation_enabled, False) else "",
        "conversation_enabled": coerce_bool_default(conversation_enabled, False),
        "speaker_voices": speaker_voices if coerce_bool_default(conversation_enabled, False) else [],
        "prompt": resolved_instructions,
        "created_at": existing.get("created_at") or now,
        "updated_at": now,
        "last_practiced_at": existing.get("last_practiced_at") or "",
        "practice_count": coerce_non_negative_int_default(existing.get("practice_count"), 0),
        "practice_seconds": coerce_non_negative_int_default(existing.get("practice_seconds"), 0),
        **receipt_fields(existing),
        "line_count": len(lines),
        "word_count": library_service.saved_item_word_count(lines),
        "content": preserved_content,
        "lines": lines,
    }
    resolved_audio_provider = clean_text(audio_provider)
    if resolved_audio_provider:
        item["audio_provider"] = resolved_audio_provider
    return write_saved_item(item)


def create_item_from_text(
    title,
    text,
    voice,
    secondary_voice=None,
    conversation_enabled=False,
    conversation_speakers=None,
    instructions=None,
    tags=None,
    source=None,
    line_texts=None,
    replace_slug="",
    progress_callback=None,
    provider=TEXT_CREATE_PROVIDER_OPENAI,
    keep_local_conversation=False,
    translate=True,
):
    text_provider = normalize_text_create_provider(provider)
    local_provider = text_provider == TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
    # A local conversation is kept only when asked for: by AI-written texts,
    # audio for a saved conversation, and the create form with Supertonic.
    local_conversation = local_provider and coerce_bool_default(keep_local_conversation, False)
    selected_voice = normalize_local_voice_name(voice) if local_provider else normalize_voice_name(voice)
    asked_speakers = conversation_speakers
    if local_conversation and coerce_bool_default(conversation_enabled, False):
        # The speakers come from the text itself, so one renamed or added there
        # is never missing. The local voices are given out below.
        conversation_speakers = [{"name": name} for name in parse_conversation_turns(text)["speakers"]]
    resolved_input = build_line_blueprints_from_text(
        text,
        selected_voice,
        secondary_voice=secondary_voice,
        conversation_enabled=conversation_enabled if local_conversation or not local_provider else False,
        line_texts=line_texts,
        conversation_speakers=conversation_speakers if local_conversation or not local_provider else None,
    )
    line_blueprints = resolved_input["line_blueprints"]
    if local_provider:
        speakers = local_conversation_speakers(resolved_input["speaker_voices"], asked_speakers, selected_voice)
        for blueprint in line_blueprints:
            slot = blueprint.get("speaker_slot")
            blueprint["voice"] = selected_voice if slot is None else speakers[slot]["voice"]
        if resolved_input["conversation_enabled"]:
            resolved_input["secondary_voice"] = speakers[1]["voice"] if len(speakers) > 1 else selected_voice
            resolved_input["speaker_voices"] = speakers
    german_sentences = [line["german"] for line in line_blueprints]
    slug = None
    with SAVED_ITEM_UPDATE_LOCK:
        replacement_target = replacement_audio_generation_target(replace_slug)
        if replacement_target is not None:
            slug = replacement_target["slug"]
            if slug in AUDIO_REPLACEMENTS_RUNNING:
                raise ValueError("Audio is already being generated for this text.")
            AUDIO_REPLACEMENTS_RUNNING.add(slug)
    item_saved = False
    try:
        if local_provider:
            (ensure_local_provider_ready if translate else ensure_local_voice_ready)(selected_voice)
        english_sentences = [""] * len(line_blueprints)
        if translate:
            notify_text_create_translation_progress(progress_callback, 0, len(line_blueprints))
            translate_kwargs = {"progress_callback": progress_callback} if progress_callback else {}
            english_sentences = translate_sentences_for_provider(
                german_sentences, provider=text_provider, **translate_kwargs,
            )
        for blueprint, english in zip(line_blueprints, english_sentences):
            blueprint["english"] = english

        requested_title = derive_title(title, german_sentences)
        if replacement_target is None:
            resolved_title, slug = reserve_saved_item_identity(requested_title)
        else:
            resolved_title = clean_text(title) or replacement_target.get("title") or requested_title
        resolved_instructions = resolve_voice_instructions(instructions)
        # Cleanup errors are ignored: the staging folder is removed after the
        # item is saved, and a leftover temp folder must not report a saved
        # item (and its paid audio) as failed.
        with tempfile.TemporaryDirectory(
            prefix=f"sprechly-{slug}-",
            dir=str(CACHE_DIR),
            ignore_cleanup_errors=True,
        ) as staging_dir:
            if progress_callback:
                progress_callback({
                    "active": True,
                    "phase": "generating_audio",
                    "current": 0,
                    "total": len(line_blueprints),
                })
            build_lines_kwargs = {"instructions": resolved_instructions}
            if local_provider:
                build_lines_kwargs.update({
                    "audio_request_fn": request_local_audio,
                    "voice_normalize_fn": normalize_saved_voice_name,
                })
            if progress_callback:
                build_lines_kwargs["progress_callback"] = progress_callback
            lines = build_lines_with_staged_audio(
                line_blueprints,
                slug,
                Path(staging_dir) / "audio",
                **build_lines_kwargs,
            )
            if progress_callback:
                progress_callback({
                    "active": True,
                    "phase": "saving",
                    "current": len(lines),
                    "total": len(line_blueprints),
                })
            if replacement_target is not None:
                replacement_script = (
                    "\n".join(german_sentences)
                    if resolved_input["conversation_enabled"]
                    else resolved_input["content"]
                )
                return save_replacement_practice_item(
                    replacement_target,
                    resolved_title,
                    lines,
                    voice=selected_voice,
                    secondary_voice=resolved_input["secondary_voice"],
                    conversation_enabled=resolved_input["conversation_enabled"],
                    speaker_voices=resolved_input["speaker_voices"],
                    instructions=resolved_instructions,
                    tags=tags,
                    content=resolved_input["content"],
                    source=source,
                    audio_provider=text_provider if local_provider else "",
                    normalize_voice_name_fn=normalize_saved_voice_name if local_provider else normalize_voice_name,
                    script=replacement_script,
                )
            saved = save_practice_item(
                resolved_title,
                lines,
                "manual",
                voice=selected_voice,
                secondary_voice=resolved_input["secondary_voice"],
                conversation_enabled=resolved_input["conversation_enabled"],
                speaker_voices=resolved_input["speaker_voices"],
                instructions=resolved_instructions,
                tags=tags,
                content=resolved_input["content"],
                source=source,
                audio_provider=text_provider if local_provider else "",
                normalize_voice_name_fn=normalize_saved_voice_name if local_provider else normalize_voice_name,
                slug=slug,
            )
            item_saved = True
            clear_saved_item_reservation(slug)
            return saved
    finally:
        if replacement_target is not None:
            with SAVED_ITEM_UPDATE_LOCK:
                AUDIO_REPLACEMENTS_RUNNING.discard(slug)
        elif slug and not item_saved:
            discard_saved_item_reservation(slug)


AI_TEXT_PROVIDER_NONE = ai_text_generation_service.AUDIO_PROVIDER_NONE
AI_TEXT_SOURCE = "Generated with AI"


def normalize_ai_text_provider(provider):
    return ai_text_generation_service.normalize_audio_provider(provider, normalize_text_create_provider)


def default_ready_thorsten_voice():
    if thorsten_model_status(DEFAULT_THORSTEN_VOICE_NAME)["ready"]:
        return DEFAULT_THORSTEN_VOICE_NAME
    ready = ready_thorsten_voices()
    return ready[0] if ready else DEFAULT_THORSTEN_VOICE_NAME


def generate_german_text_from_description(description):
    return ai_text_generation_service.generate_german_text_from_description(
        description,
        call_responses_json_fn=call_responses_json,
    )


def create_item_from_description(description, provider=AI_TEXT_PROVIDER_NONE, progress_callback=None, translate=True):
    """Generate a German text from a description and save it.

    No audio saves a speech-mode item; OpenAI or local audio goes through
    the regular text creation, with voices picked for each speaker.
    """
    ai_provider = normalize_ai_text_provider(provider)
    description = ai_text_generation_service.normalize_description(description)
    local_provider = ai_provider == TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
    local_voice = default_local_voice() if local_provider else ""
    # Fail before writing the text when the chosen audio cannot be made.
    if local_provider:
        (ensure_local_provider_ready if translate else ensure_local_voice_ready)(local_voice)
    elif ai_provider == TEXT_CREATE_PROVIDER_OPENAI:
        try:
            require_api_key()
        except RuntimeError as exc:
            raise ValueError(f"OpenAI TTS needs an OpenAI API key. Add one in {SETTINGS_LOCATION}, or choose Local TTS or No audio instead.") from exc

    if progress_callback:
        progress_callback({"active": True, "phase": "writing", "current": 0, "total": 0})
    generated = generate_german_text_from_description(description)
    title = generated["title"]
    text = generated["text"]
    conversation = generated["conversation"]

    if ai_provider == AI_TEXT_PROVIDER_NONE:
        if progress_callback:
            progress_callback({"active": True, "phase": "saving", "current": 0, "total": 0})
        return create_speech_text_item(
            title or derive_title("", split_sentences(text)),
            text,
            source=AI_TEXT_SOURCE,
            conversation_enabled=conversation,
        )

    main_voice, speaker_configs = ai_text_generation_service.plan_audio_voices(
        generated,
        ai_provider,
        local_voice,
        SUPPORTED_VOICE_OPTIONS,
        DEFAULT_VOICE_NAME,
        role_voices=list(local_voices_service.SUPERTONIC_VOICES) if supertonic_ready() else [],
    )
    # create_item_from_text checks local audio again: it may have stopped
    # while the text was being written.
    return create_item_from_text(
        title,
        text,
        main_voice,
        conversation_enabled=conversation,
        conversation_speakers=speaker_configs,
        source=AI_TEXT_SOURCE,
        progress_callback=progress_callback,
        provider=ai_provider,
        keep_local_conversation=True,
        translate=translate,
    )


def ready_thorsten_voices():
    return [voice for voice in THORSTEN_VOICE_OPTIONS if thorsten_model_status(voice)["ready"]]


def resolve_tagebuch_speech_voice(voice=None):
    """The voice to speak with: the OpenAI or local one asked for, else the
    default local one, else any installed one."""
    requested = clean_text(voice).lower()
    if requested in SUPPORTED_VOICE_OPTIONS:
        return requested
    ready = ready_local_voices()
    if not ready:
        raise ValueError("No local voice is installed. Download one in Library > Create first.")

    if requested:
        if requested not in local_voice_options():
            raise ValueError("That local voice is not available.")
        if requested not in ready:
            raise ValueError(f"{local_voice_label(requested)} is not installed.")
        return requested
    return default_local_voice()


def tagebuch_speech_cache_dir(date_key):
    """Paid sentences of one writing, deleted with it."""
    return CACHE_DIR / "tagebuch-speech" / date_key


def clear_tagebuch_speech_cache(date_key):
    path = tagebuch_speech_cache_dir(date_key)
    try:
        retry_while_in_use(lambda: shutil.rmtree(path))
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise RuntimeError("Could not delete this writing's audio. Try again.") from exc


def tagebuch_speech_request(date_value, text):
    try:
        date_key = tagebuch_service.writing_key(date_value)
    except RuntimeError as exc:
        raise ValueError(str(exc)) from exc
    script = clean_multiline_text(text)
    if not script:
        raise ValueError("There is no text to speak.")
    return date_key, script


def saved_tagebuch_speech_item(date_key, script, voice=None, *, summary_only=False):
    """The writing's audio if it still speaks this text, in this voice when one is given."""
    slug = tagebuch_speech_slug(date_key)
    existing = tagebuch_service.read_owned_speech_item(saved_item_path(slug), date_key)
    if not existing:
        return None
    # Summaries need file availability, not tokenization and annotation resolution.
    if not summary_only:
        existing = normalize_saved_item(existing, slug_hint=slug)
    lines = existing.get("lines")
    if not isinstance(lines, list) or not lines or clean_multiline_text(existing.get("content")) != script:
        return None
    for line in lines:
        if not isinstance(line, dict) or (voice and line.get("voice") != voice):
            return None
        # Missing or empty files count as no audio, so the app asks for a voice and makes it again.
        path = audio_storage_path_from_url(line.get("audio_url"))
        try:
            info = path.stat() if path else None
        except FileNotFoundError:
            return None
        if not info or not stat.S_ISREG(info.st_mode) or not info.st_size:
            return None
    return existing if summary_only else attach_saved_item_audio_versions(existing)


def find_tagebuch_speech_item(date_value, text):
    date_key, script = tagebuch_speech_request(date_value, text)
    with TAGEBUCH_LOCK, LIBRARY_LOCK:
        return saved_tagebuch_speech_item(date_key, script)


def require_current_writing(date_key, script):
    entry = tagebuch_service.load_tagebuch_entry(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR)
    if not entry or entry["better_text"] != script:
        raise ValueError("This writing changed or was deleted. Reopen it before creating audio.")


def create_tagebuch_speech_item(date_value, text, voice=None):
    """Speak a Tagebuch text with a local or OpenAI voice, kept out of the library.

    Each attempt has one item, so asking again for the same text and voice
    reuses its audio, and a changed text or voice replaces it. Only the voice
    is needed, not the translation service, so no English is generated.
    """
    date_key, script = tagebuch_speech_request(date_value, text)
    voice = resolve_tagebuch_speech_voice(voice)
    slug = tagebuch_speech_slug(date_key)
    with TAGEBUCH_LOCK, LIBRARY_LOCK:
        if voice in SUPPORTED_VOICE_OPTIONS:
            require_current_writing(date_key, script)
        existing = saved_tagebuch_speech_item(date_key, script, voice)
        if existing:
            return existing

        generation = object()
        TAGEBUCH_SPEECH_GENERATIONS[date_key] = generation
        deletions = TAGEBUCH_SPEECH_DELETIONS.get(date_key, 0)

    try:
        return build_tagebuch_speech_item(date_key, script, voice, slug, generation, deletions)
    finally:
        with TAGEBUCH_LOCK:
            if TAGEBUCH_SPEECH_GENERATIONS.get(date_key) is generation:
                del TAGEBUCH_SPEECH_GENERATIONS[date_key]


def build_tagebuch_speech_item(date_key, script, voice, slug, generation, deletions):
    uses_openai = voice in SUPPORTED_VOICE_OPTIONS

    def check_generation():
        if TAGEBUCH_SPEECH_GENERATIONS.get(date_key) is not generation:
            raise ValueError("Diary audio generation was cancelled.")
        if uses_openai:
            require_current_writing(date_key, script)

    def cache_audio(audio, path):
        # Deletion holds the same lock, so a request from before it leaves nothing behind.
        with TAGEBUCH_LOCK:
            if TAGEBUCH_SPEECH_DELETIONS.get(date_key, 0) == deletions and not path.is_file():
                vocab_service.write_vocab_review_audio_cache(audio, path)

    def request_line_audio(text, voice=None, instructions=None):
        # A deleted or replaced writing must not pay for its remaining sentences.
        with TAGEBUCH_LOCK:
            check_generation()
        if uses_openai:
            cache_dir = tagebuch_speech_cache_dir(date_key)
            audio, audio_format = request_cached_openai_audio(
                text, voice, cache_dir=cache_dir, write_cache_fn=cache_audio,
            )
            # Audio shared from a request that was deleted meanwhile is not cached yet.
            with suppress(OSError):
                cache_audio(audio, vocab_service.vocab_review_audio_cache_path(
                    text, f"openai-{voice}", cache_dir=cache_dir, audio_format=audio_format,
                ))
            return audio, audio_format
        return request_local_audio(text, voice=voice, instructions=instructions)

    line_blueprints = build_line_blueprints_from_text(script, voice)["line_blueprints"]
    for blueprint in line_blueprints:
        blueprint["voice"] = voice
        blueprint["english"] = ""

    title = f"Writing {date_key[8:10]}.{date_key[5:7]}.{date_key[0:4]}"
    with tempfile.TemporaryDirectory(
        prefix=f"sprechly-{slug}-",
        dir=str(CACHE_DIR),
        ignore_cleanup_errors=True,  # see create_item_from_text
    ) as staging_dir:
        lines = build_lines_with_staged_audio(
            line_blueprints,
            slug,
            Path(staging_dir) / "audio",
            audio_request_fn=request_line_audio,
            voice_normalize_fn=normalize_saved_voice_name,
        )
        with TAGEBUCH_LOCK, SAVED_ITEM_UPDATE_LOCK, LIBRARY_LOCK:
            check_generation()
            # A library item may have acquired this slug during synthesis.
            existing = tagebuch_service.read_owned_speech_item(saved_item_path(slug), date_key)
            previous = existing.get("lines") if existing else None
            # Repeated sentences must keep their own marks when only the audio changes.
            if isinstance(previous, list) and len(previous) == len(lines) and all(
                isinstance(old, dict) and old.get("german") == new["german"] for old, new in zip(previous, lines)
            ):
                for old, new in zip(previous, lines):
                    for field in ("speech_meanings", "speech_marks", "note_markdown"):
                        if field in old:
                            new[field] = old[field]
            elif isinstance(previous, list):
                attach_speech_meanings_to_replacement_lines(existing, lines, script)
            return save_practice_item(
                title,
                lines,
                "manual",
                voice=voice,
                content=script,
                audio_provider=(
                    TEXT_CREATE_PROVIDER_OPENAI if uses_openai else TEXT_CREATE_PROVIDER_THORSTEN_LIBRETRANSLATE
                ),
                normalize_voice_name_fn=normalize_saved_voice_name,
                slug=slug,
                tagebuch_date=date_key,
            )


def delete_tagebuch_speech_item(date_value):
    date_key = tagebuch_service.writing_key(date_value)
    slug = tagebuch_speech_slug(date_key)
    with TAGEBUCH_LOCK, SAVED_ITEM_UPDATE_LOCK, LIBRARY_LOCK:
        TAGEBUCH_SPEECH_GENERATIONS.pop(date_key, None)
        TAGEBUCH_SPEECH_DELETIONS[date_key] = TAGEBUCH_SPEECH_DELETIONS.get(date_key, 0) + 1
        clear_tagebuch_speech_cache(date_key)
        try:
            existing = tagebuch_service.read_owned_speech_item(saved_item_path(slug), date_key)
        except ValueError:
            return
        if existing:
            delete_saved_item(slug)


def create_speech_text_item(title, text, tags=None, source=None, conversation_enabled=False):
    script = clean_multiline_text(text)
    if not clean_text(title):
        raise ValueError("Add a title first.")
    if not script:
        raise ValueError("Paste German text first.")

    enabled = coerce_bool_default(conversation_enabled, False)
    if enabled:
        parsed = parse_conversation_turns(script)
        lines = []
        for index, turn in enumerate(parsed["turns"], start=1):
            line = {
                "id": index,
                "german": turn["german"],
                "english": "",
                "audio_url": "",
                "voice": "",
            }
            speaker_slot = normalize_speaker_slot(turn.get("speaker_slot"))
            if speaker_slot is not None:
                line["speaker_slot"] = speaker_slot
                line["speaker_name"] = parsed["speakers"][speaker_slot]
            lines.append(line)
    else:
        lines = [
            {
                "id": 1,
                "german": script,
                "english": "",
                "audio_url": "",
                "voice": "",
            }
        ]

    # Reserve the slug so a concurrent create with the same title cannot
    # write to it before this item is saved.
    resolved_title, slug = reserve_saved_item_identity(clean_text(title))
    item_saved = False
    try:
        saved = save_practice_item(
            resolved_title,
            lines,
            "speech",
            voice=DEFAULT_VOICE_NAME,
            conversation_enabled=enabled,
            speaker_voices=[{"name": speaker} for speaker in parsed["speakers"]] if enabled else [],
            tags=tags,
            content=script,
            source=source,
            slug=slug,
        )
        item_saved = True
        clear_saved_item_reservation(slug)
        return saved
    finally:
        if not item_saved:
            discard_saved_item_reservation(slug)


def translate_saved_item_english(slug, progress_callback=None):
    """Translate a timed transcript sentence by sentence and save it as english_snippets."""
    try:
        item = load_saved_item(slug)
    except RuntimeError as exc:
        # A missing text is a bad request, not an upstream failure.
        raise ValueError(str(exc)) from exc
    lines = item.get("lines") or []
    if not saved_item_is_timed_external_transcript(item) or len(lines) != 1:
        raise ValueError("English translation is only available for imported transcripts.")
    segments = speech_translation_service.translation_segments(lines[0].get("german"), lines[0].get("word_timings"))
    if not segments:
        raise ValueError("This transcript has no timed sentences to translate.")
    with ENGLISH_TRANSLATIONS_LOCK:
        if item["slug"] in ENGLISH_TRANSLATIONS_RUNNING:
            raise ValueError("This text is already being translated.")
        ENGLISH_TRANSLATIONS_RUNNING.add(item["slug"])
    try:
        return save_english_translation(item, lines, segments, progress_callback)
    finally:
        with ENGLISH_TRANSLATIONS_LOCK:
            ENGLISH_TRANSLATIONS_RUNNING.discard(item["slug"])


def save_english_translation(item, lines, segments, progress_callback=None):
    if progress_callback:
        progress_callback({"active": True, "phase": "translating", "current": 0, "total": len(segments)})
    kinds = set()
    translations = translate_sentences(
        [segment["german"] for segment in segments],
        speech_transcript=True,
        finished=ENGLISH_TRANSLATIONS_FINISHED.setdefault(item["slug"], {}),
        kinds=kinds,
        progress_callback=progress_callback,
    )
    snippets = speech_translation_service.english_snippets_from_translations(segments, translations)
    if not snippets:
        ENGLISH_TRANSLATIONS_FINISHED.pop(item["slug"], None)
        # Every sentence came back empty (noise), so saving would show nothing and invite a paid retry.
        raise RuntimeError("No English came back for this transcript. It may be mostly noise.")

    # Reread after the slow translation, under the update lock, so edits made meanwhile are kept
    # and a text deleted meanwhile is not recreated.
    with SAVED_ITEM_UPDATE_LOCK:
        stored_path = saved_item_path(item["slug"])
        if not stored_path.exists():
            raise ValueError("The text was deleted during translation.")
        stored = normalize_saved_item(
            read_saved_item_json(stored_path),
            slug_hint=item["slug"],
        )
        stored_lines = stored.get("lines") or []
        # The English follows the audio clock, so word corrections made meanwhile keep it valid.
        if len(stored_lines) != 1 or (
            stored_lines[0].get("german") != lines[0].get("german")
            and not speech_translation_service.word_times_preserved(
                lines[0].get("word_timings"), stored_lines[0].get("word_timings"),
            )
        ):
            raise ValueError("The transcript changed during translation. Try again.")
        stored_lines[0]["english_snippets"] = snippets
        stored["english_transcript_kind"] = "mixed" if len(kinds) > 1 else next(iter(kinds), "openai")
        write_saved_item(stored)
    ENGLISH_TRANSLATIONS_FINISHED.pop(item["slug"], None)
    return load_saved_item(item["slug"])


def create_youtube_library_item(title, youtube_url, tags=None, progress_callback=None, download_video=False):
    total_steps = 7 if download_video else 6
    requested_title = clean_text(title)
    if not requested_title:
        raise ValueError("Add a title first.")
    requested_url = clean_text(youtube_url)
    if not requested_url:
        raise ValueError("Enter a YouTube URL.")

    if progress_callback:
        progress_callback({
            "active": True,
            "phase": "validating_url",
            "current": 1,
            "total": total_steps,
        })
    video_id = youtube_import_service.extract_youtube_video_id(requested_url)
    canonical_url = youtube_import_service.youtube_url_for_video_id(video_id)
    resolved_title, slug = reserve_saved_item_identity(requested_title)
    item_saved = False

    try:
        if progress_callback:
            progress_callback({
                "active": True,
                "phase": "fetching_transcript",
                "current": 2,
                "total": total_steps,
            })
        transcript = youtube_import_service.fetch_german_transcript(video_id)

        with tempfile.TemporaryDirectory(
            prefix=f"sprechly-youtube-{slug}-",
            dir=str(CACHE_DIR),
            ignore_cleanup_errors=True,  # see create_item_from_text
        ) as staging_dir:
            staging_path = Path(staging_dir)
            if progress_callback:
                progress_callback({
                    "active": True,
                    "phase": "downloading_audio",
                    "current": 3,
                    "total": total_steps,
                })
            staged_audio_path = youtube_import_service.download_youtube_audio(
                canonical_url,
                staging_path / "audio",
                filename_base="source",
            )

            staged_video_path = None
            video_download_error = ""
            if download_video:
                if progress_callback:
                    progress_callback({
                        "active": True,
                        "phase": "downloading_video",
                        "current": 4,
                        "total": total_steps,
                    })
                try:
                    staged_video_path = youtube_import_service.download_youtube_video(
                        canonical_url, staging_path / "video", filename_base="source",
                    )
                except (youtube_import_service.YouTubeVideoImportError, OSError) as exc:
                    video_download_error = str(exc) or "Video download failed."

            if progress_callback:
                progress_callback({
                    "active": True,
                    "phase": "processing_timing",
                    "current": total_steps - 2,
                    "total": total_steps,
                })
            transcript_payload = youtube_import_service.build_transcript_payload(transcript["snippets"])

            if progress_callback:
                progress_callback({
                    "active": True,
                    "phase": "creating_library_item",
                    "current": total_steps - 1,
                    "total": total_steps,
                })

            audio_filename = saved_item_audio_filename_with_extension(1, staged_audio_path.suffix)
            line = {
                "id": 1,
                "german": transcript_payload["text"],
                "english": "",
                "audio_url": saved_item_audio_url(slug, audio_filename),
                "voice": DEFAULT_VOICE_NAME,
                "staged_audio_path": str(staged_audio_path),
                "audio_filename": audio_filename,
                "audio_start": transcript_payload["audio_start"],
                "audio_end": transcript_payload["audio_end"],
                "audio_duration": transcript_payload["audio_duration"],
                "word_timings": transcript_payload["word_timings"],
            }
            now = utc_now_iso()
            item = {
                "slug": slug,
                "title": resolved_title,
                "source_type": "speech",
                "source_kind": "youtube",
                "source": canonical_url,
                "youtube_url": canonical_url,
                "youtube_video_id": video_id,
                "transcript_language_code": transcript.get("language_code") or "de",
                "transcript_kind": "translated"
                if transcript.get("is_translated")
                else ("generated" if transcript.get("is_generated") else "manual"),
                "tags": normalize_library_tags(tags),
                "favorite": False,
                "voice": DEFAULT_VOICE_NAME,
                "secondary_voice": "",
                "conversation_enabled": False,
                "speaker_voices": [],
                "prompt": DEFAULT_VOICE_INSTRUCTIONS,
                "created_at": now,
                "updated_at": now,
                "last_practiced_at": "",
                "practice_count": 0,
                "practice_seconds": 0,
                "line_count": 1,
                "word_count": library_service.saved_item_word_count([line]),
                "content": transcript_payload["text"],
                "lines": [line],
            }
            if staged_video_path:
                try:
                    item["video_url"] = library_service.store_saved_item_video(
                        slug, staged_video_path, library_dir=LIBRARY_DIR,
                    )
                except (ValueError, OSError):
                    video_download_error = "Could not save the downloaded video."
            if video_download_error:
                item["video_download_error"] = video_download_error
            saved = write_saved_item(item)
            item_saved = True
            clear_saved_item_reservation(slug)
            return saved
    finally:
        if not item_saved:
            discard_saved_item_reservation(slug)


def create_easy_german_library_item(
    title,
    audio_filename,
    audio_bytes,
    transcript_filename,
    transcript_bytes,
    tags=None,
    audio_file=None,
    transcript_file=None,
):
    requested_audio_filename = Path(clean_text(audio_filename)).name
    if not requested_audio_filename:
        raise ValueError("Choose the Easy German MP3 file.")
    if Path(requested_audio_filename).suffix.casefold() != ".mp3":
        raise ValueError("The Easy German audio file must be an MP3.")
    audio_stream = audio_file if audio_file is not None else io.BytesIO(bytes(audio_bytes or b""))
    audio_stream.seek(0, 2)
    audio_size = audio_stream.tell()
    audio_stream.seek(0)
    if audio_size <= 0:
        raise ValueError("The Easy German MP3 file is empty.")
    if not easy_german_import_service.mp3_file_is_valid(audio_stream):
        raise ValueError("The selected audio file is not a valid MP3.")
    source_audio_duration = easy_german_import_service.mp3_duration_seconds(audio_stream)

    requested_transcript_filename = Path(clean_text(transcript_filename)).name
    if not requested_transcript_filename:
        raise ValueError("Choose the Easy German HTML transcript.")
    if Path(requested_transcript_filename).suffix.casefold() not in {".html", ".htm"}:
        raise ValueError("The Easy German transcript must be an HTML file.")
    transcript_stream = (
        transcript_file
        if transcript_file is not None
        else io.BytesIO(bytes(transcript_bytes or b""))
    )
    transcript_stream.seek(0, 2)
    transcript_size = transcript_stream.tell()
    transcript_stream.seek(0)
    if transcript_size > easy_german_import_service.MAX_TRANSCRIPT_UPLOAD_BYTES:
        raise ValueError("The Easy German HTML transcript is too large.")
    transcript_payload = transcript_stream.read(easy_german_import_service.MAX_TRANSCRIPT_UPLOAD_BYTES + 1)
    if not transcript_payload:
        raise ValueError("The Easy German HTML transcript is empty.")

    try:
        parsed = easy_german_import_service.parse_easy_german_transcript(
            transcript_payload,
            audio_duration=source_audio_duration,
        )
    except easy_german_import_service.EasyGermanImportError as exc:
        raise ValueError(str(exc)) from exc
    requested_title = clean_text(title) or parsed["title"]
    if not requested_title:
        raise ValueError("Add a title first.")

    resolved_title, slug = reserve_saved_item_identity(requested_title)
    item_saved = False
    try:
        with tempfile.TemporaryDirectory(
            prefix=f"sprechly-easy-german-{slug}-",
            dir=str(CACHE_DIR),
            ignore_cleanup_errors=True,  # see create_item_from_text
        ) as staging_dir:
            staged_audio_path = Path(staging_dir) / "source.mp3"
            audio_stream.seek(0)
            with staged_audio_path.open("wb") as staged_audio_file:
                shutil.copyfileobj(audio_stream, staged_audio_file, length=1024 * 1024)
            audio_filename = saved_item_audio_filename_with_extension(1, ".mp3")
            line = {
                "id": 1,
                "german": parsed["text"],
                "english": "",
                "audio_url": saved_item_audio_url(slug, audio_filename),
                "voice": DEFAULT_VOICE_NAME,
                "staged_audio_path": str(staged_audio_path),
                "audio_filename": audio_filename,
                "audio_start": parsed["audio_start"],
                "audio_end": parsed["audio_end"],
                "audio_duration": parsed["audio_duration"],
                "word_timings": parsed["word_timings"],
                "speech_conversation_turns": [
                    {
                        "speaker_slot": turn.get("speaker_slot"),
                        "speaker_name": turn.get("speaker") or "",
                        "start_char_index": turn["start_char_index"],
                        "end_char_index": turn["end_char_index"],
                        "start_word_index": turn["start_word_index"],
                        "end_word_index": turn["end_word_index"],
                    }
                    for turn in parsed["turns"]
                ],
            }
            now = utc_now_iso()
            item = {
                "slug": slug,
                "title": resolved_title,
                "source_type": "speech",
                "source_kind": easy_german_import_service.EASY_GERMAN_SOURCE_KIND,
                "source": "",
                "transcript_language_code": "de",
                "transcript_kind": easy_german_import_service.EASY_GERMAN_TRANSCRIPT_KIND,
                "tags": normalize_library_tags(tags),
                "favorite": False,
                "voice": DEFAULT_VOICE_NAME,
                "secondary_voice": "",
                "conversation_enabled": len(parsed["speakers"]) >= 2,
                "speaker_voices": [
                    {"name": speaker}
                    for speaker in parsed["speakers"]
                ],
                "prompt": DEFAULT_VOICE_INSTRUCTIONS,
                "created_at": now,
                "updated_at": now,
                "last_practiced_at": "",
                "practice_count": 0,
                "practice_seconds": 0,
                "line_count": 1,
                "word_count": library_service.saved_item_word_count([line]),
                "content": parsed["text"],
                "lines": [line],
            }
            saved = write_saved_item(item)
            item_saved = True
            clear_saved_item_reservation(slug)
            return saved
    finally:
        if not item_saved:
            shutil.rmtree(saved_item_dir(slug), ignore_errors=True)
            discard_saved_item_reservation(slug)


def load_saved_item(slug):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice not found.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")
    item = normalize_saved_item(
        read_saved_item_json(path),
        slug_hint=candidate,
        tag_catalog=library_tag_catalog(),
    )
    attach_saved_item_audio_versions(item)
    progress = saved_item_playback_progress(candidate)
    if progress:
        item["playback_progress"] = progress
    return item


@serialized_saved_item_update
def save_saved_item_playback_progress(slug, word_index=0, total_words=0, position_version=None, *, created_at=None):
    candidate = validated_saved_delete_slug(slug)
    try:
        raw = read_saved_item_json(saved_item_path(candidate))
    except FileNotFoundError:
        if created_at:
            return None
        raise RuntimeError("Saved practice not found.") from None
    item = normalize_saved_item(raw, slug_hint=candidate)
    if created_at and item["created_at"] != created_at:
        return None  # A retry belongs to the deleted text that used this slug.
    if not saved_item_is_timed_external_transcript(item):
        raise RuntimeError("Playback progress is only available for timed transcripts.")

    normalized_index = coerce_non_negative_int_default(word_index, 0)
    normalized_total = coerce_non_negative_int_default(total_words, 0)
    path = saved_item_playback_progress_path(candidate)
    with LIBRARY_LOCK:
        previous = saved_item_playback_progress_payload(candidate) or {}
        previous_version = coerce_non_negative_int_default(previous.get("position_version"), 0)
        requested_version = (
            coerce_non_negative_int_default(position_version, 0)
            if position_version is not None
            else previous_version + 1
        )
        if requested_version < previous_version:
            return saved_item_playback_progress(candidate)
        if normalized_index >= normalized_total:
            normalized_index = 0
        progress = {
            "word_index": normalized_index,
            "total_words": normalized_total,
            "position_version": requested_version,
            "updated_at": utc_now_iso(),
        }
        write_file_atomic(path, json.dumps(progress, ensure_ascii=False, indent=2))
    return progress if normalized_index else None


@serialized_saved_item_update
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
            retry_while_in_use(lambda: shutil.rmtree(item_dir))
        except OSError as exc:
            raise RuntimeError("Could not delete the saved practice.") from exc
    ENGLISH_TRANSLATIONS_FINISHED.pop(candidate, None)

    return {
        "ok": True,
        "slug": candidate,
        "deleted_audio_count": deleted_audio_count,
    }


def add_sample_items():
    """Copy the bundled sample texts into the library, keeping any already there."""
    prepared = []
    added = []
    # Prepare every text on the library filesystem first, so a failed copy adds nothing.
    with tempfile.TemporaryDirectory(prefix=".sprechly-samples-", dir=LIBRARY_DIR) as staging_dir:
        for source in sorted(path for path in SAMPLE_LIBRARY_DIR.iterdir() if path.is_dir()):
            target = saved_item_dir(source.name)
            if target.exists():
                continue
            staged = Path(staging_dir) / source.name
            shutil.copytree(source, staged)
            item_path = staged / "item.json"
            item = json.loads(item_path.read_text(encoding="utf-8"))
            item["created_at"] = item["updated_at"] = utc_now_iso()
            write_file_atomic(item_path, json.dumps(item, ensure_ascii=False, indent=2))
            prepared.append((staged, target))
        with LIBRARY_LOCK:
            for staged, target in prepared:
                if not target.exists():
                    staged.rename(target)
                    added.append(target.name)
    return {"added": added}


def list_saved_items():
    items = []
    entries = load_saved_library_entries()
    catalog = build_library_tag_catalog(entries)
    for payload in entries:
        if saved_item_is_hidden(payload):
            continue
        audio_voices = saved_item_audio_voices(payload)
        items.append(
            {
                "slug": payload.get("slug") or "",
                "title": payload.get("title") or "",
                "line_count": int(payload.get("line_count") or len(payload.get("lines") or [])),
                "updated_at": payload.get("updated_at") or payload.get("created_at") or "",
                "source_type": payload.get("source_type") or "manual",
                "source": clean_text(payload.get("source")),
                "source_kind": clean_text(payload.get("source_kind")),
                "youtube_video_id": clean_text(payload.get("youtube_video_id")),
                "youtube_url": clean_text(payload.get("youtube_url")),
                "transcript_language_code": clean_text(payload.get("transcript_language_code")),
                "transcript_kind": clean_text(payload.get("transcript_kind")),
                "tags": canonicalize_library_tags(payload.get("tags"), catalog=catalog),
                "has_audio": coerce_bool_default(payload.get("has_audio"), False),
                "voice": payload.get("voice") or "",
                "secondary_voice": payload.get("secondary_voice") or "",
                "audio_provider": clean_text(payload.get("audio_provider")),
                "conversation_enabled": saved_item_has_conversation_audio(payload, audio_voices=audio_voices),
                "audio_voices": audio_voices,
                "favorite": coerce_bool_default(payload.get("favorite"), False),
                "created_at": payload.get("created_at") or "",
                "last_practiced_at": payload.get("last_practiced_at") or "",
                "practice_count": coerce_non_negative_int_default(payload.get("practice_count"), 0),
                "practice_seconds": coerce_non_negative_int_default(payload.get("practice_seconds"), 0),
                "word_count": coerce_non_negative_int_default(payload.get("word_count"), 0),
                "pending_meaning_count": payload.get("pending_meaning_count", 0),
            }
        )
    return items


def saved_item_audio_voices(item):
    payload = item if isinstance(item, dict) else {}
    voices = []
    seen = set()

    def push_voice(value):
        voice = clean_text(value).lower()
        if not voice or voice in seen:
            return
        seen.add(voice)
        voices.append(voice)

    push_voice(payload.get("voice"))
    push_voice(payload.get("secondary_voice"))
    for line in payload.get("lines") or []:
        if not isinstance(line, dict) or not clean_text(line.get("audio_url")):
            continue
        push_voice(line.get("voice"))
    return voices


def saved_item_has_conversation_audio(item, audio_voices=None):
    payload = item if isinstance(item, dict) else {}
    if coerce_bool_default(payload.get("conversation_enabled"), False):
        return True

    speaker_slots = set()
    for line in payload.get("lines") or []:
        if not isinstance(line, dict) or not clean_text(line.get("audio_url")):
            continue
        speaker_slot = normalize_speaker_slot(line.get("speaker_slot"))
        if speaker_slot is not None:
            speaker_slots.add(speaker_slot)

    voices = audio_voices if audio_voices is not None else saved_item_audio_voices(payload)
    return len(speaker_slots) > 1 or len(voices) > 1


@serialized_saved_item_update
def mark_saved_item_practiced(slug, practice_seconds=0, count_session=True, *, log_id=None,
                              created_at=None, practiced_at=None):
    candidate = validated_saved_delete_slug(slug)
    if log_id is not None:
        validate_log_id(log_id)
        seconds = coerce_non_negative_int(practice_seconds if practice_seconds is not None else 0, "practice_seconds")
    else:
        seconds = coerce_non_negative_int_default(practice_seconds, 0)
    path = saved_item_path(candidate)
    try:
        raw = read_saved_item_json(path)
    except FileNotFoundError:
        if log_id is not None:
            return None
        raise RuntimeError("Saved practice not found.") from None
    item = normalize_saved_item(raw, slug_hint=candidate)
    if log_id is not None:
        if created_at and item["created_at"] != created_at:
            return None  # The original was deleted and the slug has been reused.
        if previous_receipt(item, path, log_id) is not None:
            return item
        item["log_receipts"][log_id] = 0
    when = parse_saved_item_timestamp(practiced_at) or utc_now()
    previous = parse_saved_item_timestamp(item["last_practiced_at"])
    if previous is None or when > previous:
        item["last_practiced_at"] = when.isoformat()
    if coerce_bool_default(count_session, True):
        item["practice_count"] = coerce_non_negative_int_default(item.get("practice_count"), 0) + 1
    item["practice_seconds"] = coerce_non_negative_int_default(item.get("practice_seconds"), 0) + seconds
    return write_saved_item(item)


@serialized_saved_item_update
def update_saved_item_metadata(slug, tags=None, favorite=None, source=None, title=None):
    candidate = clean_text(slug)
    if not candidate:
        raise RuntimeError("Saved practice slug is required.")

    path = saved_item_path(candidate)
    if not path.exists():
        raise RuntimeError("Saved practice not found.")

    item = normalize_saved_item(read_saved_item_json(path), slug_hint=candidate)
    if title is not None:
        normalized_title = clean_text(title)
        if normalized_title:
            item["title"] = normalized_title
    if tags is not None:
        item["tags"] = normalize_library_tags(tags)
    if source is not None:
        item["source"] = clean_text(source)
    if favorite is not None:
        item["favorite"] = coerce_bool_default(favorite, item.get("favorite", False))
    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


@serialized_saved_item_update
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

    item = normalize_saved_item(read_saved_item_json(path), slug_hint=candidate)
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


def saved_item_is_timed_external_transcript(item):
    """Only an import's own fields mark a timed transcript; a pasted YouTube source link does not."""
    return (
        clean_text(item.get("source_kind")).casefold() in {
            "youtube",
            easy_german_import_service.EASY_GERMAN_SOURCE_KIND,
        }
        or bool(clean_text(item.get("youtube_video_id")))
    )


def saved_item_is_youtube_transcript(item):
    return saved_item_is_timed_external_transcript(item)


def transcript_word_spans(text):
    return youtube_import_service.transcript_word_matches(text)


def normalize_transcript_word_replacement(value):
    return clean_text(value)


def transcript_text_after_word_replacement(text, word_start, word_end, replacement):
    original = str(text or "")
    normalized_replacement = clean_text(replacement)
    prefix = original[:word_start]
    suffix = original[word_end:]
    if normalized_replacement and re.search(r"[,.;:!?…]\s*$", normalized_replacement):
        suffix = re.sub(r"^\s*[,.;:!?…]+", "", suffix, count=1)
    elif not normalized_replacement and not clean_text(prefix):
        suffix = re.sub(r"^\s*[,.;:!?…]+\s*", "", suffix, count=1)

    updated = clean_multiline_text(f"{prefix}{normalized_replacement}{suffix}")
    updated = re.sub(r"[^\S\n]+", " ", updated)
    updated = re.sub(r" *\n *", "\n", updated)
    return re.sub(r"[^\S\n]+([,.;:!?…])", r"\1", updated)


def transcript_word_key(value):
    return clean_text(value).lower()


def transcript_replacement_word_values(value):
    return [span.group(0) for span in transcript_word_spans(value)]


def transcript_adjacent_punctuation_end(text, word_end, next_word_start=None):
    original = str(text or "")
    boundary_end = (
        min(len(original), max(word_end, next_word_start))
        if next_word_start is not None
        else len(original)
    )
    between = original[word_end:boundary_end]
    match = re.match(r"\s*[,.;:!?…]+", between)
    if not match:
        return word_end
    return word_end + match.end()


def transcript_replacement_range(text, spans, word_index, replacement_words):
    match = spans[word_index]
    range_end_index = word_index
    range_end = match.end()
    if len(replacement_words) <= 1:
        replacement_word = replacement_words[0] if replacement_words else ""
        if transcript_word_key(replacement_word) == transcript_word_key(match.group(0)):
            next_word_start = spans[word_index + 1].start() if word_index + 1 < len(spans) else None
            range_end = transcript_adjacent_punctuation_end(text, range_end, next_word_start=next_word_start)
        return {
            "start": match.start(),
            "end": range_end,
            "start_word_index": word_index,
            "end_word_index": range_end_index,
            "word_count": 1,
        }

    if transcript_word_key(replacement_words[0]) != transcript_word_key(match.group(0)):
        return {
            "start": match.start(),
            "end": range_end,
            "start_word_index": word_index,
            "end_word_index": range_end_index,
            "word_count": 1,
        }

    candidate_end_index = word_index
    for offset, replacement_word in enumerate(replacement_words[1:], start=1):
        next_index = word_index + offset
        if next_index >= len(spans):
            return {
                "start": match.start(),
                "end": range_end,
                "start_word_index": word_index,
                "end_word_index": range_end_index,
                "word_count": 1,
            }
        if transcript_word_key(spans[next_index].group(0)) != transcript_word_key(replacement_word):
            return {
                "start": match.start(),
                "end": range_end,
                "start_word_index": word_index,
                "end_word_index": range_end_index,
                "word_count": 1,
            }
        candidate_end_index = next_index

    range_end_index = candidate_end_index
    range_end = spans[range_end_index].end()
    return {
        "start": match.start(),
        "end": range_end,
        "start_word_index": word_index,
        "end_word_index": range_end_index,
        "word_count": range_end_index - word_index + 1,
    }


def shift_transcript_token_index(value, line_word_offset, old_line_word_count, delta):
    token_index = coerce_optional_transcript_index(value)
    if token_index is None or not delta:
        return clean_text(value)

    if line_word_offset <= token_index < line_word_offset + old_line_word_count:
        return str(max(0, token_index + delta))
    if 0 <= token_index < old_line_word_count:
        return str(max(0, token_index + delta))
    return clean_text(value)


def shift_later_global_transcript_meanings(item, target_line, old_word_offset, delta):
    if not delta:
        return

    target_line_id = coerce_non_negative_int_default(target_line.get("id"), 0)
    found_target = False
    line_word_offset = old_word_offset
    for line in item.get("lines") or []:
        if not isinstance(line, dict):
            continue
        if not found_target:
            if line is target_line or coerce_non_negative_int_default(line.get("id"), 0) == target_line_id:
                found_target = True
            continue

        spans = transcript_word_spans(line.get("german"))
        line_word_count = len(spans)
        if line_word_count <= 0:
            continue

        line_id = coerce_non_negative_int_default(line.get("id"), 0)
        for field, normalize_entries in (
            ("speech_meanings", normalize_line_speech_meanings),
            ("speech_marks", library_service.normalize_line_speech_marks),
        ):
            shifted_entries = []
            for entry in normalize_entries(line.get(field)):
                next_entry = dict(entry)
                token_index = coerce_optional_transcript_index(next_entry.get("token_index"))
                token_index_is_clear_global = False
                if token_index is not None and line_word_offset <= token_index < line_word_offset + line_word_count:
                    local_index = token_index - line_word_offset
                    if token_index >= line_word_count:
                        token_index_is_clear_global = True
                    elif 0 <= local_index < len(spans):
                        surface = transcript_word_key(next_entry.get("surface_word") or next_entry.get("word"))
                        local_surface_matches = transcript_word_key(spans[token_index].group(0)) == surface
                        global_surface_matches = transcript_word_key(spans[local_index].group(0)) == surface
                        token_index_is_clear_global = global_surface_matches and not local_surface_matches
                if (
                    token_index is not None
                    and token_index_is_clear_global
                ):
                    next_entry["token_index"] = str(max(0, token_index + delta))
                    if speech_meaning_key_tracks_context(next_entry.get("key")):
                        next_entry["key"] = speech_meaning_storage_key(
                            line_id,
                            next_entry.get("token_index"),
                            next_entry.get("surface_word") or next_entry.get("word"),
                            next_entry.get("context"),
                        )
                shifted_entries.append(next_entry)

            if shifted_entries:
                line[field] = shifted_entries
            else:
                line.pop(field, None)
        line_word_offset += line_word_count


def speech_meaning_key_tracks_context(key):
    try:
        value = json.loads(clean_text(key))
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    return isinstance(value, list) and len(value) == 4


def transcript_context_occurrences(text, context):
    if not context:
        return []

    occurrences = []
    start = 0
    while start <= len(text):
        index = text.find(context, start)
        if index < 0:
            break
        occurrences.append((index, index + len(context)))
        start = index + 1
    return occurrences


def transcript_index_text(value):
    if value is None:
        return ""
    return str(value).strip()


def coerce_optional_transcript_index(value):
    candidate = transcript_index_text(value)
    if not candidate:
        return None
    try:
        index = int(candidate)
    except (TypeError, ValueError):
        return None
    return index if index >= 0 else None


def transcript_line_word_offset(item, target_line):
    target_line_id = coerce_non_negative_int_default(target_line.get("id"), 0)
    word_offset = 0
    for line in item.get("lines") or []:
        if line is target_line or coerce_non_negative_int_default(line.get("id"), 0) == target_line_id:
            return word_offset
        word_offset += len(transcript_word_spans(line.get("german")))
    return 0


def transcript_local_word_index_from_occurrence(meaning, spans, context_ranges):
    occurrence_index = coerce_optional_transcript_index(meaning.get("occurrence_index"))
    surface = transcript_word_key(meaning.get("surface_word") or meaning.get("word"))
    if occurrence_index is None or not surface or not context_ranges:
        return None

    occurrence_count = 0
    for index, span in enumerate(spans):
        if transcript_word_key(span.group(0)) != surface:
            continue
        if not any(start <= span.start() and span.end() <= end for start, end in context_ranges):
            continue
        if occurrence_count == occurrence_index:
            return index
        occurrence_count += 1

    return None


def transcript_local_word_index_from_meaning(meaning, spans, context_ranges, line_word_offset):
    token_index = coerce_optional_transcript_index(meaning.get("token_index"))
    candidates = []
    if token_index is not None:
        if line_word_offset <= token_index < line_word_offset + len(spans):
            candidates.append(token_index - line_word_offset)
        if 0 <= token_index < len(spans) and token_index not in candidates:
            candidates.append(token_index)

    occurrence_word_index = transcript_local_word_index_from_occurrence(meaning, spans, context_ranges)
    if occurrence_word_index is not None and (not candidates or occurrence_word_index in candidates):
        return occurrence_word_index
    if candidates:
        return candidates[0]
    return None


def transcript_context_after_word_replacement(
    context,
    old_text,
    word_start,
    word_end,
    replacement,
    meaning_word_start=None,
    meaning_word_end=None,
):
    normalized_context = clean_text(context)
    if not normalized_context:
        return ""

    old_value = str(old_text or "")
    context_ranges = transcript_context_occurrences(old_value, normalized_context)
    if not context_ranges:
        return normalized_context

    context_range = None
    if meaning_word_start is not None and meaning_word_end is not None:
        context_range = next(
            (
                (start, end)
                for start, end in context_ranges
                if start <= meaning_word_start and meaning_word_end <= end
            ),
            None,
        )
    elif len(context_ranges) == 1:
        context_range = context_ranges[0]

    if context_range is None:
        return normalized_context

    context_start, context_end = context_range
    if word_start < context_start or word_end > context_end:
        return normalized_context

    relative_start = word_start - context_start
    relative_end = word_end - context_start
    return transcript_text_after_word_replacement(
        normalized_context,
        relative_start,
        relative_end,
        replacement,
    )


def shift_speech_conversation_turns_after_transcript_replacement(
    turns,
    char_start,
    char_end,
    replacement_char_count,
    word_start,
    word_end,
    replacement_word_count,
):
    if not isinstance(turns, list):
        return []

    char_delta = replacement_char_count - max(0, char_end - char_start)
    word_delta = replacement_word_count - max(0, word_end - word_start)

    def shifted_boundary(value, edit_start, edit_end, delta, replacement_count, is_end=False):
        position = coerce_non_negative_int_default(value, 0)
        if position <= edit_start:
            return position
        if position >= edit_end:
            return max(0, position + delta)
        return edit_start + (replacement_count if is_end else 0)

    shifted_turns = []
    for turn in turns:
        if not isinstance(turn, dict):
            continue
        shifted = dict(turn)
        shifted["start_char_index"] = shifted_boundary(
            turn.get("start_char_index"),
            char_start,
            char_end,
            char_delta,
            replacement_char_count,
        )
        shifted["end_char_index"] = shifted_boundary(
            turn.get("end_char_index"),
            char_start,
            char_end,
            char_delta,
            replacement_char_count,
            is_end=True,
        )
        shifted["start_word_index"] = shifted_boundary(
            turn.get("start_word_index"),
            word_start,
            word_end,
            word_delta,
            replacement_word_count,
        )
        shifted["end_word_index"] = shifted_boundary(
            turn.get("end_word_index"),
            word_start,
            word_end,
            word_delta,
            replacement_word_count,
            is_end=True,
        )
        if (
            shifted["start_char_index"] < shifted["end_char_index"]
            and shifted["start_word_index"] < shifted["end_word_index"]
        ):
            shifted_turns.append(shifted)
    return shifted_turns


def transcript_text_changed_range(previous, updated):
    old_text = str(previous or "")
    new_text = str(updated or "")
    shared_prefix = 0
    max_prefix = min(len(old_text), len(new_text))
    while shared_prefix < max_prefix and old_text[shared_prefix] == new_text[shared_prefix]:
        shared_prefix += 1

    shared_suffix = 0
    max_suffix = min(len(old_text) - shared_prefix, len(new_text) - shared_prefix)
    while (
        shared_suffix < max_suffix
        and old_text[len(old_text) - shared_suffix - 1] == new_text[len(new_text) - shared_suffix - 1]
    ):
        shared_suffix += 1

    return {
        "start": shared_prefix,
        "old_end": len(old_text) - shared_suffix,
        "new_end": len(new_text) - shared_suffix,
    }


@serialized_saved_item_update
def update_saved_item_transcript_word(slug, line_id, word_index, replacement, expected_word=""):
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

    try:
        resolved_word_index = int(word_index)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Transcript word is invalid.") from exc
    if resolved_word_index < 0:
        raise RuntimeError("Transcript word is invalid.")

    normalized_replacement = normalize_transcript_word_replacement(replacement)
    normalized_expected = clean_text(expected_word)

    item = normalize_saved_item(read_saved_item_json(path), slug_hint=candidate)
    playback_progress = saved_item_playback_progress(candidate)
    if not saved_item_is_timed_external_transcript(item):
        raise RuntimeError("Only timed imported transcripts can be corrected word by word.")

    target_line = None
    for line in item.get("lines", []):
        if coerce_non_negative_int_default(line.get("id"), 0) == resolved_line_id:
            target_line = line
            break

    if target_line is None:
        raise RuntimeError("Saved practice line not found.")

    german = str(target_line.get("german") or "")
    spans = transcript_word_spans(german)
    if resolved_word_index >= len(spans):
        raise RuntimeError("Transcript word was not found.")

    match = spans[resolved_word_index]
    current_word = match.group(0)
    if normalized_expected and current_word != normalized_expected:
        raise RuntimeError("Transcript word changed. Reload the text and try again.")

    line_word_offset = transcript_line_word_offset(item, target_line)
    replacement_words = transcript_replacement_word_values(normalized_replacement)
    replacement_range = transcript_replacement_range(german, spans, resolved_word_index, replacement_words)
    word_start = replacement_range["start"]
    word_end = replacement_range["end"]
    replaced_word_count = replacement_range["word_count"]
    replacement_end_word_index = replacement_range["end_word_index"]
    replacement_word_count = len(replacement_words)
    word_index_delta = replacement_word_count - replaced_word_count
    updated_german = transcript_text_after_word_replacement(
        german,
        word_start,
        word_end,
        normalized_replacement,
    )
    changed_char_range = transcript_text_changed_range(german, updated_german)
    shifted_conversation_turns = shift_speech_conversation_turns_after_transcript_replacement(
        target_line.get("speech_conversation_turns"),
        changed_char_range["start"],
        changed_char_range["old_end"],
        changed_char_range["new_end"] - changed_char_range["start"],
        resolved_word_index,
        replacement_end_word_index + 1,
        replacement_word_count,
    )
    if shifted_conversation_turns:
        target_line["speech_conversation_turns"] = shifted_conversation_turns
    else:
        target_line.pop("speech_conversation_turns", None)
    target_line["german"] = updated_german

    word_timings = []
    for timing in target_line.get("word_timings") or []:
        if not isinstance(timing, dict):
            continue
        next_timing = dict(timing)
        timing_word_index = coerce_non_negative_int_default(next_timing.get("word_index"), 0)
        if resolved_word_index <= timing_word_index <= replacement_end_word_index:
            replacement_offset = timing_word_index - resolved_word_index
            if replacement_offset >= replacement_word_count:
                continue
            next_timing["word_index"] = resolved_word_index + replacement_offset
            next_timing["word"] = replacement_words[replacement_offset]
        elif timing_word_index > replacement_end_word_index:
            next_timing["word_index"] = timing_word_index + word_index_delta
        word_timings.append(next_timing)
    if word_timings:
        target_line["word_timings"] = word_timings
    else:
        target_line.pop("word_timings", None)

    for field, normalize_entries in (
        ("speech_meanings", normalize_line_speech_meanings),
        ("speech_marks", library_service.normalize_line_speech_marks),
    ):
        entries = []
        for entry in normalize_entries(target_line.get(field)):
            next_entry = dict(entry)
            context_ranges = transcript_context_occurrences(german, clean_text(next_entry.get("context")))
            entry_word_index = transcript_local_word_index_from_meaning(
                next_entry,
                spans,
                context_ranges,
                line_word_offset,
            )
            if (
                entry_word_index is not None
                and resolved_word_index <= entry_word_index <= replacement_end_word_index
            ):
                replacement_offset = entry_word_index - resolved_word_index
                replacement_word = replacement_words[replacement_offset] if replacement_offset < replacement_word_count else ""
                old_word = spans[entry_word_index].group(0)
                if transcript_word_key(replacement_word) != transcript_word_key(old_word):
                    continue

            old_token_index = clean_text(next_entry.get("token_index"))
            if entry_word_index is not None and entry_word_index > replacement_end_word_index:
                next_entry["token_index"] = shift_transcript_token_index(
                    next_entry.get("token_index"),
                    line_word_offset,
                    len(spans),
                    word_index_delta,
                )
            token_index_changed = clean_text(next_entry.get("token_index")) != old_token_index
            entry_span = spans[entry_word_index] if entry_word_index is not None else None
            next_context = transcript_context_after_word_replacement(
                next_entry.get("context"),
                german,
                word_start,
                word_end,
                normalized_replacement,
                meaning_word_start=entry_span.start() if entry_span else None,
                meaning_word_end=entry_span.end() if entry_span else None,
            )
            context_changed = next_context and next_context != clean_text(next_entry.get("context"))
            if context_changed:
                next_entry["context"] = next_context
            if (
                (token_index_changed or context_changed)
                and speech_meaning_key_tracks_context(next_entry.get("key"))
            ):
                next_entry["key"] = speech_meaning_storage_key(
                    resolved_line_id,
                    next_entry.get("token_index"),
                    next_entry.get("surface_word") or next_entry.get("word"),
                    next_entry.get("context"),
                )
            entries.append(next_entry)
        if entries:
            target_line[field] = entries
        else:
            target_line.pop(field, None)

    shift_later_global_transcript_meanings(
        item,
        target_line,
        line_word_offset + len(spans),
        word_index_delta,
    )

    item["content"] = library_service.saved_item_content_fallback(
        item.get("lines"),
        source_type=item.get("source_type"),
        conversation_enabled=item.get("conversation_enabled"),
    )
    item["updated_at"] = utc_now_iso()
    saved = write_saved_item(item)
    if playback_progress:
        edited_global_word_index = line_word_offset + resolved_word_index
        replaced_global_end = line_word_offset + replacement_end_word_index
        resume_word_index = playback_progress["word_index"]
        if resume_word_index > replaced_global_end:
            resume_word_index += word_index_delta
        elif resume_word_index >= edited_global_word_index:
            resume_word_index = edited_global_word_index + min(
                resume_word_index - edited_global_word_index,
                max(0, replacement_word_count - 1),
            )
        save_saved_item_playback_progress(
            candidate,
            word_index=max(0, resume_word_index),
            total_words=max(0, playback_progress["total_words"] + word_index_delta),
        )
    return saved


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


def load_saved_item_speech_word_target(slug, line_id, key, token_index, word, surface_word, context):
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

    item = normalize_saved_item(read_saved_item_json(path), slug_hint=candidate)
    target_line = None
    for line in item.get("lines", []):
        if coerce_non_negative_int_default(line.get("id"), 0) == resolved_line_id:
            target_line = line
            break

    if target_line is None:
        raise RuntimeError("Saved practice line not found.")

    return item, target_line, normalized_key, normalized_surface_word, normalized_context


@serialized_saved_item_update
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
    item, target_line, normalized_key, normalized_surface_word, normalized_context = (
        load_saved_item_speech_word_target(slug, line_id, key, token_index, word, surface_word, context)
    )

    # A corrected sentence boundary can move the same meaning to another line.
    key_folded = normalized_key.casefold()
    for line in item["lines"]:
        if "speech_meanings" in line:
            kept = [m for m in line["speech_meanings"] if m["key"].casefold() != key_folded]
            if kept:
                line["speech_meanings"] = kept
            else:
                line.pop("speech_meanings")

    cleaned_meaning = vocab_service.without_empty_sentence_translation(clean_multiline_text(meaning_markdown))
    if cleaned_meaning:
        target_line.setdefault("speech_meanings", []).insert(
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

        clear_marks_for_speech_word(
            item, target_line, line_id, normalized_key, token_index, occurrence_index,
            normalized_surface_word, normalized_context,
        )

    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


def clear_marks_for_speech_word(
    item, line, line_id, key, token_index, occurrence_index, surface_word, context, replace_key=True,
):
    """Remove marks on the word the client acted on, plus any mark stored under the key being written."""
    if library_service.clear_resolved_speech_marks(item, line_id, token_index, occurrence_index, surface_word, context):
        if replace_key:
            clear_speech_marks_for_word(line, key)
        return
    # The word no longer resolves: match it loosely, like the client does, so a
    # mark stored under an older key is replaced or removed instead of duplicated.
    clear_speech_marks_for_word(
        line, key, token_index=token_index, occurrence_index=occurrence_index,
        surface_word=surface_word, context=context,
    )


def clear_speech_marks_for_word(line, key, token_index="", occurrence_index="", surface_word="", context=""):
    """Drop marks for a word whose meaning was just saved."""
    surface = clean_text(surface_word).casefold()
    token = clean_text(token_index)
    occurrence = clean_text(occurrence_index)

    def same_word(mark):
        if clean_text(mark.get("key")).casefold() == clean_text(key).casefold():
            return True
        if clean_text(mark.get("context")) != clean_text(context):
            return False
        if clean_text(mark.get("surface_word") or mark.get("word")).casefold() != surface:
            return False
        return bool(
            (token and clean_text(mark.get("token_index")) == token)
            or (occurrence and clean_text(mark.get("occurrence_index")) == occurrence)
        )

    marks = [
        mark
        for mark in library_service.normalize_line_speech_marks(line.get("speech_marks"))
        if not same_word(mark)
    ]
    if marks:
        line["speech_marks"] = marks
    else:
        line.pop("speech_marks", None)


@serialized_saved_item_update
def update_saved_item_speech_mark(
    slug,
    line_id,
    key="",
    token_index="",
    occurrence_index="",
    word="",
    surface_word="",
    context="",
    marked=True,
):
    item, target_line, normalized_key, normalized_surface_word, normalized_context = (
        load_saved_item_speech_word_target(slug, line_id, key, token_index, word, surface_word, context)
    )

    # An unmark's key comes from a client-side lookup, so trust the resolver instead.
    clear_marks_for_speech_word(
        item, target_line, line_id, normalized_key, token_index, occurrence_index,
        normalized_surface_word, normalized_context, replace_key=bool(marked),
    )
    marks = library_service.normalize_line_speech_marks(target_line.get("speech_marks"))
    if marked:
        if not normalized_context:
            raise RuntimeError("Speech mark context is required.")
        marks.insert(
            0,
            {
                "key": normalized_key,
                "token_index": clean_text(token_index),
                "occurrence_index": clean_text(occurrence_index),
                "word": clean_text(word),
                "surface_word": normalized_surface_word,
                "context": normalized_context,
                "marked_at": utc_now_iso(),
            },
        )

    if marks:
        target_line["speech_marks"] = marks
    else:
        target_line.pop("speech_marks", None)

    item["updated_at"] = utc_now_iso()
    return write_saved_item(item)


configure_handler_runtime(sys.modules[__name__])
phone_access = PhoneAccess(PhoneHandler)


def parse_server_args(argv=None, environ=None):
    environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description="Run the Sprechly local web app.")
    parser.add_argument("--host", default=environ.get("SPRECHLY_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(environ.get("PORT", "8000")))
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser at startup.")
    return parser.parse_args(argv)


class SprechlyServer(ThreadingHTTPServer):
    # The page loads many files at once. With the default queue of 5, Windows refuses
    # some of those connections and the page stays dead.
    request_queue_size = 128
    # On Windows this option would let a second Sprechly share the port.
    allow_reuse_address = os.name != "nt"


def hold_instance_lock():
    """Exit when another Sprechly already uses this data folder."""
    locks, blocked = instance_lock.hold_all([INSTANCE_LOCK_PATH, LIBRARY_LOCK_PATH])
    if locks is None:
        port = instance_lock.read_port(blocked)
        where = f" at http://127.0.0.1:{port}" if port else ""
        raise SystemExit(f"Sprechly is already running with {blocked.parent}{where}. Use that one, or stop it first.")
    return locks


def main(argv=None):
    args = parse_server_args(argv)
    locks = hold_instance_lock()
    server = SprechlyServer((args.host, args.port), SprechlyHandler)
    # Scripts and services have no terminal and should not open tabs.
    if not args.no_browser and sys.stdout is not None and sys.stdout.isatty():
        host = "127.0.0.1" if args.host in ("", "0.0.0.0") else args.host
        # In the background, because a text browser (over SSH) blocks until it closes.
        Thread(target=webbrowser.open, args=(f"http://{host}:{server.server_address[1]}",), daemon=True).start()
    serve(server, locks)


def serve(server, locks):
    """Run a bound server with the locks of hold_instance_lock, which stay held until it exits."""
    host, port = server.server_address[:2]
    for lock in locks:
        # Either lock can be the one that stops a second server, which then reads it.
        instance_lock.write_port(lock, port)
    add_bundled_certificates()
    print(f"Serving Sprechly on http://{host}:{port}")
    print(f"Asset directory: {ASSET_ROOT}")
    print(f"Data directory: {DATA_DIR}")
    print(f"Voice preview directory: {VOICE_PREVIEW_DIR}")
    print(f"Library directory: {LIBRARY_DIR}")
    # Warm the library entry cache so the first page load doesn't pay for it.
    Thread(target=warm_saved_library_entry_cache, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        phone_access.switch(False)


if __name__ == "__main__":
    main()
