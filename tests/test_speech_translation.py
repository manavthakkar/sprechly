import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly import speech_translation
from sprechly.text_processing import transcript_word_matches


def timed(text, step=1.0):
    words = list(transcript_word_matches(text))
    return [
        {"word_index": index, "word": match.group(0), "start": index * step, "end": index * step + 0.5}
        for index, match in enumerate(words)
    ]


class SpeechTranslationSegmentTests(unittest.TestCase):
    def test_splits_sentences_with_word_timings(self):
        text = "Hallo Welt. Wie geht es dir? Gut!"
        segments = speech_translation.translation_segments(text, timed(text))

        self.assertEqual(segments, [
            {"start": 0.0, "end": 1.5, "german": "Hallo Welt."},
            {"start": 2.0, "end": 5.5, "german": "Wie geht es dir?"},
            {"start": 6.0, "end": 6.5, "german": "Gut!"},
        ])

    def test_keeps_numbers_abbreviations_and_lowercase_continuations_together(self):
        text = "Es sank im 20. Jahrhundert. Mehr Geld, z. B. Renten. Probiere ground. news/kurz aus."
        segments = speech_translation.translation_segments(text, timed(text))

        self.assertEqual([segment["german"] for segment in segments], [
            "Es sank im 20. Jahrhundert.",
            "Mehr Geld, z. B. Renten.",
            "Probiere ground. news/kurz aus.",
        ])

    def test_years_and_long_numbers_still_end_sentences(self):
        text = "Das war im Jahr 2020. Dann kam am 3. Oktober die Wende. Es kostete 1500. Danach nichts."
        segments = speech_translation.translation_segments(text, timed(text))

        self.assertEqual([segment["german"] for segment in segments], [
            "Das war im Jahr 2020.",
            "Dann kam am 3. Oktober die Wende.",
            "Es kostete 1500.",
            "Danach nichts.",
        ])

    def test_dotted_numbers_stay_whole_and_can_end_a_sentence(self):
        text = "123.456 Menschen kamen. Es waren 100.000. Es kostet 3.50. Ich habe 1.500 Euro."
        segments = speech_translation.translation_segments(text, timed(text))

        self.assertEqual([segment["german"] for segment in segments], [
            "123.456 Menschen kamen.",
            "Es waren 100.000.",
            "Es kostet 3.50.",
            "Ich habe 1.500 Euro.",
        ])
        self.assertEqual(segments[0]["start"], 0.0)

    def test_long_sentences_are_split_into_even_parts(self):
        text = " ".join(["Wort"] * 29 + ["Ende"]) + "."
        segments = speech_translation.translation_segments(text, timed(text), max_words=25)

        self.assertEqual([len(segment["german"].split()) for segment in segments], [15, 15])
        self.assertEqual(segments[1]["start"], 15.0)
        self.assertTrue(segments[1]["german"].endswith("Ende."))

    def test_skips_segments_without_latin_letters_or_digits(self):
        text = "Hallo Welt. 2026 war gut. อ"
        segments = speech_translation.translation_segments(text, timed(text))

        self.assertEqual([segment["german"] for segment in segments], ["Hallo Welt.", "2026 war gut."])

    def test_untimed_edge_words_use_the_nearest_timed_words(self):
        text = "Hallo Welt. Wie geht es dir? Gut!"
        # "Wie" and "dir" are untimed; "Gut" has no timed word at all.
        timings = [timing for timing in timed(text) if timing["word_index"] not in (2, 5, 6)]
        segments = speech_translation.translation_segments(text, timings)

        self.assertEqual(segments, [
            {"start": 0.0, "end": 1.5, "german": "Hallo Welt."},
            {"start": 3.0, "end": 4.5, "german": "Wie geht es dir?"},
        ])

    def test_snippets_skip_empty_translations(self):
        segments = [{"start": 0.0, "end": 1.0, "german": "Hallo."}, {"start": 1.0, "end": 2.0, "german": "Tschüss."}]

        self.assertEqual(
            speech_translation.english_snippets_from_translations(segments, ["Hello.", "  "]),
            [{"start": 0.0, "end": 1.0, "text": "Hello."}],
        )


class TranslateSavedItemEnglishTests(unittest.TestCase):
    def write_item(self, slug, **overrides):
        german = "Hallo Welt. Wie geht es dir?"
        item = {
            "slug": slug,
            "title": slug,
            "source_type": "speech",
            "source_kind": "youtube",
            "youtube_video_id": "nGFZAe2az9Q",
            "lines": [{"id": 1, "german": german, "english": "", "word_timings": timed(german)}],
        }
        item.update(overrides)
        return server.write_saved_item(item)

    def test_translates_sentences_and_saves_snippets(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            progress = []
            with mock.patch.object(
                server, "translate_sentences", return_value=["Hello world.", "How are you?"],
            ) as translate:
                item = server.translate_saved_item_english("demo", progress_callback=progress.append)

            translate.assert_called_once()
            self.assertEqual(translate.call_args.args[0], ["Hallo Welt.", "Wie geht es dir?"])
            self.assertTrue(translate.call_args.kwargs["speech_transcript"])
            self.assertEqual(progress[0], {"active": True, "phase": "translating", "current": 0, "total": 2})
            self.assertEqual(item["lines"][0]["english_snippets"], [
                {"start": 0.0, "end": 1.5, "text": "Hello world."},
                {"start": 2.0, "end": 5.5, "text": "How are you?"},
            ])
            self.assertEqual(item["english_transcript_kind"], "openai")
            saved = json.loads((Path(tmpdir) / "demo" / "item.json").read_text(encoding="utf-8"))
            self.assertEqual(len(saved["lines"][0]["english_snippets"]), 2)

    def test_translates_easy_german_episodes(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("podcast", source_kind="easy_german_podcast", youtube_video_id="")
            with mock.patch.object(server, "translate_sentences", return_value=["Hello world.", "How are you?"]):
                item = server.translate_saved_item_english("podcast")

            self.assertEqual(item["source_kind"], "easy_german_podcast")
            self.assertEqual(len(item["lines"][0]["english_snippets"]), 2)

    def test_speech_transcript_translation_allows_empty_items(self):
        payload = {"translations": [{"id": 1, "english": "Hello world."}, {"id": 2, "english": ""}]}
        with mock.patch.object(server, "call_responses_json", return_value=payload) as call:
            self.assertEqual(
                server.translate_sentences(["Hallo Welt.", "Ähm."], speech_transcript=True),
                ["Hello world.", ""],
            )

        call.assert_called_once()
        self.assertIn("speech-recognition", call.call_args.args[0])

    def test_speech_transcript_translation_retries_missing_items(self):
        for missing in ({"id": 2}, {"id": 2, "english": None}):
            with self.subTest(missing=missing):
                payload = {"translations": [{"id": 1, "english": "Hello world."}, missing]}
                with mock.patch.object(server, "call_responses_json", return_value=payload) as call:
                    with self.assertRaisesRegex(RuntimeError, "sentence count"):
                        server.translate_sentences(["Hallo Welt.", "Ähm."], speech_transcript=True)
                # Two batch attempts, then one-by-one recovery fails on the second item.
                self.assertGreater(call.call_count, 1)

    def test_plain_translation_still_rejects_empty_items(self):
        payload = {"translations": [{"id": 1, "english": ""}]}
        with mock.patch.object(server, "call_responses_json", return_value=payload):
            with self.assertRaisesRegex(RuntimeError, "sentence count"):
                server.translate_sentences(["Hallo."])

    def test_failures_save_nothing(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            self.write_item("manual", source_kind="", youtube_video_id="")
            with mock.patch.object(server, "translate_sentences", side_effect=RuntimeError("OPENAI_API_KEY is not set.")):
                with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                    server.translate_saved_item_english("demo")
            with self.assertRaisesRegex(ValueError, "imported transcripts"):
                server.translate_saved_item_english("manual")
            self.assertNotIn("english_snippets", server.load_saved_item("demo")["lines"][0])

    def test_a_retry_after_a_failure_only_sends_the_unfinished_batches(self):
        german = " ".join(f"Satz {letter} endet." for letter in "abcdefghijklmnopqrstuvwxy")
        sent = []

        def respond(_system, prompt):
            items = json.loads(prompt)["items"]
            sent.append([item["id"] for item in items])
            if len(sent) == 2:
                raise RuntimeError("Your ChatGPT usage limit was reached.")
            return {"translations": [{"id": item["id"], "english": f"English {item['id']}."} for item in items]}

        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)), \
                mock.patch.object(server, "call_responses_json", side_effect=respond):
            self.write_item("demo", lines=[{"id": 1, "german": german, "english": "", "word_timings": timed(german)}])
            with self.assertRaisesRegex(RuntimeError, "usage limit"):
                server.translate_saved_item_english("demo")
            item = server.translate_saved_item_english("demo")

        self.assertEqual([ids[0] for ids in sent], [1, 11, 11, 21])
        self.assertEqual(
            [snippet["text"] for snippet in item["lines"][0]["english_snippets"]],
            [f"English {number}." for number in range(1, 26)],
        )
        self.assertNotIn("demo", server.ENGLISH_TRANSLATIONS_FINISHED)

    def test_retry_after_provider_change_keeps_completed_batches_and_single_sentences(self):
        pin = server.openai_service.text_provider_pin
        token = pin.set({"provider": "anthropic_key"})
        self.addCleanup(pin.reset, token)
        german = "Eins. Zwei. Drei. Vier."
        sent = []

        def respond(_system, prompt):
            ids = [row["id"] for row in json.loads(prompt)["items"]]
            sent.append(ids)
            if ids == [3, 4]:
                return {"translations": []}
            if ids == [4] and pin.get()["provider"] == "anthropic_key":
                raise RuntimeError("interrupted")
            return {"translations": [{"id": i, "english": f"Translation {i}."} for i in ids]}

        with (tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)),
              mock.patch.object(server, "TRANSLATION_BATCH_SIZE", 2),
              mock.patch.object(server, "call_responses_json", side_effect=respond)):
            self.write_item("demo", lines=[{"german": german, "word_timings": timed(german)}])
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                server.translate_saved_item_english("demo")
            self.assertEqual(sent[-2:], [[3], [4]])
            sent.clear()
            pin.set({"provider": "chatgpt"})
            item = server.translate_saved_item_english("demo")

        self.assertEqual(sent, [[4]])
        self.assertEqual(item["english_transcript_kind"], "mixed")
        self.assertEqual([s["text"] for s in item["lines"][0]["english_snippets"]],
                         [f"Translation {i}." for i in range(1, 5)])

    def test_a_second_translation_of_the_same_text_is_refused_while_one_runs(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            started, release = threading.Event(), threading.Event()

            def slow_translate(sentences, **kwargs):
                started.set()
                release.wait(5)
                return ["Hello world.", "How are you?"]

            with mock.patch.object(server, "translate_sentences", side_effect=slow_translate) as translate:
                worker = threading.Thread(target=server.translate_saved_item_english, args=("demo",))
                worker.start()
                self.assertTrue(started.wait(5))
                with self.assertRaisesRegex(ValueError, "already being translated"):
                    server.translate_saved_item_english("demo")
                release.set()
                worker.join(5)
                self.assertEqual(translate.call_count, 1)
                # Once it finishes, the text can be translated again.
                server.translate_saved_item_english("demo")
                self.assertEqual(translate.call_count, 2)

    def test_an_all_empty_translation_is_an_error_and_saves_nothing(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            with mock.patch.object(server, "translate_sentences", return_value=["", "  "]):
                with self.assertRaisesRegex(RuntimeError, "No English came back"):
                    server.translate_saved_item_english("demo")
            stored = server.load_saved_item("demo")
            self.assertNotIn("english_snippets", stored["lines"][0])
            self.assertNotIn("english_transcript_kind", stored)

    def test_a_word_corrected_during_translation_keeps_the_english(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")

            def correct_then_translate(sentences, **kwargs):
                server.update_saved_item_transcript_word("demo", 1, 1, "Erde", expected_word="Welt")
                return ["Hello world.", "How are you?"]

            with mock.patch.object(server, "translate_sentences", side_effect=correct_then_translate):
                item = server.translate_saved_item_english("demo")
            self.assertEqual(item["lines"][0]["german"], "Hallo Erde. Wie geht es dir?")
            self.assertEqual(len(item["lines"][0]["english_snippets"]), 2)

    def test_a_transcript_rewritten_during_translation_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            other = "Ganz anderer Text hier. Mit neuen Zeiten."

            def rewrite_then_translate(sentences, **kwargs):
                self.write_item("demo", lines=[{"id": 1, "german": other, "word_timings": timed(other, step=1.3)}])
                return ["Hello world.", "How are you?"]

            with mock.patch.object(server, "translate_sentences", side_effect=rewrite_then_translate):
                with self.assertRaisesRegex(ValueError, "changed during translation"):
                    server.translate_saved_item_english("demo")
            self.assertNotIn("english_snippets", server.load_saved_item("demo")["lines"][0])

    def test_text_deleted_during_translation_is_not_recreated(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")

            def delete_then_translate(sentences, **kwargs):
                server.delete_saved_item("demo")
                return ["Hello world.", "How are you?"]

            with mock.patch.object(server, "translate_sentences", side_effect=delete_then_translate):
                with self.assertRaisesRegex(ValueError, "deleted during translation"):
                    server.translate_saved_item_english("demo")
            self.assertFalse((Path(tmpdir) / "demo").exists())

    def test_missing_text_is_a_bad_request(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            for slug in ("missing", ""):
                with self.subTest(slug=slug), self.assertRaisesRegex(ValueError, "not found"):
                    server.translate_saved_item_english(slug)

    def test_item_updates_wait_for_a_running_translation_save(self):
        with tempfile.TemporaryDirectory() as tmpdir, mock.patch.object(server, "LIBRARY_DIR", Path(tmpdir)):
            self.write_item("demo")
            done = threading.Event()

            def save_note():
                server.update_saved_item_line_note("demo", 1, "Notiz")
                done.set()

            # The translation's final save holds the update lock; other item updates must wait for it.
            with server.SAVED_ITEM_UPDATE_LOCK:
                worker = threading.Thread(target=save_note)
                worker.start()
                self.assertFalse(done.wait(0.2))
            self.assertTrue(done.wait(5))
            worker.join()
            for update in (
                server.update_saved_item_speech_mark,
                server.update_saved_item_speech_meaning,
                server.update_saved_item_transcript_word,
                server.update_saved_item_metadata,
                server.mark_saved_item_practiced,
                server.save_replacement_practice_item,
                server.delete_saved_item,
            ):
                self.assertTrue(hasattr(update, "__wrapped__"), update.__name__)


if __name__ == "__main__":
    unittest.main()
