"""Stores the learner's own speaking topics and recordings, one folder per topic."""
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sprechly.file_storage import read_stored_text, retry_while_in_use, write_file_atomic
from sprechly.text_processing import clean_text

DEFAULT_MINUTES = {"talk": 4, "discussion": 5}
LONGEST_MINUTES = 30
MOST_POINTS = 30
LONGEST_TEXT = 300
TOPIC_FILE = "topic.json"
AUDIO_TYPES = {"webm": "audio/webm", "ogg": "audio/ogg", "mp4": "audio/mp4"}
_TOPIC_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_RECORDING_ID = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}")
_AUDIO_FILE = re.compile(rf"({_RECORDING_ID.pattern})\.({'|'.join(AUDIO_TYPES)})")


def _now():
    return datetime.now(timezone.utc)


def _topic_folder(folder, topic_id):
    if not isinstance(topic_id, str) or not _TOPIC_ID.fullmatch(topic_id):
        raise ValueError("This topic does not exist.")
    return Path(folder) / topic_id


def _recording_path(folder, topic_id, recording_id):
    if not isinstance(recording_id, str) or not _RECORDING_ID.fullmatch(recording_id):
        raise ValueError("This recording does not exist.")
    return _topic_folder(folder, topic_id) / f"{recording_id}.json"


def _read(path, missing):
    try:
        data = json.loads(read_stored_text(path))
    except FileNotFoundError as exc:
        raise ValueError(missing) from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} is damaged.")
    return data


def _write(path, data):
    write_file_atomic(path, json.dumps(data, ensure_ascii=False))


def normalize_topic(data):
    mode = data.get("mode")
    if mode not in DEFAULT_MINUTES:
        raise ValueError("Choose a talk or a discussion.")
    title = clean_text(data.get("title"))
    if not title:
        raise ValueError("Write a topic first." if mode == "talk" else "Write a question first.")
    points = data.get("points", [])
    if not isinstance(points, list) or not all(isinstance(point, str) for point in points):
        raise ValueError("Points must be a list of texts.")
    points = [point for point in map(clean_text, points) if point]
    if len(title) > LONGEST_TEXT or len(points) > MOST_POINTS or any(len(point) > LONGEST_TEXT for point in points):
        raise ValueError(f"Use at most {MOST_POINTS} points with at most {LONGEST_TEXT} characters each.")
    minutes = data.get("minutes", DEFAULT_MINUTES[mode])
    if type(minutes) is not int or not 1 <= minutes <= LONGEST_MINUTES:
        raise ValueError(f"Choose between 1 and {LONGEST_MINUTES} minutes.")
    return {"mode": mode, "title": title, "points": points, "minutes": minutes}


def normalize_recording(data):
    topic = normalize_topic(data)
    seconds = data.get("duration_seconds")
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not 0 <= seconds < 24 * 3600:
        raise ValueError("The length of the recording is missing.")
    turns = data.get("turns", [])
    if not isinstance(turns, list):
        raise ValueError("The turns of the discussion are damaged.")
    words = data.get("words")
    try:
        turns = [{"prompt": clean_text(turn["prompt"]), "start": float(turn["start"])} for turn in turns]
        if words is not None:
            words = [{"word": str(word["word"]), "start": float(word["start"]), "end": float(word["end"])} for word in words]
    except (TypeError, KeyError, ValueError) as exc:
        raise ValueError("The recording is damaged.") from exc
    if not _AUDIO_FILE.fullmatch(str(data.get("file"))) or data["file"].rsplit(".", 1)[0] != data.get("id"):
        raise ValueError("The recording has no audio file.")
    return {
        **topic, "id": data["id"], "created_at": str(data.get("created_at") or ""), "file": data["file"],
        "duration_seconds": round(float(seconds), 2), "turns": turns, "words": words,
        "model": str(data.get("model") or ""), "feedback": str(data.get("feedback") or ""),
    }


def load_topic(folder, topic_id):
    data = _read(_topic_folder(folder, topic_id) / TOPIC_FILE, "This topic does not exist.")
    return {
        "id": topic_id, **normalize_topic(data),
        "created_at": str(data.get("created_at") or ""), "updated_at": str(data.get("updated_at") or ""),
    }


def save_topic(folder, data):
    topic = normalize_topic(data)
    now = _now().isoformat()
    topic_id, created_at = data.get("id"), now
    if topic_id:
        created_at = load_topic(folder, topic_id)["created_at"]
    else:
        topic_id = uuid.uuid4().hex
    path = _topic_folder(folder, topic_id)
    path.mkdir(parents=True, exist_ok=True)
    _write(path / TOPIC_FILE, {**topic, "created_at": created_at, "updated_at": now})
    return load_topic(folder, topic_id)


def recordings(folder, topic_id):
    """The recordings of a topic, the newest first. A damaged one must not hide the others."""
    found = []
    for path in sorted(_topic_folder(folder, topic_id).glob("*.json"), reverse=True):
        if _RECORDING_ID.fullmatch(path.stem):
            try:
                found.append(load_recording(folder, topic_id, path.stem))
            except (OSError, ValueError):
                continue
    return found


def list_topics(folder):
    topics = []
    if not Path(folder).is_dir():
        return topics
    for path in Path(folder).iterdir():
        if not _TOPIC_ID.fullmatch(path.name) or not (path / TOPIC_FILE).is_file():
            continue
        try:
            topic = load_topic(folder, path.name)
        except (OSError, ValueError):
            continue
        topics.append({**topic, "recordings": [{
            key: recording[key] for key in ("id", "created_at", "duration_seconds")
        } | {
            "words_per_minute": round(len(recording["words"]) * 60 / recording["duration_seconds"])
            if recording["words"] and recording["duration_seconds"] else None,
        } for recording in recordings(folder, path.name)]})
    return sorted(topics, key=lambda topic: max(
        [topic["updated_at"], *(recording["created_at"] for recording in topic["recordings"])],
    ), reverse=True)


def delete_topic(folder, topic_id):
    load_topic(folder, topic_id)
    retry_while_in_use(lambda: shutil.rmtree(_topic_folder(folder, topic_id)))


def add_recording(folder, topic_id, audio, content_type, *, seconds, turns):
    topic = load_topic(folder, topic_id)
    suffix = next((suffix for suffix, kind in AUDIO_TYPES.items() if kind == content_type), None)
    if suffix is None:
        raise ValueError("This kind of recording is not supported.")
    now = _now()
    recording_id = f"{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    recording = normalize_recording({
        **topic, "id": recording_id, "created_at": now.isoformat(), "file": f"{recording_id}.{suffix}",
        "duration_seconds": seconds, "turns": turns,
    })
    path = _recording_path(folder, topic_id, recording_id)
    with path.with_name(recording["file"]).open("xb") as target:
        shutil.copyfileobj(audio, target)
        empty = not target.tell()
    if empty:
        path.with_name(recording["file"]).unlink()
        raise ValueError("The recording is empty.")
    _write(path, recording)
    return {**recording, "topic_id": topic_id}


def load_recording(folder, topic_id, recording_id):
    path = _recording_path(folder, topic_id, recording_id)
    return {**normalize_recording(_read(path, "This recording does not exist.")), "topic_id": topic_id}


def update_recording(folder, topic_id, recording_id, **changes):
    recording = normalize_recording({**load_recording(folder, topic_id, recording_id), **changes})
    _write(_recording_path(folder, topic_id, recording_id), recording)
    return {**recording, "topic_id": topic_id}


def delete_recording(folder, topic_id, recording_id):
    path = _recording_path(folder, topic_id, recording_id)
    for file in [path, *(path.with_suffix(f".{suffix}") for suffix in AUDIO_TYPES)]:
        retry_while_in_use(lambda: file.unlink(missing_ok=True))


def audio_path(folder, topic_id, filename):
    if not _TOPIC_ID.fullmatch(topic_id) or not _AUDIO_FILE.fullmatch(filename):
        return None
    path = Path(folder) / topic_id / filename
    return path if path.is_file() and not path.is_symlink() else None


def backup_names(folder):
    """The files a backup holds, each record before what belongs to it."""
    names = []
    for path in sorted(Path(folder).iterdir()) if Path(folder).is_dir() else ():
        if not (path / TOPIC_FILE).is_file():
            continue
        names.append(f"{path.name}/{TOPIC_FILE}")
        files = {file.name for file in path.iterdir()}
        for name in sorted(files):
            if name.endswith(".json") and _RECORDING_ID.fullmatch(name[:-5]):
                names += [f"{path.name}/{name}", *(
                    f"{path.name}/{name[:-5]}.{suffix}" for suffix in AUDIO_TYPES if f"{name[:-5]}.{suffix}" in files
                )]
    return names


def backup_name_allowed(parts):
    return len(parts) == 2 and bool(_TOPIC_ID.fullmatch(parts[0])) and (
        parts[1] == TOPIC_FILE or bool(_AUDIO_FILE.fullmatch(parts[1]))
        or parts[1].endswith(".json") and bool(_RECORDING_ID.fullmatch(parts[1][:-5]))
    )
