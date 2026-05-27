import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import library


class LibraryModuleTests(unittest.TestCase):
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
        self.assertEqual(library.saved_item_audio_filename(7), "007.mp3")
        self.assertEqual(library.saved_item_audio_filename(7, speech_format="wav"), "007.wav")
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
        voices = ["alloy", "echo", "nova"]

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
                "secondary_voice": "nova",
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
        self.assertEqual(metadata["secondary_voice"], "secondary:nova:voice:echo")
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
                "voice": "echo",
                "secondary_voice": "nova",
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
        self.assertEqual(item["voice"], "voice:echo")
        self.assertEqual(item["secondary_voice"], "secondary:nova:voice:echo")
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


if __name__ == "__main__":
    unittest.main()
