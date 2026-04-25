import json
import re

from sprechly.text_processing import clean_text


GRAMMAR_TOKEN_RE = re.compile(
    r"\d+(?:[.,:/-]\d+)*|[^\W\d_]+(?:[-’'][^\W\d_]+)*|[^\s]",
    re.UNICODE,
)
GRAMMAR_WORD_TOKEN_RE = re.compile(r"^[^\W\d_]+(?:[-’'][^\W\d_]+)*$", re.UNICODE)
GRAMMAR_HIGHLIGHT_TYPES = {"noun_gender"}
GRAMMAR_GENDER_VALUES = {"masculine", "feminine", "neuter", "plural"}


def tokenize_grammar_line(text):
    return GRAMMAR_TOKEN_RE.findall(str(text or ""))


def empty_line_annotations():
    return {
        "tokens": [],
        "highlights": [],
    }


def is_grammar_word_token(token):
    return bool(GRAMMAR_WORD_TOKEN_RE.fullmatch(str(token or "")))


def sort_annotation_highlights(highlights):
    return sorted(
        highlights,
        key=lambda item: (
            int(item.get("token_index", -1)),
            0 if item.get("type") == "noun_gender" else 1,
            clean_text(item.get("surface")),
        ),
    )


def resolved_line_annotations(value, german_text, preserve_empty=False):
    if not isinstance(value, dict):
        return None

    normalized = normalize_line_annotations(value, german_text, allow_empty=True)
    if not normalized:
        return empty_line_annotations() if preserve_empty else None
    if normalized["highlights"]:
        return normalized
    return empty_line_annotations() if preserve_empty else None


def normalize_line_annotation_highlight(value, tokens):
    if not isinstance(value, dict):
        return None

    highlight_type = clean_text(value.get("type"))
    if highlight_type not in GRAMMAR_HIGHLIGHT_TYPES:
        return None

    try:
        token_index = int(value.get("token_index"))
    except (TypeError, ValueError):
        return None
    if token_index < 0 or token_index >= len(tokens):
        return None

    token_text = tokens[token_index]
    normalized = {
        "type": highlight_type,
        "token_index": token_index,
        "surface": clean_text(value.get("surface")) or token_text,
    }

    group_id = clean_text(value.get("group_id"))
    if group_id:
        normalized["group_id"] = group_id

    if highlight_type == "noun_gender":
        gender = clean_text(value.get("gender")).casefold()
        if gender not in GRAMMAR_GENDER_VALUES:
            return None
        normalized["gender"] = gender
        article = clean_text(value.get("article"))
        if article:
            normalized["article"] = article
        return normalized

    return None


def normalize_line_annotations(value, german_text, allow_empty=False):
    tokens = tokenize_grammar_line(german_text)
    if not isinstance(value, dict):
        return empty_line_annotations() if allow_empty else None

    candidate_tokens = value.get("tokens")
    if isinstance(candidate_tokens, list):
        provided_tokens = [
            str(token)
            for token in candidate_tokens
            if str(token or "") and not str(token).isspace()
        ]
        if provided_tokens != tokens:
            return empty_line_annotations() if allow_empty else None

    raw_highlights = value.get("highlights")
    if not isinstance(raw_highlights, list):
        return empty_line_annotations() if allow_empty else None

    normalized_highlights = []
    seen = set()
    for item in raw_highlights:
        normalized = normalize_line_annotation_highlight(item, tokens)
        if not normalized:
            continue
        dedupe_key = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        normalized_highlights.append(normalized)

    if normalized_highlights:
        return {
            "tokens": tokens,
            "highlights": sort_annotation_highlights(normalized_highlights),
        }

    return empty_line_annotations() if allow_empty else None


def annotation_batch_items(lines):
    items = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        try:
            line_id = int(line.get("id"))
        except (TypeError, ValueError):
            continue
        german = clean_text(line.get("german"))
        if not german:
            continue
        items.append(
            {
                "id": line_id,
                "german": german,
                "tokens": tokenize_grammar_line(german),
            }
        )
    return items


def normalized_annotation_payload(payload, batch_items):
    if isinstance(payload, list):
        annotations = payload
    elif isinstance(payload, dict):
        annotations = payload.get("annotations")
    else:
        raise RuntimeError("Grammar annotations must be a JSON object or annotations array.")

    if not isinstance(annotations, list):
        raise RuntimeError("Grammar annotations must include an annotations array.")

    expected_ids = [item["id"] for item in batch_items]
    item_by_id = {item["id"]: item for item in batch_items}
    normalized_by_id = {}

    for item in annotations:
        if not isinstance(item, dict):
            raise RuntimeError("Grammar annotations were invalid.")
        try:
            item_id = int(item.get("id"))
        except (TypeError, ValueError) as exc:
            raise RuntimeError("Grammar annotations must use numeric line ids.") from exc
        if item_id not in item_by_id or item_id in normalized_by_id:
            raise RuntimeError("Grammar annotations must include every line id exactly once.")
        if not isinstance(item.get("highlights"), list):
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")

        normalized = normalize_line_annotations(
            {
                "tokens": item_by_id[item_id]["tokens"],
                "highlights": item.get("highlights"),
            },
            item_by_id[item_id]["german"],
            allow_empty=True,
        )
        if normalized is None:
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")
        if item.get("highlights") and not normalized["highlights"]:
            raise RuntimeError(f"Grammar annotations for line {item_id} were invalid.")

        resolved = resolved_line_annotations(
            normalized,
            item_by_id[item_id]["german"],
            preserve_empty=True,
        )
        normalized_by_id[item_id] = resolved if resolved is not None else normalized

    if len(normalized_by_id) != len(batch_items):
        raise RuntimeError("Grammar annotations must include every line id exactly once.")

    ordered = []
    for item_id in expected_ids:
        ordered.append(normalized_by_id[item_id])
    return ordered
