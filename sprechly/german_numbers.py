"""German number words in Swiss spelling, for comparing speech and for speaking."""
import re

ONES = ["", "ein", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
        "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
TENS = ["", "", "zwanzig", "dreissig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"]
_ORDINALS = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}


def below_hundred(number):
    if number < 20:
        return ONES[number]
    ones, tens = number % 10, TENS[number // 10]
    return f"{ONES[ones]}und{tens}" if ones else tens


def number_word(number):
    """1974 is "neunzehnhundertvierundsiebzig", which suits years and prices alike."""
    if number < 100:
        return {0: "null", 1: "eins"}.get(number) or below_hundred(number)
    size, name = (100, "hundert") if number < 1000 or 1100 <= number < 2000 else (1000, "tausend")
    if number >= 1_000_000:
        size, name = 1_000_000, " Millionen "
    count, rest = divmod(number, size)
    if count == 1:
        head = "eine Million " if size == 1_000_000 else name
    else:
        head = re.sub("eins$", "ein", number_word(count)) + name
    return f"{head}{number_word(rest) if rest else ''}".strip()


def ordinal_stem(number):
    """"dritt" for 3, so the ending can follow."""
    rest = number % 100
    head = number_word(number - rest) if number > rest else ""
    return head + (_ORDINALS.get(rest) or below_hundred(rest) + ("t" if 0 < rest < 20 else "st"))
