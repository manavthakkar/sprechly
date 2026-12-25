import ast
import re
import sys
import unicodedata

# Match the browser tokenizer (PRACTICE_TEXT_SEGMENT_RE): words are \p{L} letter
# runs or ASCII digit runs. Python's \w also accepts numeric symbols such as
# "½" and "²", so those are excluded to keep word indices aligned.
_NUMERIC_SYMBOLS = re.escape("".join(
    char for char in map(chr, range(sys.maxunicode + 1))
    if char.isnumeric() and not char.isalpha() and not char.isdecimal()
))
_LETTER = rf"[^\W\d_{_NUMERIC_SYMBOLS}]"
TRANSCRIPT_WORD_RE = re.compile(rf"[0-9]+(?:[.,:/-][0-9]+)*|{_LETTER}+(?:[-’']{_LETTER}+)*")


def transcript_word_matches(text):
    return list(TRANSCRIPT_WORD_RE.finditer(str(text or "")))


def speech_word_key(value):
    value = str(value or "").strip()
    while value and not value[0].isalnum():
        value = value[1:]
    while value and not value[-1].isalnum():
        value = value[:-1]
    return value.casefold() if any(char.isalpha() for char in value) else ""


SENTENCE_SPLIT_RE = re.compile(
    r"(?:(?<=[!?…])|(?<=[!?…][\"'\)\]»”“’])|(?<!\d\.)(?<=\.)|(?<!\d\.)(?<=\.[\"'\)\]»”“’]))\s+|\n+"
)
GERMAN_SENTENCE_ABBREVIATIONS = (
    "z.B.",
    "z. B.",
    "bspw.",
    "d.h.",
    "d. h.",
    "d.h.a.",
    "d. h. a.",
    "bzw.",
    "u.a.",
    "u. a.",
    "u.U.",
    "u. U.",
    "ggf.",
    "usw.",
    "etc.",
    "v.a.",
    "v. a.",
    "vllt.",
    "ca.",
    "sog.",
    "inkl. MwSt.",
    "inkl.",
    "exkl.",
    "bzgl.",
    "hins.",
    "lt.",
    "gem.",
    "i.d.R.",
    "i. d. R.",
    "i.A.",
    "i. A.",
    "i.V.m.",
    "i. V. m.",
    "i.V.",
    "i. V.",
    "i.S.v.",
    "i. S. v.",
    "o.Ä.",
    "o. Ä.",
    "o.g.",
    "o. g.",
    "u.g.",
    "u. g.",
    "s.o.",
    "s. o.",
    "s.u.",
    "s. u.",
    "z.T.",
    "z. T.",
    "z.Zt.",
    "z. Zt.",
    "m.E.",
    "m. E.",
    "m.W.",
    "m. W.",
    "a.D.",
    "a. D.",
    "b.a.w.",
    "b. a. w.",
    "z.Hd.",
    "z. Hd.",
    "evtl.",
    "näml.",
    "u.s.w.",
    "u. s. w.",
    "u.v.m.",
    "u. v. m.",
    "u.v.a.",
    "u. v. a.",
    "o.k.",
    "o. k.",
    "Nr.",
    "Abs.",
    "Art.",
    "Anm.",
    "Abb.",
    "Tab.",
    "vgl.",
    "insb.",
    "allg.",
    "rel.",
    "ggü.",
    "zw.",
    "zzgl.",
    "MwSt.",
    "u. Ä.",
    "u.Ä.",
    "u. dgl.",
    "u.dgl.",
    "f.",
    "ff.",
    "s.a.",
    "s. a.",
    "Hr.",
    "Fr.",
    "geb.",
    "gest.",
    "Dr.",
    "Prof.",
    "bsp.",
    "u.z.",
    "u. z.",
    "zzt.",
    "od.",
    "b.",
    "glz.",
    "entspr.",
    "insges.",
    "wahrsch.",
    "verm.",
    "tel.",
    "pers.",
    "öfftl.",
    "min.",
    "max.",
    "std.",
    "tgl.",
    "wöchentl.",
    "mtl.",
    "jährl.",
)
GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATIONS = (
    "inkl. MwSt.",
    "usw.",
    "etc.",
    "b.a.w.",
    "b. a. w.",
    "u.s.w.",
    "u. s. w.",
    "u.v.m.",
    "u. v. m.",
    "u.v.a.",
    "u. v. a.",
    "o.k.",
    "o. k.",
    "MwSt.",
    "f.",
    "ff.",
)
GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATIONS = (
    "ggf.",
    "vllt.",
    "u.a.",
    "u. a.",
    "i.d.R.",
    "i. d. R.",
    "o.Ä.",
    "o. Ä.",
    "s.o.",
    "s. o.",
    "s.u.",
    "s. u.",
    "z.T.",
    "z. T.",
    "m.E.",
    "m. E.",
    "m.W.",
    "m. W.",
    "a.D.",
    "a. D.",
    "evtl.",
    "u. Ä.",
    "u.Ä.",
    "u. dgl.",
    "u.dgl.",
    "s.a.",
    "s. a.",
    "zzt.",
    "wahrsch.",
    "verm.",
    "min.",
    "max.",
    "std.",
    "tgl.",
    "wöchentl.",
    "mtl.",
    "jährl.",
)
GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATION_KEYS = {
    abbreviation.casefold()
    for abbreviation in GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATIONS
}
GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATION_KEYS = {
    abbreviation.casefold()
    for abbreviation in GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATIONS
}
LIKELY_ABBREVIATION_SENTENCE_START_WORDS = {
    "aber",
    "anschließend",
    "ausserdem",
    "außerdem",
    "beide",
    "bitte",
    "da",
    "dabei",
    "dadurch",
    "dafür",
    "dagegen",
    "daher",
    "damit",
    "danach",
    "dann",
    "darauf",
    "daraufhin",
    "darum",
    "das",
    "dass",
    "denn",
    "der",
    "deshalb",
    "deswegen",
    "die",
    "dies",
    "diese",
    "dieser",
    "dieses",
    "doch",
    "dort",
    "du",
    "ein",
    "eine",
    "einer",
    "eines",
    "er",
    "es",
    "heute",
    "hier",
    "ich",
    "ihr",
    "im",
    "in",
    "jetzt",
    "man",
    "morgen",
    "nachher",
    "nun",
    "sie",
    "so",
    "trotzdem",
    "und",
    "wir",
    "zudem",
    "zuerst",
    "zuletzt",
}
ABBREVIATION_DOT_SENTINEL = "__SPRECHLY_ABBR_DOT__"
GERMAN_SENTENCE_ABBREVIATION_RE = re.compile(
    r"(?<!\w)(?:"
    + "|".join(re.escape(abbreviation) for abbreviation in sorted(
        GERMAN_SENTENCE_ABBREVIATIONS,
        key=len,
        reverse=True,
    ))
    + r")(?!\w)",
    re.IGNORECASE,
)
CLOSING_SENTENCE_BOUNDARY_CHARS = "\"')]}»”“’"
OPENING_SENTENCE_BOUNDARY_CHARS = "\"'([{»“‘„‚"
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


# What each letter of a search may stand for in a text, so "fruhstuck" and
# "fruehstueck" both find "Frühstück". A typed umlaut stays strict: "schön"
# does not find "schon". Keep in step with static/js/german-search.js.
SEARCH_LETTERS = {
    "ae": "(?:ae|ä|aë)", "oe": "(?:oe|ö|oë)", "ue": "(?:ue|ü)", "ss": "(?:ss|ß)",
    "ä": "(?:ä|ae)", "ö": "(?:ö|oe)", "ü": "(?:ü|ue)", "ß": "(?:ß|ss)",
    "a": "[aäàáâ]", "c": "[cç]", "e": "[eéèêë]", "o": "[oöóô]", "s": "[sß]", "u": "[uüùúû]",
}
SEARCH_LETTERS_RE = re.compile("ae|oe|ue|ss|[äöüßaceosu]")


def german_search_pattern(query):
    escaped = re.escape(unicodedata.normalize("NFC", clean_text(query)).lower())
    return re.compile(SEARCH_LETTERS_RE.sub(lambda match: SEARCH_LETTERS[match.group()], escaped), re.IGNORECASE)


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


def sentence_start_token_after_index(text, index):
    cursor = index
    while cursor < len(text) and text[cursor] in CLOSING_SENTENCE_BOUNDARY_CHARS:
        cursor += 1
    if cursor >= len(text) or not text[cursor].isspace():
        return ""
    while cursor < len(text) and text[cursor].isspace():
        cursor += 1
    while cursor < len(text) and text[cursor] in OPENING_SENTENCE_BOUNDARY_CHARS:
        cursor += 1
    if cursor >= len(text):
        return ""

    start = cursor
    while cursor < len(text) and (text[cursor].isalnum() or text[cursor] in "-_"):
        cursor += 1
    return text[start:cursor]


def text_after_index_starts_sentence(text, index, require_likely_word=False):
    token = sentence_start_token_after_index(text, index)
    if not token:
        return False
    if token[0].isdigit():
        return not require_likely_word
    if not token[0].isupper():
        return False
    return (
        not require_likely_word
        or token.casefold() in LIKELY_ABBREVIATION_SENTENCE_START_WORDS
    )


def protect_sentence_abbreviation_periods(text):
    def protect_match(match):
        abbreviation = match.group(0)
        protected = abbreviation.replace(".", ABBREVIATION_DOT_SENTINEL)
        if (
            abbreviation.casefold() in GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATION_KEYS
            and text_after_index_starts_sentence(text, match.end())
        ) or (
            abbreviation.casefold() in GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATION_KEYS
            and text_after_index_starts_sentence(text, match.end(), require_likely_word=True)
        ):
            protected_prefix, dot, protected_suffix = protected.rpartition(ABBREVIATION_DOT_SENTINEL)
            return f"{protected_prefix}.{protected_suffix}" if dot else protected
        return protected

    return GERMAN_SENTENCE_ABBREVIATION_RE.sub(
        protect_match,
        text,
    )


def restore_sentence_abbreviation_periods(text):
    return text.replace(ABBREVIATION_DOT_SENTINEL, ".")


def split_sentences(text):
    cleaned = clean_multiline_text(text)
    if not cleaned:
        return []

    normalized = INLINE_WHITESPACE_RE.sub(" ", cleaned)
    parts = []
    protected = protect_sentence_abbreviation_periods(normalized)
    for segment in SENTENCE_SPLIT_RE.split(protected):
        part = restore_sentence_abbreviation_periods(segment.strip())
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


# Windows cannot create folders with these names.
WINDOWS_RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"{port}{n}" for port in ("com", "lpt") for n in range(10))}


def slugify_title(title):
    base = re.sub(r"[^a-z0-9]+", "-", clean_text(title).lower()).strip("-")
    if base in WINDOWS_RESERVED_NAMES:
        return f"text-{base}"
    return base or "practice"
