import csv
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from sprechly import noun_hint_rules as rules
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
GRAMMATICAL_CASES = {"nominativ", "genitiv", "dativ", "akkusativ"}
GRAMMATICAL_NUMBERS = {"singular", "plural"}
SENTENCE_END_TOKENS = {".", "!", "?", "…", "。", "！", "？"}
SENTENCE_EDGE_TOKENS = {
    "\"", "'", "“", "”", "„", "“", "‚", "‘", "’", "»", "«",
    "(", "[", "{", "-", "–", "—", "•",
}
CLAUSE_START_TOKENS = {":"}
ADJECTIVE_ENDINGS = ("e", "en", "em", "er", "es")
# A clause can open after these, so the next word may be capitalized without being a noun.
CLAUSE_OPENING_EDGE_TOKENS = SENTENCE_EDGE_TOKENS | CLAUSE_START_TOKENS | {"/", ")"}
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
    "man",
}
CONTEXT_REQUIRED_NOUN_FORMS = {"nutze", "schau", "warten"}
NOMINATIVE_MASCULINE_SINGULAR = ("nominativ", "masculine", "singular")
GENITIVE_PLURAL = ("genitiv", "plural", "plural")
NOMINATIVE_SUBJECT_VERB_FORMS = {
    "ist",
    "war",
    "wird",
    "bleibt",
    "kommt",
    "steht",
    "liegt",
    "beginnt",
    "endet",
    "hilft",
}
NOUN_CONTEXT_OPTIONS_BY_FORM = {
    "der": (
        ("nominativ", "masculine", "singular"),
        ("genitiv", "feminine", "singular"),
        ("dativ", "feminine", "singular"),
        ("genitiv", "plural", "plural"),
    ),
    "die": (
        ("nominativ", "feminine", "singular"),
        ("akkusativ", "feminine", "singular"),
        ("nominativ", "plural", "plural"),
        ("akkusativ", "plural", "plural"),
    ),
    "das": (
        ("nominativ", "neuter", "singular"),
        ("akkusativ", "neuter", "singular"),
    ),
    "den": (
        ("akkusativ", "masculine", "singular"),
        ("dativ", "plural", "plural"),
    ),
    "dem": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "des": (
        ("genitiv", "masculine", "singular"),
        ("genitiv", "neuter", "singular"),
    ),
    "ein": (
        ("nominativ", "masculine", "singular"),
        ("nominativ", "neuter", "singular"),
        ("akkusativ", "neuter", "singular"),
    ),
    "eine": (
        ("nominativ", "feminine", "singular"),
        ("akkusativ", "feminine", "singular"),
    ),
    "einen": (("akkusativ", "masculine", "singular"),),
    "einem": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "einer": (
        ("genitiv", "feminine", "singular"),
        ("dativ", "feminine", "singular"),
    ),
    "eines": (
        ("genitiv", "masculine", "singular"),
        ("genitiv", "neuter", "singular"),
    ),
    "zur": (("dativ", "feminine", "singular"),),
    "zum": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "im": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "am": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "beim": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
    "vom": (
        ("dativ", "masculine", "singular"),
        ("dativ", "neuter", "singular"),
    ),
}
for _form in ("ins", "ans", "aufs", "fürs", "übers", "durchs", "ums"):
    NOUN_CONTEXT_OPTIONS_BY_FORM[_form] = (("akkusativ", "neuter", "singular"),)
DECLINED_EIN_CONTEXT_OPTIONS = {
    "": NOUN_CONTEXT_OPTIONS_BY_FORM["ein"],
    "e": (
        ("nominativ", "feminine", "singular"),
        ("akkusativ", "feminine", "singular"),
        ("nominativ", "plural", "plural"),
        ("akkusativ", "plural", "plural"),
    ),
    "en": (
        ("akkusativ", "masculine", "singular"),
        ("dativ", "plural", "plural"),
    ),
    "em": NOUN_CONTEXT_OPTIONS_BY_FORM["einem"],
    "er": (
        ("genitiv", "feminine", "singular"),
        ("dativ", "feminine", "singular"),
        ("genitiv", "plural", "plural"),
    ),
    "es": NOUN_CONTEXT_OPTIONS_BY_FORM["eines"],
}
for _stem in ("kein", "mein", "dein", "sein", "ihr", "unser"):
    for _suffix, _options in DECLINED_EIN_CONTEXT_OPTIONS.items():
        NOUN_CONTEXT_OPTIONS_BY_FORM[f"{_stem}{_suffix}"] = _options
for _suffix, _options in DECLINED_EIN_CONTEXT_OPTIONS.items():
    NOUN_CONTEXT_OPTIONS_BY_FORM[f"eur{_suffix}" if _suffix else "euer"] = _options

DECLINED_DIESER_CONTEXT_OPTIONS = {
    "er": NOUN_CONTEXT_OPTIONS_BY_FORM["der"],
    "e": NOUN_CONTEXT_OPTIONS_BY_FORM["die"],
    "es": (
        ("nominativ", "neuter", "singular"),
        ("akkusativ", "neuter", "singular"),
        ("genitiv", "masculine", "singular"),
        ("genitiv", "neuter", "singular"),
    ),
    "en": NOUN_CONTEXT_OPTIONS_BY_FORM["den"],
    "em": NOUN_CONTEXT_OPTIONS_BY_FORM["dem"],
}
for _stem in ("dies", "jen", "welch"):
    for _suffix, _options in DECLINED_DIESER_CONTEXT_OPTIONS.items():
        NOUN_CONTEXT_OPTIONS_BY_FORM[f"{_stem}{_suffix}"] = _options

NOUN_CONTEXT_OPTIONS_BY_FORM.update({
    "jeder": NOUN_CONTEXT_OPTIONS_BY_FORM["der"][:3],
    "jede": NOUN_CONTEXT_OPTIONS_BY_FORM["eine"],
    "jedes": DECLINED_DIESER_CONTEXT_OPTIONS["es"],
    # Also "eines jeden Tages".
    "jeden": NOUN_CONTEXT_OPTIONS_BY_FORM["einen"] + NOUN_CONTEXT_OPTIONS_BY_FORM["des"],
    "jedem": NOUN_CONTEXT_OPTIONS_BY_FORM["dem"],
})

NOUN_LEFT_CONTEXT_FORMS = set(NOUN_CONTEXT_OPTIONS_BY_FORM)
PLACE_PREPOSITION_FORMS = {"in", "nach", "aus", "von", "bei", "zu"}
BARE_PLACE_NAME_FORMS = {"deutschland", "schweiz", "wien"}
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


def source_column_case(source_column):
    column = clean_text(source_column).casefold()
    matches = {case for case in GRAMMATICAL_CASES if case in column}
    if len(matches) == 1:
        return next(iter(matches))
    return ""


def source_column_number(source_column):
    column = clean_text(source_column).casefold()
    matches = {number for number in GRAMMATICAL_NUMBERS if number in column}
    if len(matches) == 1:
        return next(iter(matches))
    return ""


def noun_form_matches_context(gender, source_column, context_options):
    row_case = source_column_case(source_column)
    row_number = source_column_number(source_column)
    for context_case, context_gender, context_number in context_options or ():
        if gender != context_gender:
            continue
        if not row_case or row_case != context_case:
            continue
        if not row_number or row_number != context_number:
            continue
        return True
    return False


def noun_form_signature(row):
    return (source_column_case(row[4]), row[2], source_column_number(row[4]))


def next_word_key(tokens, index):
    for token in tokens[index + 1:]:
        if token in SENTENCE_END_TOKENS:
            return ""
        if token in SENTENCE_EDGE_TOKENS:
            continue
        if is_grammar_word_token(token):
            return normalize_lookup_form(token)
        return ""
    return ""


def has_nominative_subject_right_context(tokens, index):
    return next_word_key(tokens, index) in NOMINATIVE_SUBJECT_VERB_FORMS


def resolve_nominative_masculine_subject_rows(rows, tokens, index):
    if not tokens or index is None or not has_nominative_subject_right_context(tokens, index):
        return rows

    signatures = {noun_form_signature(row) for row in rows}
    if not signatures or not signatures <= {NOMINATIVE_MASCULINE_SINGULAR, GENITIVE_PLURAL}:
        return rows
    if NOMINATIVE_MASCULINE_SINGULAR not in signatures:
        return rows

    return [
        row
        for row in rows
        if noun_form_signature(row) == NOMINATIVE_MASCULINE_SINGULAR
    ]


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
    # Windows cannot replace a file that is still open.
    with closing(sqlite3.connect(temp_path)) as conn:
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
    expected_sha256="",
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
        if expected_sha256 and sha256 != expected_sha256:
            raise RuntimeError(f"{source_url} is not the expected file (SHA-256 {sha256})")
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


def preceding_positions(tokens, index):
    """Yield the positions before index, nearest first, skipping [bracketed] annotations."""
    position = index - 1
    while position >= 0:
        if tokens[position] == "]":
            opening = next((p for p in range(position - 1, -1, -1) if tokens[p] == "["), None)
            if opening is not None:
                # A stray "]" without its "[" is an ordinary token.
                position = opening - 1
                continue
        yield position
        position -= 1


def preceding_tokens(tokens, index):
    """Yield the tokens before index, nearest first, without [bracketed] annotations."""
    for position in preceding_positions(tokens, index):
        yield tokens[position]


def is_declension_column(source_column, declension):
    return clean_text(source_column).casefold().endswith(f" {declension}")


def is_adjectival_noun(rows):
    return any(
        is_declension_column(row[4], declension)
        for row in rows
        for declension in ("stark", "schwach", "gemischt")
    )


def adjectival_declension_matches(source_column, determiner_key):
    """Whether an adjective ending fits its determiner ("die Guten", never "die Gute" as plural)."""
    if not determiner_key:
        return True
    if determiner_key in rules.WEAK_DETERMINER_FORMS:
        excluded = ("stark", "gemischt")
    else:
        # The dictionary lists some plurals after "kein" or "mein" only as weak forms.
        excluded = ("stark",)
    return not any(is_declension_column(source_column, declension) for declension in excluded)


def is_stale_dative_e(row, determiner_key):
    """A dative -e form ("dem Pakete") outside the set phrases that still use it."""
    if determiner_key not in rules.FULL_DATIVE_FORMS:
        return False
    form, lemma = row[0].casefold(), row[1].casefold()
    return (
        source_column_case(row[4]) == "dativ"
        and source_column_number(row[4]) == "singular"
        and form == f"{lemma}e"
        and not form.endswith(rules.DATIVE_E_FORMS)
    )


def is_all_caps_word(token):
    return len(token) > 1 and is_grammar_word_token(token) and token.isupper()


def is_in_all_caps_text(tokens, index):
    """Whether a neighbouring word is in capitals too, as in a title ("DER HUND IST ALT")."""
    if not tokens or index is None:
        return False
    return is_all_caps_word(previous_word(tokens, index)) or is_all_caps_word(next_token(tokens, index))


def rows_with_matching_case(rows, token, all_caps_text=False):
    """Prefer the token's own spelling; acronyms never match other words ("Dr" is not "DR")."""
    exact = [row for row in rows if row[0] == token]
    if exact:
        return exact
    is_acronym = 1 < len(token) < 5 and token.isupper() and not all_caps_text
    if is_acronym and normalize_lookup_form(token) not in rules.ACRONYM_FORMS:
        return []
    return [row for row in rows if not (len(row[0]) > 1 and row[0].isupper())]


def lookup_form(conn, token, context_options=None, tokens=None, index=None, determiner=None):
    form_key = normalize_lookup_form(token)
    rows = conn.execute(
        """
        SELECT form, lemma, gender, article, source_column
        FROM noun_forms
        WHERE form_key = ?
        ORDER BY lemma, form, source_column
        """,
        (form_key,),
    ).fetchall()
    rows = rows_with_matching_case(rows, token, is_in_all_caps_text(tokens, index))
    if not rows:
        return None

    if not context_options:
        determiner = ""
    elif determiner is None:
        determiner = immediate_preceding_word_key(tokens, index) if tokens and index is not None else ""
    if tokens and index is not None:
        if is_adjectival_noun(rows):
            if next_word_is_capitalized(tokens, index):
                # Part of a name ("im Zweiten Weltkrieg").
                return None
            if not determiner and form_key.endswith("em"):
                # Adverbial phrases are never masculine ("vor Kurzem").
                rows = [row for row in rows if row[2] != "masculine"]
                if not rows:
                    return None

    if context_options:
        has_plural = any(row[2] == "plural" for row in rows)
        rows = [
            row
            for row in rows
            if noun_form_matches_context(row[2], row[4], context_options)
            and adjectival_declension_matches(row[4], determiner)
            and not (has_plural and is_stale_dative_e(row, determiner))
        ]
        if not rows:
            return None
        if determiner in rules.ADVERBIAL_DATIVE_FORMS and is_adjectival_noun(rows):
            rows = [row for row in rows if row[2] != "masculine"]
            if not rows:
                return None

    genders = {row[2] for row in rows}
    if len(genders) != 1:
        if not follows_noun_phrase(tokens, index):
            rows = resolve_nominative_masculine_subject_rows(rows, tokens, index)
        genders = {row[2] for row in rows}
        if len(genders) != 1:
            return None

    form, lemma, gender, article, _source_column = rows[0]
    if gender == "feminine" and determiner == "der" and form_key in rules.DER_MASCULINE_ADJECTIVE_FORMS:
        return None
    return {
        "surface": token,
        "lemma": lemma,
        "gender": gender,
        "article": article,
        "matched_form": form,
    }


def next_token(tokens, index):
    return tokens[index + 1] if index + 1 < len(tokens) else ""


def next_word_is_capitalized(tokens, index):
    token = next_token(tokens, index)
    return is_grammar_word_token(token) and token[:1].isupper()


def previous_word(tokens, index):
    """The word directly before, or "" when punctuation stands between."""
    token = next(preceding_tokens(tokens, index), "")
    return token if is_grammar_word_token(token) else ""


def follows_noun_phrase(tokens, index):
    """Whether the determiner follows a noun, so it likely opens a genitive ("Arbeitsraum der Arme")."""
    if not tokens or index is None:
        return False
    positions = preceding_positions(tokens, index)
    next(positions, None)
    position = next(positions, None)
    if position is None:
        return False
    previous = tokens[position]
    if normalize_lookup_form(previous) in NOUN_LEFT_CONTEXT_FORMS:
        return True
    return is_capitalized_mid_clause(tokens, position)


def is_capitalized_mid_clause(tokens, position):
    """Whether a capitalized word is not just capitalized for opening a clause ("Aber der Koffer")."""
    token = tokens[position]
    return is_grammar_word_token(token) and token[:1].isupper() and not opens_clause_at(tokens, position)


def opens_clause_at(tokens, position):
    """Whether the word at position begins a sentence, quoted speech, or a clause after a colon."""
    for previous in preceding_positions(tokens, position):
        token = tokens[previous]
        if token in SENTENCE_END_TOKENS:
            return not is_abbreviation_period(tokens, previous)
        if token in CLAUSE_OPENING_EDGE_TOKENS:
            return True
        return False
    return True


def is_abbreviation_period(tokens, position):
    """Whether the "." at position ends a title abbreviation ("Dr. Krebs")."""
    if tokens[position] != ".":
        return False
    before = next(preceding_tokens(tokens, position), "")
    return normalize_lookup_form(before) in rules.ABBREVIATED_TITLE_FORMS


def preceding_word_keys(tokens, index, limit=2):
    keys = []
    for token in preceding_tokens(tokens, index):
        if token in SENTENCE_END_TOKENS or token in CLAUSE_START_TOKENS:
            break
        if not is_grammar_word_token(token):
            continue
        keys.append(normalize_lookup_form(token))
        if len(keys) >= limit:
            break
    return keys


def has_noun_context_before(tokens, index):
    return any(key in NOUN_LEFT_CONTEXT_FORMS for key in preceding_word_keys(tokens, index))


def noun_context_options_before(tokens, index):
    return NOUN_CONTEXT_OPTIONS_BY_FORM.get(immediate_preceding_word_key(tokens, index), ())


def determiner_phrase(tokens, index):
    """The determiner and its context options, also with one adjective in between ("ein klares Nein")."""
    options = noun_context_options_before(tokens, index)
    if options:
        return immediate_preceding_word_key(tokens, index), options
    adjective_position = next(preceding_positions(tokens, index), None)
    if adjective_position is None:
        return "", ()
    adjective = tokens[adjective_position]
    if is_grammar_word_token(adjective) and adjective.islower() and adjective.endswith(ADJECTIVE_ENDINGS):
        options = noun_context_options_before(tokens, adjective_position)
        if options:
            return immediate_preceding_word_key(tokens, adjective_position), options
    return "", ()


def determiner_phrase_options(tokens, index):
    return determiner_phrase(tokens, index)[1]


def immediate_preceding_word_key(tokens, index):
    for token in preceding_tokens(tokens, index):
        if token in SENTENCE_END_TOKENS:
            return ""
        if token in SENTENCE_EDGE_TOKENS or token == ")" or token[:1].isdigit():
            continue
        if is_grammar_word_token(token):
            return normalize_lookup_form(token)
        return ""
    return ""


def has_bare_place_name_context_before(tokens, index):
    token_key = normalize_lookup_form(tokens[index])
    if token_key not in BARE_PLACE_NAME_FORMS:
        return False
    return immediate_preceding_word_key(tokens, index) in PLACE_PREPOSITION_FORMS


def is_sentence_initial_word(tokens, index):
    for position in preceding_positions(tokens, index):
        token = tokens[position]
        if token in SENTENCE_END_TOKENS:
            return not is_abbreviation_period(tokens, position)
        if token in SENTENCE_EDGE_TOKENS:
            continue
        return False
    return True


def is_gender_neutral_stem(tokens, index):
    """Whether the token is the stem of a spelling like "Kolleg*innen"."""
    position = index + 1
    marks = 0
    while position < len(tokens) and tokens[position] in rules.GENDER_SUFFIX_MARKS | {"-"}:
        marks += tokens[position] in rules.GENDER_SUFFIX_MARKS
        position += 1
    if not marks or position >= len(tokens):
        return False
    # "Haus: in Berlin" and "Haus/in" differ only by spacing, which tokens drop.
    if marks == 1 and tokens[index + 1] in {":", "/"} and tokens[position] == "in":
        return False
    return tokens[position] in rules.GENDER_SUFFIXES


def is_letter_name(tokens, index):
    """Single letters are only nouns on their own ("das A"), not in "der A2" or "die K ..."."""
    if len(tokens[index]) != 1:
        return False
    if next_token(tokens, index)[:1].isdigit():
        return True
    return not any(option[1] == "neuter" for option in noun_context_options_before(tokens, index))


def is_surname(tokens, index):
    position = next(preceding_positions(tokens, index), None)
    if position is not None and is_abbreviation_period(tokens, position):
        # Whatever follows "Dr." or "Prof." is a name.
        return True
    previous = normalize_lookup_form(previous_word(tokens, index))
    is_name_start = previous in rules.TITLE_FORMS or previous in rules.FIRST_NAME_FORMS
    return is_name_start and normalize_lookup_form(tokens[index]) in rules.SURNAME_FORMS


def is_foreign_phrase_word(tokens, index):
    key = normalize_lookup_form(tokens[index])
    following = normalize_lookup_form(next_token(tokens, index))
    previous = previous_word(tokens, index)
    if following in rules.FOREIGN_NEIGHBOR_WORDS and not noun_context_options_before(tokens, index):
        return True
    if normalize_lookup_form(previous) in rules.FOREIGN_NEIGHBOR_WORDS:
        return True
    if key in rules.FOREIGN_PHRASE_START_FORMS and next_word_is_capitalized(tokens, index):
        return True
    if key not in rules.FOREIGN_PHRASE_END_FORMS or not previous:
        return False
    position = next(preceding_positions(tokens, index))
    is_determiner = normalize_lookup_form(previous) in NOUN_LEFT_CONTEXT_FORMS
    return not is_determiner and is_capitalized_mid_clause(tokens, position)


def opens_clause(tokens, index):
    """Whether the word starts quoted or bracketed speech, or stands before its subject."""
    if noun_context_options_before(tokens, index):
        return False
    previous = next(preceding_tokens(tokens, index), "")
    if previous in CLAUSE_OPENING_EDGE_TOKENS and previous != "’":
        return True
    return normalize_lookup_form(next_token(tokens, index)) in rules.SUBJECT_PRONOUNS


def is_bare_infinitive(tokens, index):
    """Plural spellings like "Malen" or "Reden" need a plural cue; otherwise they are infinitives."""
    if noun_context_options_before(tokens, index):
        return False
    options = determiner_phrase_options(tokens, index)
    if options:
        return not any(number == "plural" for _case, _gender, number in options)
    previous = previous_word(tokens, index) or next(preceding_tokens(tokens, index), "")
    if previous[:1].isdigit():
        return False
    # Only quantifiers count: a verb before it ends in -en too ("Kinder lieben Malen").
    return normalize_lookup_form(previous) not in rules.PLURAL_QUANTIFIER_FORMS


def is_name_form(form_key, names):
    """Whether the word is one of the names, also in the genitive ("Chinas")."""
    if form_key in names:
        return True
    return form_key not in rules.NON_GENITIVE_FORMS and form_key.removesuffix("s") in names


def needs_determiner(form_key):
    return form_key in rules.FUNCTION_WORD_FORMS or is_name_form(form_key, rules.NAME_LIKE_FORMS)


def is_capitalized_non_noun(tokens, index):
    """Capitalized words that only look like a dictionary noun in this position."""
    token = tokens[index]
    form_key = normalize_lookup_form(token)
    if token in rules.NEVER_NOUN_SURFACES or is_name_form(form_key, rules.PERSON_NAME_FORMS):
        return True
    if is_gender_neutral_stem(tokens, index) or is_letter_name(tokens, index):
        return True
    if needs_determiner(form_key) and not determiner_phrase_options(tokens, index):
        return True
    if form_key in rules.INFINITIVE_LIKE_FORMS and is_bare_infinitive(tokens, index):
        return True
    if form_key in rules.CLAUSE_OPENING_FORMS and opens_clause(tokens, index):
        return True
    if (
        form_key in rules.CITY_ADJECTIVE_FORMS or form_key in rules.NAME_ADJECTIVE_FORMS
    ) and next_word_is_capitalized(tokens, index):
        return True
    return is_surname(tokens, index) or is_foreign_phrase_word(tokens, index)


def should_lookup_noun_token(tokens, index):
    token = tokens[index]
    form_key = normalize_lookup_form(token)
    if form_key in COMMON_NON_NOUN_FORMS:
        return False
    if is_sentence_initial_word(tokens, index):
        return False
    if has_bare_place_name_context_before(tokens, index):
        return False
    if form_key in CONTEXT_REQUIRED_NOUN_FORMS and not has_noun_context_before(tokens, index):
        return False
    return not is_capitalized_non_noun(tokens, index)


def lookup_context(tokens, index):
    """The determiner and context options that the noun's form must agree with."""
    if needs_determiner(normalize_lookup_form(tokens[index])):
        return determiner_phrase(tokens, index)
    return immediate_preceding_word_key(tokens, index), noun_context_options_before(tokens, index)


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
        determiner, context_options = lookup_context(tokens, index)
        match = lookup_form(
            conn,
            token,
            context_options=context_options,
            tokens=tokens,
            index=index,
            determiner=determiner,
        )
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

    with closing(sqlite3.connect(db_path)) as conn:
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

    with closing(sqlite3.connect(db_path)) as conn:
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
