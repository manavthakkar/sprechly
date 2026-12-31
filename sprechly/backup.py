"""Portable snapshots of saved learner data. Never archive an entire data directory."""

import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import zipfile
from contextlib import closing, contextmanager, suppress
from datetime import datetime
from pathlib import Path
from threading import Lock

from sprechly import speaking, stats, tagebuch, vocab, vocab_basket
from sprechly.file_storage import open_deletable, retry_while_in_use
from sprechly.log_receipts import validate_log_id
from sprechly.text_processing import WINDOWS_RESERVED_NAMES


MAX_BYTES = 32 * 1024**3
MAX_JSON = 64 * 1024**2
FORMAT = "sprechly-backup-v1"
LIBRARY_AUDIO_EXTENSIONS = set(vocab.VOCAB_REVIEW_AUDIO_CONTENT_TYPES) | {"mp4"}
INVALID = "This ZIP is damaged or isn’t a supported Sprechly backup."
_gate = Lock()
_active_requests = 0
_restoring = False


class BackupError(ValueError):
    """A message safe to display to the learner."""


class RollbackError(OSError):
    """Keep the original files when a failed restore cannot be undone."""


@contextmanager
def learner_request():
    # A request can drop its storage lock while waiting for AI or audio.
    global _active_requests
    with _gate:
        allowed = not _restoring
        if allowed:
            _active_requests += 1
    try:
        yield allowed
    finally:
        if allowed:
            with _gate:
                _active_requests -= 1


@contextmanager
def _snapshot(app):
    with (app.SPEAKING_LOCK, app.TAGEBUCH_LOCK, app.SAVED_ITEM_UPDATE_LOCK, app.LIBRARY_LOCK,
          app.SAVED_LIBRARY_ENTRY_CACHE_LOCK, app.VOCAB_DECK_LOCK, app.VOCAB_BASKET_LOCK, app.STATS_LOCK):
        yield


def _check(condition):
    if not condition:
        raise ValueError(INVALID)


def _allowed(name):
    parts = name.split("/")
    if any(not re.fullmatch(r"[\w-][\w.-]*", part) or part.endswith(".")
           or part.split(".")[0].lower() in WINDOWS_RESERVED_NAMES for part in parts):
        return False
    if name in {"stats.json", "vocab_deck/basket.json", "tagebuch/entries/topics/saved.json"}:
        return True
    if parts[:2] in (["vocab_deck", "cards"], ["tagebuch", "entries"]):
        return len(parts) == 3 and name.endswith(".json")
    if parts[0] == "speaking":
        return speaking.backup_name_allowed(parts[1:])
    if parts[0] != "library":
        return False
    if len(parts) == 3:
        return parts[2] in {"item.json", "playback-progress.json"}
    if len(parts) == 4:
        extension = Path(name).suffix.lower()[1:]
        return (parts[2] == "audio" and extension in LIBRARY_AUDIO_EXTENSIONS
                or parts[2] == "video" and extension in {"mp4", "webm"})
    return False


def _linked(path):
    path = path.absolute()
    # resolve() also expands Windows short names such as RUNNER~1, which are not links.
    if path.resolve() == path:
        return False
    for part in (path, *path.parents):
        try:
            os.readlink(part)  # Also reads Windows junctions, unlike is_symlink().
            return True
        except (OSError, ValueError):
            pass
    return False


def _destination(app, name):
    _check(_allowed(name))
    if name == "stats.json":
        path = app.STATS_PATH
    elif name == "vocab_deck/basket.json":
        path = app.VOCAB_BASKET_PATH
    elif name.startswith("vocab_deck/cards/"):
        path = app.VOCAB_DECK_CARDS_DIR / Path(name).name
    elif name.startswith("tagebuch/entries/"):
        path = app.TAGEBUCH_ENTRIES_DIR / name.removeprefix("tagebuch/entries/")
    elif name.startswith("speaking/"):
        path = app.SPEAKING_DIR / name.removeprefix("speaking/")
    else:
        path = app.LIBRARY_DIR / name.removeprefix("library/")
    if _linked(path):
        raise OSError("Linked data path")
    return path


def _exists(path):
    # Path.exists() can hide access errors on newer Python versions.
    try:
        path.stat()
    except FileNotFoundError:
        return False
    return True


def _owners(name):
    # The records that a file only makes sense with.
    parts = name.split("/")
    if parts[0] == "library":
        return [f"library/{parts[1]}/item.json"]
    if parts[0] == "speaking":
        return [f"speaking/{parts[1]}/{speaking.TOPIC_FILE}", str(Path(name).with_suffix(".json").as_posix())]
    return []


def _files(app, replacing=()):
    names = []
    for name in ("stats.json", "vocab_deck/basket.json", "tagebuch/entries/topics/saved.json"):
        if _exists(_destination(app, name)):
            names.append(name)
    for folder, prefix in ((app.VOCAB_DECK_CARDS_DIR, "vocab_deck/cards"),
                           (app.TAGEBUCH_ENTRIES_DIR, "tagebuch/entries")):
        names.extend(f"{prefix}/{path.name}" for path in folder.iterdir() if path.match("*.json"))
    for directory in app.LIBRARY_DIR.iterdir():
        if not stat.S_ISDIR(directory.stat().st_mode):
            continue
        slug = directory.name
        if _exists(directory / "item.json"):
            names.append(f"library/{slug}/item.json")
        elif directory / "item.json" not in replacing:
            continue
        # A missing item.json can leave media and a playback position at the incoming path.
        if _exists(directory / "playback-progress.json"):
            names.append(f"library/{slug}/playback-progress.json")
        for kind in ("audio", "video"):
            if not _exists(directory / kind):
                continue
            for path in (directory / kind).iterdir():
                name = f"library/{slug}/{kind}/{path.name}"
                if _allowed(name):
                    names.append(name)
    names.extend(f"speaking/{name}" for name in speaking.backup_names(app.SPEAKING_DIR))
    for name in names:
        if not _allowed(name):
            raise BackupError(f"“{name}” has a name Sprechly can’t back up. Rename it or move it elsewhere, then try again.")
    return {name: _destination(app, name) for name in names}


def _portable_record(app, path):
    data = app.read_saved_item_json(path) if path.name == "item.json" else json.loads(path.read_bytes())
    _check(isinstance(data, dict))
    # Transfer receipt rows as data, never install an uploaded SQLite database.
    if data.pop("log_archive", False):
        database = path.with_suffix(".receipts.sqlite3").absolute()
        if _linked(database):
            raise OSError("Linked receipts")
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as db:
            data.setdefault("log_receipts", {}).update(db.execute("SELECT id, carried FROM receipts"))
    return data


def _copy_to_zip(archive, name, path):
    if name.endswith(".json"):
        archive.write(path, name)
    else:
        # A player or a backup must not keep Windows from deleting the live media.
        with open_deletable(path) as source, archive.open(name, "w", force_zip64=True) as target:
            shutil.copyfileobj(source, target, 1024 * 1024)


def _write_zip(app, files, stream, *, manual=None):
    if len({name.casefold() for name in files}) != len(files):
        raise BackupError("Two saved files have the same name when capitalization is ignored.")
    with zipfile.ZipFile(stream, "w", strict_timestamps=False) as archive:
        for name, path in files.items():
            if not path.is_file():
                raise OSError("Missing data file")
            # _files lists each item before its progress and media.
            if manual is not None and any(owner not in files or owner in manual for owner in _owners(name)):
                manual[name] = path
                continue
            data = None
            try:
                if name == "stats.json" or name.endswith("/item.json"):
                    data = _portable_record(app, path)
                if name.endswith(".json"):
                    _validate_record(app, name, path, files, data)
            except Exception as exc:
                if manual is None:
                    raise BackupError(
                        f"Could not back up “{name}”. It is damaged, or its audio or video is missing."
                    ) from exc
                manual[name] = path
                continue
            if data is not None:
                archive.writestr(name, json.dumps(data, ensure_ascii=False))
            else:
                _copy_to_zip(archive, name, path)
        archive.writestr("manifest.json", json.dumps({"format": FORMAT, "files": archive.namelist()}))
    if stream.tell() > MAX_BYTES or any(
        entry.filename.endswith(".json") and entry.file_size > MAX_JSON for entry in archive.infolist()
    ):
        raise BackupError("This library is too large for a backup.")


def export_backup(app, stream):
    with tempfile.TemporaryDirectory(dir=app.STATS_PATH.parent, prefix=".export-") as tmp:
        snapshot = {}
        with _snapshot(app):
            for name, path in _files(app).items():
                target = Path(tmp) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                snapshot[name] = target
                # Sprechly replaces media instead of editing it in place. Pin the
                # old file during export without copying videos under the locks.
                if not name.endswith(".json"):
                    try:
                        os.link(path, target)
                        continue
                    except OSError:
                        pass  # Separate volumes and some filesystems need a copy.
                shutil.copy2(path, target)
                if name == "stats.json" or name.endswith("/item.json"):
                    database = path.with_suffix(".receipts.sqlite3")
                    if _exists(database):
                        if _linked(database):
                            raise OSError("Linked receipts")
                        shutil.copyfile(database, target.with_suffix(".receipts.sqlite3"))
        if not snapshot:
            raise BackupError("There’s no saved data to back up yet.")
        _write_zip(app, snapshot, stream)


def _validate_record(app, name, path, files, data=None, *, restoring=False):
    if name.startswith("vocab_deck/cards/"):
        vocab.load_vocab_deck_card_from_path(path)
        return
    if name == "vocab_deck/basket.json":
        vocab_basket.read_basket_items(path)
        return
    if name == "tagebuch/entries/topics/saved.json":
        tagebuch.writing_topics(path.parent.parent)
        return
    if data is None:
        data = json.loads(path.read_text(encoding="utf-8"))
    _check(isinstance(data, dict))
    if name.startswith("tagebuch/"):
        tagebuch.normalize_tagebuch_entry(data, fallback_date=path.stem)
        return
    if name.startswith("speaking/"):
        if path.name == speaking.TOPIC_FILE:
            speaking.normalize_topic(data)
        else:
            recording = speaking.normalize_recording(data)
            _check(recording["id"] == path.stem and str(Path(name).with_name(recording["file"]).as_posix()) in files)
        return
    if path.name == "playback-progress.json":
        _check(all(type(data.get(key)) is int and data[key] >= 0 for key in ("word_index", "total_words")))
        # Ordering only applies to writes from the original clock.
        if restoring and "position_version" in data:
            del data["position_version"]
            path.write_text(json.dumps(data), encoding="utf-8")
        return

    receipts = data.get("log_receipts", {})
    _check("log_archive" not in data and isinstance(receipts, dict))
    for key, value in receipts.items():
        validate_log_id(key)
        _check(type(value) is int and 0 <= value < 2**63)
    if name == "stats.json":
        _check(isinstance(data.get("daily"), dict))
        stats.date_bucket_map(data)
        for date, day in data["daily"].items():
            stats.normalize_stats_date(date)
            _check(isinstance(day, dict) and day.get("date", date) == date)
            for key in ("speaking_seconds", "session_count"):
                stats.coerce_non_negative_int(day.get(key, 0), key)
        return

    slug = path.parent.name
    _check(data.get("slug", slug) == slug and isinstance(data.get("lines"), list) and data["lines"])
    if data.get("tagebuch_date"):
        _check(slug == app.tagebuch_speech_slug(data["tagebuch_date"]))

    def check_media(url, kind):
        if url:
            _check(url.startswith(f"/library/{slug}/{kind}/") and url[1:] in files)
            _check((path.parent / kind / Path(url).name).stat().st_size > 0)

    for line in data["lines"]:
        _check(isinstance(line, dict) and isinstance(line.get("german"), str) and "staged_audio_path" not in line)
        if line.get("audio_filename"):
            _check(_allowed(f"library/{slug}/audio/{line['audio_filename']}"))
        check_media(line.get("audio_url"), "audio")
    check_media(data.get("video_url"), "video")
    app.normalize_saved_item(data, slug_hint=slug)


def _stage(app, stream, folder):
    files = {}
    seen = set()
    with zipfile.ZipFile(stream) as archive:
        for entry in archive.infolist():
            name = entry.filename
            _check(name == entry.orig_filename and name.casefold() not in seen)
            seen.add(name.casefold())
            _check(entry.compress_type == zipfile.ZIP_STORED and entry.file_size == entry.compress_size
                   and not stat.S_ISLNK(entry.external_attr >> 16))
            if name.endswith(".json"):
                _check(entry.file_size <= MAX_JSON)
            if name == "manifest.json":
                continue
            files[name] = _destination(app, name)
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, path.open("xb") as target:
                path.chmod(0o600)
                shutil.copyfileobj(source, target)
            _check(path.stat().st_size == entry.file_size)
        _check("manifest.json" in seen and files)
        manifest = json.loads(archive.read("manifest.json"))
        _check(manifest == {"format": FORMAT, "files": list(files)})
    for name in files:
        _check(all(owner in files for owner in _owners(name)))
        if name.endswith(".json"):
            _validate_record(app, name, folder / name, files, restoring=True)
    return files


def _save_recovery(app, current, databases, folder):
    recovery = manual_path = None
    if not current and not databases:
        return recovery, manual_path
    backups = app.STATS_PATH.parent / ".backups"
    backups.mkdir(mode=0o700, exist_ok=True)
    if _linked(backups):
        raise OSError("Linked backup folder")
    # Only publish complete, synced recovery copies before moving live files.
    prefix = datetime.now().strftime("before-restore-%Y%m%d-%H%M%S-")
    manual = {}
    with tempfile.NamedTemporaryFile(dir=folder, prefix=prefix, suffix=".zip", delete=False) as stream:
        _write_zip(app, current, stream, manual=manual)
        stream.flush()
        os.fsync(stream.fileno())
    staged_zip = Path(stream.name)
    has_recovery = len(manual) < len(current)
    # Damaged or missing counters could not carry their archived receipts into JSON.
    for name, database in databases.items():
        if name in manual or name not in current:
            manual[Path(name).with_suffix(".receipts.sqlite3").as_posix()] = database
    if manual:
        staged_manual = staged_zip.with_suffix(".manual.zip")
        with staged_manual.open("xb") as stream:
            staged_manual.chmod(0o600)
            with zipfile.ZipFile(stream, "w", strict_timestamps=False) as archive:
                for name, path in manual.items():
                    _copy_to_zip(archive, name, path)
            stream.flush()
            os.fsync(stream.fileno())
        manual_path = str(staged_manual.rename(backups / staged_manual.name).absolute())
    if has_recovery:
        recovery = str(staged_zip.rename(backups / staged_zip.name).absolute())
    return recovery, manual_path


def _replace(app, incoming, folder):
    current = _files(app, replacing=set(incoming.values()))
    paths = {"stats.json": app.STATS_PATH, **current, **incoming}
    databases = {}
    for name, path in paths.items():
        if name != "stats.json" and not (name.startswith("library/") and name.endswith("/item.json")):
            continue
        database = path.with_suffix(".receipts.sqlite3")
        if database.is_symlink():
            raise OSError("Linked receipts")
        if _exists(database):
            if not database.is_file():
                raise OSError("Invalid receipts path")
            databases[name] = database
    recovery, manual_path = _save_recovery(app, current, databases, folder)
    moves = []

    def move(source, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        if _exists(target) or target.is_symlink():
            raise FileExistsError(target)
        source.rename(target)
        moves.append((source, target))

    try:
        for name, path in current.items():
            move(path, folder / "old" / name)
        for name, database in databases.items():
            move(database, (folder / "old" / name).with_suffix(".receipts.sqlite3"))
        for name, path in incoming.items():
            move(folder / name, path)
    except OSError:
        failed = False
        for source, target in reversed(moves):
            try:
                if _exists(source):
                    raise FileExistsError(source)
                retry_while_in_use(lambda: target.rename(source))
            except OSError:
                failed = True
        if failed:
            message = "Restore failed and some changes could not be undone."
            if recovery:
                message += f" Your previous backup is at {recovery}."
            if manual_path:
                message += f" Files for manual recovery are at {manual_path}."
            message += f" Remaining originals are in {folder / 'old'}."
            raise RollbackError(message)
        # Everything is back in place, so retries must not pile up full copies.
        for path in (recovery, manual_path):
            if path:
                with suppress(OSError):
                    Path(path).unlink()
        raise
    finally:
        # Empty item directories reserve their slug, including Writing audio.
        directories = {path.parent for name, path in paths.items() if name.startswith(("library/", "speaking/"))}
        for directory in sorted(directories, key=lambda p: len(p.parts), reverse=True):
            with suppress(OSError):
                directory.rmdir()
    vocab.clear_deck_session()
    app.SAVED_LIBRARY_ENTRY_CACHE.clear()
    app.YOUTUBE_IMPORT_JOBS.clear()
    app.TEXT_CREATE_PROGRESS.clear()
    app.ENGLISH_TRANSLATIONS_FINISHED.clear()
    return recovery, manual_path


def restore_backup(app, stream):
    global _restoring
    folder = Path(tempfile.mkdtemp(dir=app.STATS_PATH.parent, prefix=".restore-"))
    try:
        try:
            incoming = _stage(app, stream, folder)
        except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OverflowError,
                EOFError, zipfile.BadZipFile) as exc:
            raise ValueError(INVALID) from exc
        with _gate, app.YOUTUBE_IMPORT_JOBS_LOCK:
            if _restoring or _active_requests or any(job["active"] for job in app.YOUTUBE_IMPORT_JOBS.values()):
                raise BlockingIOError
            _restoring = True
        try:
            with _snapshot(app), app.YOUTUBE_IMPORT_JOBS_LOCK, app.TEXT_CREATE_PROGRESS_LOCK:
                return _replace(app, incoming, folder)
        finally:
            with _gate:
                _restoring = False
    except RollbackError:
        folder = None  # The learner may need the originals that could not be moved back.
        raise
    finally:
        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)
