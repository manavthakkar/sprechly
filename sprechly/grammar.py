import re

GRAMMAR_TOKEN_RE = re.compile(
    r"\d+(?:[.,:/-]\d+)*|[^\W\d_]+(?:[-’'][^\W\d_]+)*|[^\s]",
    re.UNICODE,
)
GRAMMAR_WORD_TOKEN_RE = re.compile(r"^[^\W\d_]+(?:[-’'][^\W\d_]+)*$", re.UNICODE)


def tokenize_grammar_line(text):
    return GRAMMAR_TOKEN_RE.findall(str(text or ""))


def is_grammar_word_token(token):
    return bool(GRAMMAR_WORD_TOKEN_RE.fullmatch(str(token or "")))
