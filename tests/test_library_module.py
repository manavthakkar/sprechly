import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import library


class LibraryModuleTests(unittest.TestCase):
    def test_saved_item_lines_keep_normalized_english_snippets(self):
        lines = library.normalize_saved_item_lines([{
            "id": 1,
            "german": "Hallo Welt",
            "english_snippets": [
                {"start": 3.25, "end": 2.0, "text": " Later "},
                {"start": 1.0, "end": 3.0, "text": "Hello world"},
                {"start": 4.0, "end": 5.0, "text": ""},
                "invalid",
            ],
        }])

        self.assertEqual(lines[0]["english_snippets"], [
            {"start": 1.0, "end": 3.0, "text": "Hello world"},
            {"start": 3.25, "end": 3.25, "text": "Later"},
        ])
        self.assertNotIn("english_snippets", library.normalize_saved_item_lines([{"german": "Hallo"}])[0])

    def test_a_failed_item_save_keeps_the_previous_item_file(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            server.write_saved_item({"slug": "rede", "title": "Alt", "source_type": "speech", "content": "Hallo."})
            with mock.patch("sprechly.file_storage.os.fsync", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    server.write_saved_item({"slug": "rede", "title": "Neu", "source_type": "speech", "content": "Hallo."})

            self.assertEqual(server.load_saved_item("rede")["title"], "Alt")
            self.assertEqual([path.name for path in (Path(temp_dir) / "rede").iterdir()], ["item.json"])

    def test_item_audio_version_follows_the_audio_file_not_item_edits(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            audio_path = Path(temp_dir) / "rede" / "audio" / "001.mp3"
            audio_path.parent.mkdir(parents=True)
            audio_path.write_bytes(b"first")
            item = {
                "slug": "rede",
                "title": "Alt",
                "source_type": "speech",
                "lines": [{"id": 1, "german": "Hallo.", "audio_url": "/library/rede/audio/001.mp3"}],
            }
            saved = server.write_saved_item(item)
            version = saved["lines"][0]["audio_version"]

            renamed = server.write_saved_item({**item, "title": "Neu"})
            self.assertEqual(renamed["lines"][0]["audio_version"], version)
            self.assertEqual(server.load_saved_item("rede")["lines"][0]["audio_version"], version)
            stored = json.loads((Path(temp_dir) / "rede" / "item.json").read_text(encoding="utf-8"))
            self.assertNotIn("audio_version", stored["lines"][0])

            audio_path.write_bytes(b"second audio")
            self.assertNotEqual(server.load_saved_item("rede")["lines"][0]["audio_version"], version)

            # A same-size replacement that keeps the old mtime, like a renamed staged file.
            rewritten = server.load_saved_item("rede")["lines"][0]["audio_version"]
            stat = audio_path.stat()
            replacement = audio_path.with_name("replacement.mp3")
            replacement.write_bytes(b"second AUDIO")
            os.utime(replacement, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            os.replace(replacement, audio_path)
            self.assertNotEqual(server.load_saved_item("rede")["lines"][0]["audio_version"], rewritten)

            audio_path.unlink()
            self.assertNotIn("audio_version", server.load_saved_item("rede")["lines"][0])

    def test_server_persists_timed_transcript_playback_progress_in_sidecar(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            server.write_saved_item({
                "slug": "episode",
                "title": "Episode",
                "source_type": "speech",
                "source_kind": "youtube",
                "lines": [{"id": 1, "german": "eins zwei drei vier fünf"}],
            })

            progress = server.save_saved_item_playback_progress("episode", word_index=3, total_words=5)
            loaded = server.load_saved_item("episode")

            self.assertEqual(progress["word_index"], 3)
            self.assertEqual(loaded["playback_progress"]["word_index"], 3)
            self.assertEqual(loaded["playback_progress"]["total_words"], 5)
            self.assertTrue((Path(temp_dir) / "episode" / "playback-progress.json").is_file())

            server.save_saved_item_playback_progress("episode", word_index=0, total_words=5)
            self.assertNotIn("playback_progress", server.load_saved_item("episode"))

    def test_server_rejects_playback_progress_for_untimed_speech(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            server.write_saved_item({
                "slug": "speech",
                "title": "Speech",
                "source_type": "speech",
                "lines": [{"id": 1, "german": "eins zwei"}],
            })

            with self.assertRaisesRegex(RuntimeError, "timed transcripts"):
                server.save_saved_item_playback_progress("speech", word_index=1, total_words=2)

    def test_playback_retry_skips_deleted_and_replaced_texts(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            item = {"slug": "episode", "title": "Episode", "source_kind": "youtube",
                    "lines": [{"id": 1, "german": "eins zwei"}]}
            server.write_saved_item(item)
            original = server.load_saved_item("episode")["created_at"]
            self.assertIsNotNone(server.save_saved_item_playback_progress("episode", 1, 2, created_at=original))
            server.delete_saved_item("episode")
            self.assertIsNone(server.save_saved_item_playback_progress("episode", 1, 2, created_at=original))
            for kind in ("youtube", ""):
                server.write_saved_item({**item, "source_kind": kind, "created_at": "2025-01-01T00:00:00+00:00"})
                self.assertIsNone(server.save_saved_item_playback_progress("episode", 1, 2, created_at=original))
                self.assertNotIn("playback_progress", server.load_saved_item("episode"))

    def test_playback_progress_rejects_path_traversal_slug(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            outside = Path(temp_dir).parent / f"{Path(temp_dir).name}-outside"
            outside.mkdir()
            try:
                (outside / "item.json").write_text("{}", encoding="utf-8")

                with self.assertRaisesRegex(RuntimeError, "slug is invalid"):
                    server.save_saved_item_playback_progress(
                        f"../{outside.name}",
                        word_index=1,
                        total_words=2,
                    )

                self.assertFalse((outside / "playback-progress.json").exists())
            finally:
                for path in outside.iterdir():
                    path.unlink()
                outside.rmdir()

    def test_newer_playback_progress_version_wins_over_late_request(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            server.write_saved_item({
                "slug": "episode",
                "title": "Episode",
                "source_kind": "youtube",
                "lines": [{"id": 1, "german": "eins zwei drei vier fünf"}],
            })

            server.save_saved_item_playback_progress(
                "episode", word_index=4, total_words=5, position_version=200,
            )
            server.save_saved_item_playback_progress(
                "episode", word_index=2, total_words=5, position_version=100,
            )

            self.assertEqual(server.load_saved_item("episode")["playback_progress"]["word_index"], 4)

    def test_transcript_edits_shift_later_playback_progress(self):
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(server, "LIBRARY_DIR", Path(temp_dir)):
            server.write_saved_item({
                "slug": "episode",
                "title": "Episode",
                "source_type": "speech",
                "source_kind": "youtube",
                "lines": [{"id": 1, "german": "eins zwei drei vier fünf"}],
            })
            server.save_saved_item_playback_progress("episode", word_index=4, total_words=5)

            server.update_saved_item_transcript_word(
                "episode",
                line_id=1,
                word_index=1,
                replacement="zwei Worte",
                expected_word="zwei",
            )

            progress = server.load_saved_item("episode")["playback_progress"]
            self.assertEqual(progress["word_index"], 5)
            self.assertEqual(progress["total_words"], 6)

    def test_transcript_word_deletion_collapses_horizontal_space_only(self):
        self.assertEqual(
            server.transcript_text_after_word_replacement("Hallo lieber Freund.", 6, 12, ""),
            "Hallo Freund.",
        )
        self.assertEqual(
            server.transcript_text_after_word_replacement("Hallo lieber\n\nFreund.", 6, 12, ""),
            "Hallo\n\nFreund.",
        )

    def test_builds_library_paths_from_injected_root(self):
        root = Path("/tmp/sprechly-library-test")

        self.assertEqual(library.saved_item_dir("demo", library_dir=root), root / "demo")
        self.assertEqual(library.saved_item_path("demo", library_dir=root), root / "demo" / "item.json")
        self.assertEqual(library.saved_item_audio_dir("demo", library_dir=root), root / "demo" / "audio")
        self.assertEqual(
            library.saved_item_audio_path("demo", "001.mp3", library_dir=root),
            root / "demo" / "audio" / "001.mp3",
        )

    def test_builds_audio_filename_and_url(self):
        self.assertEqual(library.saved_item_audio_filename(7), "007.wav")
        self.assertEqual(library.saved_item_audio_filename(7, speech_format="mp3"), "007.mp3")
        self.assertEqual(
            library.saved_item_audio_url("morgen üben", "001 demo.mp3"),
            "/library/morgen%20%C3%BCben/audio/001%20demo.mp3",
        )

    def test_audio_storage_path_from_url_uses_injected_root(self):
        root = Path("/tmp/sprechly-library-test")

        self.assertEqual(
            library.audio_storage_path_from_url("/library/demo/audio/001.mp3", library_dir=root),
            root / "demo" / "audio" / "001.mp3",
        )
        self.assertIsNone(library.audio_storage_path_from_url("/assets/voice-previews/alloy.mp3", library_dir=root))
        self.assertIsNone(library.audio_storage_path_from_url("/library/demo/audio/..", library_dir=root))
        self.assertIsNone(library.audio_storage_path_from_url("/library/de%5Cmo/audio/001.mp3", library_dir=root))
        self.assertIsNone(library.audio_storage_path_from_url("/library/demo/audio/..%5C001.mp3", library_dir=root))
        self.assertIsNone(library.audio_storage_path_from_url("/library/D%3Afoo/audio/001.mp3", library_dir=root))
        self.assertIsNone(library.audio_storage_path_from_url("/library/demo/audio/D%3A001.mp3", library_dir=root))

    def test_server_library_dir_patch_point_still_controls_wrappers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                self.assertEqual(server.saved_item_dir("demo"), library_dir / "demo")
                self.assertEqual(server.saved_item_audio_path("demo", "001.mp3"), library_dir / "demo" / "audio" / "001.mp3")
                self.assertEqual(
                    server.audio_storage_path_from_url("/library/demo/audio/001.mp3"),
                    library_dir / "demo" / "audio" / "001.mp3",
                )

    def test_server_metadata_update_edits_title_without_renaming_slug(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({"title": "Original Title", "lines": []})
                updated = server.update_saved_item_metadata(
                    item["slug"],
                    title=" Neuer Titel ",
                    source=" imported ",
                )

                self.assertEqual(updated["slug"], item["slug"])
                self.assertEqual(updated["title"], "Neuer Titel")
                self.assertEqual(updated["source"], "imported")
                self.assertTrue((library_dir / item["slug"] / "item.json").exists())
                self.assertFalse((library_dir / "neuer-titel").exists())

                preserved = server.update_saved_item_metadata(
                    item["slug"],
                    title="   ",
                    source=" second ",
                )

                self.assertEqual(preserved["slug"], item["slug"])
                self.assertEqual(preserved["title"], "Neuer Titel")
                self.assertEqual(preserved["source"], "second")

    def test_server_transcript_word_update_preserves_youtube_timing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-demo",
                    "title": "YouTube Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "content": "Hallo schöne Walt.",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo schöne Walt.",
                            "english": "",
                            "audio_url": "/library/yt-demo/audio/001.mp3",
                            "audio_start": 4.0,
                            "audio_end": 10.0,
                            "audio_duration": 6.0,
                            "word_timings": [
                                {"word_index": 0, "word": "Hallo", "start": 4.0, "end": 5.0},
                                {"word_index": 1, "word": "schöne", "start": 5.0, "end": 6.0},
                                {"word_index": 2, "word": "Walt", "start": 6.0, "end": 7.0},
                            ],
                            "speech_meanings": [
                                {
                                    "key": "old-word",
                                    "token_index": "2",
                                    "occurrence_index": "0",
                                    "word": "Walt",
                                    "surface_word": "Walt",
                                    "context": "Hallo schöne Walt.",
                                    "lemma": "Walt",
                                    "meaning_markdown": "Old meaning.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(
                                        1,
                                        "1",
                                        "schöne",
                                        "Hallo schöne Walt.",
                                    ),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "schöne",
                                    "surface_word": "schöne",
                                    "context": "Hallo schöne Walt.",
                                    "lemma": "schön",
                                    "meaning_markdown": "Other meaning.",
                                },
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=2,
                    replacement="Welt",
                    expected_word="Walt",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "Hallo schöne Welt.")
            self.assertEqual(updated["content"], "Hallo schöne Welt.")
            self.assertEqual(updated["word_count"], 3)
            self.assertEqual(line["audio_url"], "/library/yt-demo/audio/001.mp3")
            self.assertEqual(line["audio_start"], 4.0)
            self.assertEqual(line["audio_end"], 10.0)
            self.assertEqual(line["audio_duration"], 6.0)
            self.assertEqual(line["word_timings"][2]["word"], "Welt")
            self.assertEqual(line["word_timings"][2]["start"], 6.0)
            self.assertEqual(len(line["speech_meanings"]), 1)
            self.assertEqual(line["speech_meanings"][0]["context"], "Hallo schöne Welt.")
            self.assertEqual(
                line["speech_meanings"][0]["key"],
                server.speech_meaning_storage_key(1, "1", "schöne", "Hallo schöne Welt."),
            )

    def test_transcript_correction_updates_marks_and_removes_replaced_words(self):
        for replacement in ("Welt", "weite Welt", ""):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as tmpdir:
                with mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir) / "library"):
                    context = "Hallo Walt heute."
                    marks = [
                        {
                            "key": server.speech_meaning_storage_key(1, str(index), word, context),
                            "token_index": str(index),
                            "occurrence_index": "0",
                            "word": word,
                            "surface_word": word,
                            "context": context,
                            "marked_at": "2026-01-01T00:00:00Z",
                        }
                        for index, word in enumerate(("Hallo", "Walt", "heute"))
                    ]
                    item = server.write_saved_item({
                        "slug": "marked-correction",
                        "title": "Marked correction",
                        "source_type": "speech",
                        "source_kind": "youtube",
                        "youtube_video_id": "nGFZAe2az9Q",
                        "lines": [{"id": 1, "german": context, "speech_marks": marks}],
                    })
                    updated = server.update_saved_item_transcript_word(
                        item["slug"], 1, 1, replacement, expected_word="Walt",
                    )
                    line = updated["lines"][0]
                    self.assertEqual({mark["surface_word"] for mark in line["speech_marks"]}, {"Hallo", "heute"})
                    for mark in line["speech_marks"]:
                        index = 0 if mark["surface_word"] == "Hallo" else 1 + len(replacement.split())
                        self.assertEqual(mark["context"], line["german"])
                        self.assertEqual(mark["token_index"], str(index))
                        self.assertEqual(mark["key"], server.speech_meaning_storage_key(
                            1, str(index), mark["surface_word"], line["german"],
                        ))
                        self.assertEqual(mark["marked_at"], "2026-01-01T00:00:00Z")
                    stored = json.loads(server.saved_item_path(item["slug"]).read_text())
                    self.assertEqual(stored["lines"][0]["speech_marks"], line["speech_marks"])

    def test_server_transcript_word_update_removes_first_word_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-first-word-demo",
                    "title": "YouTube First Word Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Walt bleibt.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "0", "Walt", "Walt bleibt."),
                                    "token_index": "0",
                                    "occurrence_index": "0",
                                    "word": "Walt",
                                    "surface_word": "Walt",
                                    "context": "Walt bleibt.",
                                    "lemma": "Walt",
                                    "meaning_markdown": "Old meaning.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "1", "bleibt", "Walt bleibt."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "bleibt",
                                    "surface_word": "bleibt",
                                    "context": "Walt bleibt.",
                                    "lemma": "bleiben",
                                    "meaning_markdown": "Other meaning.",
                                },
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=0,
                    replacement="Welt",
                    expected_word="Walt",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "Welt bleibt.")
            self.assertEqual(len(line["speech_meanings"]), 1)
            self.assertEqual(line["speech_meanings"][0]["word"], "bleibt")
            self.assertEqual(line["speech_meanings"][0]["context"], "Welt bleibt.")

    def test_server_transcript_word_update_removes_meaning_when_german_spelling_changes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-spelling-demo",
                    "title": "YouTube Spelling Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Die Masse bleibt.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "1", "Masse", "Die Masse bleibt."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "Masse",
                                    "surface_word": "Masse",
                                    "context": "Die Masse bleibt.",
                                    "lemma": "die Masse",
                                    "meaning_markdown": "Mass.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "2", "bleibt", "Die Masse bleibt."),
                                    "token_index": "2",
                                    "occurrence_index": "0",
                                    "word": "bleibt",
                                    "surface_word": "bleibt",
                                    "context": "Die Masse bleibt.",
                                    "lemma": "bleiben",
                                    "meaning_markdown": "Remains.",
                                },
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="Maße",
                    expected_word="Masse",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "Die Maße bleibt.")
            self.assertEqual(len(line["speech_meanings"]), 1)
            self.assertEqual(line["speech_meanings"][0]["word"], "bleibt")
            self.assertEqual(line["speech_meanings"][0]["context"], "Die Maße bleibt.")

    def test_server_transcript_word_update_removes_global_token_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-multiline-token-demo",
                    "title": "YouTube Multiline Token Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "content": "Erste Zeile.\nHallo Walt.",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Erste Zeile.",
                            "english": "",
                        },
                        {
                            "id": 2,
                            "german": "Hallo Walt.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(2, "3", "Walt", "Hallo Walt."),
                                    "token_index": "3",
                                    "occurrence_index": "0",
                                    "word": "Walt",
                                    "surface_word": "Walt",
                                    "context": "Hallo Walt.",
                                    "lemma": "Walt",
                                    "meaning_markdown": "Old meaning.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(2, "2", "Hallo", "Hallo Walt."),
                                    "token_index": "2",
                                    "occurrence_index": "0",
                                    "word": "Hallo",
                                    "surface_word": "Hallo",
                                    "context": "Hallo Walt.",
                                    "lemma": "Hallo",
                                    "meaning_markdown": "Other meaning.",
                                },
                            ],
                        },
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=2,
                    word_index=1,
                    replacement="Welt",
                    expected_word="Walt",
                )

            line = updated["lines"][1]
            self.assertEqual(line["german"], "Hallo Welt.")
            self.assertEqual(len(line["speech_meanings"]), 1)
            self.assertEqual(line["speech_meanings"][0]["word"], "Hallo")
            self.assertEqual(line["speech_meanings"][0]["token_index"], "2")
            self.assertEqual(line["speech_meanings"][0]["context"], "Hallo Welt.")

    def test_server_transcript_word_update_shifts_later_global_meaning_indexes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-later-global-demo",
                    "title": "YouTube Later Global Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "content": "Hallo Walt.\nGerne hier.",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Walt.",
                            "english": "",
                        },
                        {
                            "id": 2,
                            "german": "Gerne hier.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(2, "2", "Gerne", "Gerne hier."),
                                    "token_index": "2",
                                    "occurrence_index": "0",
                                    "word": "Gerne",
                                    "surface_word": "Gerne",
                                    "context": "Gerne hier.",
                                    "lemma": "gern",
                                    "meaning_markdown": "Gladly.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(2, "1", "hier", "Gerne hier."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "hier",
                                    "surface_word": "hier",
                                    "context": "Gerne hier.",
                                    "lemma": "hier",
                                    "meaning_markdown": "Here.",
                                },
                            ],
                        },
                    ],
                })
                local_item = server.write_saved_item({
                    "slug": "yt-later-local-demo",
                    "title": "YouTube Later Local Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "content": "Walt.\neins zwei drei.",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Walt.",
                            "english": "",
                        },
                        {
                            "id": 2,
                            "german": "eins zwei drei.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(2, "1", "zwei", "eins zwei drei."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "zwei",
                                    "surface_word": "zwei",
                                    "context": "eins zwei drei.",
                                    "lemma": "zwei",
                                    "meaning_markdown": "Two.",
                                },
                            ],
                        },
                    ],
                })

                for source_item in (item, local_item):
                    source_item["lines"][1]["speech_marks"] = [
                        {**meaning, "marked_at": "2026-01-01T00:00:00Z"}
                        for meaning in source_item["lines"][1]["speech_meanings"]
                    ]
                    server.write_saved_item(source_item)

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="schöne Welt",
                    expected_word="Walt",
                )
                local_updated = server.update_saved_item_transcript_word(
                    local_item["slug"],
                    line_id=1,
                    word_index=0,
                    replacement="schöne Welt",
                    expected_word="Walt",
                )

            line = updated["lines"][1]
            meanings = {meaning["word"]: meaning for meaning in line["speech_meanings"]}
            self.assertEqual(updated["lines"][0]["german"], "Hallo schöne Welt.")
            self.assertEqual(meanings["Gerne"]["token_index"], "3")
            self.assertEqual(
                meanings["Gerne"]["key"],
                server.speech_meaning_storage_key(2, "3", "Gerne", "Gerne hier."),
            )
            self.assertEqual(meanings["hier"]["token_index"], "1")
            local_meaning = local_updated["lines"][1]["speech_meanings"][0]
            self.assertEqual(local_updated["lines"][0]["german"], "schöne Welt.")
            self.assertEqual(local_meaning["word"], "zwei")
            self.assertEqual(local_meaning["token_index"], "1")
            self.assertEqual(
                local_meaning["key"],
                server.speech_meaning_storage_key(2, "1", "zwei", "eins zwei drei."),
            )

            for corrected in (updated, local_updated):
                later_line = corrected["lines"][1]
                expected = {
                    meaning["word"]: (meaning["token_index"], meaning["key"])
                    for meaning in later_line["speech_meanings"]
                }
                actual = {
                    mark["word"]: (mark["token_index"], mark["key"])
                    for mark in later_line["speech_marks"]
                }
                self.assertEqual(actual, expected)

    def test_server_transcript_word_update_uses_token_position_for_repeated_contexts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                later_item = server.write_saved_item({
                    "slug": "yt-repeated-later-demo",
                    "title": "YouTube Repeated Later Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Walt. Hallo Walt.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "0", "Hallo", "Hallo Walt."),
                                    "token_index": "0",
                                    "occurrence_index": "0",
                                    "word": "Hallo",
                                    "surface_word": "Hallo",
                                    "context": "Hallo Walt.",
                                    "lemma": "Hallo",
                                    "meaning_markdown": "First hello.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "2", "Hallo", "Hallo Walt."),
                                    "token_index": "2",
                                    "occurrence_index": "1",
                                    "word": "Hallo",
                                    "surface_word": "Hallo",
                                    "context": "Hallo Walt.",
                                    "lemma": "Hallo",
                                    "meaning_markdown": "Second hello.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "3", "Walt", "Hallo Walt."),
                                    "token_index": "3",
                                    "occurrence_index": "1",
                                    "word": "Walt",
                                    "surface_word": "Walt",
                                    "context": "Hallo Walt.",
                                    "lemma": "Walt",
                                    "meaning_markdown": "Old word.",
                                },
                            ],
                        }
                    ],
                })
                first_item = server.write_saved_item({
                    "slug": "yt-repeated-first-demo",
                    "title": "YouTube Repeated First Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Walt. Hallo Walt.",
                            "english": "",
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "0", "Hallo", "Hallo Walt."),
                                    "token_index": "0",
                                    "occurrence_index": "0",
                                    "word": "Hallo",
                                    "surface_word": "Hallo",
                                    "context": "Hallo Walt.",
                                    "lemma": "Hallo",
                                    "meaning_markdown": "First hello.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "2", "Hallo", "Hallo Walt."),
                                    "token_index": "2",
                                    "occurrence_index": "1",
                                    "word": "Hallo",
                                    "surface_word": "Hallo",
                                    "context": "Hallo Walt.",
                                    "lemma": "Hallo",
                                    "meaning_markdown": "Second hello.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "1", "Walt", "Hallo Walt."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "Walt",
                                    "surface_word": "Walt",
                                    "context": "Hallo Walt.",
                                    "lemma": "Walt",
                                    "meaning_markdown": "Old word.",
                                },
                            ],
                        }
                    ],
                })

                later_updated = server.update_saved_item_transcript_word(
                    later_item["slug"],
                    line_id=1,
                    word_index=3,
                    replacement="Welt",
                    expected_word="Walt",
                )
                first_updated = server.update_saved_item_transcript_word(
                    first_item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="Welt",
                    expected_word="Walt",
                )

            later_meanings = {
                meaning["token_index"]: meaning
                for meaning in later_updated["lines"][0]["speech_meanings"]
            }
            self.assertEqual(later_updated["lines"][0]["german"], "Hallo Walt. Hallo Welt.")
            self.assertEqual(set(later_meanings), {"0", "2"})
            self.assertEqual(later_meanings["0"]["context"], "Hallo Walt.")
            self.assertEqual(later_meanings["2"]["context"], "Hallo Welt.")
            self.assertEqual(
                later_meanings["2"]["key"],
                server.speech_meaning_storage_key(1, "2", "Hallo", "Hallo Welt."),
            )

            first_meanings = {
                meaning["token_index"]: meaning
                for meaning in first_updated["lines"][0]["speech_meanings"]
            }
            self.assertEqual(first_updated["lines"][0]["german"], "Hallo Welt. Hallo Walt.")
            self.assertEqual(set(first_meanings), {"0", "2"})
            self.assertEqual(first_meanings["0"]["context"], "Hallo Welt.")
            self.assertEqual(first_meanings["2"]["context"], "Hallo Walt.")
            self.assertEqual(
                first_meanings["0"]["key"],
                server.speech_meaning_storage_key(1, "0", "Hallo", "Hallo Welt."),
            )

    def test_server_transcript_word_update_allows_split_without_changing_timestamps(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-split-demo",
                    "title": "YouTube Split Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Walt bleibt.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "Hallo", "start": 4.0, "end": 5.0},
                                {"word_index": 1, "word": "Walt", "start": 5.0, "end": 6.0},
                                {"word_index": 2, "word": "bleibt", "start": 6.0, "end": 7.0},
                            ],
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "2", "bleibt", "Hallo Walt bleibt."),
                                    "token_index": "2",
                                    "occurrence_index": "0",
                                    "word": "bleibt",
                                    "surface_word": "bleibt",
                                    "context": "Hallo Walt bleibt.",
                                    "lemma": "bleiben",
                                    "meaning_markdown": "Remains.",
                                },
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="schöne Welt",
                    expected_word="Walt",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "Hallo schöne Welt bleibt.")
            self.assertEqual(
                [(item["word_index"], item["word"], item["start"], item["end"]) for item in line["word_timings"]],
                [(0, "Hallo", 4.0, 5.0), (1, "schöne", 5.0, 6.0), (3, "bleibt", 6.0, 7.0)],
            )
            self.assertEqual(line["speech_meanings"][0]["token_index"], "3")
            self.assertEqual(line["speech_meanings"][0]["context"], "Hallo schöne Welt bleibt.")
            self.assertEqual(
                line["speech_meanings"][0]["key"],
                server.speech_meaning_storage_key(1, "3", "bleibt", "Hallo schöne Welt bleibt."),
            )

    def test_server_transcript_word_update_allows_delete_and_punctuation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                delete_item = server.write_saved_item({
                    "slug": "yt-delete-demo",
                    "title": "YouTube Delete Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Walt, bleibt.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "Hallo", "start": 0.0, "end": 1.0},
                                {"word_index": 1, "word": "Walt", "start": 1.0, "end": 2.0},
                                {"word_index": 2, "word": "bleibt", "start": 2.0, "end": 3.0},
                            ],
                        }
                    ],
                })
                first_word_delete_item = server.write_saved_item({
                    "slug": "yt-first-word-delete-demo",
                    "title": "YouTube First Word Delete Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Walt, bleibt.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "Walt", "start": 0.0, "end": 1.0},
                                {"word_index": 1, "word": "bleibt", "start": 1.0, "end": 2.0},
                            ],
                        }
                    ],
                })
                punctuation_item = server.write_saved_item({
                    "slug": "yt-punctuation-demo",
                    "title": "YouTube Punctuation Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "Hallo Welt.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "Hallo", "start": 0.0, "end": 1.0},
                                {"word_index": 1, "word": "Welt", "start": 1.0, "end": 2.0},
                            ],
                        }
                    ],
                })

                deleted = server.update_saved_item_transcript_word(
                    delete_item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="",
                    expected_word="Walt",
                )
                first_word_deleted = server.update_saved_item_transcript_word(
                    first_word_delete_item["slug"],
                    line_id=1,
                    word_index=0,
                    replacement="",
                    expected_word="Walt",
                )
                punctuated = server.update_saved_item_transcript_word(
                    punctuation_item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="Welt!",
                    expected_word="Welt",
                )

            delete_line = deleted["lines"][0]
            self.assertEqual(delete_line["german"], "Hallo, bleibt.")
            self.assertEqual(
                [(item["word_index"], item["word"], item["start"], item["end"]) for item in delete_line["word_timings"]],
                [(0, "Hallo", 0.0, 1.0), (1, "bleibt", 2.0, 3.0)],
            )
            first_word_delete_line = first_word_deleted["lines"][0]
            self.assertEqual(first_word_delete_line["german"], "bleibt.")
            self.assertEqual(
                [(item["word_index"], item["word"], item["start"], item["end"]) for item in first_word_delete_line["word_timings"]],
                [(0, "bleibt", 1.0, 2.0)],
            )
            punctuation_line = punctuated["lines"][0]
            self.assertEqual(punctuation_line["german"], "Hallo Welt!")
            self.assertEqual(punctuation_line["word_timings"][1]["word"], "Welt")
            self.assertEqual(punctuation_line["word_timings"][1]["start"], 1.0)
            self.assertEqual(punctuation_line["word_timings"][1]["end"], 2.0)

    def test_server_transcript_word_update_can_remove_comma_between_split_words(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-comma-demo",
                    "title": "YouTube Comma Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "nicht, gerne hier.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "nicht", "start": 1.0, "end": 2.0},
                                {"word_index": 2, "word": "hier", "start": 2.0, "end": 3.0},
                            ],
                            "speech_meanings": [
                                {
                                    "key": server.speech_meaning_storage_key(1, "0", "nicht", "nicht, gerne hier."),
                                    "token_index": "0",
                                    "occurrence_index": "0",
                                    "word": "nicht",
                                    "surface_word": "nicht",
                                    "context": "nicht, gerne hier.",
                                    "lemma": "nicht",
                                    "meaning_markdown": "Not.",
                                },
                                {
                                    "key": server.speech_meaning_storage_key(1, "1", "gerne", "nicht, gerne hier."),
                                    "token_index": "1",
                                    "occurrence_index": "0",
                                    "word": "gerne",
                                    "surface_word": "gerne",
                                    "context": "nicht, gerne hier.",
                                    "lemma": "gern",
                                    "meaning_markdown": "Gladly.",
                                },
                            ],
                        }
                    ],
                })
                same_word_item = server.write_saved_item({
                    "slug": "yt-same-word-comma-demo",
                    "title": "YouTube Same Word Comma Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "mit, dir",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "mit", "start": 1.0, "end": 2.0},
                                {"word_index": 1, "word": "dir", "start": 2.0, "end": 3.0},
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=0,
                    replacement="nicht gerne",
                    expected_word="nicht",
                )
                same_word_updated = server.update_saved_item_transcript_word(
                    same_word_item["slug"],
                    line_id=1,
                    word_index=0,
                    replacement="mit",
                    expected_word="mit",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "nicht gerne hier.")
            self.assertEqual(
                [(item["word_index"], item["word"], item["start"], item["end"]) for item in line["word_timings"]],
                [(0, "nicht", 1.0, 2.0), (2, "hier", 2.0, 3.0)],
            )
            meanings = {meaning["word"]: meaning for meaning in line["speech_meanings"]}
            self.assertEqual(set(meanings), {"nicht", "gerne"})
            self.assertEqual(meanings["nicht"]["context"], "nicht gerne hier.")
            self.assertEqual(meanings["gerne"]["context"], "nicht gerne hier.")
            self.assertEqual(meanings["nicht"]["token_index"], "0")
            self.assertEqual(meanings["gerne"]["token_index"], "1")
            same_word_line = same_word_updated["lines"][0]
            self.assertEqual(same_word_line["german"], "mit dir")
            self.assertEqual(
                [(item["word_index"], item["word"], item["start"], item["end"]) for item in same_word_line["word_timings"]],
                [(0, "mit", 1.0, 2.0), (1, "dir", 2.0, 3.0)],
            )

    def test_server_transcript_word_update_rejects_unsafe_edits(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                youtube_item = server.write_saved_item({
                    "slug": "yt-demo",
                    "title": "YouTube Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [{"id": 1, "german": "Hallo Walt.", "english": ""}],
                })
                manual_item = server.write_saved_item({
                    "slug": "manual-demo",
                    "title": "Manual Demo",
                    "source_type": "speech",
                    "lines": [{"id": 1, "german": "Hallo Walt.", "english": ""}],
                })
                source_only_item = server.write_saved_item({
                    "slug": "source-only-youtube-demo",
                    "title": "Source Only YouTube Demo",
                    "source_type": "speech",
                    "source": "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                    "lines": [{"id": 1, "german": "Hallo Walt.", "english": ""}],
                })

                with self.assertRaisesRegex(RuntimeError, "changed"):
                    server.update_saved_item_transcript_word(
                        youtube_item["slug"],
                        line_id=1,
                        word_index=1,
                        replacement="Welt",
                        expected_word="Falsch",
                    )

                with self.assertRaisesRegex(RuntimeError, "Only timed imported transcripts"):
                    server.update_saved_item_transcript_word(
                        manual_item["slug"],
                        line_id=1,
                        word_index=1,
                        replacement="Welt",
                    )

                # A YouTube link pasted as the source does not make a text an import.
                with self.assertRaisesRegex(RuntimeError, "Only timed imported transcripts"):
                    server.update_saved_item_transcript_word(
                        source_only_item["slug"],
                        line_id=1,
                        word_index=1,
                        replacement="Welt",
                        expected_word="Walt",
                    )

    def test_server_transcript_word_update_uses_youtube_token_boundaries(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_dir = Path(tmpdir) / "library"

            with mock.patch.object(server, "LIBRARY_DIR", library_dir):
                item = server.write_saved_item({
                    "slug": "yt-token-demo",
                    "title": "YouTube Token Demo",
                    "source_type": "speech",
                    "source_kind": "youtube",
                    "youtube_video_id": "nGFZAe2az9Q",
                    "lines": [
                        {
                            "id": 1,
                            "german": "E-Mail kostet 10:30.",
                            "english": "",
                            "word_timings": [
                                {"word_index": 0, "word": "E-Mail", "start": 1.0, "end": 2.0},
                                {"word_index": 1, "word": "kostet", "start": 2.0, "end": 3.0},
                                {"word_index": 2, "word": "10:30", "start": 3.0, "end": 4.0},
                            ],
                        }
                    ],
                })

                updated = server.update_saved_item_transcript_word(
                    item["slug"],
                    line_id=1,
                    word_index=1,
                    replacement="dauert",
                    expected_word="kostet",
                )

            line = updated["lines"][0]
            self.assertEqual(line["german"], "E-Mail dauert 10:30.")
            self.assertEqual(line["word_timings"][0]["word"], "E-Mail")
            self.assertEqual(line["word_timings"][1]["word"], "dauert")

    def test_normalizes_and_deduplicates_tags(self):
        self.assertEqual(
            library.normalize_library_tags(" News, Grammar\nnews "),
            ["News", "Grammar"],
        )
        self.assertEqual(library.library_tag_key("  German News! "), "germannews")

    def test_builds_and_applies_tag_catalog(self):
        catalog = library.build_library_tag_catalog(
            [
                {"tags": ["Perfekt", "News"]},
                {"tags": ["perfekt", "Story"]},
            ]
        )

        self.assertEqual(catalog, {"perfekt": "Perfekt", "news": "News", "story": "Story"})
        self.assertEqual(
            library.canonicalize_library_tags(["perfekt", "story", "New Tag"], catalog=catalog),
            ["Perfekt", "Story", "New Tag"],
        )

    def test_merges_legacy_library_tags(self):
        self.assertEqual(
            library.merge_library_tags(
                tags=["Saved"],
                topics="saved, Practice",
                format_key="conversation",
            ),
            ["Saved", "saved, Practice", "Conversation"],
        )
        self.assertEqual(library.legacy_library_tag(format_label="Other", legacy_type="news"), "News")

    def test_server_keeps_tag_helper_compatibility_wrappers(self):
        self.assertIs(server.LIBRARY_FORMAT_LABELS, library.LIBRARY_FORMAT_LABELS)
        self.assertEqual(server.normalize_library_tags("News, news"), ["News"])
        self.assertEqual(server.merge_library_tags(format_key="story"), ["Story"])

    def test_validates_saved_delete_slug(self):
        self.assertEqual(library.validated_saved_delete_slug(" demo "), "demo")

        with self.assertRaisesRegex(RuntimeError, "Choose a saved practice"):
            library.validated_saved_delete_slug("")
        with self.assertRaisesRegex(RuntimeError, "slug is invalid"):
            library.validated_saved_delete_slug("../demo")

    def test_coerces_default_values(self):
        self.assertEqual(library.coerce_non_negative_int_default("4.6"), 5)
        self.assertEqual(library.coerce_non_negative_int_default("-3"), 0)
        self.assertEqual(library.coerce_non_negative_int_default("nope", default=7), 7)

        self.assertTrue(library.coerce_bool_default("yes"))
        self.assertFalse(library.coerce_bool_default("off", default=True))
        self.assertTrue(library.coerce_bool_default("unknown", default=True))

    def test_counts_saved_item_words_from_german_lines(self):
        self.assertEqual(library.count_german_words("Hallo, Welt! Läuft's gut?"), 4)
        self.assertEqual(
            library.saved_item_word_count([
                {"german": "Der Hund schläft."},
                {"german": "Anna: Bitte komm morgen."},
                {"english": "Ignored"},
            ]),
            7,
        )

    def test_normalizes_secondary_voice_with_explicit_dependencies(self):
        voices = ["alloy", "echo", "shimmer"]

        self.assertEqual(
            library.normalize_secondary_voice_name("echo", primary_voice="alloy", supported_voice_options=voices),
            "echo",
        )
        self.assertEqual(
            library.normalize_secondary_voice_name("alloy", primary_voice="alloy", supported_voice_options=voices),
            "echo",
        )
        self.assertEqual(
            library.normalize_secondary_voice_name("unknown", primary_voice="echo", supported_voice_options=voices),
            "alloy",
        )

    def test_builds_saved_item_content_fallback(self):
        lines = [
            {"german": " Hallo   Welt ", "speaker_name": "Anna"},
            "not-a-line",
            {"german": "  "},
            {"german": "Bis bald", "speaker_name": "Ben"},
        ]

        self.assertEqual(
            library.saved_item_content_fallback(lines, conversation_enabled=True),
            "Anna: Hallo Welt\nBen: Bis bald",
        )
        self.assertEqual(
            library.saved_item_content_fallback(lines, conversation_enabled=False),
            "Hallo Welt\nBis bald",
        )

    def test_saved_item_content_fallback_preserves_speech_newlines(self):
        lines = [{"german": "Zeile eins\r\nZeile zwei", "speaker_name": "Anna"}]

        self.assertEqual(
            library.saved_item_content_fallback(lines, source_type="speech", conversation_enabled=True),
            "Anna: Zeile eins\nZeile zwei",
        )

    def test_normalizes_saved_item_lines_with_explicit_callbacks(self):
        lines = [
            "not-a-line",
            {
                "id": "2.6",
                "german": " Das Haus ",
                "english": " The house ",
                "audio_url": " /library/demo/audio/001.mp3 ",
                "voice": "echo",
                "speaker_slot": "1",
                "speaker_name": " Anna ",
                "staged_audio_path": " /tmp/demo.mp3 ",
                "note_markdown": " Note\r\ntext ",
                "speech_meanings": [{"raw": True}],
            },
        ]

        normalized = library.normalize_saved_item_lines(
            lines,
            normalize_voice_name_fn=lambda voice: f"voice:{voice}",
            normalize_line_speech_meanings_fn=lambda items: [{"key": "meaning"}] if items else [],
        )

        self.assertEqual(len(normalized), 1)
        self.assertEqual(normalized[0]["id"], 3)
        self.assertEqual(normalized[0]["german"], "Das Haus")
        self.assertEqual(normalized[0]["english"], "The house")
        self.assertEqual(normalized[0]["audio_url"], "/library/demo/audio/001.mp3")
        self.assertEqual(normalized[0]["voice"], "voice:echo")
        self.assertEqual(normalized[0]["speaker_slot"], 1)
        self.assertEqual(normalized[0]["speaker_name"], "Anna")
        self.assertEqual(normalized[0]["staged_audio_path"], "/tmp/demo.mp3")
        self.assertEqual(normalized[0]["note_markdown"], "Note\ntext")
        self.assertEqual(normalized[0]["speech_meanings"], [{"key": "meaning"}])

    def test_normalizes_saved_item_lines_preserves_speech_format(self):
        normalized = library.normalize_saved_item_lines(
            [{"german": "Zeile eins\r\nZeile zwei"}],
            preserve_german_format=True,
            normalize_voice_name_fn=lambda voice: voice or "default",
        )

        self.assertEqual(normalized[0]["german"], "Zeile eins\nZeile zwei")

    def test_normalizes_saved_item_line_translation_lists(self):
        normalized = library.normalize_saved_item_lines(
            [
                {
                    "german": "Der Koffer ist neu.",
                    "english": [
                        "The suitcase is new.",
                        "I am taking the suitcase.",
                    ],
                },
                {
                    "german": "Ich fahre mit dem Koffer.",
                    "english": "['I travel with the suitcase.']",
                },
            ],
            normalize_voice_name_fn=lambda voice: voice or "default",
        )

        self.assertEqual(
            [line["english"] for line in normalized],
            [
                "The suitcase is new. I am taking the suitcase.",
                "I travel with the suitcase.",
            ],
        )

    def test_normalizes_line_speech_meanings_with_explicit_dependencies(self):
        meanings = library.normalize_line_speech_meanings(
            [
                {
                    "key": "older",
                    "token_index": 1,
                    "occurrence_index": 0,
                    "word": " Häuser ",
                    "surface_word": "",
                    "context": " Ich sehe Häuser. ",
                    "meaning_markdown": " **Lemma:** Haus ",
                    "updated_at": "2024-01-01T00:00:00+00:00",
                },
                {
                    "key": "newer",
                    "context": "Das ist neu.",
                    "meaning_markdown": "New meaning",
                },
                {
                    "key": "OLDER",
                    "context": "Duplicate should be skipped.",
                    "meaning_markdown": "Duplicate meaning",
                    "updated_at": "2025-01-01T00:00:00+00:00",
                },
                {"key": "missing-context", "meaning_markdown": "Skip"},
                "not-a-meaning",
            ],
            normalize_vocab_lemma_fn=lambda value: "",
            lemma_from_meaning_markdown_fn=lambda markdown: "haus",
            clean_response_copy_fn=lambda value: str(value or "").strip(),
            utc_now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
        )

        self.assertEqual([item["key"] for item in meanings], ["newer", "older"])
        self.assertEqual(meanings[0]["updated_at"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(meanings[1]["surface_word"], "Häuser")
        self.assertEqual(meanings[1]["word"], "Häuser")
        self.assertEqual(meanings[1]["lemma"], "haus")

    def test_normalizes_saved_item_scalar_metadata_with_explicit_dependencies(self):
        metadata = library.normalize_saved_item_scalar_metadata(
            {
                "title": " Dialog title ",
                "source_type": " speech ",
                "source": " imported ",
                "voice": "echo",
                "secondary_voice": "shimmer",
                "conversation_enabled": "yes",
                "favorite": "on",
                "prompt": " Speak clearly ",
                "last_practiced_at": " yesterday ",
                "practice_count": "2.6",
                "practice_seconds": "89.5",
                "content": " Zeile eins\r\nZeile zwei ",
            },
            now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            normalize_voice_name_fn=lambda voice: f"voice:{voice}",
            normalize_secondary_voice_name_fn=lambda secondary, primary: f"secondary:{secondary}:{primary}",
            resolve_voice_instructions_fn=lambda prompt: f"prompt:{prompt}",
        )

        self.assertEqual(metadata["slug"], "dialog-title")
        self.assertEqual(metadata["title"], "Dialog title")
        self.assertEqual(metadata["source_type"], "speech")
        self.assertEqual(metadata["source"], "imported")
        self.assertTrue(metadata["favorite"])
        self.assertEqual(metadata["voice"], "voice:echo")
        self.assertEqual(metadata["secondary_voice"], "secondary:shimmer:voice:echo")
        self.assertTrue(metadata["conversation_enabled"])
        self.assertEqual(metadata["prompt"], "prompt: Speak clearly ")
        self.assertEqual(metadata["created_at"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(metadata["updated_at"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(metadata["last_practiced_at"], "yesterday")
        self.assertEqual(metadata["practice_count"], 3)
        self.assertEqual(metadata["practice_seconds"], 90)
        self.assertEqual(metadata["content"], "Zeile eins\nZeile zwei")

    def test_normalizes_saved_item_with_explicit_dependencies(self):
        item = library.normalize_saved_item(
            {
                "title": " Dialog title ",
                "source_type": " speech ",
                "audio_provider": " thorsten_libretranslate ",
                "voice": "echo",
                "secondary_voice": "shimmer",
                "conversation_enabled": "yes",
                "tags": ["Saved"],
                "topics": ["practice", "Saved"],
                "format_key": "conversation",
                "lines": [
                    {
                        "german": " Hallo ",
                        "voice": "echo",
                        "speaker_name": " Anna ",
                        "speech_meanings": [{"raw": True}],
                    }
                ],
            },
            tag_catalog={"saved": "Saved", "practice": "Practice", "conversation": "Conversation"},
            now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            normalize_voice_name_fn=lambda voice: f"voice:{voice}",
            normalize_secondary_voice_name_fn=lambda secondary, primary: f"secondary:{secondary}:{primary}",
            resolve_voice_instructions_fn=lambda prompt: f"prompt:{prompt}",
            normalize_line_speech_meanings_fn=lambda items: [{"key": "meaning"}] if items else [],
        )

        self.assertEqual(item["slug"], "dialog-title")
        self.assertEqual(item["tags"], ["Saved", "Practice", "Conversation"])
        self.assertEqual(item["audio_provider"], "thorsten_libretranslate")
        self.assertEqual(item["voice"], "voice:echo")
        self.assertEqual(item["secondary_voice"], "secondary:shimmer:voice:echo")
        self.assertEqual(item["practice_seconds"], 0)
        self.assertEqual(item["word_count"], 1)
        self.assertEqual(item["prompt"], "prompt:None")
        self.assertEqual(item["created_at"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(item["content"], "Anna: Hallo")
        self.assertEqual(item["lines"][0]["voice"], "voice:echo")
        self.assertEqual(item["lines"][0]["speech_meanings"], [{"key": "meaning"}])

    def test_server_keeps_saved_item_dependency_helper_wrappers(self):
        self.assertEqual(server.validated_saved_delete_slug(" demo "), "demo")
        self.assertEqual(server.coerce_non_negative_int_default("2.2"), 2)
        self.assertTrue(server.coerce_bool_default(1))

    def test_server_keeps_secondary_voice_wrapper_patch_points(self):
        with (
            mock.patch.object(server, "SUPPORTED_VOICE_OPTIONS", ["alpha", "beta"]),
            mock.patch.object(server, "DEFAULT_VOICE_NAME", "alpha"),
        ):
            self.assertEqual(server.normalize_secondary_voice_name("alpha", primary_voice="alpha"), "beta")

    def test_server_keeps_saved_item_line_wrapper_dependencies(self):
        with (
            mock.patch.object(server, "normalize_voice_name", side_effect=lambda voice: f"server:{voice}"),
            mock.patch.object(
                server,
                "normalize_line_speech_meanings",
                return_value=[{"key": "server-meaning"}],
            ),
        ):
            normalized = server.normalize_saved_item_lines(
                [{"german": "Hallo", "voice": "echo", "speech_meanings": [{"raw": True}]}]
            )

        self.assertEqual(normalized[0]["voice"], "server:echo")
        self.assertEqual(normalized[0]["speech_meanings"], [{"key": "server-meaning"}])

    def test_server_preserves_saved_thorsten_voices_outside_active_options(self):
        with mock.patch.object(server, "THORSTEN_VOICE_OPTIONS", ["thorsten-medium"]):
            item = server.normalize_saved_item(
                {
                    "title": "Thorsten Saved",
                    "voice": "thorsten-high",
                    "lines": [
                        {
                            "german": "Hallo.",
                            "english": "Hello.",
                            "voice": "thorsten-high",
                        }
                    ],
                }
            )

        self.assertEqual(item["voice"], "thorsten-high")
        self.assertEqual(item["lines"][0]["voice"], "thorsten-high")

    def test_server_generation_keeps_builtin_thorsten_voice_outside_active_options(self):
        with mock.patch.object(server, "THORSTEN_VOICE_OPTIONS", ["thorsten-medium"]):
            self.assertEqual(server.normalize_thorsten_voice_name("thorsten-high"), "thorsten-high")

    def test_server_keeps_speech_meaning_wrapper_dependencies(self):
        with (
            mock.patch.object(server, "normalize_vocab_lemma", return_value=""),
            mock.patch.object(server, "lemma_from_meaning_markdown", return_value="server-lemma"),
            mock.patch.object(server, "clean_response_copy", return_value=""),
            mock.patch.object(server, "utc_now_iso", return_value="server-now"),
        ):
            meanings = server.normalize_line_speech_meanings(
                [
                    {
                        "key": "meaning",
                        "context": "Ein Kontext.",
                        "meaning_markdown": "Markdown",
                    }
                ]
            )

        self.assertEqual(meanings[0]["lemma"], "server-lemma")
        self.assertEqual(meanings[0]["updated_at"], "server-now")

    def test_server_normalize_saved_item_uses_scalar_metadata_dependencies(self):
        with (
            mock.patch.object(server, "utc_now_iso", return_value="server-now"),
            mock.patch.object(server, "normalize_voice_name", side_effect=lambda voice: f"server:{voice}"),
            mock.patch.object(
                server,
                "normalize_secondary_voice_name",
                side_effect=lambda secondary, primary: f"secondary:{secondary}:{primary}",
            ),
            mock.patch.object(server, "resolve_voice_instructions", side_effect=lambda prompt: f"prompt:{prompt}"),
        ):
            item = server.normalize_saved_item(
                {
                    "title": "Dialog",
                    "voice": "alloy",
                    "secondary_voice": "echo",
                    "conversation_enabled": True,
                    "lines": [],
                }
            )

        self.assertEqual(item["voice"], "server:alloy")
        self.assertEqual(item["secondary_voice"], "secondary:echo:server:alloy")
        self.assertEqual(item["prompt"], "prompt:None")
        self.assertEqual(item["created_at"], "server-now")

    def test_server_normalize_saved_item_uses_content_fallback(self):
        item = server.normalize_saved_item(
            {
                "title": "Dialog",
                "conversation_enabled": True,
                "lines": [
                    {"german": "Guten Morgen", "speaker_name": "Anna"},
                    {"german": "Guten Morgen", "speaker_name": "Ben"},
                ],
            }
        )

        self.assertEqual(item["content"], "Anna: Guten Morgen\nBen: Guten Morgen")


    def test_saved_items_keep_a_voice_that_is_no_longer_offered(self):
        item = server.normalize_saved_item({
            "slug": "alt", "title": "Alt", "voice": "onyx", "secondary_voice": "nova", "conversation_enabled": True,
            "speaker_voices": [{"name": "Tom", "voice": "onyx"}, {"name": "Mia", "voice": "nova"}],
            "lines": [{"id": 1, "german": "Hallo.", "voice": "nova", "audio_url": "/library/alt/audio/001.mp3"}],
        })
        self.assertEqual((item["voice"], item["secondary_voice"], item["lines"][0]["voice"]), ("onyx", "nova", "nova"))
        self.assertEqual([speaker["voice"] for speaker in item["speaker_voices"]], ["onyx", "nova"])
        self.assertNotIn("nova", server.SUPPORTED_VOICE_OPTIONS)


if __name__ == "__main__":
    unittest.main()
