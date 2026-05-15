import csv
import hashlib
import json
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from sprechly.grammar import is_grammar_word_token, tokenize_grammar_line
from sprechly.text_processing import clean_text


ARTICLE_BY_GENDER = {
    "masculine": "der",
    "feminine": "die",
    "neuter": "das",
    "plural": "die",
}
GENDER_BY_GENUS = {
    "m": "masculine",
    "f": "feminine",
    "n": "neuter",
}
SKIP_COLUMNS = {"lemma", "pos"}
NUMERIC_SUFFIXES = {"1", "2", "3", "4"}
SENTENCE_END_TOKENS = {".", "!", "?", "…", "。", "！", "？"}
SENTENCE_EDGE_TOKENS = {"\"", "'", "“", "”", "„", "“", "‚", "‘", "’", "»", "«", "(", "[", "{"}
COMMON_NON_NOUN_FORMS = {
    "ich",
    "du",
    "er",
    "sie",
    "es",
    "wir",
    "ihr",
    "mich",
    "dich",
    "sich",
    "uns",
    "euch",
    "mir",
    "dir",
    "ihm",
    "ihnen",
}
CONTEXT_REQUIRED_NOUN_FORMS = {"nutze", "schau"}
NOUN_LEFT_CONTEXT_FORMS = {
    "der",
    "die",
    "das",
    "den",
    "dem",
    "des",
    "ein",
    "eine",
    "einen",
    "einem",
    "einer",
    "eines",
    "kein",
    "keine",
    "keinen",
    "keinem",
    "keiner",
    "keines",
    "mein",
    "meine",
    "meinen",
    "meinem",
    "meiner",
    "meines",
    "dein",
    "deine",
    "deinen",
    "deinem",
    "deiner",
    "deines",
    "sein",
    "seine",
    "seinen",
    "seinem",
    "seiner",
    "seines",
    "ihr",
    "ihre",
    "ihren",
    "ihrem",
    "ihrer",
    "ihres",
    "unser",
    "unsere",
    "unseren",
    "unserem",
    "unserer",
    "unseres",
    "dieser",
    "diese",
    "dieses",
    "diesen",
    "diesem",
    "jener",
    "jene",
    "jenes",
    "jenen",
    "jenem",
    "welcher",
    "welche",
    "welches",
    "welchen",
    "welchem",
    "zur",
    "zum",
    "im",
    "am",
    "beim",
}
NOUN_CONTEXT_GENDERS_BY_FORM = {
    "der": {"masculine", "feminine", "plural"},
    "die": {"feminine", "plural"},
    "das": {"neuter"},
    "den": {"masculine", "plural"},
    "dem": {"masculine", "neuter"},
    "des": {"masculine", "neuter"},
    "ein": {"masculine", "neuter"},
    "eine": {"feminine"},
    "einen": {"masculine"},
    "einem": {"masculine", "neuter"},
    "einer": {"feminine"},
    "eines": {"masculine", "neuter"},
    "kein": {"masculine", "neuter"},
    "keine": {"feminine", "plural"},
    "keinen": {"masculine", "plural"},
    "keinem": {"masculine", "neuter"},
    "keiner": {"feminine", "plural"},
    "keines": {"masculine", "neuter"},
    "mein": {"masculine", "neuter"},
    "meine": {"feminine", "plural"},
    "meinen": {"masculine", "plural"},
    "meinem": {"masculine", "neuter"},
    "meiner": {"feminine", "plural"},
    "meines": {"masculine", "neuter"},
    "dein": {"masculine", "neuter"},
    "deine": {"feminine", "plural"},
    "deinen": {"masculine", "plural"},
    "deinem": {"masculine", "neuter"},
    "deiner": {"feminine", "plural"},
    "deines": {"masculine", "neuter"},
    "sein": {"masculine", "neuter"},
    "seine": {"feminine", "plural"},
    "seinen": {"masculine", "plural"},
    "seinem": {"masculine", "neuter"},
    "seiner": {"feminine", "plural"},
    "seines": {"masculine", "neuter"},
    "ihr": {"masculine", "neuter"},
    "ihre": {"feminine", "plural"},
    "ihren": {"masculine", "plural"},
    "ihrem": {"masculine", "neuter"},
    "ihrer": {"feminine", "plural"},
    "ihres": {"masculine", "neuter"},
    "unser": {"masculine", "neuter"},
    "unsere": {"feminine", "plural"},
    "unseren": {"masculine", "plural"},
    "unserem": {"masculine", "neuter"},
    "unserer": {"feminine", "plural"},
    "unseres": {"masculine", "neuter"},
    "dieser": {"masculine"},
    "diese": {"feminine", "plural"},
    "dieses": {"neuter"},
    "diesen": {"masculine", "plural"},
    "diesem": {"masculine", "neuter"},
    "jener": {"masculine"},
    "jene": {"feminine", "plural"},
    "jenes": {"neuter"},
    "jenen": {"masculine", "plural"},
    "jenem": {"masculine", "neuter"},
    "welcher": {"masculine"},
    "welche": {"feminine", "plural"},
    "welches": {"neuter"},
    "welchen": {"masculine", "plural"},
    "welchem": {"masculine", "neuter"},
    "zur": {"feminine"},
    "zum": {"masculine", "neuter"},
    "im": {"masculine", "neuter"},
    "am": {"masculine", "neuter"},
    "beim": {"masculine", "neuter"},
}
COMMON_NON_NOUN_FORMS.update(NOUN_LEFT_CONTEXT_FORMS)
COMMON_NON_NOUN_FORMS.update({
    "heute",
    "gestern",
    "vorgestern",
    "morgen",
    "übermorgen",
})


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def normalize_lookup_form(value):
    return clean_text(value).casefold()


def metadata_payload(
    *,
    source_url,
    fork_url,
    upstream_url,
    license_name,
    commit_sha,
    sha256,
    row_count,
    form_count,
):
    return {
        "source_url": source_url,
        "fork_url": fork_url,
        "upstream_url": upstream_url,
        "license": license_name,
        "commit_sha": commit_sha,
        "sha256": sha256,
        "row_count": max(0, int(row_count or 0)),
        "form_count": max(0, int(form_count or 0)),
        "downloaded_at": utc_now_iso(),
    }


def read_metadata(metadata_path):
    try:
        return json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def notify_progress(progress_callback, **payload):
    if progress_callback:
        progress_callback(payload)


def dictionary_status(
    csv_path,
    db_path,
    metadata_path,
    source_url="",
    fork_url="",
    upstream_url="",
    license_name="",
    commit_sha="",
):
    metadata = read_metadata(metadata_path)
    csv_file = Path(csv_path)
    db_file = Path(db_path)
    installed = csv_file.is_file() and db_file.is_file()
    return {
        "installed": installed,
        "csv_present": csv_file.is_file(),
        "index_present": db_file.is_file(),
        "row_count": int(metadata.get("row_count") or 0),
        "form_count": int(metadata.get("form_count") or 0),
        "downloaded_at": clean_text(metadata.get("downloaded_at")),
        "source_url": clean_text(metadata.get("source_url")) or clean_text(source_url),
        "fork_url": clean_text(metadata.get("fork_url")) or clean_text(fork_url),
        "upstream_url": clean_text(metadata.get("upstream_url")) or clean_text(upstream_url),
        "license": clean_text(metadata.get("license")) or clean_text(license_name),
        "commit_sha": clean_text(metadata.get("commit_sha")) or clean_text(commit_sha),
        "sha256": clean_text(metadata.get("sha256")),
    }


def download_csv(source_url, csv_path, timeout=120, opener=None, progress_callback=None):
    target = Path(csv_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    open_url = opener or urlopen
    digest = hashlib.sha256()

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("wb", delete=False, dir=str(target.parent), prefix="nouns-", suffix=".csv") as temp_file:
            temp_path = Path(temp_file.name)
            with open_url(source_url, timeout=timeout) as response:
                try:
                    total_bytes = int(response.headers.get("Content-Length") or 0)
                except (AttributeError, TypeError, ValueError):
                    total_bytes = 0
                received_bytes = 0
                notify_progress(
                    progress_callback,
                    phase="downloading",
                    bytes_received=received_bytes,
                    bytes_total=total_bytes,
                    percent=0 if total_bytes else None,
                )
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                    temp_file.write(chunk)
                    received_bytes += len(chunk)
                    percent = None
                    if total_bytes:
                        percent = min(100, round((received_bytes / total_bytes) * 100))
                    notify_progress(
                        progress_callback,
                        phase="downloading",
                        bytes_received=received_bytes,
                        bytes_total=total_bytes,
                        percent=percent,
                    )

        temp_path.replace(target)
    except Exception:
        if temp_path is not None:
            try:
                temp_path.unlink()
            except FileNotFoundError:
                pass
        raise
    return digest.hexdigest()


def genus_values_for_row(row):
    values = {}
    all_values = set()
    for key, raw_value in row.items():
        key_text = clean_text(key)
        if key_text == "genus":
            suffix = ""
        elif key_text.startswith("genus "):
            suffix = clean_text(key_text.removeprefix("genus "))
        else:
            continue

        genders = {
            GENDER_BY_GENUS[value.strip().casefold()]
            for value in clean_text(raw_value).split(",")
            if value.strip().casefold() in GENDER_BY_GENUS
        }
        if genders:
            values[suffix] = genders
            all_values.update(genders)

    values["*"] = all_values
    return values


def column_variant_suffix(column):
    parts = clean_text(column).split()
    if parts and parts[-1] in NUMERIC_SUFFIXES:
        return parts[-1]
    return ""


def gender_candidates_for_column(row_genders, column):
    if "plural" in clean_text(column).casefold():
        return {"plural"}

    suffix = column_variant_suffix(column)
    if suffix and row_genders.get(suffix):
        return row_genders[suffix]
    if row_genders.get(""):
        return row_genders[""]
    return row_genders.get("*", set())


def iter_index_rows(csv_path):
    row_count = 0
    seen = set()
    with Path(csv_path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            row_count += 1
            lemma = clean_text(row.get("lemma"))
            if not lemma or lemma.startswith("-"):
                continue

            row_genders = genus_values_for_row(row)
            if not row_genders.get("*"):
                continue

            for column, raw_value in row.items():
                column_name = clean_text(column)
                if not column_name or column_name in SKIP_COLUMNS or column_name.startswith("genus"):
                    continue

                form = clean_text(raw_value)
                if not form or form.startswith("-"):
                    continue

                for gender in gender_candidates_for_column(row_genders, column_name):
                    article = ARTICLE_BY_GENDER.get(gender, "")
                    if not article:
                        continue
                    key = (normalize_lookup_form(form), form, lemma, gender, column_name)
                    if key in seen:
                        continue
                    seen.add(key)
                    yield row_count, {
                        "form_key": key[0],
                        "form": form,
                        "lemma": lemma,
                        "gender": gender,
                        "article": article,
                        "source_column": column_name,
                    }


def build_sqlite_index(csv_path, db_path, progress_callback=None):
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path = target.with_suffix(".tmp")
    if temp_path.exists():
        temp_path.unlink()

    row_count = 0
    form_count = 0
    notify_progress(progress_callback, phase="preparing", row_count=0, form_count=0)
    with sqlite3.connect(temp_path) as conn:
        conn.execute("PRAGMA journal_mode=OFF")
        conn.execute("PRAGMA synchronous=OFF")
        conn.execute(
            """
            CREATE TABLE noun_forms (
              form_key TEXT NOT NULL,
              form TEXT NOT NULL,
              lemma TEXT NOT NULL,
              gender TEXT NOT NULL,
              article TEXT NOT NULL,
              source_column TEXT NOT NULL
            )
            """
        )
        rows = []
        for row_count, item in iter_index_rows(csv_path):
            rows.append((
                item["form_key"],
                item["form"],
                item["lemma"],
                item["gender"],
                item["article"],
                item["source_column"],
            ))
            if len(rows) >= 5000:
                conn.executemany("INSERT INTO noun_forms VALUES (?, ?, ?, ?, ?, ?)", rows)
                form_count += len(rows)
                rows = []
                notify_progress(
                    progress_callback,
                    phase="preparing",
                    row_count=row_count,
                    form_count=form_count,
                )
        if rows:
            conn.executemany("INSERT INTO noun_forms VALUES (?, ?, ?, ?, ?, ?)", rows)
            form_count += len(rows)
            notify_progress(
                progress_callback,
                phase="preparing",
                row_count=row_count,
                form_count=form_count,
            )
        notify_progress(
            progress_callback,
            phase="finishing",
            row_count=row_count,
            form_count=form_count,
        )
        conn.execute("CREATE INDEX idx_noun_forms_key ON noun_forms(form_key)")
        conn.commit()

    temp_path.replace(target)
    return {"row_count": row_count, "form_count": form_count}


def install_dictionary(
    *,
    source_url,
    csv_path,
    db_path,
    metadata_path,
    fork_url,
    upstream_url,
    license_name,
    commit_sha,
    timeout=120,
    opener=None,
    progress_callback=None,
):
    target_csv = Path(csv_path)
    target_db = Path(db_path)
    staged_csv = target_csv.with_suffix(".download.csv")
    staged_db = target_db.with_suffix(".download.sqlite")
    try:
        sha256 = download_csv(
            source_url,
            staged_csv,
            timeout=timeout,
            opener=opener,
            progress_callback=progress_callback,
        )
        counts = build_sqlite_index(staged_csv, staged_db, progress_callback=progress_callback)
        notify_progress(progress_callback, phase="installing", percent=100)
        staged_csv.replace(target_csv)
        staged_db.replace(target_db)
    finally:
        for path in (staged_csv, staged_db):
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    metadata = metadata_payload(
        source_url=source_url,
        fork_url=fork_url,
        upstream_url=upstream_url,
        license_name=license_name,
        commit_sha=commit_sha,
        sha256=sha256,
        row_count=counts["row_count"],
        form_count=counts["form_count"],
    )
    Path(metadata_path).write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return dictionary_status(
        csv_path,
        db_path,
        metadata_path,
        source_url,
        fork_url,
        upstream_url,
        license_name,
        commit_sha,
    )


def lookup_form(conn, token, context_genders=None):
    form_key = normalize_lookup_form(token)
    gender_rows = conn.execute(
        """
        SELECT DISTINCT gender
        FROM noun_forms
        WHERE form_key = ?
        ORDER BY gender
        """,
        (form_key,),
    ).fetchall()
    if not gender_rows:
        return None

    genders = {row[0] for row in gender_rows}
    if context_genders:
        context_matches = genders.intersection(context_genders)
        if not context_matches:
            return None
        genders = context_matches
    if len(genders) != 1:
        return None

    gender = next(iter(genders))
    row = conn.execute(
        """
        SELECT form, lemma, gender, article
        FROM noun_forms
        WHERE form_key = ? AND gender = ?
        ORDER BY lemma, form
        LIMIT 1
        """,
        (form_key, gender),
    ).fetchone()
    if not row:
        return None

    form, lemma, gender, article = row
    return {
        "surface": token,
        "lemma": lemma,
        "gender": gender,
        "article": article,
        "matched_form": form,
    }


def preceding_word_keys(tokens, index, limit=2):
    keys = []
    for token in reversed(tokens[:index]):
        if token in SENTENCE_END_TOKENS:
            break
        if not is_grammar_word_token(token):
            continue
        keys.append(normalize_lookup_form(token))
        if len(keys) >= limit:
            break
    return keys


def has_noun_context_before(tokens, index):
    return any(key in NOUN_LEFT_CONTEXT_FORMS for key in preceding_word_keys(tokens, index))


def noun_context_genders_before(tokens, index):
    for key in preceding_word_keys(tokens, index, limit=1):
        return NOUN_CONTEXT_GENDERS_BY_FORM.get(key, set())
    return set()


def is_sentence_initial_word(tokens, index):
    for token in reversed(tokens[:index]):
        if token in SENTENCE_END_TOKENS:
            return True
        if token in SENTENCE_EDGE_TOKENS:
            continue
        if is_grammar_word_token(token):
            return False
        return False
    return True


def should_lookup_noun_token(tokens, index):
    token = tokens[index]
    form_key = normalize_lookup_form(token)
    if form_key in COMMON_NON_NOUN_FORMS:
        return False
    if is_sentence_initial_word(tokens, index) and not has_noun_context_before(tokens, index):
        return False
    if form_key in CONTEXT_REQUIRED_NOUN_FORMS and not has_noun_context_before(tokens, index):
        return False
    return True


def lookup_line_hints_with_connection(conn, german):
    tokens = tokenize_grammar_line(german)
    highlights = []
    if not tokens:
        return {"tokens": tokens, "highlights": []}

    for index, token in enumerate(tokens):
        if not is_grammar_word_token(token):
            continue
        if not token[:1].isupper():
            continue
        if not should_lookup_noun_token(tokens, index):
            continue
        match = lookup_form(conn, token, context_genders=noun_context_genders_before(tokens, index))
        if not match:
            continue
        highlights.append({
            "type": "noun_gender",
            "token_index": index,
            "surface": token,
            "gender": match["gender"],
            "article": match["article"],
            "lemma": match["lemma"],
        })

    return {"tokens": tokens, "highlights": highlights}


def lookup_line_hints(german, db_path):
    if not Path(db_path).is_file():
        return {"tokens": tokenize_grammar_line(german), "highlights": []}

    with sqlite3.connect(db_path) as conn:
        return lookup_line_hints_with_connection(conn, german)


def lookup_lines(lines, db_path):
    results = []
    if not Path(db_path).is_file():
        for line in lines:
            if not isinstance(line, dict):
                continue
            try:
                line_id = int(line.get("id"))
            except (TypeError, ValueError):
                continue
            german = clean_text(line.get("german"))
            if not line_id:
                continue
            results.append({
                "id": line_id,
                "hints": {
                    "tokens": tokenize_grammar_line(german),
                    "highlights": [],
                },
            })
        return {
            "available": False,
            "lines": results,
        }

    with sqlite3.connect(db_path) as conn:
        for line in lines:
            if not isinstance(line, dict):
                continue
            try:
                line_id = int(line.get("id"))
            except (TypeError, ValueError):
                continue
            german = clean_text(line.get("german"))
            if not line_id or not german:
                continue
            results.append({
                "id": line_id,
                "hints": lookup_line_hints_with_connection(conn, german),
            })
    return {"available": True, "lines": results}
