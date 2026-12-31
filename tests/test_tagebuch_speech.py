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
                lambda voice: dict.fromkeys(("installed", "ready"), voice in self.ready_voices),
            ),
            mock.patch.object(server, "request_thorsten_audio", self.fake_audio),
            mock.patch.object(server, "supertonic_ready", return_value=False),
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

    def save_writing(self, text):
        server.save_tagebuch_entry({"date": "2026-09-26", "entry_text": "Gut.", "better_text": text})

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

    def test_an_openai_voice_needs_no_local_voice_and_is_reused(self):
        self.save_writing("Gut.")
        self.ready_voices = set()
        with mock.patch.object(server, "request_tts_audio", return_value=b"wav") as openai_audio:
            item = server.create_tagebuch_speech_item("2026-09-26", "Gut.", voice="shimmer")
            self.assertEqual(openai_audio.call_args.kwargs["voice"], "shimmer")
            # The same text and voice are not paid for twice.
            server.create_tagebuch_speech_item("2026-09-26", "Gut.", voice="shimmer")
            self.assertEqual(openai_audio.call_count, 1)

        self.assertEqual(item["lines"][0]["voice"], "shimmer")
        self.assertEqual(item["audio_provider"], "openai")
        self.assertTrue(item["lines"][0]["audio_url"].endswith(".wav"))
        self.assertEqual(self.audio_requests, [])

    def test_writing_reuses_legacy_sentences_alongside_new_wav_audio(self):
        date = "2026-09-26"
        self.save_writing("Eins. Zwei.")
        cache = server.tagebuch_speech_cache_dir(date)
        legacy = server.vocab_service.vocab_review_audio_cache_path("Eins.", "openai-shimmer", cache, "mp3")
        server.vocab_service.write_vocab_review_audio_cache(b"old mp3", legacy)
        with mock.patch.object(server, "request_tts_audio", return_value=b"new wav") as paid:
            item = server.create_tagebuch_speech_item(date, "Eins. Zwei.", "shimmer")
        paid.assert_called_once_with("Zwei.", voice="shimmer")
        paths = [server.audio_storage_path_from_url(line["audio_url"]) for line in item["lines"]]
        self.assertEqual([(p.suffix, p.read_bytes()) for p in paths], [(".mp3", b"old mp3"), (".wav", b"new wav")])
        self.assertFalse(legacy.with_suffix(".wav").exists())

    def test_openai_sentences_are_paid_for_once(self):
        self.save_writing("Eins. Zwei.")
        paid = []
        failing = {"Zwei."}

        def openai_audio(text, voice=None, instructions=None):
            if text in failing:
                raise RuntimeError("timed out")
            paid.append((text, voice))
            return b"wav"

        with mock.patch.object(server, "request_tts_audio", openai_audio):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")
            failing.clear()
            server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")
            server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="thorsten-medium")
            item = server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")

        self.assertEqual(paid, [("Eins.", "shimmer"), ("Zwei.", "shimmer")])
        self.assertEqual(item["lines"][0]["voice"], "shimmer")
        self.assertTrue(list(self.cache_dir.rglob("*.wav")))
        server.delete_tagebuch_speech_item("2026-09-26")
        self.assertEqual(list(self.cache_dir.rglob("*.wav")) + list(self.library_dir.rglob("*.wav")), [])

    def test_an_overlapping_openai_request_shares_the_paid_audio(self):
        self.save_writing("Eins. Zwei.")
        started, release, paid = Event(), Event(), []

        def openai_audio(text, voice=None, instructions=None):
            paid.append(text)
            started.set()
            release.wait(timeout=5)
            return b"wav"

        with mock.patch.object(server, "request_tts_audio", openai_audio), ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Eins. Zwei.", "shimmer")
            self.assertTrue(started.wait(timeout=5))
            second = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Eins. Zwei.", "shimmer")
            release.set()
            first.exception(timeout=5)
            self.assertTrue(second.result(timeout=5)["has_audio"])
        self.assertEqual(sorted(paid), ["Eins.", "Zwei."])

    def test_deleting_the_writing_stops_paid_requests(self):
        self.save_writing("Eins. Zwei. Drei.")
        paid = []

        def openai_audio(text, voice=None, instructions=None):
            paid.append(text)
            server.delete_tagebuch_entry("2026-09-26")
            return b"wav"

        with mock.patch.object(server, "request_tts_audio", openai_audio):
            with self.assertRaisesRegex(ValueError, "cancelled"):
                server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei. Drei.", voice="shimmer")
        self.assertEqual(paid, ["Eins."])
        self.assertEqual(list(self.cache_dir.rglob("*.wav")), [])
        self.assertEqual(server.TAGEBUCH_SPEECH_GENERATIONS, {})

    def test_paid_audio_rejects_stale_or_deleted_writing_before_billing(self):
        self.save_writing("Neu.")
        with mock.patch.object(server, "request_tts_audio") as paid:
            with self.assertRaisesRegex(ValueError, "changed"):
                server.create_tagebuch_speech_item("2026-09-26", "Alt.", "shimmer")
            server.delete_tagebuch_entry("2026-09-26")
            with self.assertRaisesRegex(ValueError, "deleted"):
                server.create_tagebuch_speech_item("2026-09-26", "Neu.", "shimmer")
            paid.assert_not_called()
        self.assertFalse(list(self.cache_dir.iterdir()))
        self.assertFalse(list(self.library_dir.iterdir()))

    def test_changed_feedback_stops_paid_sentences_and_prevents_stale_commit(self):
        def edit(*args, **kwargs):
            self.save_writing("Neu.")
            return b"wav"

        for script in ("Alt. Weiter.", "Anders."):
            self.save_writing(script)
            with mock.patch.object(server, "request_tts_audio", side_effect=edit) as paid:
                with self.assertRaisesRegex(ValueError, "changed"):
                    server.create_tagebuch_speech_item("2026-09-26", script, "shimmer")
                paid.assert_called_once()
            self.assertFalse(list(self.library_dir.iterdir()))

    def test_empty_paid_cache_does_not_replace_audio_or_trigger_billing(self):
        self.save_writing("Gut.")
        original = server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        path = server.vocab_service.vocab_review_audio_cache_path(
            "Gut.", "openai-shimmer", server.tagebuch_speech_cache_dir("2026-09-26"), "wav",
        )
        path.parent.mkdir(parents=True)
        path.touch()
        with mock.patch.object(server, "request_tts_audio") as paid:
            with self.assertRaisesRegex(RuntimeError, "cached sentence audio is empty"):
                server.create_tagebuch_speech_item("2026-09-26", "Gut.", "shimmer")
            paid.assert_not_called()
        self.assertEqual(server.find_tagebuch_speech_item("2026-09-26", "Gut.")["lines"], original["lines"])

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

    def test_a_failed_replacement_keeps_the_paid_audio_for_a_retry(self):
        self.save_writing("Eins. Zwei.")
        started, release, paid = Event(), Event(), []

        def openai_audio(text, voice=None, instructions=None):
            if voice == "ash":
                raise RuntimeError("timed out")
            paid.append(text)
            started.set()
            release.wait(timeout=5)
            return b"wav"

        with mock.patch.object(server, "request_tts_audio", openai_audio), ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Eins. Zwei.", "shimmer")
            self.assertTrue(started.wait(timeout=5))
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="ash")
            release.set()
            self.assertIsInstance(first.exception(timeout=5), ValueError)
            server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")
        self.assertEqual(paid, ["Eins.", "Zwei."])

    def test_a_request_from_before_a_deletion_cannot_touch_the_restored_writing(self):
        # The old request finishes before or after the restored writing's own one.
        for old_first in (True, False):
            with self.subTest(old_first=old_first):
                self.save_writing("Alt.")
                started, release, paid = Event(), Event(), []

                def openai_audio(text, voice=None, instructions=None):
                    paid.append((text, voice))
                    if voice == "shimmer" and not started.is_set():
                        started.set()
                        release.wait(timeout=5)
                    return b"wav"

                with mock.patch.object(server, "request_tts_audio", openai_audio), ThreadPoolExecutor(1) as pool:
                    old = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Alt.", "shimmer")
                    self.assertTrue(started.wait(timeout=5))
                    server.delete_tagebuch_entry("2026-09-26")
                    self.save_writing("Neu.")
                    if old_first:
                        release.set()
                        self.assertIsNotNone(old.exception(timeout=5))
                    server.create_tagebuch_speech_item("2026-09-26", "Neu.", voice="ash")
                    release.set()
                    self.assertIsNotNone(old.exception(timeout=5))

                    self.assertEqual(len(list(self.cache_dir.rglob("*.wav"))), 1)
                    server.create_tagebuch_speech_item("2026-09-26", "Neu.", voice="thorsten-medium")
                    server.create_tagebuch_speech_item("2026-09-26", "Neu.", voice="ash")
                self.assertEqual(paid, [("Alt.", "shimmer"), ("Neu.", "ash")])
                server.delete_tagebuch_speech_item("2026-09-26")
                self.assertEqual(list(self.cache_dir.rglob("*.wav")), [])

    def test_a_restored_writing_keeps_the_sentence_it_shared_with_the_deleted_one(self):
        self.save_writing("Gut.")
        started, release, paid = Event(), Event(), []

        def openai_audio(text, voice=None, instructions=None):
            paid.append(text)
            started.set()
            release.wait(timeout=5)
            return b"wav"

        with mock.patch.object(server, "request_tts_audio", openai_audio), ThreadPoolExecutor(2) as pool:
            old = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Gut.", "shimmer")
            self.assertTrue(started.wait(timeout=5))
            server.delete_tagebuch_entry("2026-09-26")
            self.save_writing("Gut.")
            restored = pool.submit(server.create_tagebuch_speech_item, "2026-09-26", "Gut.", "shimmer")
            while "2026-09-26" not in server.TAGEBUCH_SPEECH_GENERATIONS and not restored.done():
                pass
            release.set()
            self.assertIsNotNone(old.exception(timeout=5))
            self.assertTrue(restored.result(timeout=5)["has_audio"])
        self.assertEqual(len(list(self.cache_dir.rglob("*.wav"))), 1)

    def test_an_unreadable_cache_folder_is_reported(self):
        with mock.patch.object(Path, "exists", side_effect=PermissionError("denied")), mock.patch.object(
            server.shutil, "rmtree", side_effect=PermissionError("denied"),
        ):
            with self.assertRaisesRegex(RuntimeError, "Could not delete this writing's audio"):
                server.clear_tagebuch_speech_cache("2026-09-26")

    def test_saved_audio_is_found_only_for_the_same_text(self):
        self.assertIsNone(server.find_tagebuch_speech_item("2026-09-26", "Gut."))
        server.create_tagebuch_speech_item("2026-09-26", "Gut.")
        requests = len(self.audio_requests)
        self.assertEqual(server.find_tagebuch_speech_item("2026-09-26", "Gut.")["slug"], "tagebuch-2026-09-26")
        self.assertIsNone(server.find_tagebuch_speech_item("2026-09-26", "Besser."))
        self.assertEqual(len(self.audio_requests), requests)

    def test_audio_repair_preserves_saved_meanings_and_marks(self):
        sentence = "Gut gekocht."
        text = f"{sentence} {sentence}"
        item = server.create_tagebuch_speech_item("2026-09-26", text)
        slug = item["slug"]
        server.update_saved_item_line_note(slug, 2, "Keep this note.")
        server.update_saved_item_speech_meaning(
            slug, 2, key="gut", surface_word="Gut", token_index="0", context=sentence, meaning_markdown="good",
        )
        before = server.update_saved_item_speech_mark(
            slug, 2, key="gekocht", surface_word="gekocht", token_index="1", context=sentence,
        )
        server.audio_storage_path_from_url(item["lines"][0]["audio_url"]).unlink()
        rebuilt = server.create_tagebuch_speech_item("2026-09-26", text)
        for field in ("speech_meanings", "speech_marks", "note_markdown"):
            self.assertNotIn(field, rebuilt["lines"][0])
            self.assertEqual(rebuilt["lines"][1][field], before["lines"][1][field])

    def test_missing_or_empty_audio_is_made_again(self):
        entry = {"date": "2026-09-26", "entry_text": "Gut.", "better_text": "Eins. Zwei."}
        server.save_tagebuch_entry(entry)
        with mock.patch.object(server, "request_tts_audio", return_value=b"wav") as openai_audio:
            for damage in (Path.unlink, lambda path: path.write_bytes(b"")):
                item = server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")
                path = server.audio_storage_path_from_url(item["lines"][1]["audio_url"])
                damage(path)

                self.assertIsNone(server.find_tagebuch_speech_item("2026-09-26", "Eins. Zwei."))
                self.assertEqual(server.list_tagebuch_entries()[0]["speech_voice"], "")
                rebuilt = server.create_tagebuch_speech_item("2026-09-26", "Eins. Zwei.", voice="shimmer")
                for line in rebuilt["lines"]:
                    self.assertEqual(server.audio_storage_path_from_url(line["audio_url"]).read_bytes(), b"wav")
            # The cached sentences rebuild it without paying again.
            self.assertEqual(openai_audio.call_count, 2)

    def test_the_list_names_the_voice_only_while_the_audio_matches(self):
        def listed():
            return server.list_tagebuch_entries()[0]["speech_voice"]

        entry = {"date": "2026-09-26", "entry_text": "Gut.", "better_text": "Sehr gut."}
        server.save_tagebuch_entry(entry)
        self.assertEqual(listed(), "")
        server.create_tagebuch_speech_item("2026-09-26", "Sehr gut.")
        with mock.patch.object(server, "normalize_saved_item", side_effect=AssertionError("full item read")):
            self.assertEqual(listed(), "thorsten-medium")
        server.save_tagebuch_entry({**entry, "better_text": "Ganz gut."})
        self.assertEqual(listed(), "")

    def test_audio_that_cannot_be_deleted_keeps_the_writing_for_a_retry(self):
        self.save_writing("Gut.")
        with mock.patch.object(server, "request_tts_audio", return_value=b"wav"):
            server.create_tagebuch_speech_item("2026-09-26", "Gut.", voice="shimmer")
        with mock.patch.object(server.shutil, "rmtree", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(RuntimeError, "Could not delete this writing's audio"):
                server.delete_tagebuch_entry("2026-09-26")
        self.assertTrue(list(self.tagebuch_dir.glob("*.json")))

        self.assertTrue(server.delete_tagebuch_entry("2026-09-26"))
        self.assertEqual(list(self.cache_dir.rglob("*.wav")), [])

    def test_deleting_the_writing_keeps_its_vocab_cards_and_their_audio(self):
        deck_dir = Path(self._temp_dir.name) / "vocab_deck"
        with (
            mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", deck_dir),
            mock.patch.object(server, "schedule_vocab_review_audio_generation"),
            mock.patch.object(server, "request_tts_audio", return_value=b"wav") as openai_audio,
        ):
            self.save_writing("Gut gekocht.")
            server.create_tagebuch_speech_item("2026-09-26", "Gut gekocht.", voice="shimmer")
            server.save_vocab_card("kochen", "gekocht", "Gut gekocht.", meaning_markdown="to cook")
            server.request_vocab_sentence_audio("Gut gekocht.", openai_voice="shimmer")
            cards = {p.name: p.read_bytes() for p in deck_dir.rglob("*.json")}
            self.assertTrue(cards)

            server.delete_tagebuch_entry("2026-09-26")

            self.assertEqual({p.name: p.read_bytes() for p in deck_dir.rglob("*.json")}, cards)
            requests = openai_audio.call_count
            server.request_vocab_sentence_audio("Gut gekocht.", openai_voice="shimmer")
            self.assertEqual(openai_audio.call_count, requests)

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
