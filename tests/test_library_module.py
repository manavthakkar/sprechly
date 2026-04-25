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
