"""Keep recent receipts in the same atomic JSON write as their counters."""

import re
import sqlite3
from contextlib import closing


RECEIPT_BATCH = 64


def receipt_fields(store):
    return {key: store[key] for key in ("log_receipts", "log_archive") if key in store}


def validate_log_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", value):
        raise RuntimeError("Invalid stats log ID.")


def previous_receipt(store, path, log_id):
    """Look up a retry under the caller's write lock. Zero is a valid receipt.

    Only archive IDs from an already committed file. If the next JSON write
    fails, those IDs remain in JSON too, and the new ID is still safe to retry.
    """
    recent = store.setdefault("log_receipts", {})
    if not isinstance(recent, dict) or any(type(value) is not int or value < 0 for value in recent.values()):
        raise OSError("Invalid log receipts")
    if log_id in recent:
        return recent[log_id]
    archived = store.get("log_archive")
    if not archived and len(recent) < RECEIPT_BATCH:
        return None

    # Never silently replace a missing archive with an empty database.
    archive = path.with_suffix(".receipts.sqlite3").absolute().as_uri()
    mode = "rw" if archived else "rwc"
    with closing(sqlite3.connect(f"{archive}?mode={mode}", uri=True)) as db, db:
        if archived:
            row = db.execute("SELECT carried FROM receipts WHERE id = ?", (log_id,)).fetchone()
            if row:
                return row[0]
        if len(recent) >= RECEIPT_BATCH:
            if not archived:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS receipts (id TEXT PRIMARY KEY, carried INTEGER NOT NULL) WITHOUT ROWID"
                )
            db.executemany("INSERT OR IGNORE INTO receipts VALUES (?, ?)", recent.items())
            store["log_archive"] = True
            recent.clear()
    return None
