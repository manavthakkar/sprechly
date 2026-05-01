import ast
import re


SENTENCE_SPLIT_RE = re.compile(
    r"(?:(?<=[!?…])|(?<=[!?…][\"'\)\]»”“’])|(?<!\d\.)(?<=\.)|(?<!\d\.)(?<=\.[\"'\)\]»”“’]))\s+|\n+"
)
SPEAKER_PREFIX_RE = re.compile(r"^\s*([^:\n：]+?)\s*[:：]\s*(.*)$")
ORDERED_LIST_ITEM_RE = re.compile(r"^(\d+)([.)])\s+(.*\S.*)$")
ORDERED_LIST_INTRO_ITEM_RE = re.compile(r"^(.*?:)\s+(\d+[.)]\s+.+)$")
INLINE_WHITESPACE_RE = re.compile(r"[^\S\n]+")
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
    return candidate if candidate in {0, 1} else None


def parse_conversation_turns(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        raise ValueError("Paste German text first.")

    turns = []
    speaker_slots = {}
    speaker_order = []

    for line_number, raw_line in enumerate(cleaned.split("\n"), start=1):
        candidate = raw_line.strip()
        if not candidate:
            continue

        match = SPEAKER_PREFIX_RE.fullmatch(raw_line)
        if not match:
            raise ValueError(f"Conversation line {line_number} must use 'Speaker: text'.")

        speaker_label = clean_text(match.group(1))
        utterance = clean_text(match.group(2))
        if not utterance:
            raise ValueError(f"Conversation line {line_number} needs text after the speaker name.")

        speaker_key = speaker_label.casefold()
        if speaker_key not in speaker_slots:
            if len(speaker_slots) >= 2:
                raise ValueError("Conversation mode supports exactly 2 speakers.")
            speaker_slots[speaker_key] = len(speaker_slots)
            speaker_order.append(speaker_label)

        turns.append(
            {
                "german": utterance,
                "speaker_slot": speaker_slots[speaker_key],
            }
        )

    if not turns:
        raise ValueError("Paste German text first.")
    if len(speaker_slots) < 2:
        raise ValueError("Conversation mode needs exactly 2 speakers.")

    return {
        "turns": turns,
        "speakers": speaker_order,
    }


def slugify_title(title):
    base = re.sub(r"[^a-z0-9]+", "-", clean_text(title).lower()).strip("-")
    return base or "practice"
