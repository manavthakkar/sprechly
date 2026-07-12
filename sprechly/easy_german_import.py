import re
from html.parser import HTMLParser

from sprechly.text_processing import clean_text
from sprechly.youtube_import import transcript_words, word_timings_from_transcript


EASY_GERMAN_SOURCE_KIND = "easy_german_podcast"
EASY_GERMAN_TRANSCRIPT_KIND = "member_html"
DEFAULT_LAST_WORD_DURATION_SECONDS = 1.0
TIMESTAMP_RE = re.compile(r"^(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)$")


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

    def handle_endtag(self, tag):
        normalized_tag = str(tag).lower()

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


def parse_easy_german_transcript(value):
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

    for index, snippet in enumerate(snippets):
        next_start = snippets[index + 1]["start"] if index + 1 < len(snippets) else None
        duration = DEFAULT_LAST_WORD_DURATION_SECONDS
        if next_start is not None and next_start > snippet["start"]:
            duration = next_start - snippet["start"]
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
