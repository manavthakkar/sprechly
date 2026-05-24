import ast
import re


SENTENCE_SPLIT_RE = re.compile(
    r"(?:(?<=[!?…])|(?<=[!?…][\"'\)\]»”“’])|(?<!\d\.)(?<=\.)|(?<!\d\.)(?<=\.[\"'\)\]»”“’]))\s+|\n+"
)
SPEAKER_PREFIX_RE = re.compile(r"^\s*([^:\n：]+?)\s*[:：]\s*(.*)$")
SPEAKER_LABEL_MAX_WORDS = 5
SPEAKER_LABEL_MAX_CHARS = 48
NARRATION_PREFIX_LABELS = {
    "achtung",
    "anmerkung",
    "beispiel",
    "beschreibung",
    "hintergrund",
    "hinweis",
    "kontext",
    "link",
    "merke",
    "notiz",
    "ort",
    "quelle",
    "seite",
    "thema",
    "titel",
    "url",
    "website",
    "webseite",
    "wichtig",
    "zeit",
    "zusammenfassung",
}
NARRATION_PREFIX_FIRST_WORDS = {
    "abschnitt",
    "akt",
    "kapitel",
    "prolog",
    "epilog",
    "szene",
    "teil",
    "ueberschrift",
    "überschrift",
}
ORDERED_LIST_ITEM_RE = re.compile(r"^(\d+)([.)])\s+(.*\S.*)$")
ORDERED_LIST_INTRO_ITEM_RE = re.compile(r"^(.*?:)\s+(\d+[.)]\s+.+)$")
INLINE_WHITESPACE_RE = re.compile(r"[^\S\n]+")
URL_START_RE = re.compile(r"^\s*(?:https?://|www\.)\S+", re.IGNORECASE)
UPPERCASE_TOKEN_RE = re.compile(r"^[A-ZÄÖÜ]{2,}$")
WHITESPACE_RE = re.compile(r"\s+")
ORDINAL_NON_LIST_FIRST_WORDS = {
    "januar",
    "februar",
    "märz",
    "maerz",
    "april",
    "mai",
    "juni",
    "juli",
    "august",
    "september",
    "oktober",
    "november",
    "dezember",
    "bundesliga",
    "liga",
    "klasse",
    "stock",
    "kapitel",
    "artikel",
    "abschnitt",
    "teil",
    "akt",
    "advent",
    "weltkrieg",
}


def clean_text(text):
    return WHITESPACE_RE.sub(" ", str(text or "").strip())


def normalize_translation_text(value):
    if isinstance(value, (list, tuple)):
        parts = []
        for item in value:
            normalized = normalize_translation_text(item)
            if normalized:
                parts.append(normalized)
        return clean_text(" ".join(parts))

    if not isinstance(value, str):
        return clean_text(value)

    cleaned = clean_text(value)
    if not (cleaned.startswith("[") and cleaned.endswith("]")):
        return cleaned

    try:
        parsed = ast.literal_eval(cleaned)
    except (SyntaxError, ValueError):
        return cleaned

    if isinstance(parsed, (list, tuple)):
        normalized = normalize_translation_text(parsed)
        return normalized or cleaned
    return cleaned


def clean_multiline_text(text):
    value = str(text or "")
    if not value.strip():
        return ""
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def clean_instructions(text):
    return str(text or "").strip()


def ordered_list_item_looks_non_list(text):
    words = clean_text(text).split()
    if not words:
        return False

    first_word = words[0].strip(".,;:!?()[]{}\"'").casefold()
    if first_word in ORDINAL_NON_LIST_FIRST_WORDS:
        return True

    raw_first_word = words[0].strip(".,;:!?()[]{}\"'")
    return bool(raw_first_word and UPPERCASE_TOKEN_RE.fullmatch(raw_first_word))


def split_sentences(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        return []

    normalized = INLINE_WHITESPACE_RE.sub(" ", cleaned)
    parts = []
    for segment in SENTENCE_SPLIT_RE.split(normalized):
        part = segment.strip()
        if not part:
            continue
        intro_match = ORDERED_LIST_INTRO_ITEM_RE.fullmatch(part)
        if intro_match:
            parts.append(intro_match.group(1).strip())
            parts.append(intro_match.group(2).strip())
            continue
        parts.append(part)

    def append_sentence(sentences, part):
        part = part.strip()
        if not part:
            return
        if len(part) > 320:
            fragments = [
                fragment.strip()
                for fragment in re.split(r"(?<=,|;|:)\s+", part)
                if fragment.strip()
            ]
            if len(fragments) > 1:
                sentences.extend(fragments)
                return
        sentences.append(part)

    sentences = []
    index = 0
    while index < len(parts):
        ordered_item = ORDERED_LIST_ITEM_RE.fullmatch(parts[index])
        if not ordered_item:
            append_sentence(sentences, parts[index])
            index += 1
            continue

        run_texts = []
        run_delimiters = []
        expected_number = int(ordered_item.group(1))
        cursor = index

        while cursor < len(parts):
            candidate = ORDERED_LIST_ITEM_RE.fullmatch(parts[cursor])
            if not candidate or int(candidate.group(1)) != expected_number:
                break
            run_delimiters.append(candidate.group(2))
            run_texts.append(candidate.group(3).strip())
            expected_number += 1
            cursor += 1

        previous_part = parts[index - 1] if index > 0 else ""
        should_strip_run = (
            len(run_texts) >= 3
            or previous_part.endswith(":")
            or any(delimiter == ")" for delimiter in run_delimiters)
            or "\n" in cleaned
            or (
                len(run_texts) >= 2
                and not any(ordered_list_item_looks_non_list(item_text) for item_text in run_texts)
            )
        )

        if should_strip_run and len(run_texts) >= 2:
            for item_text in run_texts:
                append_sentence(sentences, item_text)
            index = cursor
            continue

        append_sentence(sentences, parts[index])
        index += 1

    return sentences


def normalize_speaker_slot(value):
    try:
        candidate = int(value)
    except (TypeError, ValueError):
        return None
    return candidate if candidate >= 0 else None


def speaker_label_looks_valid(label):
    candidate = clean_text(label)
    if not candidate or len(candidate) > SPEAKER_LABEL_MAX_CHARS:
        return False

    words = candidate.split()
    if not words or len(words) > SPEAKER_LABEL_MAX_WORDS:
        return False

    for word in words:
        stripped = word.strip(".,'\"()[]{}")
        if not stripped or any(character in stripped for character in ";!?"):
            return False

        if any(character.isdigit() for character in stripped):
            return False

        first_alpha = next((character for character in stripped if character.isalpha()), "")
        if not first_alpha or not first_alpha.isupper():
            return False

    return True


def speaker_label_looks_like_uncapitalized_speaker(label):
    candidate = clean_text(label)
    if not candidate or len(candidate) > SPEAKER_LABEL_MAX_CHARS:
        return False

    words = candidate.split()
    if not words or len(words) > SPEAKER_LABEL_MAX_WORDS:
        return False

    saw_lowercase_alpha = False
    for word in words:
        stripped = word.strip(".,'\"()[]{}")
        if not stripped or any(character in stripped for character in ";!?"):
            return False
        if any(character.isdigit() for character in stripped):
            return False
        first_alpha = next((character for character in stripped if character.isalpha()), "")
        if not first_alpha:
            return False
        if not first_alpha.isupper():
            saw_lowercase_alpha = True

    return saw_lowercase_alpha


def speaker_prefix_looks_like_narration(label, inline_utterance):
    if not inline_utterance:
        return False

    words = []
    for word in clean_text(label).split():
        stripped = word.strip(".,'\"()[]{}")
        if stripped:
            words.append(stripped.casefold())
    if not words:
        return False

    label_key = " ".join(words)
    return label_key in NARRATION_PREFIX_LABELS or words[0] in NARRATION_PREFIX_FIRST_WORDS


def parse_conversation_turns(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        raise ValueError("Paste German text first.")

    turns = []
    speaker_slots = {}
    speaker_order = []
    current_speaker_label = ""
    current_speaker_slot = None
    current_speaker_line_number = 0
    current_speaker_uses_header = False
    current_text_lines = []
    speaker_format = ""

    def speaker_slot_for(speaker_label):
        speaker_key = speaker_label.casefold()
        if speaker_key not in speaker_slots:
            speaker_slots[speaker_key] = len(speaker_slots)
            speaker_order.append(speaker_label)
        return speaker_slots[speaker_key]

    def start_narration(line_number):
        nonlocal current_speaker_label, current_speaker_slot
        nonlocal current_speaker_line_number, current_speaker_uses_header, current_text_lines
        if current_speaker_label:
            emit_current_turn()
        current_speaker_label = ""
        current_speaker_slot = None
        current_speaker_line_number = line_number
        current_speaker_uses_header = False
        current_text_lines = []

    def emit_current_turn():
        if not current_speaker_label and not current_text_lines:
            return
        utterance = clean_multiline_text("\n".join(current_text_lines))
        if not utterance:
            if current_speaker_label:
                raise ValueError(
                    f"Conversation line {current_speaker_line_number} needs text after the speaker name."
                )
            return
        turn = {"german": utterance}
        if current_speaker_slot is not None:
            turn["speaker_slot"] = current_speaker_slot
        turns.append(turn)
        current_text_lines.clear()

    def append_text_line(line_number, raw_line):
        if not current_speaker_label:
            if not current_text_lines:
                start_narration(line_number)
            current_text_lines.append(raw_line)
            return

        if speaker_format == "inline" and not current_speaker_uses_header:
            start_narration(line_number)
            current_text_lines.append(raw_line)
            return

        current_text_lines.append(raw_line)

    for line_number, raw_line in enumerate(cleaned.split("\n"), start=1):
        candidate = raw_line.strip()
        if not candidate:
            if current_speaker_label:
                current_text_lines.append("")
            continue

        if URL_START_RE.match(candidate):
            append_text_line(line_number, raw_line)
            continue

        match = SPEAKER_PREFIX_RE.fullmatch(raw_line)
        if match:
            speaker_label = clean_text(match.group(1))
            speaker_key = speaker_label.casefold()
            inline_utterance = match.group(2).strip()
            if (
                speaker_format == "header"
                and current_speaker_label
                and speaker_key not in speaker_slots
                and inline_utterance
            ):
                current_text_lines.append(raw_line)
                continue
            if speaker_key not in speaker_slots and not speaker_label_looks_valid(speaker_label):
                if speaker_label_looks_like_uncapitalized_speaker(speaker_label):
                    raise ValueError(
                        f"Conversation line {line_number} must use a speaker name that starts with a capital letter."
                    )
                append_text_line(line_number, raw_line)
                continue

            if (
                speaker_key not in speaker_slots
                and speaker_prefix_looks_like_narration(speaker_label, inline_utterance)
            ):
                append_text_line(line_number, raw_line)
                continue

            emit_current_turn()
            if not speaker_format:
                speaker_format = "inline" if inline_utterance else "header"
            current_speaker_label = speaker_label
            current_speaker_slot = speaker_slot_for(speaker_label)
            current_speaker_line_number = line_number
            current_speaker_uses_header = not inline_utterance
            current_text_lines = []
            if inline_utterance:
                current_text_lines.append(inline_utterance)
                if speaker_format == "inline":
                    emit_current_turn()
                    current_speaker_label = ""
                    current_speaker_slot = None
                    current_speaker_line_number = 0
                    current_speaker_uses_header = False
            continue

        append_text_line(line_number, raw_line)

    emit_current_turn()

    if not turns:
        raise ValueError("Paste German text first.")
    if len(speaker_slots) < 2:
        raise ValueError("Conversation mode needs at least 2 speakers.")

    return {
        "turns": turns,
        "speakers": speaker_order,
    }


def slugify_title(title):
    base = re.sub(r"[^a-z0-9]+", "-", clean_text(title).lower()).strip("-")
    return base or "practice"
