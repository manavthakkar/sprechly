import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import library


class LibrarySpeechTextTests(unittest.TestCase):
    def test_pending_meaning_count_excludes_saved_occurrences_and_duplicate_marks(self):
        context = "Wort Wort Wort Wort Wort."
        marks = [
            {"key": f"mark-{index}", "token_index": str(index),
             "occurrence_index": str(index), "surface_word": "Wort", "context": context}
            for index in range(5)
        ]
        meanings = [
            {"key": "MARK-0", "meaning_markdown": "word", "context": context},
            {"key": "token-alias", "token_index": "1", "surface_word": "wort",
             "meaning_markdown": "word", "context": context},
            {"key": "occurrence-alias", "occurrence_index": "2", "surface_word": "Wort",
             "meaning_markdown": "word", "context": context},
            {**marks[3], "meaning_markdown": "  "},
        ]
        line = {"id": 1, "german": context, "speech_marks": marks + [None, {}], "speech_meanings": meanings}
        item = library.normalize_saved_item({"slug": "test", "lines": [line, line, None]})
        self.assertEqual(item["pending_meaning_count"], 2)
        self.assertEqual(library.normalize_saved_item({"slug": "test", "lines": None})["pending_meaning_count"], 0)

    def test_library_summary_resolves_legacy_meaning_on_another_line_without_rewriting(self):
        meaning = {
            "key": "old", "token_index": "20", "surface_word": "Zweite",
            "context": "Zweite Zeile.", "meaning_markdown": "second",
        }
        mark = {**meaning, "key": "new", "token_index": "0", "occurrence_index": "0"}
        mark.pop("meaning_markdown")
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
                item = server.write_saved_item({
                    "slug": "legacy-pending", "title": "Legacy pending",
                    "lines": [
                        {"id": 1, "german": "Hallo Welt.", "speech_meanings": [meaning]},
                        {"id": 2, "german": "Zweite Zeile.", "speech_marks": [mark]},
                    ],
                })
                path = server.saved_item_path(item["slug"])
                original = path.read_bytes()
                self.assertEqual(server.list_saved_items()[0]["pending_meaning_count"], 0)
                self.assertEqual(server.list_saved_items()[0]["pending_meaning_count"], 0)
                self.assertEqual(path.read_bytes(), original)

    def test_create_speech_text_item_saves_without_audio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Rede ueben",
                    text="Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.",
                    tags=["Speech", "Perfekt"],
                    source="https://example.com/rede",
                )
                listed = server.list_saved_items()

            self.assertEqual(item["source_type"], "speech")
            self.assertFalse(item["has_audio"])
            self.assertEqual(item["source"], "https://example.com/rede")
            self.assertEqual(item["content"], "Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.")
            self.assertEqual(item["lines"][0]["german"], "Ich habe heute viel gesagt.\n\nDas  bleibt als Absatz.")
            self.assertEqual(item["lines"][0]["audio_url"], "")
            self.assertEqual(item["word_count"], 9)
            self.assertEqual(item["tags"], ["Speech", "Perfekt"])
            self.assertEqual(listed[0]["slug"], item["slug"])
            self.assertFalse(listed[0]["has_audio"])
            self.assertEqual(listed[0]["word_count"], 9)
            self.assertEqual(listed[0]["practice_seconds"], 0)

    def test_library_listing_cache_follows_item_file_changes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(title="Alpha", text="Ich spreche Deutsch.")
                first = server.list_saved_items()
                item_path = library_dir / item["slug"] / "item.json"
                # An atomic replacement can have the same size and mtime.
                stat = item_path.stat()
                replacement = item_path.with_suffix(".tmp")
                replacement.write_bytes(item_path.read_bytes().replace(b"Alpha", b"Omega"))
                os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                replacement.replace(item_path)
                renamed = server.list_saved_items()
                renamed_title = renamed[0]["title"]
                renamed[0]["title"] = "mutated by caller"
                after_mutation = server.list_saved_items()
                item_path.write_bytes(item_path.read_bytes().replace(b"Omega", b"Delta"))
                edited = server.list_saved_items()
                item_path.unlink()
                removed = server.list_saved_items()

            self.assertEqual(first[0]["title"], "Alpha")
            self.assertEqual(renamed_title, "Omega")
            self.assertEqual(after_mutation[0]["title"], "Omega")
            self.assertEqual(edited[0]["title"], "Delta")
            self.assertEqual(removed, [])

    def test_practice_only_reads_the_changed_library_item_after_warmup(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            item = server.create_speech_text_item("Alpha", "Ich spreche Deutsch.")
            server.create_speech_text_item("Beta", "Guten Tag.")
            server.list_saved_items()
            with mock.patch.object(Path, "open", autospec=True, side_effect=Path.open) as opened:
                server.list_saved_items()
                opened.assert_not_called()
                server.mark_saved_item_practiced(item["slug"], practice_seconds=34)
                listed = server.list_saved_items()
                reads = [call.args[0] for call in opened.call_args_list if call.args[0].name == "item.json"]
            self.assertEqual(reads, [server.saved_item_path(item["slug"])] * 2)
            self.assertEqual({row["title"]: row["practice_seconds"] for row in listed}, {"Alpha": 34, "Beta": 0})

    def test_create_speech_text_item_saves_conversation_lines_without_audio(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Dialog ohne Audio",
                    text=(
                        "Philipp:\n"
                        "Guten Tag.\n\n"
                        "Manav:\n"
                        "Guten Tag, Philipp.\n\n"
                        "Philipp:\n"
                        "Sehr gut.\n\n"
                        "Wie geht es Ihnen?\n\n"
                        "Manav:\n"
                        "Sehr gut, danke.\n\n"
                        "Ciao."
                    ),
                    conversation_enabled=True,
                    tags=["Conversation"],
                )
                listed = server.list_saved_items()

            self.assertEqual(item["source_type"], "speech")
            self.assertTrue(item["conversation_enabled"])
            self.assertFalse(item["has_audio"])
            self.assertEqual(item["line_count"], 4)
            self.assertEqual([line["german"] for line in item["lines"]], [
                "Guten Tag.",
                "Guten Tag, Philipp.",
                "Sehr gut.\n\nWie geht es Ihnen?",
                "Sehr gut, danke.\n\nCiao.",
            ])
            self.assertEqual([line["speaker_slot"] for line in item["lines"]], [0, 1, 0, 1])
            self.assertEqual(
                [line["speaker_name"] for line in item["lines"]],
                ["Philipp", "Manav", "Philipp", "Manav"],
            )
            self.assertTrue(all(not line["audio_url"] for line in item["lines"]))
            self.assertFalse(listed[0]["has_audio"])
            self.assertTrue(listed[0]["conversation_enabled"])

    def test_create_speech_text_item_saves_narration_without_speaker_slot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Dialog mit Erzaehlung",
                    text=(
                        "Harry und Sara trafen sich im Park.\n"
                        "Harry: Hallo Sara.\n"
                        "Sara: Hallo Harry.\n"
                        "Ron: Guten Abend."
                    ),
                    conversation_enabled=True,
                )

            self.assertEqual([line["german"] for line in item["lines"]], [
                "Harry und Sara trafen sich im Park.",
                "Hallo Sara.",
                "Hallo Harry.",
                "Guten Abend.",
            ])
            self.assertNotIn("speaker_slot", item["lines"][0])
            self.assertEqual([line.get("speaker_slot") for line in item["lines"][1:]], [0, 1, 2])
            self.assertEqual(item["speaker_voices"], [
                {"name": "Harry"},
                {"name": "Sara"},
                {"name": "Ron"},
            ])

    def test_create_speech_text_item_validates_checked_conversation_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                with self.assertRaisesRegex(ValueError, "Conversation mode needs at least 2 speakers"):
                    server.create_speech_text_item(
                        title="Dialog",
                        text="Guten Morgen ohne Sprecher.",
                        conversation_enabled=True,
                    )

    def test_mark_saved_item_practiced_accumulates_duration(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Practice Time Demo",
                    text="Ich spreche jetzt.",
                )
                first = server.mark_saved_item_practiced(
                    item["slug"],
                    practice_seconds="56",
                    count_session=True,
                )
                second = server.mark_saved_item_practiced(
                    item["slug"],
                    practice_seconds=92,
                    count_session=False,
                )
                listed = server.list_saved_items()

            saved_payload = json.loads(
                (library_dir / item["slug"] / "item.json").read_text(encoding="utf-8")
            )
            self.assertEqual(first["practice_count"], 1)
            self.assertEqual(first["practice_seconds"], 56)
            self.assertEqual(first["word_count"], 3)
            self.assertEqual(second["practice_count"], 1)
            self.assertEqual(second["practice_seconds"], 148)
            self.assertEqual(listed[0]["practice_seconds"], 148)
            self.assertEqual(listed[0]["word_count"], 3)
            self.assertEqual(saved_payload["practice_seconds"], 148)
            self.assertEqual(saved_payload["word_count"], 3)

    def test_normalize_saved_item_reports_audio_presence(self):
        item = library.normalize_saved_item(
            {
                "slug": "audio-demo",
                "title": "Audio Demo",
                "lines": [
                    {
                        "id": 1,
                        "german": "Hallo.",
                        "audio_url": "/library/audio-demo/audio/001.mp3",
                    }
                ],
            }
        )

        self.assertTrue(item["has_audio"])

    def test_list_saved_items_exposes_conversation_audio_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            item_dir = library_dir / "dialog-demo"
            item_dir.mkdir(parents=True, exist_ok=True)
            (item_dir / "item.json").write_text(
                json.dumps(
                    {
                        "slug": "dialog-demo",
                        "title": "Dialog Demo",
                        "voice": "alloy",
                        "lines": [
                            {
                                "id": 1,
                                "german": "Hallo.",
                                "audio_url": "/library/dialog-demo/audio/001.mp3",
                                "voice": "alloy",
                                "speaker_slot": 0,
                            },
                            {
                                "id": 2,
                                "german": "Guten Tag.",
                                "audio_url": "/library/dialog-demo/audio/002.mp3",
                                "voice": "echo",
                                "speaker_slot": 1,
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                listed = server.list_saved_items()

        self.assertEqual(listed[0]["slug"], "dialog-demo")
        self.assertTrue(listed[0]["has_audio"])
        self.assertTrue(listed[0]["conversation_enabled"])
        self.assertEqual(listed[0]["voice"], "alloy")
        self.assertEqual(listed[0]["audio_voices"], ["alloy", "echo"])

    def test_update_speech_meaning_upserts_and_removes_line_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Meaning Demo",
                    text="Er hat nichts gesagt.",
                )
                updated = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key='[1,"3","gesagt","Er hat nichts gesagt."]',
                    token_index="3",
                    occurrence_index="0",
                    word="gesagt",
                    surface_word="gesagt",
                    context="Er hat nichts gesagt.",
                    lemma="sagen",
                    meaning_markdown="**Dictionary form:** sagen\n\n## Sentence translation\n\n## Meaning\nsaid",
                )

                self.assertEqual(updated["lines"][0]["speech_meanings"][0]["lemma"], "sagen")
                self.assertEqual(
                    updated["lines"][0]["speech_meanings"][0]["meaning_markdown"],
                    "**Dictionary form:** sagen\n\n## Meaning\nsaid",
                )

                saved_payload = json.loads(
                    (library_dir / item["slug"] / "item.json").read_text(encoding="utf-8")
                )
                self.assertEqual(saved_payload["lines"][0]["speech_meanings"][0]["word"], "gesagt")
                self.assertEqual(saved_payload["lines"][0]["speech_meanings"][0]["occurrence_index"], "0")

                cleared = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key='[1,"3","gesagt","Er hat nichts gesagt."]',
                    meaning_markdown="",
                )

            self.assertNotIn("speech_meanings", cleared["lines"][0])

    def test_edit_and_clear_meaning_after_sentence_moves_to_another_line(self):
        key = '[1,"4","Danach","“ Danach gehen wir."]'
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            server.write_saved_item({
                "slug": "quote", "content": "Hallo. Er sagt: „Los!“ Danach gehen wir.",
                "lines": [
                    {"id": 1, "german": "Hallo.", "speech_meanings": [
                        {"key": key, "context": "“ Danach gehen wir.", "surface_word": "Danach",
                         "token_index": "4", "meaning_markdown": "old"},
                        {"key": "other", "context": "Hallo.", "surface_word": "Hallo", "meaning_markdown": "hi"},
                    ]},
                    {"id": 2, "german": "Er sagt: „Los!“"},
                    {"id": 3, "german": "Danach gehen wir."},
                ],
            })
            server.update_saved_item_speech_meaning(
                "quote", 3, key=key, context="Danach gehen wir.", surface_word="Danach",
                token_index="4", meaning_markdown="afterwards",
            )
            edited = server.load_saved_item("quote")
            self.assertEqual(edited["speech_word_state"]["meaning_keys"]["4"], key)
            self.assertEqual([m["key"] for m in edited["lines"][0]["speech_meanings"]], ["other"])
            self.assertEqual(edited["lines"][2]["speech_meanings"][0]["meaning_markdown"], "afterwards")

            server.update_saved_item_speech_meaning("quote", 1, key=key, meaning_markdown="")
            cleared = server.load_saved_item("quote")
            self.assertNotIn("speech_meanings", cleared["lines"][2])
            self.assertEqual(cleared["lines"][0]["speech_meanings"][0]["key"], "other")

    def test_update_speech_mark_adds_and_removes_mark_without_touching_meanings(self):
        key = '[1,"3","gesagt","Er hat nichts gesagt."]'
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(
                    title="Mark Demo",
                    text="Er hat nichts gesagt.",
                )
                self.assertNotIn("speech_marks", item["lines"][0])
                server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key='[1,"2","nichts","Er hat nichts gesagt."]',
                    token_index="2",
                    word="nichts",
                    surface_word="nichts",
                    context="Er hat nichts gesagt.",
                    meaning_markdown="nothing",
                )
                marked = server.update_saved_item_speech_mark(
                    slug=item["slug"],
                    line_id=1,
                    key=key,
                    token_index="3",
                    occurrence_index="0",
                    word="gesagt",
                    surface_word="gesagt",
                    context="Er hat nichts gesagt.",
                    marked=True,
                )

                mark = marked["lines"][0]["speech_marks"][0]
                self.assertEqual(mark["key"], key)
                self.assertEqual(mark["token_index"], "3")
                self.assertEqual(mark["surface_word"], "gesagt")
                self.assertTrue(mark["marked_at"])
                self.assertEqual(len(marked["lines"][0]["speech_meanings"]), 1)

                reloaded = server.load_saved_item(item["slug"])
                self.assertEqual(reloaded["lines"][0]["speech_marks"][0]["key"], key)

                unmarked = server.update_saved_item_speech_mark(
                    slug=item["slug"],
                    line_id=1,
                    key=key,
                    marked=False,
                )

            self.assertNotIn("speech_marks", unmarked["lines"][0])
            self.assertEqual(len(unmarked["lines"][0]["speech_meanings"]), 1)

    def test_saving_meaning_clears_still_to_look_up_mark_for_that_word_only(self):
        context = "Er hat nichts gesagt."
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(title="Lookup Demo", text=context)
                for token_index, word in (("2", "nichts"), ("3", "gesagt")):
                    server.update_saved_item_speech_mark(
                        slug=item["slug"],
                        line_id=1,
                        key=f"mark-{word}",
                        token_index=token_index,
                        occurrence_index="0",
                        word=word,
                        surface_word=word,
                        context=context,
                    )

                cleared_meaning = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key="meaning-gesagt",
                    token_index="3",
                    word="gesagt",
                    surface_word="gesagt",
                    context=context,
                    meaning_markdown="",
                )
                self.assertEqual(len(cleared_meaning["lines"][0]["speech_marks"]), 2)
                self.assertEqual(server.list_saved_items()[0]["pending_meaning_count"], 2)

                saved = server.update_saved_item_speech_meaning(
                    slug=item["slug"],
                    line_id=1,
                    key="meaning-gesagt",
                    token_index="3",
                    occurrence_index="0",
                    word="gesagt",
                    surface_word="gesagt",
                    context=context,
                    meaning_markdown="said",
                )
                self.assertEqual(server.list_saved_items()[0]["pending_meaning_count"], 1)

            self.assertEqual(
                [mark["surface_word"] for mark in saved["lines"][0]["speech_marks"]],
                ["nichts"],
            )

    def test_update_speech_mark_replaces_same_word_stored_under_older_key(self):
        context = "Er hat nichts gesagt."
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"
            library_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.create_speech_text_item(title="Rekey Demo", text=context)
                for key in ("old-key", "new-key"):
                    marked = server.update_saved_item_speech_mark(
                        slug=item["slug"],
                        line_id=1,
                        key=key,
                        token_index="3",
                        occurrence_index="0",
                        word="gesagt",
                        surface_word="gesagt",
                        context=context,
                    )
                self.assertEqual([mark["key"] for mark in marked["lines"][0]["speech_marks"]], ["new-key"])

                unmarked = server.update_saved_item_speech_mark(
                    slug=item["slug"],
                    line_id=1,
                    key="some-other-key",
                    token_index="3",
                    word="gesagt",
                    surface_word="gesagt",
                    context=context,
                    marked=False,
                )

            self.assertNotIn("speech_marks", unmarked["lines"][0])

    def test_replacement_lines_keep_marks_alongside_meanings(self):
        context = "Er hat nichts gesagt."
        existing = {
            "lines": [
                {
                    "id": 1,
                    "german": context,
                    "speech_meanings": [
                        {"key": "m", "context": context, "word": "nichts", "meaning_markdown": "nothing"},
                    ],
                    "speech_marks": [
                        {"key": "k", "context": context, "word": "gesagt", "token_index": "3"},
                        {"key": "gone", "context": "Nicht mehr da.", "word": "da"},
                    ],
                }
            ]
        }
        lines = [{"id": 1, "german": context}]

        server.attach_speech_meanings_to_replacement_lines(existing, lines, context)

        self.assertEqual([meaning["key"] for meaning in lines[0]["speech_meanings"]], ["m"])
        self.assertEqual([mark["key"] for mark in lines[0]["speech_marks"]], ["k"])

    def test_normalize_line_speech_marks_drops_invalid_and_duplicate_entries(self):
        marks = library.normalize_line_speech_marks(
            [
                {"key": "a", "context": "Satz eins.", "word": "eins", "marked_at": "2026-01-01T00:00:00Z"},
                {"key": "A", "context": "Satz eins.", "word": "eins"},
                {"key": "b", "context": ""},
                "nonsense",
                {"key": "c", "context": "Satz zwei.", "surface_word": "zwei", "marked_at": "2026-02-01T00:00:00Z"},
            ]
        )

        self.assertEqual([mark["key"] for mark in marks], ["c", "a"])
        self.assertEqual(marks[1]["surface_word"], "eins")
        self.assertEqual(library.normalize_line_speech_marks(None), [])


if __name__ == "__main__":
    unittest.main()
