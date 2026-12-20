"""Vocabulary basket: words noted for later, before they get a meaning and become cards."""

import json
import uuid
from pathlib import Path

from sprechly.config import VOCAB_BASKET_PATH
from sprechly.file_storage import read_stored_text, write_file_atomic
from sprechly.text_processing import clean_text
from sprechly.vocab import utc_now_iso


VOCAB_BASKET_VERSION = 1
MAX_BASKET_WORD_LENGTH = 200
MAX_BASKET_SENTENCE_LENGTH = 1000


def new_basket_item_id():
    return uuid.uuid4().hex[:12]


def normalize_basket_item(raw):
    if not isinstance(raw, dict):
        return None
    item_id = clean_text(raw.get("id"))
    word = clean_text(raw.get("word"))[:MAX_BASKET_WORD_LENGTH]
    if not item_id or not word:
        return None
    return {
        "id": item_id,
        "word": word,
        "sentence": clean_text(raw.get("sentence"))[:MAX_BASKET_SENTENCE_LENGTH],
        "created_at": clean_text(raw.get("created_at")),
    }


def read_basket_items(path=VOCAB_BASKET_PATH):
    """Returns the basket, newest first. A missing file is an empty basket."""
    path = Path(path)
    if not path.exists():
        return []
    try:
        payload = json.loads(read_stored_text(path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Saved vocabulary basket file is invalid.") from exc
    raw_items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(raw_items, list):
        raise RuntimeError("Saved vocabulary basket file is invalid.")
    items = []
    seen_ids = set()
    for raw in raw_items:
        item = normalize_basket_item(raw)
        if item and item["id"] not in seen_ids:
            seen_ids.add(item["id"])
            items.append(item)
    return items


def write_basket_items(items, path=VOCAB_BASKET_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"version": VOCAB_BASKET_VERSION, "items": items}, ensure_ascii=False, indent=2) + "\n"
    write_file_atomic(path, body)


def add_basket_items(
    words, sentence="", replace_ids=None, path=VOCAB_BASKET_PATH, now_iso_fn=None, id_fn=None, sentences=None,
):
    """Adds words to the front of the basket and returns (items, added_count).

    A word already in the basket (ignoring case) is not added twice; a sentence
    given for it replaces the stored one. `sentences`, when given, pairs one
    sentence with each word; otherwise `sentence` only applies when a single
    word is added, matching the add-card dialog.

    `replace_ids` are the items the dialog was opened from. Any whose word is
    no longer among `words` is removed in the same write, and the ones kept
    store the sentence sent for them even when it is empty.
    """
    now_iso = now_iso_fn or utc_now_iso
    make_id = id_fn or new_basket_item_id
    words = words if isinstance(words, list) else []
    paired = isinstance(sentences, list)
    if not paired:
        sentences = [sentence] if len(words) == 1 else []
    cleaned = []
    seen = set()
    for index, word in enumerate(words):
        text = clean_text(word)[:MAX_BASKET_WORD_LENGTH]
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            note = sentences[index] if index < len(sentences) else ""
            cleaned.append((text, clean_text(note)[:MAX_BASKET_SENTENCE_LENGTH]))
    if not cleaned:
        raise RuntimeError("Enter at least one German word.")
    # Without paired sentences only a single word carries one, so only then is an empty one meant.
    explicit = paired or len(cleaned) == 1

    replace_ids = {clean_text(item_id) for item_id in replace_ids or [] if clean_text(item_id)}
    items = [
        item for item in read_basket_items(path)
        if item["id"] not in replace_ids or item["word"].casefold() in seen
    ]
    existing = {item["word"].casefold(): item for item in items}
    created_at = now_iso()
    added = []
    for word, note in cleaned:
        item = existing.get(word.casefold())
        if item:
            if note or (explicit and item["id"] in replace_ids):
                item["sentence"] = note
            continue
        added.append({"id": make_id(), "word": word, "sentence": note, "created_at": created_at})
    items = added + items
    write_basket_items(items, path)
    return items, len(added)


def delete_basket_items(item_ids, path=VOCAB_BASKET_PATH):
    """Removes items and returns (items, deleted_count). Deleting a missing item is not an error."""
    targets = {clean_text(item_id) for item_id in item_ids if clean_text(item_id)} if isinstance(item_ids, list) else set()
    if not targets:
        raise RuntimeError("Choose a basket word to remove.")
    items = read_basket_items(path)
    remaining = [item for item in items if item["id"] not in targets]
    deleted = len(items) - len(remaining)
    if deleted:
        write_basket_items(remaining, path)
    return remaining, deleted
