import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import library, speech_words, text_processing, youtube_import


class SpeechWordResolutionTests(unittest.TestCase):
    def test_shared_tokenizer_keeps_youtube_compatibility_alias(self):
        self.assertIs(youtube_import.transcript_word_matches, text_processing.transcript_word_matches)
        words = text_processing.transcript_word_matches("Die E-Mail von O’Neill kam 12:30.")
        self.assertEqual([word.group() for word in words], ["Die", "E-Mail", "von", "O’Neill", "kam", "12:30"])

    def test_tokenizer_skips_numeric_symbols_like_the_browser(self):
        words = text_processing.transcript_word_matches("2 m² und ½ Liter, ٣ Äpfel")
        self.assertEqual([word.group() for word in words], ["2", "m", "und", "Liter", "Äpfel"])

    def test_line_relative_unmark_clears_the_acted_on_occurrence(self):
        context = "Ein Haus, ein Haus."
        item = library.normalize_saved_item({"slug": "lines", "lines": [
            {"id": 1, "german": "Ja Haus."},
            {"id": 2, "german": context, "speech_marks": [
                {"key": "first", "token_index": "1", "occurrence_index": "0", "surface_word": "Haus", "context": context},
                {"key": "second", "token_index": "3", "occurrence_index": "1", "surface_word": "Haus", "context": context},
            ]},
        ]})
        self.assertEqual(item["speech_word_state"]["marked_token_indices"], [3, 5])
        # Line-relative token 3 is the second "Haus"; item-relative 3 is the first.
        speech_words.clear_resolved_speech_marks(item, 2, "3", "1", "Haus", context)
        self.assertEqual([mark["key"] for mark in item["lines"][1]["speech_marks"]], ["first"])

    def test_meaning_resolves_to_its_own_line_when_the_sentence_recurs(self):
        # Line 1 quotes line 2's whole sentence; occurrence indices are line-relative.
        context = "Sie wird eine hervorragende Ärztin."
        item = library.normalize_saved_item({"slug": "recur", "lines": [
            {"id": 1, "german": f"Mit Adjektiv: {context}"},
            {"id": 2, "german": context, "speech_meanings": [{
                "key": "own", "token_index": "3", "occurrence_index": "0", "surface_word": "hervorragende",
                "context": context, "meaning_markdown": "excellent",
            }]},
        ]})
        line_states = {state["line_id"]: state for state in item["speech_word_state"]["lines"]}
        self.assertEqual(line_states[1]["meaning_keys"], {})
        self.assertEqual(line_states[2]["meaning_keys"], {"3": "own"})

    def test_meaning_with_a_stale_token_index_stays_on_its_line_when_the_sentence_recurs(self):
        context = "Sie wird eine hervorragende Ärztin."
        for token_index in ("4", None):
            with self.subTest(token_index=token_index):
                meaning = {"key": "own", "occurrence_index": "0", "surface_word": "hervorragende",
                           "context": context, "meaning_markdown": "excellent"}
                if token_index is not None:
                    meaning["token_index"] = token_index
                item = library.normalize_saved_item({"slug": "recur", "lines": [
                    {"id": 1, "german": f"Mit Adjektiv: {context}"},
                    {"id": 2, "german": context, "speech_meanings": [meaning]},
                ]})
                line_states = {state["line_id"]: state for state in item["speech_word_state"]["lines"]}
                self.assertEqual(line_states[1]["meaning_keys"], {})
                self.assertEqual(line_states[2]["meaning_keys"], {"3": "own"})

    def test_speech_mode_annotations_resolve_when_the_sentence_recurs(self):
        # Speech mode stores the first line holding the sentence, an item-relative
        # token index and an occurrence counted across the whole script.
        context = "Sie wird eine hervorragende Ärztin."
        entry = {"token_index": "10", "occurrence_index": "1", "surface_word": "hervorragende", "context": context}
        item = library.normalize_saved_item({"slug": "recur", "lines": [
            {"id": 1, "german": f"Mit Adjektiv: {context}",
             "speech_meanings": [{**entry, "key": "speech", "meaning_markdown": "excellent"}],
             "speech_marks": [{**entry, "key": "mark"}]},
            {"id": 2, "german": context},
        ]})
        state = item["speech_word_state"]
        self.assertEqual(state["meaning_token_indices"], [10])
        self.assertEqual(state["marked_token_indices"], [10])
        line_states = {line["line_id"]: line for line in state["lines"]}
        self.assertEqual(line_states[2]["meaning_keys"], {"3": "speech"})

        speech_words.clear_resolved_speech_marks(item, 1, "10", "1", "hervorragende", context)
        self.assertNotIn("speech_marks", item["lines"][0])

    def test_item_relative_unmark_keeps_the_other_occurrence(self):
        # Marks saved from line practice use line-relative token indices; Speech mode
        # unmarks with item-relative ones, so loose token matching must not run too.
        context = "Ein Haus, ein Haus."
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(server, "LIBRARY_DIR", Path(directory)):
                server.write_saved_item({"slug": "speech", "lines": [
                    {"id": 1, "german": "Ja Haus."},
                    {"id": 2, "german": context, "speech_marks": [
                        {"key": "first", "token_index": "1", "occurrence_index": "0", "surface_word": "Haus", "context": context},
                        {"key": "second", "token_index": "3", "occurrence_index": "1", "surface_word": "Haus", "context": context},
                    ]},
                ]})
                updated = server.update_saved_item_speech_mark(
                    "speech", 2, key="second", token_index="3", occurrence_index="0",
                    surface_word="Haus", context=context, marked=False,
                )
                self.assertEqual([mark["key"] for mark in updated["lines"][1]["speech_marks"]], ["second"])
                self.assertEqual(updated["pending_meaning_count"], 1)

    def test_orphan_mark_is_separate_and_can_be_cleared_without_persisting_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(server, "LIBRARY_DIR", Path(directory)):
                item = server.write_saved_item({
                    "slug": "stale", "content": "Er geht.",
                    "lines": [{"id": 1, "german": "Er geht.", "speech_marks": [{
                        "key": "old", "surface_word": "sagte", "token_index": "1", "context": "Er sagte etwas.",
                    }]}],
                })
                self.assertEqual(item["pending_meaning_count"], 0)
                self.assertEqual(item["speech_word_state"]["stale_marks"][0]["key"], "old")
                self.assertEqual(item["speech_word_state"]["marked_token_indices"], [])
                stored = json.loads(server.saved_item_path("stale").read_text())
                self.assertNotIn("speech_word_state", stored)
                self.assertNotIn("pending_meaning_count", stored)
                self.assertEqual(len(stored["lines"][0]["speech_marks"]), 1)
                cleared = server.update_saved_item_speech_mark("stale", 1, key="old", marked=False)
                self.assertEqual(cleared["speech_word_state"]["stale_marks"], [])

    def test_actual_speech_content_is_used_when_lines_differ(self):
        item = library.normalize_saved_item({
            "content": "Neue Wörter.", "lines": [{"id": 1, "german": "Alte Wörter.", "speech_marks": [{
                "key": "alt", "surface_word": "Alte", "token_index": "0", "context": "Alte Wörter.",
            }]}],
        })
        self.assertEqual(item["pending_meaning_count"], 0)
        self.assertEqual(len(item["speech_word_state"]["stale_marks"]), 1)

    def test_annotations_that_cannot_open_a_meaning_are_reported_as_stale(self):
        resolved = speech_words.resolve_speech_words([{
            "id": 1, "german": "Heute 123 Wörter.", "speech_marks": [{
                "key": "numeric", "surface_word": "123", "token_index": "1", "context": "Heute 123 Wörter.",
            }],
        }])
        self.assertEqual(resolved["pending"], [])
        self.assertEqual(resolved["stale_marks"][0]["key"], "numeric")

    def test_canonical_legacy_mark_aliases_can_be_unmarked_or_resolved_by_saving(self):
        for save_meaning in (False, True):
            with self.subTest(save_meaning=save_meaning), tempfile.TemporaryDirectory() as directory:
                with mock.patch.object(server, "LIBRARY_DIR", Path(directory)):
                    item = server.write_saved_item({"slug": "alias", "lines": [
                        {"id": 1, "german": "Hallo.", "speech_marks": [{
                            "key": "old", "token_index": "20", "surface_word": "Haus,", "context": "Ein Haus bleibt.",
                        }]},
                        {"id": 2, "german": "Ein Haus bleibt."},
                    ]})
                    self.assertEqual(item["speech_word_state"]["pending"][0]["token_index"], 2)
                    payload = dict(slug="alias", line_id=2, key="current", token_index="2",
                                   surface_word="Haus", context="Ein Haus bleibt.")
                    if save_meaning:
                        updated = server.update_saved_item_speech_meaning(**payload, meaning_markdown="house")
                    else:
                        updated = server.update_saved_item_speech_mark(**payload, marked=False)
                    self.assertEqual(updated["speech_word_state"]["marks"], [])
                    self.assertEqual(updated["pending_meaning_count"], 0)

    def test_library_caches_resolution_until_item_bytes_change(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(server, "LIBRARY_DIR", Path(directory)):
                server.write_saved_item({"slug": "cache", "lines": [{"id": 1, "german": "Ein Wort.",
                    "speech_marks": [{"key": "wort", "word": "Wort", "context": "Ein Wort."}]}]})
                server.write_saved_item({"slug": "plain", "lines": [{"german": "Ohne Markierung."}]})
                with mock.patch.dict(server.SAVED_LIBRARY_ENTRY_CACHE, clear=True), mock.patch.object(
                    library, "resolve_speech_words", wraps=library.resolve_speech_words,
                ) as resolve:
                    server.list_saved_items()
                    server.list_saved_items()
                    self.assertEqual(resolve.call_count, 1)
                    self.assertEqual(resolve.call_args.args[0][0]["german"], "Ein Wort.")

    def test_large_shared_context_is_indexed_without_pairwise_word_scans(self):
        size = 1000
        context = "Wort " * (size * 2)
        line = {"id": 1, "german": context,
                "speech_meanings": [{"key": f"meaning-{index}", "token_index": str(index),
                                     "surface_word": "Wort", "context": context, "meaning_markdown": "word"}
                                    for index in range(size)],
                "speech_marks": [{"key": f"mark-{index}", "token_index": str(size + index),
                                  "surface_word": "Wort", "context": context} for index in range(size)]}
        with mock.patch.object(speech_words, "speech_word_key", wraps=speech_words.speech_word_key) as normalize:
            with mock.patch.object(speech_words, "transcript_word_matches", wraps=speech_words.transcript_word_matches) as tokenize:
                result = speech_words.resolve_speech_words([line])
                self.assertEqual(len(result["pending"]), size)
                self.assertLess(normalize.call_count, size * 10)
                self.assertEqual(tokenize.call_count, 1)
