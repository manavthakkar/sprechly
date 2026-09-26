import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sprechly.config import TAGEBUCH_ENTRIES_DIR


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PREVIEW_LENGTH = 120
TAGEBUCH_ENTRY_VERSION = 1


def read_owned_speech_item(path, date_key):
    """Fail closed when a diary audio path belongs to another library item."""
    if not path.parent.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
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


def tagebuch_entry_path(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR):
    return entries_dir / f"{normalize_tagebuch_date(date_key)}.json"


def iter_tagebuch_entry_paths(entries_dir=TAGEBUCH_ENTRIES_DIR):
    if not entries_dir.exists():
        return []
    return sorted(entries_dir.glob("*.json"))


def read_tagebuch_entry_payload(path):
    # A file that cannot be read or decoded is treated as invalid like bad
    # JSON, so one damaged file cannot take the whole list down with it.
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Saved Tagebuch entry file is invalid: {path.name}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"Saved Tagebuch entry file is invalid: {path.name}")
    return payload


def normalize_tagebuch_entry(payload, fallback_date=None, now_iso_fn=None):
    if not isinstance(payload, dict):
        raise RuntimeError("Tagebuch entry must be an object.")

    now_iso = now_iso_fn or utc_now_iso
    date_key = normalize_tagebuch_date(payload.get("date") or fallback_date)
    entry_text = normalize_tagebuch_text(payload.get("entry_text"))
    if not entry_text:
        raise RuntimeError("Write something before saving the entry.")

    created_at = str(payload.get("created_at") or "").strip() or now_iso()
    updated_at = str(payload.get("updated_at") or "").strip() or created_at

    return {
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


def save_tagebuch_entry(payload, entries_dir=TAGEBUCH_ENTRIES_DIR, now_iso_fn=None):
    now_iso = now_iso_fn or utc_now_iso
    normalized = normalize_tagebuch_entry(payload, now_iso_fn=now_iso)

    existing = None
    try:
        existing = load_tagebuch_entry(normalized["date"], entries_dir=entries_dir, now_iso_fn=now_iso)
    except RuntimeError:
        existing = None
    if existing:
        normalized["created_at"] = existing["created_at"]
    normalized["updated_at"] = now_iso()

    entries_dir.mkdir(parents=True, exist_ok=True)
    path = tagebuch_entry_path(normalized["date"], entries_dir=entries_dir)
    body = json.dumps(normalized, ensure_ascii=False, indent=2)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=entries_dir,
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


def tagebuch_entry_summary(entry):
    entry_text = entry.get("entry_text") or ""
    preview = " ".join(entry_text.split())
    if len(preview) > PREVIEW_LENGTH:
        preview = f"{preview[:PREVIEW_LENGTH].rstrip()}..."

    return {
        "date": entry["date"],
        "updated_at": entry.get("updated_at") or "",
        "has_correction": bool(
            entry.get("corrected_text") or entry.get("better_text") or entry.get("notes_markdown")
        ),
        "word_count": len(entry_text.split()),
        "preview": preview,
        "search_text": " ".join(
            part
            for part in (entry_text, entry.get("corrected_text") or "", entry.get("better_text") or "")
            if part
        ),
    }


def list_tagebuch_entries(entries_dir=TAGEBUCH_ENTRIES_DIR, now_iso_fn=None):
    summaries = []
    for path in iter_tagebuch_entry_paths(entries_dir=entries_dir):
        try:
            payload = read_tagebuch_entry_payload(path)
            entry = normalize_tagebuch_entry(payload, fallback_date=path.stem, now_iso_fn=now_iso_fn)
        except RuntimeError:
            continue
        summaries.append(tagebuch_entry_summary(entry))

    summaries.sort(key=lambda summary: summary["date"], reverse=True)
    return summaries


def delete_tagebuch_entry(date_key, entries_dir=TAGEBUCH_ENTRIES_DIR):
    path = tagebuch_entry_path(date_key, entries_dir=entries_dir)
    if not path.exists():
        return False

    path.unlink()
    return True
