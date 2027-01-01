"""Compares a German text with what speech recognition understood, in one spelling for both sides."""
import re
import unicodedata

from sprechly.german_numbers import ONES, below_hundred, number_word, ordinal_stem

_ARTICLE_FORMS = {"ein", "eine", "einen", "einem", "einer", "eines"}
_UNITS = {
    "%": "prozent", "€": "euro", "$": "dollar", "°": "grad", "&": "und", "+": "plus",
    "km": "kilometer", "kg": "kilogramm", "cm": "zentimeter", "std.": "stunden", "min.": "minuten",
    "chf": "franken", "fr.": "franken", "nr.": "nummer", "dr.": "doktor", "prof.": "professor", "ca.": "circa",
    "bzw.": "beziehungsweise", "usw.": "und so weiter", "etc.": "et cetera", "inkl.": "inklusive",
    "evtl.": "eventuell", "z.b.": "zum beispiel", "d.h.": "das heisst", "u.a.": "unter anderem", "st.": "sankt",
}
# Written as two words, so each half keeps its own place in the sentence.
_SPLIT_ABBREVIATIONS = {
    ("z.", "b."): ("zum", "beispiel"), ("d.", "h."): ("das", "heisst"), ("u.", "a."): ("unter", "anderem"),
}
# How many words may be joined on either side: "Zoo-Besuch", "Zoo Besuch" and "Zoobesuch".
_LONGEST_JOIN = 4
# "Bund" and "bunt" sound the same.
_HARD_END = str.maketrans("bdg", "ptk")


def _number_words():
    words = {"null": 0, "eins": 1, "zwo": 2, "hundert": 100}
    # "neunzehnhundertneunzig" reaches 1999, like years are read.
    for hundreds in range(20):
        for rest in range(100):
            number = hundreds * 100 + rest
            if not number or hundreds == 10:
                continue
            head = f"{ONES[hundreds]}hundert" if hundreds else ""
            tail = below_hundred(rest)
            # "ein" alone is an article, so only "eins" counts.
            if head or rest > 1:
                words[head + tail] = number
            if hundreds == 1:
                words["hundert" + tail] = number
            if rest == 1:
                words[f"{head}eins"] = number
            if head and rest:
                words[f"{head}und{tail}"] = number
    return words


_NUMBERS = _number_words()


def _ordinal_words():
    words = {}
    for number in range(1, 100):
        for ending in ("e", "en", "er", "es", "em"):
            words[ordinal_stem(number) + ending] = number
    return words


_ORDINAL_NUMBERS = _ordinal_words()


def _number_value(word):
    if word in _NUMBERS:
        return _NUMBERS[word]
    if word in _ORDINAL_NUMBERS:
        return _ORDINAL_NUMBERS[word]
    head, thousand, tail = word.partition("tausend")
    if thousand:
        thousands = 1 if head in ("", "ein") else _NUMBERS.get(head)
        rest = 0 if not tail else _NUMBERS.get(tail) or _NUMBERS.get(tail.removeprefix("und"))
        if thousands and rest is not None:
            return thousands * 1000 + rest
    return None


def plain_spelling(text):
    text = unicodedata.normalize("NFC", str(text or "")).lower().replace("ß", "ss").replace("’", "'")
    return re.sub(r"[àáâçèéêëìíîïñòóôùúû]", lambda letter: unicodedata.normalize("NFD", letter[0])[0], text)


def _forms(word):
    if word in _UNITS:
        return _UNITS[word].split()
    word = re.sub(r"(?<=\d)[.\s](?=\d{3}(?!\d))", "", word)
    word = re.sub(r"(?<=\d),(?=\d)", " komma ", word)
    word = re.sub(r"[%€$°&+]", lambda sign: f" {_UNITS[sign[0]]} ", word)
    forms = []
    for part in re.findall(r"[a-zäöü]+'?|\d+", word):
        number = _number_value(part)
        forms.append(str(number) if number is not None else _UNITS.get(part) or part)
    return forms


def comparable_words(text):
    """(index of the written word, comparable word) pairs"""
    written = str(text or "").split()
    plain = [plain_spelling(word).strip("«»„“”\"()[]…,;!?") for word in written]
    pairs = []
    index = 0
    while index < len(plain):
        following = plain[index + 1] if index + 1 < len(plain) else ""
        split = _SPLIT_ABBREVIATIONS.get((plain[index], following))
        clock = re.fullmatch(r"(\d{1,2})[:.](\d{2})", plain[index])
        if split:
            pairs += [(index, split[0]), (index + 1, split[1])]
            index += 2
        elif clock and following.rstrip(".") == "uhr":
            # "7:30 Uhr" is read "sieben Uhr dreissig".
            pairs += [(index, str(int(clock[1]))), (index + 1, "uhr")]
            if int(clock[2]):
                pairs.append((index + 1, str(int(clock[2]))))
            index += 2
        else:
            pairs += [(index, form) for form in _forms(plain[index])]
            index += 1
    return pairs


def _written_out(forms):
    """One word without digits: "12-jährig" and "zwölfjährig" are the same."""
    *first, last = (number_word(int(form)) if form.isdigit() and len(form) < 7 else form for form in forms)
    return "".join(re.sub("^eins$", "ein", word) for word in first) + last


def _same_when_joined(expected, heard):
    # "20" and "24" are also "2024".
    return "".join(expected) == "".join(heard) or _written_out(expected) == _written_out(heard)


def _same(expected, heard):
    if expected[:-1] == heard[:-1] and expected[-1:].translate(_HARD_END) == heard[-1:].translate(_HARD_END):
        return True
    # "koch' ich" is how "koche ich" is spoken, and "1" can be read "eine".
    return (heard.endswith("'") and heard[:-1] + "e" == expected) or (heard == "1" and expected in _ARTICLE_FORMS) \
        or (expected == "1" and heard in _ARTICLE_FORMS)


def _understood(expected, heard):
    rows, columns = len(expected), len(heard)
    # best[i][j]: (words not understood, words too many) when aligning the ends from i and j.
    best = [[(0, 0)] * (columns + 1) for _ in range(rows + 1)]
    step = {}
    for i in range(rows, -1, -1):
        for j in range(columns, -1, -1):
            if i == rows and j == columns:
                continue
            options = []
            if i < rows:
                missed, extra = best[i + 1][j]
                options.append(((missed + 1, extra), (1, 0, False)))
            if j < columns:
                missed, extra = best[i][j + 1]
                options.append(((missed, extra + 1), (0, 1, False)))
            for left in range(1, min(_LONGEST_JOIN, rows - i) + 1):
                for right in range(1, min(_LONGEST_JOIN, columns - j) + 1):
                    if left == right == 1:
                        matches = _same(expected[i], heard[j])
                    else:
                        matches = _same_when_joined(expected[i:i + left], heard[j:j + right])
                    if matches:
                        options.append((best[i + left][j + right], (left, right, True)))
            best[i][j], step[i, j] = min(options, key=lambda option: option[0])
    flags = [False] * rows
    i = j = 0
    while i < rows or j < columns:
        left, right, matches = step[i, j]
        if matches:
            flags[i:i + left] = [True] * left
        i, j = i + left, j + right
    return flags


def compare_speech(expected, heard):
    pairs = comparable_words(expected)
    flags = _understood([form for _index, form in pairs], [form for _index, form in comparable_words(heard)])
    missed = {index for (index, _form), understood in zip(pairs, flags) if not understood}
    return [{"text": word, "understood": index not in missed} for index, word in enumerate(str(expected or "").split())]


def missed_words(expected, heard):
    return [word["text"] for word in compare_speech(expected, heard) if not word["understood"]]
