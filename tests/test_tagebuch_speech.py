import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server


class TagebuchSpeechTests(unittest.TestCase):
    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        root = Path(self._temp_dir.name)
        self.library_dir = root / "library"
        self.cache_dir = root / "cache"
        self.tagebuch_dir = root / "tagebuch"
        for path in (self.library_dir, self.cache_dir, self.tagebuch_dir):
            path.mkdir(parents=True)

        self.ready_voices = {"thorsten-medium"}
        self.audio_requests = []
        self.patchers = [
            mock.patch.object(server, "LIBRARY_DIR", self.library_dir),
            mock.patch.object(server, "CACHE_DIR", self.cache_dir),
            mock.patch.object(server, "TAGEBUCH_ENTRIES_DIR", self.tagebuch_dir),
            mock.patch.object(server, "THORSTEN_VOICE_OPTIONS", ["thorsten-low", "thorsten-medium", "thorsten-high"]),
            mock.patch.object(server, "DEFAULT_THORSTEN_VOICE_NAME", "thorsten-medium"),
            mock.patch.object(
                server,
                "thorsten_model_status",
                lambda voice: {"voice": voice, "ready": voice in self.ready_voices},
            ),
            mock.patch.object(server, "request_thorsten_audio", self.fake_audio),
        ]
        for patcher in self.patchers:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.patchers):
            patcher.stop()
        self._temp_dir.cleanup()

    def fake_audio(self, text, voice=None, instructions=None):
        self.audio_requests.append((text, voice))
        return b"RIFF-fake-wav"

    def test_speech_item_has_audio_and_stays_out_of_the_library(self):
        item = server.create_tagebuch_speech_item("2026-09-26", "Ich habe gekocht. Dann habe ich gegessen.")

        self.assertEqual(item["slug"], "tagebuch-2026-09-26")
        self.assertEqual(item["tagebuch_date"], "2026-09-26")
        self.assertTrue(item["has_audio"])
        self.assertTrue(all(line["voice"] == "thorsten-medium" for line in item["lines"]))
        self.assertTrue(all(line["english"] == "" for line in item["lines"]))
        audio_files = list((self.library_dir / "tagebuch-2026-09-26" / "audio").iterdir())
        self.assertEqual(len(audio_files), len(item["lines"]))

        # The marker survives a rewrite, as practice logging does.
        reloaded = server.write_saved_item(server.load_saved_item("tagebuch-2026-09-26"))
        self.assertEqual(reloaded["tagebuch_date"], "2026-09-26")

        self.assertEqual(server.list_saved_items(), [])

    def test_same_text_and_voice_reuse_the_audio(self):
        server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.")
        requests_after_first = len(self.audio_requests)

        server.create_tagebuch_speech_item("2026-09-26", "Heute war es schön.")
        self.assertEqual(len(self.audio_requests), requests_after_first)

        changed = server.create_tagebuch_speech_item("2026-09-26", "Heute war ein schöner Tag.")
        self.assertGreater(len(self.audio_requests), requests_after_first)
        self.assertEqual(changed["content"], "Heute war ein schöner Tag.")

    def test_voice_is_the_one_asked_for_or_an_installed_one(self):
        self.ready_voices = {"thorsten-low", "thorsten-high"}
        self.assertEqual(server.ready_thorsten_voices(), ["thorsten-low", "thorsten-high"])

        # The default is not installed, so the first installed voice speaks.
        item = server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        self.assertEqual(item["lines"][0]["voice"], "thorsten-low")

        # Another voice replaces the audio even though the text is the same.
        item = server.create_tagebuch_speech_item("2026-09-26", "Gut.", voice="thorsten-high")
        self.assertEqual(item["lines"][0]["voice"], "thorsten-high")

        with self.assertRaisesRegex(ValueError, "Thorsten Medium is not installed"):
            server.create_tagebuch_speech_item("2026-09-26", "Gut.", voice="thorsten-medium")

    def test_no_installed_voice_is_explained(self):
        self.ready_voices = set()
        self.assertEqual(server.ready_thorsten_voices(), [])
        with self.assertRaisesRegex(ValueError, "No local voice is installed"):
            server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        self.assertFalse((self.library_dir / "tagebuch-2026-09-26").exists())

    def test_bad_input_is_a_value_error(self):
        with self.assertRaises(ValueError):
            server.create_tagebuch_speech_item("26.09.2026", "Gut.")
        with self.assertRaises(ValueError):
            server.create_tagebuch_speech_item("2026-09-26", "   ")

    def test_deleting_the_entry_deletes_its_audio(self):
        server.save_tagebuch_entry({"date": "2026-09-26", "entry_text": "Gut."})
        server.create_tagebuch_speech_item("2026-09-26", "Gut.")

        self.assertTrue(server.delete_tagebuch_entry("2026-09-26"))
        self.assertFalse((self.library_dir / "tagebuch-2026-09-26").exists())

    def test_hidden_titles_do_not_suffix_library_titles(self):
        server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        payload = json.loads((self.library_dir / "tagebuch-2026-09-26" / "item.json").read_text(encoding="utf-8"))

        title, _slug = server.allocate_saved_item_identity(payload["title"])
        self.assertEqual(title, payload["title"])


if __name__ == "__main__":
    unittest.main()
