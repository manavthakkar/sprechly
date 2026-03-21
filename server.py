import calendar
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
CACHE_DIR = ROOT / ".cache"
SPEECH_CACHE_DIR = CACHE_DIR / "speech"
VOCAB_CACHE_DIR = CACHE_DIR / "vocab"
LIBRARY_DIR = ROOT / "library"
APP_DATA_DIR = ROOT / ".data"
STATS_PATH = APP_DATA_DIR / "stats.json"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
SPEECH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
VOCAB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
STATS_LOCK = Lock()
VOCAB_CACHE_LOCK = Lock()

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
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_RE = re.compile(r"^\d{4}$")
WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
VOCAB_CACHE_VERSION = 7
VOCAB_DETAIL_OPTIONS = {"examples", "grammar"}
VOCAB_EXAMPLE_TOKEN_RE = re.compile(r"[A-Za-zÄÖÜäöüß]+")
VOCAB_EXAMPLE_STOPWORDS = {
    "aber",
    "als",
    "also",
    "am",
    "an",
    "auf",
    "aus",
    "bei",
    "das",
    "dass",
    "dem",
    "den",
    "der",
    "des",
    "die",
    "ein",
    "eine",
    "einem",
    "einen",
    "einer",
    "er",
    "es",
    "für",
    "hat",
    "ich",
    "ihm",
    "im",
    "in",
    "ist",
    "man",
    "mit",
    "nicht",
    "nur",
    "oder",
    "sein",
    "sie",
    "sind",
    "so",
    "und",
    "vom",
    "von",
    "war",
    "wie",
    "wir",
    "wird",
    "zu",
    "zum",
    "zur",
}


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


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


def bucket_for_date(buckets_by_date, bucket_date):
    bucket = buckets_by_date.get(bucket_date)
    if bucket:
        return bucket
    return {
        "date": bucket_date.isoformat(),
        "speaking_seconds": 0,
        "session_count": 0,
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


def build_month_period(buckets_by_date, today):
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for day_number in range(1, days_in_month + 1):
        bucket_date = today.replace(day=day_number)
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
        "label": f"{calendar.month_name[today.month]} {today.year}",
        "year": today.year,
        "month": today.month,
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


def build_stats_summary(selected_year=None):
    with STATS_LOCK:
        store = load_stats_store()
    buckets_by_date = date_bucket_map(store)
    today = datetime.now().date()
    selected_year = normalize_stats_year(selected_year, today.year)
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
        "periods": {
            "week": build_week_period(buckets_by_date, today),
            "month": build_month_period(buckets_by_date, today),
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


def clean_response_copy(text):
    return str(text or "").strip()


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


def empty_vocab_examples_detail():
    return {
        "context_meaning": "",
        "other_meanings": [],
        "examples": [],
    }


def empty_vocab_grammar():
    return {
        "part_of_speech": "",
        "grammar_explanation": "",
        "form_groups": [],
    }


def normalize_vocab_example_items(items, allow_empty=False):
    if isinstance(items, dict):
        items = [items]
    elif not isinstance(items, list):
        if allow_empty:
            return []
        raise RuntimeError("Vocabulary examples response was invalid.")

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
    raise RuntimeError("Vocabulary examples response was invalid.")


def vocab_example_content_tokens(text, word):
    normalized_word = clean_text(word).casefold()
    tokens = []

    for raw_token in VOCAB_EXAMPLE_TOKEN_RE.findall(clean_text(text)):
        token = raw_token.casefold()
        if (
            not token
            or token == normalized_word
            or len(token) < 3
            or token in VOCAB_EXAMPLE_STOPWORDS
        ):
            continue
        tokens.append(token)

    return tokens


def vocab_examples_lack_variety(examples, word):
    if len(examples) < 3:
        return False

    token_sets = []
    token_counts = {}

    for example in examples:
        tokens = set(vocab_example_content_tokens(example.get("german"), word))
        token_sets.append(tokens)
        for token in tokens:
            token_counts[token] = token_counts.get(token, 0) + 1

    if any(count >= len(token_sets) for count in token_counts.values()):
        return True

    for index, left in enumerate(token_sets):
        if not left:
            continue
        for right in token_sets[index + 1:]:
            if not right:
                continue
            overlap = len(left & right)
            union = len(left | right)
            if union and overlap / union >= 0.75:
                return True

    return False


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


def normalize_vocab_examples_detail(value, allow_empty=False):
    if not isinstance(value, dict):
        if allow_empty:
            return empty_vocab_examples_detail()
        raise RuntimeError("Vocabulary examples response was invalid.")

    details = {
        "context_meaning": clean_response_copy(value.get("context_meaning")),
        "other_meanings": normalize_vocab_copy_list(
            value.get("other_meanings"), allow_empty=True
        ),
        "examples": normalize_vocab_example_items(value.get("examples"), allow_empty=True),
    }
    if details["examples"]:
        return details
    if allow_empty:
        return empty_vocab_examples_detail()
    raise RuntimeError("Vocabulary examples response was invalid.")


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
        "examples": empty_vocab_examples_detail(),
        "grammar": empty_vocab_grammar(),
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
    entry["examples"] = normalize_vocab_examples_detail(entry.get("examples"), allow_empty=True)
    entry["grammar"] = normalize_vocab_grammar(entry.get("grammar"), allow_empty=True)
    entry["created_at"] = clean_response_copy(entry.get("created_at")) or defaults["created_at"]
    entry["updated_at"] = clean_response_copy(entry.get("updated_at")) or entry["created_at"]
    return entry


def save_vocab_entry(entry):
    payload = {
        "version": VOCAB_CACHE_VERSION,
        "word": clean_text(entry.get("word")),
        "surface_word": clean_text(entry.get("surface_word") or entry.get("word")),
        "context": clean_text(entry.get("context")),
        "examples": normalize_vocab_examples_detail(entry.get("examples"), allow_empty=True),
        "grammar": normalize_vocab_grammar(entry.get("grammar"), allow_empty=True),
        "created_at": clean_response_copy(entry.get("created_at")) or utc_now_iso(),
        "updated_at": utc_now_iso(),
    }
    path = vocab_cache_path(payload["word"], payload["context"])
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def vocab_detail_present(entry, detail):
    if detail == "examples":
        examples = normalize_vocab_examples_detail(entry.get("examples"), allow_empty=True)
        return bool(examples["examples"])
    if detail == "grammar":
        grammar = normalize_vocab_grammar(entry.get("grammar"), allow_empty=True)
        return bool(
            grammar["part_of_speech"]
            or grammar["grammar_explanation"]
            or grammar["form_groups"]
        )
    return False


def vocab_prompt(detail, word, context, examples_retry=False):
    system_prompt = (
        "You are a German tutor helping an English-speaking learner. "
        "Return JSON only."
    )

    if detail == "examples":
        instruction = (
            f"Give a concise english meaning of the word {word} as used in this sentence: "
            f"{context}. Also provide other meanings of {word} if they exist. "
            f"Then give up to 5 distinct example sentences using {word}, with English translations, "
            f"and use different tenses where natural. Each example must describe a clearly different "
            f"real-world situation. Do not merely rewrite the same sentence idea in different tenses. "
            f"Vary the subject, setting, nouns, verbs, and sentence structure. Avoid reusing the same "
            f"non-target noun or scenario across most examples. Return JSON only with keys "
            f"context_meaning, other_meanings, and examples. other_meanings must be an array. "
            f"examples must be an array of objects with german, english, and tense. If tense "
            f"variation is limited, still provide a short tense label for each example."
        )
        if examples_retry:
            instruction = (
                f"The previous examples were too similar because they reused the same scenario. "
                f"Regenerate them for the word {word} in the sentence {context}. Each example must "
                f"use a clearly different scenario, with different subjects, nouns, and sentence "
                f"structure. Do not just change tense while keeping the same sentence idea. "
                f"Avoid repeating the same non-target noun across the set. Return the same JSON "
                f"schema with context_meaning, other_meanings, and examples."
            )

        payload = {
            "instruction": instruction,
            "output_format": {
                "context_meaning": "Short English meaning in this sentence.",
                "other_meanings": ["Other common English meanings of the word, if any."],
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
    if detail == "examples":
        for attempt in range(2):
            system_prompt, user_prompt = vocab_prompt(
                detail,
                word,
                context,
                examples_retry=attempt > 0,
            )
            payload = call_responses_json(system_prompt, user_prompt)
            examples = normalize_vocab_examples_detail(payload)
            if not vocab_examples_lack_variety(examples["examples"], word):
                return examples
        raise RuntimeError("Vocabulary examples were too similar. Please try again.")

    system_prompt, user_prompt = vocab_prompt(detail, word, context)
    payload = call_responses_json(system_prompt, user_prompt)

    if detail == "grammar":
        return normalize_vocab_grammar(payload)
    raise RuntimeError("Unsupported vocabulary detail.")


def serialize_vocab_entry(entry, cached):
    payload = {
        "word": entry["word"],
        "surface_word": entry["surface_word"],
        "context": entry["context"],
        "cached": cached,
    }

    for field in ("examples", "grammar"):
        if vocab_detail_present(entry, field):
            payload[field] = entry[field]

    return payload


def lookup_vocab(word, surface_word, context, detail):
    if detail not in VOCAB_DETAIL_OPTIONS:
        raise ValueError("Vocabulary detail must be one of examples or grammar.")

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

        self.path = route
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/stats/log":
            self.handle_stats_log_request()
            return
        if self.path == "/api/library/from-text":
            self.handle_text_create_request()
            return
        if self.path == "/api/library/load":
            self.handle_library_load_request()
            return
        if self.path == "/api/vocab/lookup":
            self.handle_vocab_lookup_request()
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
            if query.get("year"):
                selected_year = query["year"][0]
            payload = build_stats_summary(selected_year=selected_year)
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
    print(f"Vocabulary cache directory: {VOCAB_CACHE_DIR}")
    print(f"Library directory: {LIBRARY_DIR}")
    server.serve_forever()


if __name__ == "__main__":
    main()
