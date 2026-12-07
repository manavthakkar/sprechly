import re
import statistics
from html.parser import HTMLParser

from sprechly.text_processing import clean_text
from sprechly.youtube_import import transcript_words, word_timings_from_transcript


EASY_GERMAN_SOURCE_KIND = "easy_german_podcast"
EASY_GERMAN_TRANSCRIPT_KIND = "member_html"
DEFAULT_LAST_WORD_DURATION_SECONDS = 1.0
MAX_TRANSCRIPT_UPLOAD_BYTES = 32 * 1024 * 1024
TIMESTAMP_RE = re.compile(r"^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)$")
# Elements that never get an end tag. Counting them as open would leave a
# label or timed span open until some later, unrelated end tag.
VOID_HTML_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
})


class EasyGermanImportError(RuntimeError):
    """User-facing Easy German import failure."""


def parse_timestamp(value):
    candidate = clean_text(value)
    match = TIMESTAMP_RE.fullmatch(candidate)
    if not match:
        raise ValueError("Invalid Easy German transcript timestamp.")
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2))
    seconds = float(match.group(3))
    if minutes >= 60 or seconds >= 60:
        raise ValueError("Invalid Easy German transcript timestamp.")
    return round((hours * 3600) + (minutes * 60) + seconds, 3)


class EasyGermanTranscriptParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.chapter_parts = []
        self.speaker_parts = []
        self.turns = []
        self._title_depth = 0
        self._chapter_depth = 0
        self._speaker_depth = 0
        self._paragraph_depth = 0
        self._current_chapter_parts = []
        self._current_speaker_parts = []
        self._current_turn = None
        self._timed_span_depth = 0
        self._timed_span_start = None
        self._timed_span_parts = []

    @staticmethod
    def _attributes(attrs):
        return {str(key).lower(): value for key, value in attrs}

    def handle_starttag(self, tag, attrs):
        normalized_tag = str(tag).lower()
        if normalized_tag in VOID_HTML_TAGS:
            return
        attributes = self._attributes(attrs)
        if normalized_tag == "h1" and attributes.get("id") == "title":
            self._title_depth = 1
        elif self._title_depth:
            self._title_depth += 1

        if normalized_tag in {"h2", "h3", "h4"}:
            self._chapter_depth = 1
            self._current_chapter_parts = []
        elif self._chapter_depth:
            self._chapter_depth += 1

        if normalized_tag == "p":
            self._paragraph_depth += 1
            if self._paragraph_depth == 1:
                self._current_turn = {"speaker": "", "chapter": self.current_chapter(), "spans": []}

        if normalized_tag in {"b", "strong"} and self._paragraph_depth:
            self._speaker_depth = 1
            self._current_speaker_parts = []
        elif self._speaker_depth:
            self._speaker_depth += 1

        if normalized_tag == "span" and "title" in attributes:
            try:
                timestamp = parse_timestamp(attributes.get("title"))
            except ValueError:
                timestamp = None
            if timestamp is not None:
                self._timed_span_depth = 1
                self._timed_span_start = timestamp
                self._timed_span_parts = []
                return
        if self._timed_span_depth:
            self._timed_span_depth += 1

    def handle_startendtag(self, tag, attrs):
        # <br/> and the like: an element with no content.
        if str(tag).lower() in VOID_HTML_TAGS:
            return
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        normalized_tag = str(tag).lower()
        if normalized_tag in VOID_HTML_TAGS:
            return

        if self._timed_span_depth:
            self._timed_span_depth -= 1
            if self._timed_span_depth == 0:
                text = "".join(self._timed_span_parts)
                if clean_text(text):
                    if self._current_turn is None:
                        self._current_turn = {"speaker": "", "chapter": self.current_chapter(), "spans": []}
                    self._current_turn["spans"].append({"text": text, "start": self._timed_span_start})
                self._timed_span_start = None
                self._timed_span_parts = []

        if self._speaker_depth:
            self._speaker_depth -= 1
            if self._speaker_depth == 0:
                speaker = clean_text("".join(self._current_speaker_parts)).rstrip(":").strip()
                if speaker:
                    if speaker not in self.speaker_parts:
                        self.speaker_parts.append(speaker)
                    if self._current_turn is not None:
                        self._current_turn["speaker"] = speaker
                self._current_speaker_parts = []

        if self._chapter_depth:
            self._chapter_depth -= 1
            if self._chapter_depth == 0:
                chapter = clean_text("".join(self._current_chapter_parts))
                if chapter:
                    self.chapter_parts.append(chapter)
                self._current_chapter_parts = []

        if self._title_depth:
            self._title_depth -= 1

        if normalized_tag == "p" and self._paragraph_depth:
            self._paragraph_depth -= 1
            if self._paragraph_depth == 0:
                if self._current_turn and self._current_turn["spans"]:
                    self.turns.append(self._current_turn)
                self._current_turn = None

    def handle_data(self, data):
        if self._title_depth:
            self.title_parts.append(data)
        if self._chapter_depth:
            self._current_chapter_parts.append(data)
        if self._speaker_depth:
            self._current_speaker_parts.append(data)
        if self._timed_span_depth:
            self._timed_span_parts.append(data)

    def current_chapter(self):
        return self.chapter_parts[-1] if self.chapter_parts else ""


def _decode_transcript_html(value):
    if isinstance(value, str):
        return value
    try:
        return bytes(value or b"").decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise EasyGermanImportError("The Easy German transcript must be UTF-8 HTML.") from exc


def _turn_text(spans):
    raw_text = "".join(str(span.get("text") or "") for span in spans)
    return re.sub(r"\s+", " ", raw_text).strip()


def _inferred_final_span_duration(snippets):
    seconds_per_word = []
    for index, snippet in enumerate(snippets[:-1]):
        next_start = snippets[index + 1]["start"]
        interval = next_start - snippet["start"]
        word_count = len(transcript_words(snippet.get("text")))
        if interval > 0 and word_count > 0:
            seconds_per_word.append(interval / word_count)
    typical_word_duration = statistics.median(seconds_per_word[-50:]) if seconds_per_word else 0.5
    final_word_count = max(1, len(transcript_words(snippets[-1].get("text"))))
    return max(DEFAULT_LAST_WORD_DURATION_SECONDS, typical_word_duration * final_word_count)


def parse_easy_german_transcript(value, audio_duration=None):
    parser = EasyGermanTranscriptParser()
    try:
        parser.feed(_decode_transcript_html(value))
        parser.close()
    except EasyGermanImportError:
        raise
    except Exception as exc:
        raise EasyGermanImportError("Could not parse the Easy German HTML transcript.") from exc

    title = clean_text("".join(parser.title_parts))
    turns = []
    snippets = []
    for turn in parser.turns:
        text = _turn_text(turn["spans"])
        if not text:
            continue
        parsed_turn = {
            "speaker": turn.get("speaker") or "",
            "chapter": turn.get("chapter") or "",
            "text": text,
            "_snippets": [],
        }
        turns.append(parsed_turn)
        for span in turn["spans"]:
            span_text = clean_text(span.get("text"))
            if span_text and transcript_words(span_text):
                snippet = {"text": span_text, "start": span["start"]}
                snippets.append(snippet)
                parsed_turn["_snippets"].append(snippet)

    if not title:
        raise EasyGermanImportError("Could not find the episode title in the Easy German transcript.")
    if not turns or not snippets:
        raise EasyGermanImportError("The Easy German transcript did not contain timestamped words.")

    inferred_final_duration = _inferred_final_span_duration(snippets)
    for index, snippet in enumerate(snippets):
        next_start = snippets[index + 1]["start"] if index + 1 < len(snippets) else None
        duration = inferred_final_duration
        if next_start is not None:
            if next_start > snippet["start"]:
                duration = next_start - snippet["start"]
        elif audio_duration is not None:
            try:
                remaining_audio = float(audio_duration) - snippet["start"]
            except (TypeError, ValueError):
                remaining_audio = 0.0
            if remaining_audio > 0:
                duration = remaining_audio
        snippet["duration"] = round(duration, 3)

    text = "\n\n".join(turn["text"] for turn in turns)
    audio_start = snippets[0]["start"]
    audio_end = round(snippets[-1]["start"] + snippets[-1]["duration"], 3)
    word_timings = word_timings_from_transcript(
        snippets,
        audio_start=audio_start,
        audio_end=audio_end,
    )
    text_words = transcript_words(text)
    timing_words = [timing["word"] for timing in word_timings]
    if text_words != timing_words:
        raise EasyGermanImportError("The Easy German transcript text and timestamps could not be aligned.")

    speaker_slots = {
        speaker.casefold(): index
        for index, speaker in enumerate(parser.speaker_parts)
    }
    resolved_turns = []
    start_char_index = 0
    start_word_index = 0
    for turn in turns:
        turn_text = turn["text"]
        turn_words = transcript_words(turn_text)
        if not turn_words:
            continue
        end_char_index = start_char_index + len(turn_text)
        end_word_index = start_word_index + len(turn_words)
        speaker = turn.get("speaker") or ""
        resolved_turn = {
            "speaker": speaker,
            "chapter": turn.get("chapter") or "",
            "text": turn_text,
            "start_char_index": start_char_index,
            "end_char_index": end_char_index,
            "start_word_index": start_word_index,
            "end_word_index": end_word_index,
        }
        speaker_slot = speaker_slots.get(speaker.casefold()) if speaker else None
        if speaker_slot is not None:
            resolved_turn["speaker_slot"] = speaker_slot
        resolved_turns.append(resolved_turn)
        start_char_index = end_char_index + 2
        start_word_index = end_word_index

    if start_word_index != len(text_words):
        raise EasyGermanImportError("The Easy German speaker turns could not be aligned with the transcript.")

    return {
        "title": title,
        "text": text,
        "turns": resolved_turns,
        "speakers": list(parser.speaker_parts),
        "chapters": list(parser.chapter_parts),
        "word_timings": word_timings,
        "audio_start": audio_start,
        "audio_end": audio_end,
        "audio_duration": round(max(0.0, audio_end - audio_start), 3),
    }


def mp3_bytes_are_valid(value):
    payload = bytes(value or b"")
    if payload.startswith(b"ID3"):
        return True
    return len(payload) >= 2 and payload[0] == 0xFF and (payload[1] & 0xE0) == 0xE0


def mp3_file_is_valid(file_obj):
    if file_obj is None:
        return False
    position = file_obj.tell()
    try:
        file_obj.seek(0)
        return mp3_bytes_are_valid(file_obj.read(3))
    finally:
        file_obj.seek(position)


def _synchsafe_integer(value):
    if len(value) != 4 or any(byte & 0x80 for byte in value):
        return 0
    return (value[0] << 21) | (value[1] << 14) | (value[2] << 7) | value[3]


def mp3_duration_seconds(file_obj):
    if file_obj is None:
        return None
    position = file_obj.tell()
    try:
        file_obj.seek(0, 2)
        file_size = file_obj.tell()
        if file_size < 4:
            return None
        file_obj.seek(0)
        header = file_obj.read(10)
        audio_start = 0
        if len(header) == 10 and header.startswith(b"ID3"):
            audio_start = 10 + _synchsafe_integer(header[6:10])
            if header[5] & 0x10:
                audio_start += 10

        file_obj.seek(audio_start)
        probe = file_obj.read(min(1024 * 1024, max(0, file_size - audio_start)))
        frame_offset = None
        frame_header = None
        for offset in range(max(0, len(probe) - 3)):
            candidate = int.from_bytes(probe[offset:offset + 4], "big")
            if candidate & 0xFFE00000 != 0xFFE00000:
                continue
            version_bits = (candidate >> 19) & 0x3
            layer_bits = (candidate >> 17) & 0x3
            bitrate_index = (candidate >> 12) & 0xF
            sample_rate_index = (candidate >> 10) & 0x3
            if version_bits == 1 or layer_bits != 1 or bitrate_index in {0, 15} or sample_rate_index == 3:
                continue
            frame_offset = audio_start + offset
            frame_header = candidate
            break
        if frame_offset is None or frame_header is None:
            return None

        version_bits = (frame_header >> 19) & 0x3
        bitrate_index = (frame_header >> 12) & 0xF
        sample_rate_index = (frame_header >> 10) & 0x3
        channel_mode = (frame_header >> 6) & 0x3
        has_crc = (frame_header >> 16) & 0x1 == 0
        if version_bits == 3:
            sample_rates = (44100, 48000, 32000)
            bitrates = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
            samples_per_frame = 1152
            side_info_size = 17 if channel_mode == 3 else 32
        elif version_bits == 2:
            sample_rates = (22050, 24000, 16000)
            bitrates = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
            samples_per_frame = 576
            side_info_size = 9 if channel_mode == 3 else 17
        else:
            sample_rates = (11025, 12000, 8000)
            bitrates = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
            samples_per_frame = 576
            side_info_size = 9 if channel_mode == 3 else 17
        sample_rate = sample_rates[sample_rate_index]
        bitrate = bitrates[bitrate_index] * 1000

        xing_offset = frame_offset + 4 + (2 if has_crc else 0) + side_info_size
        file_obj.seek(xing_offset)
        xing = file_obj.read(12)
        if xing[:4] in {b"Xing", b"Info"} and len(xing) >= 12:
            flags = int.from_bytes(xing[4:8], "big")
            if flags & 0x1:
                frame_count = int.from_bytes(xing[8:12], "big")
                if frame_count > 0:
                    return round((frame_count * samples_per_frame) / sample_rate, 3)

        file_obj.seek(frame_offset + 4)
        first_frame_data = file_obj.read(128)
        vbri_offset = first_frame_data.find(b"VBRI")
        if vbri_offset >= 0 and len(first_frame_data) >= vbri_offset + 18:
            frame_count = int.from_bytes(first_frame_data[vbri_offset + 14:vbri_offset + 18], "big")
            if frame_count > 0:
                return round((frame_count * samples_per_frame) / sample_rate, 3)

        audio_end = file_size
        if file_size >= 128:
            file_obj.seek(file_size - 128)
            if file_obj.read(3) == b"TAG":
                audio_end -= 128
        audio_bytes = max(0, audio_end - frame_offset)
        return round((audio_bytes * 8) / bitrate, 3) if bitrate > 0 else None
    finally:
        file_obj.seek(position)
