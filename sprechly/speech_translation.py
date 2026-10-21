import re

from sprechly.text_processing import clean_text, transcript_word_matches


SEGMENT_MAX_WORDS = 25
# A full stop between digits ("123.456", "100.000") is part of the number, not a sentence end.
SENTENCE_RE = re.compile(r"(?:[^.!?]|(?<=\d)\.(?=\d))+(?:[.!?]+[\"'»“”)\]]*|$)")
# A full stop after a one- or two-digit ordinal ("20. Jahrhundert", "3. Oktober") or a single letter
# ("z. B.") rarely ends a sentence; after a longer number such as a year ("im Jahr 2020.") or the last
# group of a dotted number ("3.50.", "100.000.") it usually does.
NON_SENTENCE_END_RE = re.compile(r"(?:(?<!\d\.)\b\d{1,2}|\b[^\W\d_])\.$")
# Speech recognition sometimes emits stray non-Latin characters; a segment without a Latin letter or digit is noise.
READABLE_RE = re.compile(r"[0-9A-Za-zÀ-ÖØ-öø-ÿ]")


def _sentence_spans(text):
    spans = []
    for match in SENTENCE_RE.finditer(text):
        start, end = match.span()
        if not text[start:end].strip():
            continue
        previous = text[spans[-1][0]:spans[-1][1]].strip() if spans else ""
        following = text[start:end].lstrip()
        if spans and (NON_SENTENCE_END_RE.search(previous) or following[:1].islower()):
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
    return spans


def translation_segments(german, word_timings, max_words=SEGMENT_MAX_WORDS):
    """Splits a timed transcript into sentence segments with the start and end of their words."""
    text = str(german or "")
    words = list(transcript_word_matches(text))
    timings = {}
    for timing in word_timings or []:
        if isinstance(timing, dict) and isinstance(timing.get("word_index"), int):
            timings[timing["word_index"]] = timing

    segments = []
    word_index = 0
    for span_start, span_end in _sentence_spans(text):
        indexes = []
        while word_index < len(words) and words[word_index].end() <= span_end:
            if words[word_index].start() >= span_start:
                indexes.append(word_index)
            word_index += 1
        if not indexes:
            continue
        parts = -(-len(indexes) // max_words)
        size = -(-len(indexes) // parts)
        for part_number in range(parts):
            part = indexes[part_number * size:(part_number + 1) * size]
            # Speech recognition can leave a word untimed; the nearest timed words inside the part stand in.
            timed = [timings[index] for index in part if index in timings]
            if not timed:
                continue
            first, last = timed[0], timed[-1]
            start_char = span_start if part_number == 0 else words[part[0]].start()
            end_char = span_end if part_number == parts - 1 else words[part[-1]].end()
            german_text = clean_text(text[start_char:end_char])
            if german_text and READABLE_RE.search(german_text):
                start = float(first.get("start") or 0)
                end = max(start, float(last.get("end") or start))
                segments.append({"start": round(start, 3), "end": round(end, 3), "german": german_text})
    return segments


def _word_times(word_timings):
    return {
        (timing.get("start"), timing.get("end"))
        for timing in word_timings or []
        if isinstance(timing, dict)
    }


def word_times_preserved(before, after):
    """True when `after` keeps only word times that `before` had.

    A transcript word correction keeps the corrected words' times (and drops the times of removed
    words), so English snippets, which follow the audio clock, stay valid. A rewritten or re-imported
    transcript brings times of its own.
    """
    after_times = _word_times(after)
    return bool(after_times) and after_times <= _word_times(before)


def english_snippets_from_translations(segments, translations):
    snippets = []
    for segment, english in zip(segments, translations):
        text = clean_text(english)
        if text:
            snippets.append({"start": segment["start"], "end": segment["end"], "text": text})
    return snippets
