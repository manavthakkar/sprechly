import json
import os
import re
import tempfile
from email import policy
from email.parser import BytesParser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from sprechly import backup, config
from sprechly.file_storage import open_deletable

from sprechly.routes import (
    backup_routes,
    chatgpt_routes,
    grammar_routes,
    library_routes,
    phone_routes,
    speaking_routes,
    speech_routes,
    stats_routes,
    system_routes,
    tagebuch_routes,
    vocab_routes,
)


_RUNTIME = None
_MULTIPART_CHUNK_SIZE = 64 * 1024
_MULTIPART_HEADER_LIMIT = 64 * 1024
_MULTIPART_FIELD_LIMIT = 1024 * 1024
# The page and the files it is built from, which only work together at one version.
_APP_FILE_SUFFIXES = {".html", ".js", ".css"}
_BYTE_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)", re.IGNORECASE)


def parse_single_byte_range(value, size):
    header = str(value or "").strip()
    if not header:
        return None
    match = _BYTE_RANGE_RE.fullmatch(header)
    if not match or size <= 0:
        raise ValueError
    start_text, end_text = match.groups()
    if not start_text and not end_text:
        raise ValueError
    if not start_text:
        suffix_length = int(end_text)
        if suffix_length <= 0:
            raise ValueError
        return max(0, size - suffix_length), size - 1
    start = int(start_text)
    if start >= size:
        raise ValueError
    end = size - 1 if not end_text else min(int(end_text), size - 1)
    if end < start:
        raise ValueError
    return start, end


class _MultipartStream:
    def __init__(self, stream, content_length, boundary):
        self.stream = stream
        self.remaining = content_length
        self.buffer = bytearray()
        self.boundary = boundary
        self.marker = b"\r\n--" + boundary

    def _fill(self, minimum=1):
        while len(self.buffer) < minimum and self.remaining:
            chunk = self.stream.read(min(_MULTIPART_CHUNK_SIZE, self.remaining))
            if not chunk:
                raise EOFError
            self.remaining -= len(chunk)
            self.buffer.extend(chunk)
        return len(self.buffer) >= minimum

    def read_line(self, limit=_MULTIPART_HEADER_LIMIT):
        while True:
            line_end = self.buffer.find(b"\r\n")
            if line_end >= 0:
                line = bytes(self.buffer[: line_end + 2])
                del self.buffer[: line_end + 2]
                return line
            if len(self.buffer) > limit or not self._fill(len(self.buffer) + 1):
                raise ValueError

    def start(self):
        if self.read_line() != b"--" + self.boundary + b"\r\n":
            raise ValueError

    def read_headers(self):
        header_lines = []
        header_size = 0
        while True:
            line = self.read_line()
            if line == b"\r\n":
                return b"".join(header_lines)
            header_size += len(line)
            if header_size > _MULTIPART_HEADER_LIMIT:
                raise ValueError
            header_lines.append(line)

    def copy_part(self, destination):
        while True:
            marker_at = self.buffer.find(self.marker)
            if marker_at < 0:
                keep = len(self.marker) + 2
                if len(self.buffer) > keep:
                    destination.write(self.buffer[:-keep])
                    del self.buffer[:-keep]
                if not self._fill(len(self.buffer) + 1):
                    raise EOFError
                continue

            suffix_at = marker_at + len(self.marker)
            if not self._fill(suffix_at + 2):
                raise EOFError
            suffix = bytes(self.buffer[suffix_at : suffix_at + 2])
            if suffix not in {b"\r\n", b"--"}:
                destination.write(self.buffer[: marker_at + 1])
                del self.buffer[: marker_at + 1]
                continue

            destination.write(self.buffer[:marker_at])
            del self.buffer[: suffix_at + 2]
            return suffix == b"--"


def configure_handler_runtime(runtime):
    global _RUNTIME
    _RUNTIME = runtime


def get_handler_runtime():
    if _RUNTIME is None:
        raise RuntimeError("Sprechly handler runtime is not configured.")
    return _RUNTIME


class SprechlyHandler(SimpleHTTPRequestHandler):
    # Browsers rely on these types for modules, styles and Firefox add-on installs.
    # The system MIME database can omit them or override them with text/plain.
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".css": "text/css",
        ".xpi": "application/x-xpinstall",
    }

    def log_request(self, code="-", size="-"):
        if urlparse(self.path).path.startswith("/auth/chatgpt/"):
            self.log_message('"%s %s" %s %s', self.command, urlparse(self.path).path, code, size)
            return
        super().log_request(code, size)

    @property
    def app(self):
        return get_handler_runtime()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.app.ASSET_ROOT), **kwargs)

    def static_library_audio_route(self, route):
        return self._static_library_media_route(route, "audio")

    def static_library_audio_request(self):
        route = urlparse(self.path).path
        return self.static_library_audio_route(route)

    def static_library_video_route(self, route):
        return self._static_library_media_route(route, "video")

    def _static_library_media_route(self, route, media_kind):
        path = urlparse(route).path
        segments = [segment for segment in path.split("/") if segment]
        return path.startswith("/library/") and len(segments) > 2 and segments[2] == media_kind

    def static_library_media_request(self):
        route = urlparse(self.path).path
        return self.static_library_audio_route(route) or self.static_library_video_route(route)

    def unsafe_static_library_audio_segment(self, segment):
        return (
            not segment
            or segment in {".", ".."}
            or "/" in segment
            or "\\" in segment
            or ":" in segment
        )

    def static_library_audio_segments(self, route):
        return self._static_library_media_segments(route, "audio")

    def _static_library_media_segments(self, route, media_kind):
        parsed_path = unquote(urlparse(route).path or "")
        segments = [segment for segment in parsed_path.split("/") if segment]
        if len(segments) != 4 or segments[0] != "library" or segments[2] != media_kind:
            return None

        slug, filename = segments[1], segments[3]
        if self.unsafe_static_library_audio_segment(slug) or self.unsafe_static_library_audio_segment(filename):
            return None
        return slug, filename

    def static_library_audio_path(self, route):
        segments = self.static_library_audio_segments(route)
        if segments is None:
            return None

        slug, _filename = segments
        audio_path = self.app.audio_storage_path_from_url(route)
        if audio_path is None:
            return None

        return self._confined_library_media_path(audio_path, slug, "audio")

    def static_library_video_path(self, route):
        segments = self._static_library_media_segments(route, "video")
        if segments is None:
            return None
        slug, filename = segments
        if Path(filename).suffix.lower() not in {".mp4", ".webm"}:
            return None
        path = Path(self.app.LIBRARY_DIR) / slug / "video" / filename
        return self._confined_library_media_path(path, slug, "video")

    def _confined_library_media_path(self, media_path, slug, media_kind):
        expected_audio_dir = Path(self.app.LIBRARY_DIR) / slug / media_kind
        try:
            resolved_library_dir = Path(self.app.LIBRARY_DIR).resolve(strict=True)
            resolved_audio_path = Path(media_path).resolve(strict=True)
            resolved_audio_dir = expected_audio_dir.resolve(strict=True)
        except (OSError, RuntimeError):
            return None

        try:
            resolved_audio_dir.relative_to(resolved_library_dir)
            resolved_audio_path.relative_to(resolved_library_dir)
        except ValueError:
            return None

        if not resolved_audio_path.is_file() or resolved_audio_path.parent != resolved_audio_dir:
            return None
        return resolved_audio_path

    def speaking_audio_request(self):
        return urlparse(self.path).path.startswith("/speaking/")

    def speaking_audio_path(self):
        segments = unquote(urlparse(self.path).path).split("/")[2:]
        return self.app.speaking_audio_path(*segments) if len(segments) == 2 else None

    def translate_path(self, path):
        route = urlparse(path).path
        if self.static_library_audio_route(route):
            audio_path = self.static_library_audio_path(route)
            if audio_path is not None:
                return str(audio_path)
        if self.static_library_video_route(route):
            video_path = self.static_library_video_path(route)
            if video_path is not None:
                return str(video_path)
        return super().translate_path(path)

    def end_headers(self):
        if urlparse(self.path).path.startswith(("/api/backup", "/api/chatgpt/", "/auth/chatgpt/", "/api/openai-key", "/api/anthropic-key", "/api/phone-access")):
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
        if self.static_library_media_request() or self.speaking_audio_request():
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        elif self.app_file_request():
            # Kept by the browser, but checked on every load: without this it may
            # mix files from before and after an update, and the app cannot start.
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def app_file_request(self):
        route = urlparse(self.path).path
        return not route.startswith(("/api/", "/auth/")) and (
            route.endswith("/") or Path(route).suffix.lower() in _APP_FILE_SUFFIXES
        )

    def hidden_static_path(self, requested_path):
        url_parts = unquote(urlparse(self.path).path).replace("\\", "/").split("/")
        if any(part.startswith(".") for part in url_parts if part):
            return True
        root = Path(self.directory).resolve()
        try:
            relative = requested_path.relative_to(root)
        except ValueError:
            return False
        return any(part.startswith(".") for part in relative.parts)

    def send_head(self):
        # Source checkouts serve from the repository root. Never expose the
        # credential directories, including temporary writes and symlink aliases.
        # Resolved on every request (never cached) so a repointed symlink
        # cannot move the credentials out from under this check.
        credential_dirs = (
            Path(getattr(self.app, "CHATGPT_AUTH_DIR", config.CHATGPT_AUTH_DIR)),
            config.OPENAI_KEY_PATH.parent,
            config.ANTHROPIC_KEY_PATH.parent,
            config.PHONE_CERTIFICATE_PATH.parent,
        )
        requested_path = Path(super().translate_path(self.path)).resolve()
        if any(requested_path.is_relative_to(directory.resolve()) for directory in credential_dirs):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        # Never serve dot-paths (.data, .git, .cache, .venv, ...), checked on
        # the URL and on the resolved file. This keeps credentials from an
        # earlier data directory private after SPRECHLY_DATA_DIR changes.
        if self.hidden_static_path(requested_path):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        if self.speaking_audio_request():
            audio_path = self.speaking_audio_path()
        elif self.static_library_audio_request():
            audio_path = self.static_library_audio_path(self.path)
        elif self.static_library_media_request():
            audio_path = self.static_library_video_path(self.path)
        else:
            return super().send_head()
        if audio_path is None:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None
        try:
            file_obj = open_deletable(audio_path)
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None

        # The size of the opened file: the path may already name a newer one.
        file_size = os.fstat(file_obj.fileno()).st_size
        try:
            requested_range = parse_single_byte_range(self.headers.get("Range"), file_size)
        except ValueError:
            file_obj.close()
            self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None

        self.send_response(HTTPStatus.PARTIAL_CONTENT if requested_range else HTTPStatus.OK)
        content_type = self.guess_type(str(audio_path))
        if self.speaking_audio_request():
            # The same endings are used for videos, but these files only have sound.
            content_type = content_type.replace("video/", "audio/")
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        if requested_range:
            start, end = requested_range
            content_length = end - start + 1
            file_obj.seek(start)
            self._library_audio_bytes_remaining = content_length
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        else:
            content_length = file_size
            self._library_audio_bytes_remaining = None
        self.send_header("Content-Length", str(content_length))
        self.end_headers()
        return file_obj

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_library_audio_bytes_remaining", None)
        try:
            if remaining is None:
                return super().copyfile(source, outputfile)
            while remaining > 0:
                chunk = source.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        except ConnectionError:
            # Seeking or leaving a video cancels the browser's previous range request.
            self.close_connection = True
        finally:
            self._library_audio_bytes_remaining = None

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)

        if chatgpt_routes.handle_get(self, route, query):
            return

        if route == "/api/backup":
            return backup_routes.download(self)
        if route == "/api/status":
            self.handle_status_request()
            return
        if route == "/api/phone-access":
            return phone_routes.handle_access_status_request(self)
        if route in ("/api/openai-key", "/api/anthropic-key"):
            system_routes.handle_openai_key_status_request(self)
            return
        if route == "/api/anthropic-key/models":
            system_routes.handle_anthropic_models_request(self)
            return
        if route == "/api/stats/summary":
            self.handle_stats_summary_request(query)
            return
        if route == "/api/voice-previews":
            self.handle_voice_previews_request()
            return
        if route == "/api/local-provider/status":
            self.handle_local_provider_status_request()
            return
        if route == "/api/grammar/status":
            self.handle_grammar_status_request()
            return
        if route == "/api/library/list":
            self.handle_library_list_request()
            return
        if route == "/api/library/from-text/progress":
            self.handle_text_create_progress_request(query)
            return
        if route == "/api/library/youtube-import/status":
            self.handle_youtube_import_status_request(query)
            return
        if route == "/api/vocab/deck":
            self.handle_vocab_deck_request(query)
            return
        if route == "/api/vocab/review":
            self.handle_vocab_review_queue_request(query)
            return
        if route == "/api/vocab/basket":
            self.handle_vocab_basket_request()
            return
        if route == "/api/speaking/topics":
            return speaking_routes.handle_topics_request(self)
        if route == "/api/speaking/recording":
            return speaking_routes.handle_recording_request(self, query)
        if route == "/api/tagebuch/topics":
            return tagebuch_routes.handle_topics_request(self)
        if route == "/api/tagebuch/entries":
            self.handle_tagebuch_entries_request()
            return
        if route == "/api/tagebuch/entry":
            self.handle_tagebuch_entry_request(query)
            return
        if route == "/api/tagebuch/speech-voices":
            self.handle_tagebuch_speech_voices_request()
            return

        if route.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
            return

        self.path = route
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/backup/restore":
            return backup_routes.restore(self)
        if not self.path.startswith((
            "/api/library/", "/api/speaking/", "/api/stats/", "/api/tagebuch/", "/api/vocab/",
        )):
            return self.dispatch_post()
        with backup.learner_request() as allowed:
            if not allowed:
                return self.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "A backup is being restored."})
            return self.dispatch_post()

    def dispatch_post(self):
        if chatgpt_routes.handle_post(self, self.path):
            return
        if self.path in system_routes.API_KEY_ROUTES:
            system_routes.handle_openai_key_request(self, self.path)
            return
        if self.path == "/api/phone-access":
            return phone_routes.handle_access_switch_request(self)
        if self.path == "/api/stats/streak-goal":
            self.handle_stats_streak_goal_request()
            return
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
        if self.path == "/api/library/from-description":
            self.handle_description_create_request()
            return
        if self.path == "/api/library/youtube-import":
            self.handle_youtube_import_request()
            return
        if self.path == "/api/library/easy-german-import":
            self.handle_easy_german_import_request()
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
        if self.path == "/api/library/transcript-word":
            self.handle_library_transcript_word_request()
            return
        if self.path == "/api/library/speech-meaning":
            self.handle_library_speech_meaning_request()
            return
        if self.path == "/api/library/speech-mark":
            self.handle_library_speech_mark_request()
            return
        if self.path == "/api/library/english-translation":
            self.handle_library_english_translation_request()
            return
        if self.path == "/api/grammar/download":
            self.handle_grammar_download_request()
            return
        if self.path == "/api/grammar/reinstall":
            self.handle_grammar_reinstall_request()
            return
        if self.path == "/api/grammar/lookup":
            self.handle_grammar_lookup_request()
            return
        if self.path == "/api/local-provider/install":
            self.handle_local_provider_install_request()
            return
        if self.path == "/api/speech/recognize":
            return speech_routes.handle_recognize_request(self)
        if self.path == "/api/library/add-samples":
            self.handle_library_add_samples_request()
            return
        if self.path == "/api/library/delete":
            self.handle_library_delete_request()
            return
        if self.path == "/api/library/practice":
            self.handle_library_practice_request()
            return
        if self.path == "/api/library/playback-progress":
            self.handle_library_playback_progress_request()
            return
        if self.path == "/api/vocab/meaning":
            self.handle_vocab_meaning_request()
            return
        if self.path == "/api/vocab/save":
            self.handle_vocab_save_request()
            return
        if self.path == "/api/vocab/review":
            self.handle_vocab_review_submit_request()
            return
        if self.path == "/api/vocab/review-audio":
            self.handle_vocab_review_audio_request()
            return
        if self.path == "/api/vocab/delete":
            self.handle_vocab_delete_request()
            return
        if self.path == "/api/vocab/basket/add":
            self.handle_vocab_basket_add_request()
            return
        if self.path == "/api/vocab/basket/delete":
            self.handle_vocab_basket_delete_request()
            return
        if self.path == "/api/speaking/topics":
            return speaking_routes.handle_topic_save_request(self)
        if self.path == "/api/speaking/topics/delete":
            return speaking_routes.handle_topic_delete_request(self)
        if self.path == "/api/speaking/recordings":
            return speaking_routes.handle_recording_save_request(self)
        if self.path == "/api/speaking/recordings/delete":
            return speaking_routes.handle_recording_delete_request(self)
        if self.path == "/api/speaking/evaluate":
            return speaking_routes.handle_evaluate_request(self)
        if self.path == "/api/speaking/feedback":
            return speaking_routes.handle_feedback_request(self)
        if self.path == "/api/speaking/say":
            return speaking_routes.handle_say_request(self)
        if self.path == "/api/tagebuch/topics":
            return tagebuch_routes.handle_topics_request(self, save=True)
        if self.path == "/api/tagebuch/topics/delete":
            return tagebuch_routes.handle_topics_request(self, delete=True)
        if self.path == "/api/tagebuch/generate-topic":
            return tagebuch_routes.handle_generate_topic_request(self)
        if self.path == "/api/tagebuch/hints":
            return tagebuch_routes.handle_hints_request(self)
        if self.path == "/api/tagebuch/save":
            self.handle_tagebuch_save_request()
            return
        if self.path == "/api/tagebuch/delete":
            self.handle_tagebuch_delete_request()
            return
        if self.path == "/api/tagebuch/feedback":
            self.handle_tagebuch_feedback_request()
            return
        if self.path == "/api/tagebuch/speech":
            self.handle_tagebuch_speech_request()
            return

        if self.path.startswith("/api/"):
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "Unknown endpoint."})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    def read_json_body(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0:
                raise ValueError
            raw_body = self.rfile.read(content_length)
            if len(raw_body) != content_length:
                raise ValueError
            payload = json.loads(raw_body)
        except (ValueError, OverflowError, RecursionError):
            return None, {"error": "Invalid JSON body."}
        if not isinstance(payload, dict):
            return None, {"error": "Request body must be a JSON object."}
        return payload, None

    def read_multipart_form(self, max_bytes=None, too_large="The Easy German import is too large."):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except (TypeError, ValueError):
            return None, None, {"error": "Invalid upload size."}
        if content_length <= 0:
            return None, None, {"error": "Upload body is empty."}
        if max_bytes is not None and content_length > max_bytes:
            return None, None, {"error": too_large}

        content_type = str(self.headers.get("Content-Type", "") or "")
        if not content_type.lower().startswith("multipart/form-data"):
            return None, None, {"error": "Expected a multipart form upload."}

        fields = {}
        files = {}
        temporary_files = []
        try:
            message = BytesParser(policy=policy.default).parsebytes(
                f"Content-Type: {content_type}\r\n\r\n".encode("ascii")
            )
            boundary_text = message.get_boundary()
            if not boundary_text:
                raise ValueError
            boundary = boundary_text.encode("ascii")
            multipart = _MultipartStream(self.rfile, content_length, boundary)
            multipart.start()
            for _part_number in range(20):
                headers = BytesParser(policy=policy.default).parsebytes(multipart.read_headers())
                field_name = str(headers.get_param("name", header="content-disposition") or "").strip()
                filename = headers.get_filename()
                file_obj = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")
                temporary_files.append(file_obj)
                is_final = multipart.copy_part(file_obj)
                size = file_obj.tell()
                file_obj.seek(0)
                if field_name and filename is not None:
                    old_file = files.get(field_name, {}).get("file")
                    if old_file is not None:
                        old_file.close()
                    files[field_name] = {
                        "filename": str(filename),
                        "content_type": str(headers.get_content_type() or "application/octet-stream"),
                        "file": file_obj,
                        "size": size,
                    }
                elif field_name:
                    if size > _MULTIPART_FIELD_LIMIT:
                        raise ValueError
                    charset = headers.get_content_charset() or "utf-8"
                    fields[field_name] = file_obj.read().decode(charset, errors="strict")
                    file_obj.close()
                else:
                    file_obj.close()
                if is_final:
                    break
            else:
                raise ValueError
        except (EOFError, LookupError, TypeError, UnicodeDecodeError, UnicodeEncodeError, ValueError):
            for file_obj in temporary_files:
                if not file_obj.closed:
                    file_obj.close()
            return None, None, {"error": "Invalid multipart form upload."}
        return fields, files, None

    def close_multipart_files(self, files):
        for item in (files or {}).values():
            file_obj = item.get("file") if isinstance(item, dict) else None
            if file_obj is not None:
                try:
                    file_obj.close()
                except OSError:
                    pass

    def handle_status_request(self):
        system_routes.handle_status_request(self)

    def handle_library_list_request(self):
        library_routes.handle_library_list_request(self)

    def handle_text_create_progress_request(self, query):
        library_routes.handle_text_create_progress_request(self, query)

    def handle_youtube_import_status_request(self, query):
        library_routes.handle_youtube_import_status_request(self, query)

    def handle_stats_summary_request(self, query):
        stats_routes.handle_stats_summary_request(self, query)

    def handle_stats_log_request(self):
        stats_routes.handle_stats_log_request(self)

    def handle_stats_streak_goal_request(self):
        stats_routes.handle_stats_streak_goal_request(self)

    def handle_tagebuch_entries_request(self):
        tagebuch_routes.handle_tagebuch_entries_request(self)

    def handle_tagebuch_entry_request(self, query):
        tagebuch_routes.handle_tagebuch_entry_request(self, query)

    def handle_tagebuch_save_request(self):
        tagebuch_routes.handle_tagebuch_save_request(self)

    def handle_tagebuch_delete_request(self):
        tagebuch_routes.handle_tagebuch_delete_request(self)

    def handle_tagebuch_feedback_request(self):
        tagebuch_routes.handle_tagebuch_feedback_request(self)

    def handle_tagebuch_speech_voices_request(self):
        tagebuch_routes.handle_tagebuch_speech_voices_request(self)

    def handle_tagebuch_speech_request(self):
        tagebuch_routes.handle_tagebuch_speech_request(self)

    def handle_voice_previews_request(self):
        system_routes.handle_voice_previews_request(self)

    def handle_local_provider_status_request(self):
        system_routes.handle_local_provider_status_request(self)

    def handle_local_provider_install_request(self):
        system_routes.handle_local_provider_install_request(self)

    def handle_library_preview_lines_request(self):
        library_routes.handle_library_preview_lines_request(self)

    def handle_text_create_request(self):
        library_routes.handle_text_create_request(self)

    def handle_speech_text_create_request(self):
        library_routes.handle_speech_text_create_request(self)

    def handle_description_create_request(self):
        library_routes.handle_description_create_request(self)

    def handle_youtube_import_request(self):
        library_routes.handle_youtube_import_request(self)

    def handle_easy_german_import_request(self):
        library_routes.handle_easy_german_import_request(self)

    def handle_library_load_request(self):
        library_routes.handle_library_load_request(self)

    def handle_library_update_request(self):
        library_routes.handle_library_update_request(self)

    def handle_library_line_note_request(self):
        library_routes.handle_library_line_note_request(self)

    def handle_library_transcript_word_request(self):
        library_routes.handle_library_transcript_word_request(self)

    def handle_library_speech_meaning_request(self):
        library_routes.handle_library_speech_meaning_request(self)

    def handle_library_speech_mark_request(self):
        library_routes.handle_library_speech_mark_request(self)

    def handle_library_english_translation_request(self):
        library_routes.handle_library_english_translation_request(self)

    def handle_grammar_status_request(self):
        grammar_routes.handle_grammar_status_request(self)

    def handle_grammar_download_request(self):
        grammar_routes.handle_grammar_download_request(self)

    def handle_grammar_reinstall_request(self):
        grammar_routes.handle_grammar_reinstall_request(self)

    def handle_grammar_lookup_request(self):
        grammar_routes.handle_grammar_lookup_request(self)

    def handle_library_add_samples_request(self):
        library_routes.handle_library_add_samples_request(self)

    def handle_library_delete_request(self):
        library_routes.handle_library_delete_request(self)

    def handle_library_practice_request(self):
        library_routes.handle_library_practice_request(self)

    def handle_library_playback_progress_request(self):
        library_routes.handle_library_playback_progress_request(self)

    def handle_vocab_meaning_request(self):
        vocab_routes.handle_vocab_meaning_request(self)

    def handle_vocab_deck_request(self, query):
        vocab_routes.handle_vocab_deck_request(self, query)

    def handle_vocab_review_queue_request(self, query):
        vocab_routes.handle_vocab_review_queue_request(self, query)

    def handle_vocab_save_request(self):
        vocab_routes.handle_vocab_save_request(self)

    def handle_vocab_review_submit_request(self):
        vocab_routes.handle_vocab_review_submit_request(self)

    def handle_vocab_review_audio_request(self):
        vocab_routes.handle_vocab_review_audio_request(self)

    def handle_vocab_delete_request(self):
        vocab_routes.handle_vocab_delete_request(self)

    def handle_vocab_basket_request(self):
        vocab_routes.handle_vocab_basket_request(self)

    def handle_vocab_basket_add_request(self):
        vocab_routes.handle_vocab_basket_add_request(self)

    def handle_vocab_basket_delete_request(self):
        vocab_routes.handle_vocab_basket_delete_request(self)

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
