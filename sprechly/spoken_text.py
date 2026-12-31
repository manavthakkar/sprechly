"""Writes German the way the Supertonic voice reads it best. Only for speaking, never shown."""
import re

from sprechly.german_numbers import number_word, ordinal_stem
from sprechly.text_processing import LIKELY_ABBREVIATION_SENTENCE_START_WORDS, split_sentences

_ABBREVIATIONS = {
    r"z\.\s?b\.": "zum Beispiel", r"d\.\s?h\.": "das heisst", r"u\.\s?a\.": "unter anderem", r"v\.\s?a\.": "vor allem",
    r"usw\.": "und so weiter", r"etc\.": "et cetera", r"bzw\.": "beziehungsweise", r"ca\.": "zirka",
    r"evtl\.": "eventuell", r"ggf\.": "gegebenenfalls", r"inkl\.": "inklusive", r"max\.": "maximal",
    r"nr\.": "Nummer", r"tel\.": "Telefon", r"dr\.": "Doktor", r"prof\.": "Professor", r"hr\.": "Herr",
    r"fr\.": "Frau", r"st\.": "Sankt",
}
_CURRENCIES = {"fr.": "Franken", "franken": "Franken", "chf": "Franken", "euro": "Euro", "€": "Euro", "$": "Dollar"}
_UNITS = {
    **_CURRENCIES, "%": "Prozent", "°c": "Grad", "°": "Grad", "km/h": "Kilometer pro Stunde", "km": "Kilometer",
    "m": "Meter", "cm": "Zentimeter", "mm": "Millimeter", "m²": "Quadratmeter", "kg": "Kilogramm", "g": "Gramm",
    "l": "Liter", "dl": "Deziliter", "ml": "Milliliter", "h": "Stunden", "std.": "Stunden", "min.": "Minuten",
    "mio.": "Millionen",
}
SHORTEST_PART_WORDS = 4
_DATIVE = {"in", "an", "auf", "aus", "bei", "mit", "nach", "seit", "von", "zu"}
_MONTHS = {"januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november",
           "dezember"}


def _one_of(words):
    return "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))


def _double_dot(match):
    """The dot of "usw." and of "am 3." can also end the sentence, so there each gets its own."""
    return ".." if not match[1] or match[1].lower() in LIKELY_ABBREVIATION_SENTENCE_START_WORDS else "."


def _price(match):
    whole, cents = match["whole"], match["cents"] or ""
    price = f"{whole} {_CURRENCIES[(match['before'] or match['after']).lower()]}"
    return f"{price} {cents}" if cents.strip("0–—-") else price


def _clock(match):
    hour, minute = re.findall(r"\d+", match[0])
    return f"{int(hour)} Uhr {int(minute)}" if int(minute) else f"{int(hour)} Uhr"


def _date(match):
    day, month, year = match.groups()
    return f"{ordinal_stem(int(day))}en {ordinal_stem(int(month))}en" + (f" {year}" if year else "")


def _ordinal(match):
    number, following = match[1], match[2] or ""
    # In "im 2. oder 3. Stock" the "im" counts for both.
    before = re.sub(r"(\d+\.,?\s+((und|oder|bis)\s+)?)+$", "", match.string[:match.start()].lower())
    *_, before_article, article = ["", "", *re.findall(r"\w+", before)]
    if not (
        re.fullmatch(r"d(er|ie|as|en|em|es)|am|im|vom|zu[mr]|beim|(ein|[mds]ein|ihr|unser|jed|dies)\w*", article)
        or following.lower() in _MONTHS or following[:1].islower()
    ):
        return match[0]  # "Sie ist 21."
    if article.endswith("e") or article == "das" or article == "der" and before_article not in _DATIVE:
        ending = "e"
    else:
        ending = "er" if re.fullmatch(r"\w*ein|unser|ihr", article) else "en"
    return ordinal_stem(int(number)) + ending


def _one(match):
    return ("eine " if re.search(r"(e|ung|heit|keit|schaft|ion|tät)$", match[1]) else "ein ") + match[1]


def _digits(match):
    digits = match[0]
    if len(digits) > 9 or digits[0] == "0" and len(digits) > 1:
        return " ".join(number_word(int(digit)) for digit in digits)
    return number_word(int(digits))


# In this order. All but the last few only rearrange, so digits stay digits for the next rule.
_WRITTEN_OUT = [(re.compile(pattern), spoken) for pattern, spoken in (
    (r"[«»„“”\"‹›*]", ""), (r"(?<=[!?]),", ""),
    (r"\b((?i:usw|etc))\.(?=\s+[A-ZÄÖÜ])", r"\1.."),
    (r"(?<!\.)\.(?=\s+([A-ZÄÖÜ]\w*)|\s*$)", _double_dot),
    (r"(?<=\d)\s?[–—-]\s?(?=\d)", " bis "),
    (r"(?<!\w)[–-](?=\d)", "minus "),
    (r"(?:^|\s+)[–—-]\s+|\s*[()\[\]]\s*", ", "),
    (r"(?<![\d.,])[1-9]\d{0,2}(?:['’.\s]\d{3})+(?!\d)", lambda match: re.sub(r"\D", "", match[0])),
    (rf"(?i)(?<!\w)(?P<before>{_one_of(_CURRENCIES)})\s?(?P<whole>\d+)(?:[.,](?P<cents>\d\d|[–—-]+))?(?!\d)(?P<after>)",
     _price),
    (rf"(?i)(?P<before>)(?<![\d.,])(?P<whole>\d+)[.,](?P<cents>\d\d|[–—-]+)\s?(?P<after>{_one_of(_CURRENCIES)})(?!\w)",
     _price),
    (r"(?<![\d.,])\d\d?[:.]\d\d\s?Uhr\b|(?<![\d.,:])\d\d?:\d\d(?![\d:])", _clock),
    (r"(?<![\d.,])\d\d?\.\d\d(?=\s(?:bis|und|oder)\s[\d.:]+\sUhr\b)", _clock),
    (r"(?<![\d.,])(0?[1-9]|[12]\d|3[01])\.\s?(0?[1-9]|1[0-2])\.(?:\s?(\d{4}|\d\d)(?!\d))?", _date),
    (r"(\d+)[.,](\d+)", lambda match: f"{match[1]} komma {' '.join(match[2])}"),
    (r"(?<!\d)(\d{1,3})\.(?=\.*\s+(\w+)|[.,;:]|\s*$)", _ordinal),
    (r"(?<=\d):(?=\d)", " zu "),
    (rf"(?i)(?<=\d)\s?({_one_of(_UNITS)})(?![\w²])", lambda match: f" {_UNITS[match[1].lower()]}"),
    (r"(?<=[Ss]tr)\.", "asse"),
    *((rf"(?i)(?<![\w.]){short}(?!\w)", words) for short, words in _ABBREVIATIONS.items()),
    (r"(?<![\w,.])1 (Stunde|Minute)n\b", r"eine \1"),
    (r"(?<!komma )(?<![\w,.])1 ([A-ZÄÖÜ]\w+)", _one),
    (r"(?<=\d)x\b", "mal"),
    (r"(?<=[^\W\d])(?=\d)|(?<=\d)(?=[A-ZÄÖÜ])", " "),
    (r"\d+", _digits),
    (r"\s?&\s?", " und "), (r"\s?\+\s?", " plus "), (r"\s?%", " Prozent"),
    (r"\.{2,}", "."), (r"[\s,]+(?=[.,!?;:])", ""), (r"^[\s,]+|[\s,]+$", ""), (r"\s+", " "),
)]

# Words that Swiss texts write with "ss" and standard German with "ß". Real "ss" words such as
# "Masse", "Busse", "Insassen", "floss" or "Tagespass" must stay.
_LONG_S = re.compile("|".join((
    r"(?<!h)aussen(?!d(?!i))", r"\bausser", "äusser", "strauss", "sträuss", "preuss", "scheuss",
    "(?<![dk])iess", "beiss", "fleiss", "schweiss", "schleiss", "schmeiss", "scheiss", "heiss", "dreiss", "geiss",
    "meissel", "gleissend", r"(?<![pk])reiss(?!u|ä|o|p|c|a(?!u)|t(?!\b|e))",
    r"(?<!be)(?<!hin)(?<!ver)(?<!nach)(?<!aus)weiss(?!ag)",
    r"gross(?!ist|o\b)", "gröss", r"bloss(?!om)", "blöss", "stoss", "stöss", "fuss(?!el)", "füss", "gruss", "grüss",
    "süss", "büss", "bussgeld", "geldbusse", r"(?<=\beine )busse\b", r"(?<=\beiner )busse\b", "müssig", r"\bmusse\b",
    r"\bspass(?!age)", r"(?<=[nrs])spass(?!age)", r"\bspäss", "strass(?=e|b)", "strässchen",
    "gefäss", "gefräss", "gesäss", "gemäss", "mässig", "gliedmass", "ausmasse", "mutmass",
    r"(?<!body-)mass(?=\b|es\b|nahm|stab|stäb|gab|ge|los|band|ein|regel|voll|arbeit|anzug|anfert|schneid)",
    r"(?:einig|gewiss|folgend|gleich|bekannt|geben|zwungen|dient|wiesen|\bd)ermassen",
    r"(?<=an)mass(?=en|t\b|ung)", "sosse", r"kloss\b", "klöss", r"flöss(?=en|t\b|end|ung)",
    r"(?<!in)(?<!el)sass(?=\b|en\b|t\b|est\b)", r"(?:verg|fr)ass(?=\b|en\b|t\b|est\b)",
    r"\b(?:ver|be)?(?:g|s|fr)?ässe(?=\b|n\b|t\b|st\b)",
)), re.IGNORECASE)
# Only capitals tell these apart: "ich ass" and "das Ass", "das Floss" and "es floss".
_LONG_S_BY_CASE = re.compile(r"(?<!-)\bass(?=\b|en\b|t\b|est\b)|\b(?:Floss|Schoss|Russ)\b|\bFlösse\b|\bSchoss(?=h)")

# Words the voice misreads in their normal spelling.
_PRONUNCIATION = [(re.compile(rf"(?i)\b{word}"), spoken) for word, spoken in (
    (r"voll\b", "foll"), (r"völlig\b", "föllig"), (r"gering\b", "geringg"), ("jemand", "jehmand"),
    (r"vier\b", "fier"), ("vierzig", "fierzig"), (r"heizt\b", "heitzt"), (r"stil\b", "Stiel"),
    (r"boot\b", "Boht"), (r"schlafe\b", "schlahfe"), (r"tee\b", "Teh"), ("theater", "Teahter"),
)]


def is_very_short(text):
    return len(text.split()) < SHORTEST_PART_WORDS


def spoken_parts(line):
    """The sentences of a line, written out. A very short one sounds odd alone, so it joins its neighbour."""
    sentences = [sentence for sentence in split_sentences(written_out(line)) if re.search(r"\w", sentence)]
    parts = []
    for sentence in sentences:
        if parts and (is_very_short(parts[-1]) or is_very_short(sentence)):
            parts[-1] += f" {sentence}"
        else:
            parts.append(sentence)
    # "Ja. Genau." is still too short, so nothing is gained by joining.
    return sentences if parts and is_very_short(parts[0]) else parts


def written_out(text):
    """Numbers, units and abbreviations in words, because the voice misreads "7:42" and "z. B."."""
    for pattern, spoken in _WRITTEN_OUT:
        text = pattern.sub(spoken, text)
    return text


def standard_spelling(text):
    for words in (_LONG_S, _LONG_S_BY_CASE):
        text = words.sub(lambda word: "ß".join(word[0].rsplit("ss", 1)), text)
    return text


def pronounceable(text):
    text = standard_spelling(text)
    for word, spoken in _PRONUNCIATION:
        text = word.sub(spoken, text)
    return text
