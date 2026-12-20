import html
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sprechly.text_processing import clean_text, TRANSCRIPT_WORD_RE, transcript_word_matches


YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,32}$")
WORD_TIMING_MIN_STEP_FALLBACK_SECONDS = 0.16
WORD_TIMING_MIN_STEP_FACTOR = 0.6
WORD_TIMING_MIN_STEP_MIN_SECONDS = 0.08
WORD_TIMING_MIN_STEP_MAX_SECONDS = 0.26
YOUTUBE_DEPENDENCY_HINT = (
    "From a source checkout, run: uv sync; uv run python server.py. "
    "Without uv, activate the virtual environment where Sprechly is installed, "
    "or install the checkout with: python3 -m venv .venv; "
    "source .venv/bin/activate; python3 -m pip install -e ."
)


class YouTubeImportError(RuntimeError):
    """User-facing YouTube import failure."""


class YouTubeTranscriptImportError(YouTubeImportError):
    pass


class YouTubeAudioImportError(YouTubeImportError):
    pass


class YouTubeVideoImportError(YouTubeImportError):
    pass


def _youtube_host(hostname):
    host = clean_text(hostname).lower()
    if host.startswith("www."):
        host = host[4:]
    if host.startswith("m."):
        host = host[2:]
    return host


def _clean_video_id(value):
    candidate = clean_text(value)
    if YOUTUBE_VIDEO_ID_RE.fullmatch(candidate):
        return candidate
    return ""


def extract_youtube_video_id(url):
    candidate = clean_text(url)
    if not candidate:
        raise ValueError("Enter a YouTube URL.")

    parsed = urlparse(candidate)
    if not parsed.scheme and not parsed.netloc:
        parsed = urlparse(f"https://{candidate}")

    host = _youtube_host(parsed.hostname or "")
    path_parts = [part for part in (parsed.path or "").split("/") if part]
    video_id = ""

    if host == "youtu.be" and path_parts:
        video_id = path_parts[0]
    elif host in {"youtube.com", "music.youtube.com", "youtube-nocookie.com"}:
        if parsed.path == "/watch":
            video_id = (parse_qs(parsed.query).get("v") or [""])[0]
        elif path_parts and path_parts[0] in {"embed", "shorts", "live", "v"} and len(path_parts) > 1:
            video_id = path_parts[1]

    video_id = _clean_video_id(video_id)
    if not video_id:
        raise ValueError("Could not find a YouTube video ID in that URL.")
    return video_id


def youtube_url_for_video_id(video_id):
    return f"https://www.youtube.com/watch?v={_clean_video_id(video_id)}"


def transcript_language_is_german(language_code):
    normalized = clean_text(language_code).lower().replace("_", "-")
    return normalized == "de" or normalized.startswith("de-")


def _transcript_sort_key(transcript):
    language_code = clean_text(getattr(transcript, "language_code", "")).lower().replace("_", "-")
    exact_de = 0 if language_code == "de" else 1
    generated = 1 if bool(getattr(transcript, "is_generated", False)) else 0
    return (generated, exact_de, language_code)


def _translation_language_codes(transcript):
    codes = []
    for item in getattr(transcript, "translation_languages", []) or []:
        raw_code = item.get("language_code") if isinstance(item, dict) else getattr(item, "language_code", "")
        code = clean_text(raw_code)
        if code:
            codes.append(code)
    return codes


def _german_translation_code(transcript):
    codes = _translation_language_codes(transcript)
    exact = [code for code in codes if clean_text(code).lower().replace("_", "-") == "de"]
    if exact:
        return exact[0]
    german = [code for code in codes if transcript_language_is_german(code)]
    return german[0] if german else ""


def select_german_transcript(transcript_list):
    transcripts = list(transcript_list or [])
    german = [item for item in transcripts if transcript_language_is_german(getattr(item, "language_code", ""))]
    if german:
        return sorted(german, key=_transcript_sort_key)[0], False

    for transcript in transcripts:
        translation_code = _german_translation_code(transcript)
        if not translation_code:
            continue
        try:
            return transcript.translate(translation_code), True
        except Exception:
            continue

    raise YouTubeTranscriptImportError(
        "Could not fetch a German transcript for this video. The video may have no German transcript, "
        "transcripts may be disabled, YouTube may block transcript access, or the video may be unavailable, "
        "private, region-restricted, or otherwise inaccessible."
    )


def _load_transcript_api(api_factory=None):
    if api_factory is not None:
        return api_factory()
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError as exc:
        raise YouTubeTranscriptImportError(
            f"YouTube transcript support is not installed in this Python environment. {YOUTUBE_DEPENDENCY_HINT}"
        ) from exc
    return YouTubeTranscriptApi()


def list_transcripts(video_id, api_factory=None):
    api = _load_transcript_api(api_factory=api_factory)
    if hasattr(api, "list"):
        return api.list(video_id)
    if hasattr(api, "list_transcripts"):
        return api.list_transcripts(video_id)
    raise YouTubeTranscriptImportError("YouTube transcript support is unavailable.")


def _snippet_value(snippet, key, default=None):
    if isinstance(snippet, dict):
        return snippet.get(key, default)
    return getattr(snippet, key, default)


def fetched_transcript_snippets(fetched):
    if hasattr(fetched, "to_raw_data"):
        raw_items = fetched.to_raw_data()
    else:
        raw_items = list(fetched or [])

    snippets = []
    for item in raw_items:
        text = html.unescape(str(_snippet_value(item, "text", "") or ""))
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        try:
            start = max(0.0, float(_snippet_value(item, "start", 0) or 0))
        except (TypeError, ValueError):
            start = 0.0
        try:
            duration = max(0.0, float(_snippet_value(item, "duration", 0) or 0))
        except (TypeError, ValueError):
            duration = 0.0
        snippets.append({"text": text, "start": start, "duration": duration})
    return snippets


def fetch_german_transcript(video_id, api_factory=None):
    try:
        transcript, translated = select_german_transcript(list_transcripts(video_id, api_factory=api_factory))
        fetched = transcript.fetch()
    except YouTubeTranscriptImportError:
        raise
    except Exception as exc:
        raise YouTubeTranscriptImportError(
            "Could not fetch a German transcript for this video. The video may have no German transcript, "
            "transcripts may be disabled, YouTube may block transcript access, or the video may be unavailable, "
            "private, region-restricted, or otherwise inaccessible."
        ) from exc

    snippets = fetched_transcript_snippets(fetched)
    if not snippets:
        raise YouTubeTranscriptImportError("The German transcript for this video is empty.")

    return {
        "snippets": snippets,
        "language_code": clean_text(getattr(transcript, "language_code", "")),
        "language": clean_text(getattr(transcript, "language", "")),
        "is_generated": bool(getattr(transcript, "is_generated", False)),
        "is_translated": translated,
    }


def transcript_words(text):
    return [match.group(0) for match in transcript_word_matches(clean_text(text))]


def paragraph_text_from_transcript(snippets, max_words=95):
    paragraphs = []
    current = []
    current_word_count = 0

    for snippet in snippets or []:
        text = clean_text(snippet.get("text") if isinstance(snippet, dict) else "")
        if not text:
            continue
        words = transcript_words(text)
        if not words:
            continue
        current.append(text)
        current_word_count += len(words)
        if current_word_count >= max_words and re.search(r"[.!?][\"')\]]?$", text):
            paragraphs.append(" ".join(current))
            current = []
            current_word_count = 0

    if current:
        paragraphs.append(" ".join(current))

    return "\n\n".join(paragraphs)


def _word_timing_min_step(timing_count, audio_start=0.0, audio_end=0.0):
    try:
        duration = max(0.0, float(audio_end) - float(audio_start))
    except (TypeError, ValueError):
        duration = 0.0
    if duration > 0 and timing_count > 0:
        average_step = duration / timing_count
        return max(
            WORD_TIMING_MIN_STEP_MIN_SECONDS,
            min(WORD_TIMING_MIN_STEP_MAX_SECONDS, average_step * WORD_TIMING_MIN_STEP_FACTOR),
        )
    return WORD_TIMING_MIN_STEP_FALLBACK_SECONDS


def _smooth_word_timings_for_playback(timings, audio_start=0.0, audio_end=0.0):
    if not timings:
        return []

    min_step = _word_timing_min_step(len(timings), audio_start=audio_start, audio_end=audio_end)
    starts = []
    for timing in timings:
        start = max(0.0, float(timing["start"]))
        if starts:
            start = max(start, starts[-1] + min_step)
        starts.append(start)

    smoothed = []
    for index, timing in enumerate(timings):
        start = starts[index]
        next_start = starts[index + 1] if index + 1 < len(starts) else None
        raw_end = max(start, float(timing.get("end", start) or start))
        if next_start is not None:
            end = min(raw_end, next_start)
        else:
            try:
                transcript_end = max(0.0, float(audio_end))
            except (TypeError, ValueError):
                transcript_end = 0.0
            end = max(raw_end, transcript_end, start + min_step)

        smoothed.append(
            {
                **timing,
                "start": round(start, 3),
                "end": round(max(start, end), 3),
            }
        )
    return smoothed


def word_timings_from_transcript(snippets, audio_start=0.0, audio_end=0.0):
    timings = []
    word_index = 0
    prepared_snippets = []

    for snippet in snippets or []:
        text = clean_text(snippet.get("text") if isinstance(snippet, dict) else "")
        words = transcript_words(text)
        if not words:
            continue
        start = max(0.0, float(snippet.get("start") or 0))
        duration = max(0.0, float(snippet.get("duration") or 0))
        prepared_snippets.append(
            {
                "words": words,
                "start": start,
                "end": start + duration,
            }
        )

    for index, snippet in enumerate(prepared_snippets):
        words = snippet["words"]
        start = snippet["start"]
        raw_end = snippet["end"]
        next_start = (
            prepared_snippets[index + 1]["start"]
            if index + 1 < len(prepared_snippets)
            else None
        )
        timing_end = raw_end
        if next_start is not None and start < next_start < raw_end:
            timing_end = next_start
        duration = max(0.0, timing_end - start)
        per_word = duration / len(words) if duration > 0 else 0.0
        for offset, word in enumerate(words):
            word_start = start + (per_word * offset) if per_word else start
            word_end = start + (per_word * (offset + 1)) if per_word else start
            timings.append(
                {
                    "word_index": word_index,
                    "word": word,
                    "start": round(word_start, 3),
                    "end": round(max(word_start, word_end), 3),
                }
            )
            word_index += 1

    return _smooth_word_timings_for_playback(timings, audio_start=audio_start, audio_end=audio_end)


def transcript_audio_bounds(snippets):
    starts = []
    ends = []
    for snippet in snippets or []:
        try:
            start = max(0.0, float(snippet.get("start") or 0))
            duration = max(0.0, float(snippet.get("duration") or 0))
        except (TypeError, ValueError):
            continue
        starts.append(start)
        ends.append(start + duration)
    if not starts or not ends:
        return 0.0, 0.0
    return round(min(starts), 3), round(max(ends), 3)


def build_transcript_payload(snippets):
    text = paragraph_text_from_transcript(snippets)
    audio_start, audio_end = transcript_audio_bounds(snippets)
    timings = word_timings_from_transcript(snippets, audio_start=audio_start, audio_end=audio_end)
    if not text or not timings:
        raise YouTubeTranscriptImportError("The German transcript for this video did not contain usable words.")
    return {
        "text": text,
        "word_timings": timings,
        "audio_start": audio_start,
        "audio_end": audio_end,
        "audio_duration": round(max(0.0, audio_end - audio_start), 3),
    }


def _youtube_js_runtimes():
    runtimes = {"deno": {}, "node": {}}
    try:
        from deno import find_deno_bin

        # Use the installed environment even when its scripts directory is not on PATH.
        runtimes["deno"] = {"path": str(find_deno_bin())}
    except (ImportError, FileNotFoundError, RuntimeError):
        pass
    return runtimes


YOUTUBE_CONNECTION_ERROR = re.compile(
    r"timed out|HTTPS?Connection|TransportError|Connection (?:refused|reset|aborted|broken)|getaddrinfo"
    r"|name resolution|unreachable|IncompleteRead|more expected|SSLError|EOF occurred",
    re.IGNORECASE,
)


class _YouTubeDownloadLogger:
    def __init__(self):
        self.warnings = []

    def debug(self, _message):
        pass

    def warning(self, message):
        self.warnings.append(str(message))

    def error(self, _message):
        # yt-dlp includes this message in the exception handled below.
        pass


def _youtube_download_options(output_path, filename_base, logger):
    return {
        "outtmpl": str(output_path / f"{filename_base}.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "logger": logger,
        "js_runtimes": _youtube_js_runtimes(),
        # yt-dlp retries dropped connections only on its command line by default.
        "retries": 3,
        "fragment_retries": 3,
    }


def _youtube_download_error(media, exc, logger):
    if YOUTUBE_CONNECTION_ERROR.search(str(exc)):
        return (
            f"Could not download {media} from YouTube because the connection was interrupted or too slow. "
            "Check your internet connection and try again."
        )
    reason = re.sub(r"\x1b\[[0-9;]*m", "", str(exc))
    reason = re.sub(r"^ERROR:\s*(?:\[youtube\]\s*)?(?:[A-Za-z0-9_-]{11}:\s*)?", "", reason)
    reason = re.sub(r"\s*\(caused by .*|;? please report this issue on .*|\[download\] Got error:\s*", "", reason, flags=re.S)
    # Signed media URLs can contain tokens; keep only the readable failure reason.
    reason = clean_text(re.sub(r"https?://\S+", "[URL omitted]", reason))[:500]
    message = f"Could not download {media} from YouTube."
    if reason:
        message += f" {reason}"
    warnings = " ".join(logger.warnings).lower()
    if "javascript runtime" in warnings or "challenge solver" in warnings:
        message += f" YouTube JavaScript support is missing or unavailable. {YOUTUBE_DEPENDENCY_HINT}"
    return message


def download_youtube_video(url, output_dir, filename_base="source", ydl_factory=None):
    """Download a small browser-playable video stream; practice supplies the audio."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    if ydl_factory is None:
        try:
            import yt_dlp
        except ImportError as exc:
            raise YouTubeVideoImportError(
                f"YouTube video support is not installed in this Python environment. {YOUTUBE_DEPENDENCY_HINT}"
            ) from exc
        ydl_factory = yt_dlp.YoutubeDL
    logger = _YouTubeDownloadLogger()
    options = _youtube_download_options(output_path, filename_base, logger)
    # Single streams avoid an ffmpeg dependency. Prefer H.264 MP4, then VP9 WebM.
    options["format"] = (
        "bestvideo[ext=mp4][vcodec^=avc1][height<=480]/best[ext=mp4][vcodec^=avc1][height<=480]/"
        "bestvideo[ext=webm][vcodec^=vp9][height<=480]/bestvideo[ext=webm][vcodec^=vp09][height<=480]"
    )
    for attempt in range(2):
        try:
            with ydl_factory(options) as ydl:
                ydl.download([url])
            break
        except Exception as exc:
            if attempt == 0 and "HTTP Error 403" in str(exc):
                # Re-extract fresh stream URLs instead of reusing a rejected link.
                # The new stream may differ, so discard partial download progress.
                options = {**options, "continuedl": False}
                continue
            raise YouTubeVideoImportError(_youtube_download_error("video", exc, logger)) from exc
    for extension in ("mp4", "webm"):
        candidate = output_path / f"{filename_base}.{extension}"
        if candidate.is_file() and candidate.stat().st_size:
            return candidate
    raise YouTubeVideoImportError("The downloaded video file could not be found.")


def download_youtube_audio(url, output_dir, filename_base="source", ydl_factory=None):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    if ydl_factory is None:
        try:
            import yt_dlp
        except ImportError as exc:
            raise YouTubeAudioImportError(
                f"YouTube audio support is not installed in this Python environment. {YOUTUBE_DEPENDENCY_HINT}"
            ) from exc
        ydl_factory = yt_dlp.YoutubeDL

    logger = _YouTubeDownloadLogger()
    ydl_opts = _youtube_download_options(output_path, filename_base, logger)
    ydl_opts["format"] = "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio[ext=webm]/bestaudio/best"

    try:
        with ydl_factory(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as exc:
        raise YouTubeAudioImportError(_youtube_download_error("audio", exc, logger)) from exc

    preferred = output_path / f"{filename_base}.mp3"
    if preferred.is_file():
        return preferred

    matches = sorted(path for path in output_path.glob(f"{filename_base}.*") if path.is_file())
    if matches:
        return matches[0]

    raise YouTubeAudioImportError(
        "YouTube/audio access failed for this video. The downloaded audio file could not be found."
    )
