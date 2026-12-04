"""Resolve stored speech annotations to current words for all API consumers."""

from bisect import bisect_left
from collections import Counter

from sprechly.text_processing import clean_text, speech_word_key, transcript_word_matches


def _index(value):
    try:
        return int(value) if int(value) >= 0 else None
    except (TypeError, ValueError):
        return None


def speech_script_for_item(item):
    """The text Speech mode renders: content, or the lines for conversations."""
    return None if item.get("conversation_enabled") else item.get("content")


class _SpeechWordIndex:
    def __init__(self, lines, script=None):
        self.lines = [line for line in (lines or []) if isinstance(line, dict)]
        self.text = clean_text(script if script is not None else "\n".join(str(line.get("german") or "") for line in self.lines))
        self.words = transcript_word_matches(self.text)
        self.starts = [word.start() for word in self.words]
        self.surfaces = [speech_word_key(word.group()) for word in self.words]
        self.positions = {}
        self.line_ranges = {}
        cursor = 0
        for line in self.lines:
            line_id = line.get("id", 0)
            german = clean_text(line.get("german"))
            start = self.text.find(german, cursor) if german else -1
            if start < 0:
                continue
            cursor = start + len(german)
            first, last = bisect_left(self.starts, start), bisect_left(self.starts, cursor)
            self.line_ranges[line_id] = (first, last)
            for local_index, global_index in enumerate(range(first, last)):
                self.positions[global_index] = (line_id, local_index)
        self.local_positions = {position: index for index, position in self.positions.items()}
        line_id_counts = Counter(line.get("id", 0) for line in self.lines)
        self.unique_line_ids = {line_id for line_id, count in line_id_counts.items() if count == 1}
        self.candidates_by_context = {}

    def candidates(self, entry):
        context = entry["context"]
        surface = speech_word_key(entry.get("surface_word") or entry.get("word"))
        if not surface:
            return [], set()
        if context not in self.candidates_by_context:
            grouped = {}
            offset = 0
            while context and (start := self.text.find(context, offset)) >= 0:
                end = start + len(context)
                first, last = bisect_left(self.starts, start), bisect_left(self.starts, end)
                for index in range(first, last):
                    if self.words[index].end() <= end:
                        grouped.setdefault(self.surfaces[index], []).append(index)
                offset = end
            self.candidates_by_context[context] = {key: (value, set(value)) for key, value in grouped.items()}
        return self.candidates_by_context[context].get(surface, ([], set()))

    def _occurrence_readings(self, found, line_id, occurrence):
        """The word an occurrence index names, counted in the line and in the whole script.

        Line practice counts within the word's own line; Speech mode counts
        across the script and stores the first line holding the sentence.
        """
        if occurrence is None:
            return None, None
        in_line = None
        if line_id in self.line_ranges and line_id in self.unique_line_ids:
            first, last = self.line_ranges[line_id]
            matches = [index for index in found if first <= index < last]
            in_line = matches[occurrence] if occurrence < len(matches) else None
        in_script = found[occurrence] if occurrence < len(found) else None
        return in_line, in_script

    def resolve(self, entry, unique=True):
        found, found_set = self.candidates(entry)
        occurrence = _index(entry.get("occurrence_index"))
        token = _index(entry.get("token_index"))
        local = self.local_positions.get((entry["line_id"], token))
        # A sentence can recur on other lines. Prefer the occurrence reading the
        # token index agrees with; otherwise the line-relative one, since Speech
        # mode stores the first line holding the sentence, where both readings
        # name the same word whenever the line holds it.
        in_line, in_script = self._occurrence_readings(found, entry["line_id"], occurrence)
        if in_line is not None and in_line == local:
            return in_line
        if in_script is not None and in_script == token:
            return in_script
        if in_line is not None:
            return in_line
        if in_script is not None:
            return in_script
        if token in found_set:
            return token
        if local in found_set:
            return local
        return found[0] if unique and len(found) == 1 else None

    def resolve_target(self, line_id, token_index, occurrence_index, surface_word, context):
        """Resolve a word the client acted on, whose token index may be item- or line-relative."""
        token = _index(token_index)
        entry = {"context": clean_text(context), "surface_word": surface_word, "line_id": line_id}
        found, found_set = self.candidates(entry)
        first, last = self.line_ranges.get(line_id, (0, len(self.words)))
        options = {index for index in (token, self.local_positions.get((line_id, token)))
                   if index in found_set and first <= index < last}
        if len(options) == 1:
            return options.pop()
        if options:
            readings = self._occurrence_readings(found, line_id, _index(occurrence_index))
            return next((index for index in readings if index in options), None)
        return self.resolve({**entry, "occurrence_index": occurrence_index}, unique=True)


def resolve_speech_words(lines, script=None):
    index = _SpeechWordIndex(lines, script)
    words, positions = index.words, index.positions
    line_states = [{"line_id": line.get("id", 0), "marked_token_indices": [], "meaning_token_indices": [], "meaning_keys": {}}
                   for line in index.lines]

    entries = {"speech_meanings": [], "speech_marks": []}
    for field in entries:
        seen = set()
        for line in index.lines:
            for raw in line.get(field) or []:
                if not isinstance(raw, dict):
                    continue
                key, context = clean_text(raw.get("key")), clean_text(raw.get("context"))
                if not key or not context or key.casefold() in seen:
                    continue
                if field == "speech_meanings" and not clean_text(raw.get("meaning_markdown")):
                    continue
                seen.add(key.casefold())
                entries[field].append({**raw, "key": key, "context": context, "line_id": line.get("id", 0)})

    marks = [(entry, index.resolve(entry)) for entry in entries["speech_marks"]]
    mark_positions = {entry["key"].casefold(): position for entry, position in marks if position is not None}
    groups = Counter((entry["context"], speech_word_key(entry.get("surface_word") or entry.get("word")))
                     for entry in entries["speech_meanings"])
    meanings = set()
    meaning_keys = {}
    for entry in entries["speech_meanings"]:
        group = (entry["context"], speech_word_key(entry.get("surface_word") or entry.get("word")))
        position = mark_positions.get(entry["key"].casefold())
        if position is None:
            position = index.resolve(entry, unique=groups[group] == 1)
        if position is not None:
            meanings.add(position)
            meaning_keys.setdefault(str(position), entry["key"])

    marked = set()
    pending = {}
    stale = []
    resolved_marks = []
    for entry, position in marks:
        if position is None:
            stale.append({name: entry.get(name, "") for name in ("key", "line_id", "surface_word", "word", "context")})
            continue
        marked.add(position)
        resolved_marks.append({"key": entry["key"], "line_id": entry["line_id"], "token_index": position,
                               "surface_word": words[position].group(), "context": entry["context"]})
        if position not in meanings:
            pending.setdefault(position, {"key": entry["key"], "line_id": entry["line_id"],
                                          "token_index": position, "surface_word": words[position].group(),
                                          "context": entry["context"]})

    by_line = {state["line_id"]: state for state in line_states}
    for name, indices in (("marked_token_indices", marked), ("meaning_token_indices", meanings)):
        for position in sorted(indices):
            if position in positions:
                line_id, local_index = positions[position]
                by_line[line_id][name].append(local_index)
                if name == "meaning_token_indices":
                    by_line[line_id]["meaning_keys"][str(local_index)] = meaning_keys[str(position)]
    return {"pending": [pending[position] for position in sorted(pending)], "stale_marks": stale,
            "marks": resolved_marks, "meaning_keys": meaning_keys,
            "marked_token_indices": sorted(marked), "meaning_token_indices": sorted(meanings), "lines": line_states}


def clear_resolved_speech_marks(item, line_id, token_index, occurrence_index, surface_word, context):
    """Remove aliases of a current word, including marks stored on older lines.

    Returns whether the word resolved; callers fall back to looser matching if not.
    """
    line_id = _index(line_id)
    if _index(token_index) is None or line_id is None:
        return False
    index = _SpeechWordIndex(item.get("lines"), speech_script_for_item(item))
    target = index.resolve_target(line_id, token_index, occurrence_index, surface_word, context)
    if target is None:
        return False
    keys = {mark["key"].casefold() for mark in item.get("speech_word_state", {}).get("marks", [])
            if mark["token_index"] == target}
    for line in item.get("lines", []):
        if "speech_marks" not in line:
            continue
        kept = [mark for mark in line["speech_marks"] if clean_text(mark.get("key")).casefold() not in keys]
        if kept:
            line["speech_marks"] = kept
        else:
            line.pop("speech_marks", None)
    return True
