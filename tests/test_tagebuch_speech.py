import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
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

    def test_failed_audio_replacement_keeps_the_old_recording_and_text(self):
        item = server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.")
        folder = server.saved_item_dir(item["slug"])

        def contents():
            return {p.name: p.read_bytes() for p in folder.rglob("*") if p.is_file()}

        original = contents()
        with (
            mock.patch.object(server, "request_thorsten_audio", return_value=b"new audio"),
            mock.patch.object(server, "write_file_atomic", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            server.create_tagebuch_speech_item("2026-09-26", "Neu.")
        self.assertEqual(contents(), original)
        changed = server.create_tagebuch_speech_item("2026-09-26", "Neu.")
        self.assertEqual(len(contents()), 2)
        rewritten = server.write_saved_item(server.load_saved_item(item["slug"]))
        self.assertEqual(rewritten["lines"][0]["audio_url"], changed["lines"][0]["audio_url"])
        self.assertTrue(server.audio_storage_path_from_url(changed["lines"][0]["audio_url"]).is_file())

    def test_failed_first_audio_save_can_be_retried(self):
        with mock.patch.object(server, "write_file_atomic", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                server.create_tagebuch_speech_item("2026-09-26", "Neu.")
        self.assertTrue(server.create_tagebuch_speech_item("2026-09-26", "Neu.")["has_audio"])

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

    def test_same_day_attempts_have_separate_audio(self):
        keys = ["2026-09-26-" + char * 16 for char in "ab"]
        for key in keys:
            server.save_tagebuch_entry({"id": key, "date": "2026-09-26", "entry_text": "Gut."})
            item = server.create_tagebuch_speech_item(key, "Gut.")
            self.assertEqual(item["tagebuch_date"], key)
        server.delete_tagebuch_entry(keys[0])
        self.assertFalse((self.library_dir / ("tagebuch-" + keys[0])).exists())
        self.assertTrue((self.library_dir / ("tagebuch-" + keys[1]) / "item.json").exists())

    def test_deleting_diary_audio_takes_the_item_lock_before_the_library_lock(self):
        server.create_tagebuch_speech_item("2026-09-26", "Ich habe gekocht.")
        # A transcript correction holds the item lock and then saves playback progress under the
        # library lock; the diary delete must queue for the item lock without holding the library lock.
        with ThreadPoolExecutor(max_workers=1) as pool:
            with server.SAVED_ITEM_UPDATE_LOCK:
                deleting = pool.submit(server.delete_tagebuch_speech_item, "2026-09-26")
                self.assertFalse(deleting.done())
                library_free = server.LIBRARY_LOCK.acquire(timeout=1)
                if library_free:
                    server.LIBRARY_LOCK.release()
            self.assertTrue(library_free)
            deleting.result(timeout=5)
        self.assertFalse((self.library_dir / "tagebuch-2026-09-26").exists())

    def test_hidden_titles_do_not_suffix_library_titles(self):
        server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        payload = json.loads((self.library_dir / "tagebuch-2026-09-26" / "item.json").read_text(encoding="utf-8"))

        title, _slug = server.allocate_saved_item_identity(payload["title"])
        self.assertEqual(title, payload["title"])

    def test_unrelated_library_item_is_not_reused_replaced_or_deleted(self):
        item = server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        path = server.saved_item_path(item["slug"])
        payload = json.loads(path.read_text())
        del payload["tagebuch_date"]
        path.write_text(json.dumps(payload))
        before = {p.relative_to(path.parent): p.read_bytes() for p in path.parent.rglob("*") if p.is_file()}
        for text in ("Gut.", "Anderer Text."):
            with self.assertRaisesRegex(ValueError, "another library item"):
                server.create_tagebuch_speech_item("2026-09-26", text)
        server.delete_tagebuch_entry("2026-09-26")
        after = {p.relative_to(path.parent): p.read_bytes() for p in path.parent.rglob("*") if p.is_file()}
        self.assertEqual(after, before)

    def test_unowned_or_invalid_audio_paths_are_preserved(self):
        path = server.saved_item_path("tagebuch-2026-09-26")
        path.parent.mkdir()
        for body in (None, "invalid json", "[]", '{"tagebuch_date": "2026-09-25"}'):
            with self.subTest(body=body):
                if body is not None:
                    path.write_text(body)
                with self.assertRaisesRegex(ValueError, "another library item"):
                    server.create_tagebuch_speech_item("2026-09-26", "Gut.")
                server.delete_tagebuch_entry("2026-09-26")
                self.assertTrue(path.parent.exists())
                if body is not None:
                    self.assertEqual(path.read_text(), body)

    def test_library_collision_created_during_synthesis_is_preserved(self):
        def audio(*args, **kwargs):
            server.create_speech_text_item("Tagebuch 2026-09-26", "Library text.")
            return b"RIFF-fake-wav"

        with mock.patch.object(server, "request_thorsten_audio", audio):
            with self.assertRaisesRegex(ValueError, "another library item"):
                server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        self.assertEqual(server.load_saved_item("tagebuch-2026-09-26")["content"], "Library text.")
        self.assertEqual(list(self.cache_dir.iterdir()), [])

    def test_delete_cancels_in_flight_synthesis_without_waiting_for_it(self):
        for existing_audio in (False, True):
            with self.subTest(existing_audio=existing_audio):
                server.save_tagebuch_entry({"date": "2026-09-26", "entry_text": "Gut."})
                if existing_audio:
                    server.create_tagebuch_speech_item("2026-09-26", "Gut.")
                started, release = Event(), Event()

                def audio(*args, **kwargs):
                    started.set()
                    if not release.wait(5):
                        raise RuntimeError("Timed out waiting for test")
                    return b"RIFF-fake-wav"

                with mock.patch.object(server, "request_thorsten_audio", audio), ThreadPoolExecutor() as pool:
                    generation = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Neu.")
                    try:
                        self.assertTrue(started.wait(5))
                        self.assertTrue(pool.submit(server.delete_tagebuch_entry, "2026-09-26").result(timeout=2))
                    finally:
                        release.set()
                    with self.assertRaisesRegex(ValueError, "cancelled"):
                        generation.result(timeout=5)
                self.assertIsNone(server.load_tagebuch_entry("2026-09-26"))
                self.assertFalse(server.saved_item_dir("tagebuch-2026-09-26").exists())
                self.assertEqual(list(self.cache_dir.iterdir()), [])
                self.assertEqual(server.TAGEBUCH_SPEECH_GENERATIONS, {})


if __name__ == "__main__":
    unittest.main()
