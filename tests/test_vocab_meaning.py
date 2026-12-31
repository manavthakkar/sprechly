import json
import os
import tempfile
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest import mock

from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

import server
from sprechly import config, vocab
from sprechly.api_keys import openai_key
from sprechly.text_processing import german_search_pattern


class VocabModuleTests(unittest.TestCase):
    def test_legacy_history_keeps_optional_and_numeric_string_intervals(self):
        history = vocab.normalize_vocab_review_history([{"rating": "good"}, {"interval_days": "1.25"}])
        self.assertEqual([entry["interval_days"] for entry in history], [0, 1.25])

    def test_card_read_errors_name_only_the_file_and_prevent_writes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir()
            path = cards_dir / "mein-wort.json"
            path.write_text('{"word":"Haus"}')
            with mock.patch.object(Path, "read_text", side_effect=PermissionError(str(path))):
                with self.assertRaisesRegex(RuntimeError, r"^Saved vocabulary card file is invalid: mein-wort\.json$"):
                    vocab.load_vocab_deck_card_from_path(path)
            for invalid in ("oops", -1, "NaN", 10 ** 400, True, []):
                with self.subTest(invalid=invalid):
                    original = json.dumps({"word": "Haus", "review_history": [{"interval_days": invalid}]})
                    path.write_text(original)
                    with self.assertRaisesRegex(RuntimeError, path.name):
                        vocab.submit_vocab_review("Haus", "good", cards_dir=cards_dir)
                    self.assertEqual(path.read_text(), original)
                    self.assertFalse((cards_dir.parent / "fsrs-backup-v1").exists())

    def test_builds_vocab_paths_from_injected_root(self):
        root = Path("/tmp/sprechly-vocab-test")

        self.assertEqual(vocab.vocab_deck_card_filename("abc12345"), "abc12345.json")
        self.assertEqual(vocab.vocab_deck_card_path("abc12345", cards_dir=root), root / "abc12345.json")

    def test_due_vocab_cards_can_return_complete_queue_beyond_numeric_cap(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        cards = {}
        for index in range(188):
            card = vocab.default_vocab_card(
                f"word-{index:03d}",
                f"word-{index:03d}",
                card_id=f"{index:08d}",
                now_iso_fn=lambda: now.isoformat(),
            )
            cards[card["key"]] = card
        store = {
            "version": vocab.VOCAB_DECK_VERSION,
            "cards": cards,
            "updated_at": now.isoformat(),
        }

        with mock.patch.object(vocab, "load_vocab_deck_store", return_value=store):
            complete_queue = vocab.due_vocab_cards(limit="all", utc_now_fn=lambda: now)
            capped_queue = vocab.due_vocab_cards(limit=188, utc_now_fn=lambda: now)
            with mock.patch.object(vocab.vocab_fsrs, "review_delays_seconds",
                                   wraps=vocab.vocab_fsrs.review_delays_seconds) as preview:
                limited = vocab.due_vocab_cards(limit=20, utc_now_fn=lambda: now)
                self.assertEqual(preview.call_count, 20)

        self.assertEqual(limited["cards"], complete_queue["cards"][:20])
        self.assertEqual(limited["summary"], complete_queue["summary"])
        self.assertEqual(complete_queue["summary"]["due"], 188)
        self.assertEqual(len(complete_queue["cards"]), 188)
        self.assertEqual(complete_queue["limit"], 188)
        self.assertEqual(len(capped_queue["cards"]), 100)
        self.assertEqual(capped_queue["limit"], 100)

    def test_deck_and_queue_share_normalized_cards(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            cards_dir = Path(tmp)
            for word in ("Haus", "Baum"):
                card = vocab.default_vocab_card(word, word, now_iso_fn=now.isoformat)
                vocab.save_vocab_deck_card(card, cards_dir=cards_dir)
            with mock.patch.object(vocab, "normalize_vocab_card", wraps=vocab.normalize_vocab_card) as normalize:
                for read in (vocab.list_vocab_cards, vocab.due_vocab_cards):
                    result = read(cards_dir=cards_dir, utc_now_fn=lambda: now)
                    self.assertEqual([card["word"] for card in result["cards"]], ["Baum", "Haus"])
                    self.assertEqual(normalize.call_count, 2)

    def test_cached_card_follows_replacement_corruption_and_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = vocab.default_vocab_card("Haus", "Haus")
            card["contexts"] = [{"context": "Das Haus."}]
            vocab.save_vocab_deck_card(card, cards_dir=root)
            path = vocab.vocab_deck_card_path(card["id"], cards_dir=root)
            original = vocab.load_vocab_deck_store(cards_dir=root)["cards"]["Haus"]
            original["contexts"][0]["context"] = "Changed"
            original["srs"]["status"] = "review"
            other = vocab.load_vocab_deck_store(cards_dir=root)["cards"]["Haus"]
            self.assertEqual(other["contexts"][0]["context"], "Das Haus.")
            self.assertEqual(other["srs"]["status"], "new")
            replacement = path.with_suffix(".tmp")
            replacement.write_bytes(path.read_bytes().replace(b"Haus", b"Baum"))
            stamp = path.stat().st_mtime_ns
            os.utime(replacement, ns=(stamp, stamp))
            replacement.replace(path)
            self.assertEqual(vocab.list_vocab_cards(cards_dir=root)["cards"][0]["word"], "Baum")
            path.write_text("{")
            with self.assertRaisesRegex(RuntimeError, path.name):
                vocab.list_vocab_cards(cards_dir=root, summary_only=True)
            path.unlink()
            self.assertEqual(vocab.list_vocab_cards(cards_dir=root)["summary"]["total"], 0)

    def test_card_becoming_due_during_a_read_agrees_with_the_summary(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        due = now + timedelta(milliseconds=5)
        card = vocab.default_vocab_card("Haus", "Haus", now_iso_fn=now.isoformat)
        card["srs"]["due_at"] = due.isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            vocab.save_vocab_deck_card(card, cards_dir=Path(tmp))
            for read in (vocab.list_vocab_cards, vocab.due_vocab_cards):
                with self.subTest(read=read.__name__):
                    ticks = iter([now])
                    result = read(cards_dir=Path(tmp), utc_now_fn=lambda: next(ticks, due))
                    self.assertEqual(result["summary"]["due"], 0)
                    self.assertEqual(result["summary"]["next_due_at"], due.isoformat())
                    self.assertFalse(any(card["is_due"] for card in result["cards"]))
                    ready = read(cards_dir=Path(tmp), utc_now_fn=lambda: due)
                    self.assertEqual(ready["summary"]["due"], 1)
                    self.assertTrue(ready["cards"][0]["is_due"])

    def test_summary_counts_words_added_on_the_local_day(self):
        # 00:30 UTC on the 2nd is still the 1st in any timezone behind UTC,
        # and the day a word counts for is the day its writer was living
        # in - so the stamp is read in local time, not UTC.
        now = datetime(2026, 1, 2, 0, 30, tzinfo=timezone.utc)
        today_local = now.astimezone().date()

        def card_created(created_at, key):
            card = vocab.default_vocab_card(
                key,
                key,
                card_id=f"{abs(hash(key)) % 10 ** 8:08d}",
                now_iso_fn=lambda: created_at.isoformat(),
            )
            return card

        same_day = datetime.combine(
            today_local,
            datetime.min.time(),
            tzinfo=now.astimezone().tzinfo,
        ) + timedelta(hours=9)
        cards = [
            card_created(same_day, "heute"),
            card_created(same_day - timedelta(days=1), "gestern"),
            card_created(same_day - timedelta(days=40), "alt"),
        ]

        summary = vocab.build_vocab_deck_summary(cards, utc_now_fn=lambda: now)

        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["added_today"], 1)
        self.assertEqual(summary["counted_on"], today_local.isoformat())

    def test_summary_reports_no_words_added_today_for_an_empty_deck(self):
        now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)

        summary = vocab.build_vocab_deck_summary([], utc_now_fn=lambda: now)

        self.assertEqual(summary["added_today"], 0)
        self.assertEqual(summary["counted_on"], now.astimezone().date().isoformat())

    def test_summary_reports_the_next_due_time_across_filters(self):
        now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            for minutes in (10, 0, 1):
                word = f"Wort{minutes}"
                card = vocab.default_vocab_card(word, word, now_iso_fn=now.isoformat)
                card["srs"]["due_at"] = (now + timedelta(minutes=minutes)).isoformat()
                vocab.save_vocab_deck_card(card, cards_dir=Path(tmp))
            result = vocab.list_vocab_cards(query="missing", bucket="due", cards_dir=Path(tmp), utc_now_fn=lambda: now)
            self.assertEqual(result["cards"], [])
            self.assertEqual(result["summary"]["due"], 1)
            self.assertEqual(result["summary"]["next_due_at"], (now + timedelta(minutes=1)).isoformat())
            now += timedelta(minutes=10)
            summary = vocab.due_vocab_cards(cards_dir=Path(tmp), utc_now_fn=lambda: now)["summary"]
            self.assertEqual(summary["due"], 3)
            self.assertEqual(summary["next_due_at"], "")

    def test_summary_ignores_a_card_with_no_usable_created_stamp(self):
        now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
        card = vocab.default_vocab_card("wort", "wort", card_id="00000001", now_iso_fn=lambda: now.isoformat())
        card["created_at"] = "not a date"

        self.assertEqual(
            vocab.build_vocab_deck_summary([card], utc_now_fn=lambda: now)["added_today"],
            0,
        )

    def test_vocab_review_audio_cache_generates_then_reuses_wav(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir) / "cache"
            calls = []

            def request_audio(text, voice=None):
                calls.append((text, voice))
                return b"fake wav audio"

            first = vocab.request_vocab_review_audio(
                " Das Haus ist alt. ",
                "thorsten-high",
                cache_dir=cache_dir,
                request_audio_fn=request_audio,
            )
            second = vocab.request_vocab_review_audio(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
                request_audio_fn=lambda *_args, **_kwargs: b"unexpected",
            )
            audio_path = vocab.vocab_review_audio_cache_path(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
            )
            cached_exists = audio_path.is_file()

        self.assertEqual(first, b"fake wav audio")
        self.assertEqual(second, b"fake wav audio")
        self.assertEqual(calls, [("Das Haus ist alt.", "thorsten-high")])
        self.assertTrue(cached_exists)
        self.assertTrue(str(audio_path).endswith(".wav"))

    def test_vocab_review_audio_cache_uses_configured_audio_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir) / "cache"
            calls = []

            def request_audio(text, voice=None):
                calls.append((text, voice))
                return b"fake mp3 audio"

            first = vocab.request_vocab_review_audio(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
                request_audio_fn=request_audio,
                audio_format="mp3",
            )
            second = vocab.request_vocab_review_audio(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
                request_audio_fn=lambda *_args, **_kwargs: b"unexpected",
                audio_format="mpeg",
            )
            audio_path = vocab.vocab_review_audio_cache_path(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
                audio_format="mpeg",
            )
            cached_exists = audio_path.is_file()

        self.assertEqual(first, b"fake mp3 audio")
        self.assertEqual(second, b"fake mp3 audio")
        self.assertEqual(calls, [("Das Haus ist alt.", "thorsten-high")])
        self.assertTrue(cached_exists)
        self.assertTrue(str(audio_path).endswith(".mp3"))
        self.assertEqual(vocab.vocab_review_audio_content_type("mpeg"), "audio/mpeg")

    def test_vocab_review_audio_cache_rejects_empty_text(self):
        with self.assertRaisesRegex(RuntimeError, "Vocabulary review sentence is required."):
            vocab.request_vocab_review_audio("", "thorsten-high", request_audio_fn=lambda *_args, **_kwargs: b"")

    def test_normalizes_and_persists_vocab_card_with_explicit_dependencies(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            saved = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

            store = vocab.load_vocab_deck_store(
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            )
            reviewed = vocab.schedule_reviewed_vocab_card(
                store["cards"][saved["card"]["key"]],
                "good",
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 2, tzinfo=timezone.utc),
            )

        self.assertEqual(saved["card"]["word"], "sagen")
        self.assertEqual(saved["card"]["surface_word"], "gesagt")
        self.assertEqual(saved["summary"]["total"], 1)
        self.assertEqual(store["version"], vocab.VOCAB_DECK_VERSION)
        self.assertEqual(reviewed["review_history"][0]["rating"], "good")
        self.assertEqual(reviewed["review_history"][0]["from_status"], "new")
        self.assertIn(reviewed["srs"]["status"], {"learning", "review"})

    def test_meaning_key_stays_with_its_source_when_merging_examples(self):
        context = {"context": "Das ist das Haus.", "source_slug": "demo", "source_meaning_key": "second"}
        merged = vocab.merge_vocab_context_item(context, {"source_slug": "demo"})
        self.assertEqual(merged["source_meaning_key"], "second")
        replaced = vocab.merge_vocab_context_item(merged, {"source_slug": "other"})
        self.assertNotIn("source_meaning_key", replaced)

    def test_newest_context_survives_the_limit_and_case_edits(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            for day in range(1, 26):
                vocab.save_vocab_card(
                    "Haus", "Haus", f"Haus {day}.", source_title="Demo", meaning_markdown="old",
                    cards_dir=cards_dir, now_iso_fn=lambda: f"2026-01-{day:02d}T12:00:00+00:00",
                )
            card = vocab.list_vocab_cards(cards_dir=cards_dir)["cards"][0]
            self.assertEqual([c["context"] for c in card["contexts"]], [f"Haus {i}." for i in range(25, 1, -1)])
            vocab.save_vocab_card(
                "Haus", "Haus", "haus 2.", source_title="DEMO", meaning_markdown="new",
                cards_dir=cards_dir, now_iso_fn=lambda: "2026-01-26T12:00:00+00:00",
            )
            contexts = vocab.list_vocab_cards(cards_dir=cards_dir)["cards"][0]["contexts"]
            self.assertEqual(len(contexts), 24)
            self.assertEqual(contexts[0]["context"], "haus 2.")
            self.assertEqual(contexts[0]["meaning_markdown"], "new")
            self.assertEqual(contexts[-1]["context"], "Haus 3.")

    def test_delete_vocab_card_removes_duplicate_files_for_same_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            older = vocab.default_vocab_card(
                "ziehen",
                "gezogen",
                card_id="aaaaaaaa",
                now_iso_fn=lambda: "2026-01-01T00:00:00+00:00",
            )
            older["updated_at"] = "2026-01-01T00:00:00+00:00"
            newer = vocab.default_vocab_card(
                "ziehen",
                "zieht",
                card_id="bbbbbbbb",
                now_iso_fn=lambda: "2026-01-02T00:00:00+00:00",
            )
            newer["updated_at"] = "2026-01-02T00:00:00+00:00"
            vocab.save_vocab_deck_card(older, cards_dir=cards_dir)
            vocab.save_vocab_deck_card(newer, cards_dir=cards_dir)

            result = vocab.delete_vocab_card(
                "ziehen",
                cards_dir=cards_dir,
                now_iso_fn=lambda: "2026-01-03T00:00:00+00:00",
                utc_now_fn=lambda: datetime(2026, 1, 3, tzinfo=timezone.utc),
            )
            store = vocab.load_vocab_deck_store(cards_dir=cards_dir)

        self.assertTrue(result["ok"])
        self.assertEqual(result["card"]["id"], "bbbbbbbb")
        self.assertEqual(result["summary"]["total"], 0)
        self.assertEqual(store["cards"], {})

    def test_delete_vocab_card_rejects_blank_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with self.assertRaisesRegex(RuntimeError, "Choose a vocabulary card to delete."):
                vocab.delete_vocab_card("  ", cards_dir=cards_dir)

    def test_new_card_hard_and_good_reviews_use_distinct_learning_delays(self):
        now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        card = vocab.default_vocab_card(
            "bringen",
            "bringen",
            card_id="cccccccc",
            now_iso_fn=lambda: now.isoformat(),
        )

        hard = vocab.schedule_reviewed_vocab_card(
            card,
            "hard",
            now_iso_fn=lambda: now.isoformat(),
            utc_now_fn=lambda: now,
        )
        good = vocab.schedule_reviewed_vocab_card(
            card,
            "good",
            now_iso_fn=lambda: now.isoformat(),
            utc_now_fn=lambda: now,
        )

        self.assertEqual(hard["srs"]["due_at"], (now + timedelta(minutes=5, seconds=30)).isoformat())
        self.assertEqual(good["srs"]["due_at"], (now + timedelta(minutes=10)).isoformat())
        self.assertNotEqual(hard["srs"]["due_at"], good["srs"]["due_at"])


class VocabMeaningMarkdownTests(unittest.TestCase):
    def test_create_vocab_meaning_uses_prompt_for_ai_markdown(self):
        with mock.patch.object(
            server,
            "generate_vocab_meaning_markdown",
            return_value="**Dictionary form:** laufen\n\n## Meaning\nTo run.",
        ):
            payload = server.create_vocab_meaning(
                word="laufen",
                surface_word="läuft",
                context="Er läuft schnell.",
                prompt="Prompt copied from the UI",
            )

        self.assertEqual(payload["word"], "laufen")
        self.assertEqual(payload["surface_word"], "läuft")
        self.assertEqual(payload["lemma"], "laufen")
        self.assertEqual(payload["meaning_markdown"], "**Dictionary form:** laufen\n\n## Meaning\nTo run.")

    def test_generate_vocab_meaning_markdown_uses_openai_wrapper(self):
        with mock.patch.object(
            server,
            "call_responses_text",
            return_value="## Meaning\nA response.",
        ) as call_responses_text:
            result = server.generate_vocab_meaning_markdown(" Meaning prompt ")

        self.assertEqual(result, "## Meaning\nA response.")
        call_responses_text.assert_called_once()

    def test_save_vocab_card_uses_meaning_markdown_dictionary_form_as_word(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["surface_word"], "gesagt")

    def test_save_vocab_card_drops_empty_sentence_translation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            empty = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                meaning_markdown=(
                    "**Dictionary form:** sagen\n\n## Sentence translation\n\n"
                    "## Meaning in this sentence\nSaid."
                ),
                cards_dir=cards_dir,
            )
            filled = vocab.save_vocab_card(
                word="Haus",
                surface_word="Haus",
                context="Das Haus ist alt.",
                meaning_markdown=(
                    "**Dictionary form:** das Haus\n\n## Sentence translation\nThe house is old.\n\n"
                    "## Meaning in this sentence\nHouse."
                ),
                cards_dir=cards_dir,
            )

        self.assertEqual(
            empty["card"]["contexts"][0]["meaning_markdown"],
            "**Dictionary form:** sagen\n\n## Meaning in this sentence\nSaid.",
        )
        self.assertIn("## Sentence translation\nThe house is old.", filled["card"]["contexts"][0]["meaning_markdown"])
        self.assertEqual(
            vocab.without_empty_sentence_translation("## Meaning in this sentence\nSaid.\n\n## Sentence translation"),
            "## Meaning in this sentence\nSaid.",
        )
        self.assertEqual(
            vocab.without_empty_sentence_translation("## Sentence translation:\n\n## Meaning\nSaid."),
            "## Meaning\nSaid.",
        )
        self.assertEqual(
            vocab.without_empty_sentence_translation(
                "**Sentence translation:**\n**Dictionary form:** sagen\n\n## Meaning\nSaid."
            ),
            "**Dictionary form:** sagen\n\n## Meaning\nSaid.",
        )
        filled_label = "**Sentence translation:** He said nothing.\n\n## Meaning\nSaid."
        self.assertEqual(vocab.without_empty_sentence_translation(filled_label), filled_label)
        self.assertEqual(
            vocab.without_empty_sentence_translation(
                "## Sentence translation\nHe said nothing.\n\n## Meaning\nSaid.\n\n## Sentence translation\n"
            ),
            "## Sentence translation\nHe said nothing.\n\n## Meaning\nSaid.",
        )

    def test_server_save_vocab_card_schedules_review_audio_without_blocking_save(self):
        payload = {"card": {"key": "Haus"}, "summary": {"total": 1}}
        with mock.patch.object(server.vocab_service, "save_vocab_card", return_value=payload), mock.patch.object(
            server,
            "schedule_vocab_review_audio_generation",
        ) as schedule_audio:
            result = server.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nHouse.",
            )

        self.assertEqual(result, payload)
        schedule_audio.assert_called_once_with("Das Haus ist alt.")

        with mock.patch.object(server.vocab_service, "save_vocab_card", return_value=payload), mock.patch.object(
            server,
            "schedule_vocab_review_audio_generation",
        ) as schedule_audio:
            result = server.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                context_hidden=True,
                source_title="Demo",
                meaning_markdown="## Meaning\nHouse.",
            )

        self.assertEqual(result, payload)
        schedule_audio.assert_not_called()

        with mock.patch.object(server.vocab_service, "save_vocab_card", return_value=payload), mock.patch.object(
            server,
            "schedule_vocab_review_audio_generation",
            side_effect=RuntimeError("background failed"),
        ):
            result = server.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nHouse.",
            )

        self.assertEqual(result, payload)

    def test_schedule_vocab_review_audio_skips_missing_thorsten_model(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.object(server, "CACHE_DIR", Path(tmpdir)), mock.patch.object(
                server,
                "thorsten_model_status",
                return_value={"ready": False},
            ) as status, mock.patch.object(server, "Thread") as thread:
                server.schedule_vocab_review_audio_generation("Das Haus ist alt.", voice="thorsten-high")

        status.assert_called_once_with("thorsten-high")
        thread.assert_not_called()

    def test_request_vocab_review_audio_handles_missing_model_on_cache_miss(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.object(server, "CACHE_DIR", Path(tmpdir)), mock.patch.object(
                server,
                "thorsten_model_status",
                return_value={"ready": False},
            ) as status, mock.patch.object(server, "request_thorsten_audio") as request_audio:
                with self.assertRaisesRegex(RuntimeError, "Download Thorsten High before playing review audio."):
                    server.request_vocab_review_audio("Das Haus ist alt.", voice="thorsten-high")

        status.assert_called_once_with("thorsten-high")
        request_audio.assert_not_called()

    def test_request_vocab_review_audio_serves_cache_when_model_is_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache_dir = Path(tmpdir)
            audio_path = vocab.vocab_review_audio_cache_path(
                "Das Haus ist alt.",
                "thorsten-high",
                cache_dir=cache_dir,
            )
            audio_path.parent.mkdir(parents=True, exist_ok=True)
            audio_path.write_bytes(b"cached wav")

            with mock.patch.object(server, "CACHE_DIR", cache_dir), mock.patch.object(
                server,
                "thorsten_model_status",
                return_value={"ready": False},
            ) as status, mock.patch.object(server, "request_thorsten_audio") as request_audio:
                result = server.request_vocab_review_audio("Das Haus ist alt.", voice="thorsten-high")

        self.assertEqual(result, b"cached wav")
        status.assert_not_called()
        request_audio.assert_not_called()

    def test_save_vocab_card_keeps_noun_article_from_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="zimmer",
                surface_word="Zimmer",
                context="Das Zimmer ist hell.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** das Zimmer\n\n## Meaning\nThe room in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "das Zimmer")
        self.assertEqual(card["key"], "das Zimmer")
        self.assertEqual(card["surface_word"], "Zimmer")

    def test_dictionary_form_preserves_compact_article_pair(self):
        markdown = "**Dictionary form:** der / die Überlebende\n\n## Meaning\nSurvivor."

        self.assertEqual(
            vocab.lemma_from_meaning_markdown(markdown),
            "der / die Überlebende",
        )

    def test_dictionary_form_normalizes_tight_article_pair_spacing(self):
        markdown = "**Dictionary form:** der/die Überlebende\n\n## Meaning\nSurvivor."

        self.assertEqual(
            vocab.lemma_from_meaning_markdown(markdown),
            "der / die Überlebende",
        )

    def test_dictionary_form_still_uses_first_non_article_slash_alternative(self):
        markdown = "**Dictionary form:** sprechen / reden\n\n## Meaning\nTo speak."

        self.assertEqual(vocab.lemma_from_meaning_markdown(markdown), "sprechen")

    def test_dictionary_form_still_uses_first_article_slash_alternative(self):
        markdown = "**Dictionary form:** der Grund / die Ursache\n\n## Meaning\nReason."

        self.assertEqual(vocab.lemma_from_meaning_markdown(markdown), "der Grund")

    def test_save_vocab_card_keeps_paired_noun_articles_from_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Überlebenden",
                surface_word="Überlebenden",
                context="Nach den schweren Erdbeben suchen Rettungskräfte weiter nach Überlebenden.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** der / die Überlebende\n\n## Meaning\nSurvivors.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "der / die Überlebende")
        self.assertEqual(card["key"], "der / die Überlebende")
        self.assertEqual(card["surface_word"], "Überlebenden")

    def test_save_vocab_card_preserves_legacy_positional_source_and_meaning_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                "Lesson 3",
                "## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 3")
        self.assertNotIn("source_slug", context)
        self.assertNotIn("source_meaning_key", context)
        self.assertEqual(context["meaning_markdown"], "## Meaning\nThe house in this sentence.")
        self.assertFalse(context["context_hidden"])

    def test_server_save_vocab_card_preserves_legacy_positional_source_and_meaning_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    "laufen",
                    "läuft",
                    "Er läuft schnell.",
                    "Lesson 4",
                    "## Meaning\nHe is running.",
                )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 4")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nHe is running.")
        self.assertFalse(context["context_hidden"])

    def test_save_vocab_card_preserves_positional_context_hidden_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                "Haus",
                "Haus",
                "Das Haus ist alt.",
                True,
                "Lesson 5",
                "## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 5")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nThe house in this sentence.")
        self.assertTrue(context["context_hidden"])

    def test_server_save_vocab_card_preserves_positional_context_hidden_order(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            with mock.patch.object(server, "VOCAB_DECK_CARDS_DIR", cards_dir):
                payload = server.save_vocab_card(
                    "laufen",
                    "läuft",
                    "Er läuft schnell.",
                    True,
                    "Lesson 6",
                    "## Meaning\nHe is running.",
                )

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["source_title"], "Lesson 6")
        self.assertEqual(context["meaning_markdown"], "## Meaning\nHe is running.")
        self.assertTrue(context["context_hidden"])

    def test_save_vocab_card_without_dictionary_form_updates_existing_surface_context(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="**Dictionary form:** sagen\n\n## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )
            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )
            saved_file_count = len(list(cards_dir.glob("*.json")))

        card = payload["card"]
        self.assertEqual(payload["summary"]["total"], 1)
        self.assertEqual(card["word"], "sagen")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nSaid in this sentence.")
        self.assertEqual(saved_file_count, 1)

    def test_save_vocab_card_falls_back_to_selected_word_without_dictionary_form(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="gesagt",
                surface_word="gesagt",
                context="Er hat nichts gesagt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nSaid in this sentence.",
                cards_dir=cards_dir,
            )

        card = payload["card"]
        self.assertEqual(card["word"], "gesagt")
        self.assertEqual(card["surface_word"], "gesagt")
        self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nSaid in this sentence.")

    def test_save_vocab_card_preserves_context_markdown_meaning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Haus",
                surface_word="Haus",
                context="Das Haus ist alt.",
                source_title="Demo",
                meaning_markdown="## Meaning\nThe house in this sentence.",
                cards_dir=cards_dir,
            )
            card = payload["card"]

            self.assertEqual(card["contexts"][0]["meaning_markdown"], "## Meaning\nThe house in this sentence.")

            saved_files = list(cards_dir.glob("*.json"))
            self.assertEqual(len(saved_files), 1)
            saved_payload = json.loads(saved_files[0].read_text(encoding="utf-8"))
            self.assertEqual(
                saved_payload["contexts"][0]["meaning_markdown"],
                "## Meaning\nThe house in this sentence.",
            )

    def test_vocab_search_matches_context_markdown_meaning(self):
        card = vocab.normalize_vocab_card(
            {
                "word": "Haus",
                "surface_word": "Haus",
                "contexts": [
                    {
                        "context": "Das Haus ist alt.",
                        "meaning_markdown": "A building\n  where people live.",
                    }
                ],
            }
        )

        self.assertTrue(vocab.vocab_card_matches_pattern(card, german_search_pattern("building")))
        self.assertTrue(vocab.vocab_card_matches_pattern(card, german_search_pattern("BUILDING where")))

    def test_manual_vocab_without_example_stores_no_placeholder_context(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Haus",
                surface_word="Haus",
                context="",
                context_hidden=True,
                meaning_markdown="## Meaning\nA building where people live.",
                cards_dir=cards_dir,
            )
            stored_payload = json.loads(next(cards_dir.glob("*.json")).read_text(encoding="utf-8"))

        context = payload["card"]["contexts"][0]
        self.assertEqual(context["context"], "")
        self.assertTrue(context["context_hidden"])
        self.assertEqual(context["meaning_markdown"], "## Meaning\nA building where people live.")
        self.assertEqual(stored_payload["contexts"][0]["context"], "")

    def test_hidden_one_word_context_matching_card_word_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            cards_dir.mkdir(parents=True, exist_ok=True)

            payload = vocab.save_vocab_card(
                word="Hallo",
                surface_word="Hallo",
                context="Hallo",
                context_hidden=True,
                cards_dir=cards_dir,
            )
            stored_payload = json.loads(next(cards_dir.glob("*.json")).read_text(encoding="utf-8"))

        self.assertEqual(payload["card"]["contexts"][0]["context"], "Hallo")
        self.assertEqual(stored_payload["contexts"][0]["context"], "Hallo")


class VocabSentenceAudioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        for patcher in (
            mock.patch.object(server, "CACHE_DIR", Path(directory.name)),
            mock.patch.object(config, "OPENAI_KEY_PATH", Path(directory.name) / "key.json"),
            mock.patch.dict(os.environ, OPENAI_API_KEY="sk-test"),
            mock.patch.object(openai_key, "_rejected_key_hash", ""),
            mock.patch.object(server, "supertonic_ready", return_value=False),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_sentence_audio_caches_wav_per_voice(self):
        with mock.patch.object(server, "request_tts_audio", return_value=b"wav") as tts:
            for voice in ("shimmer", "shimmer", "alloy"):
                result = server.request_vocab_sentence_audio("Das Haus ist alt.", openai_voice=voice)
                self.assertEqual(result, (b"wav", "wav"))
        self.assertEqual(tts.call_args_list, [
            mock.call("Das Haus ist alt.", voice="shimmer"),
            mock.call("Das Haus ist alt.", voice="alloy"),
        ])

    def test_sentence_paid_for_before_the_realtime_voices_is_not_paid_for_again(self):
        path = vocab.vocab_review_audio_cache_path("Hallo!", "openai-coral", server.CACHE_DIR, "mp3")
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old mp3")
        with mock.patch.object(server, "request_tts_audio") as tts:
            self.assertEqual(server.request_vocab_sentence_audio("Hallo!", openai_voice="coral"), (b"old mp3", "mp3"))
        tts.assert_not_called()

    def test_retired_voice_from_an_old_tab_reuses_mp3_or_falls_back_without_billing(self):
        path = vocab.vocab_review_audio_cache_path("Hallo!", "openai-nova", server.CACHE_DIR, "mp3")
        vocab.write_vocab_review_audio_cache(b"nova", path)
        with (
            mock.patch.object(server, "request_tts_audio", return_value=b"paid") as paid,
            mock.patch.object(server, "default_local_voice", return_value="thorsten-high"),
            mock.patch.object(server, "request_vocab_review_audio", return_value=b"local") as local,
        ):
            self.assertEqual(server.request_vocab_sentence_audio("Hallo!", openai_voice=" Nova "), (b"nova", "mp3"))
            self.assertEqual(server.request_vocab_sentence_audio("Neu!", openai_voice="nova"),
                             (b"local", server.THORSTEN_AUDIO_FORMAT))
            local.assert_called_once_with("Neu!", voice="thorsten-high")
            paid.assert_not_called()

    def test_partial_or_malformed_speech_is_never_cached_or_retried(self):
        for delta, status in (("AQI=", "incomplete"), ("AQI=!", "completed"), ("AA==", "completed")):
            with (
                self.subTest(delta=delta, status=status),
                mock.patch.object(server, "speech_connect") as connect,
                mock.patch.object(server, "request_vocab_review_audio", return_value=b"local"),
            ):
                connection = connect.return_value.__enter__.return_value
                connection.recv.side_effect = [
                    json.dumps({"type": "response.output_audio.delta", "delta": delta}),
                    json.dumps({"type": "response.done", "response": {"status": status}}),
                ]
                result = server.request_vocab_sentence_audio("Hallo!", openai_voice="coral")
                self.assertEqual(result, (b"local", server.THORSTEN_AUDIO_FORMAT))
                connect.assert_called_once()
                connection.send.assert_called_once()
                self.assertFalse(list(server.CACHE_DIR.rglob("*.wav")))

    def test_sentence_audio_shares_pending_recording_even_when_cache_write_fails(self):
        waiting = Event()

        class RecordingFuture(Future):
            def result(self):
                waiting.set()
                return super().result(timeout=5)

        def generate(text, voice):
            self.assertTrue(waiting.wait(5))
            return b"wav"

        with (
            mock.patch.object(vocab, "Future", RecordingFuture),
            mock.patch.object(vocab, "write_file_atomic", side_effect=OSError("disk full")),
            mock.patch.object(server, "request_tts_audio", side_effect=generate) as tts,
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            requests = [
                pool.submit(server.request_vocab_sentence_audio, text, openai_voice="shimmer")
                for text in ("Hallo!", " Hallo! ")
            ]
            for request in requests:
                self.assertEqual(request.result(timeout=6), (b"wav", "wav"))
            tts.assert_called_once_with("Hallo!", voice="shimmer")

    def test_legacy_cache_read_error_does_not_trigger_paid_generation(self):
        read = Path.read_bytes

        def fail_legacy(path):
            if path.suffix == ".mp3":
                raise PermissionError()
            return read(path)

        with (
            mock.patch.object(Path, "read_bytes", fail_legacy),
            mock.patch.object(server, "request_tts_audio", return_value=b"wav") as paid,
            mock.patch.object(server, "request_vocab_review_audio", return_value=b"local"),
        ):
            result = server.request_vocab_sentence_audio("Hallo!", openai_voice="shimmer")
        self.assertEqual(result, (b"local", server.THORSTEN_AUDIO_FORMAT))
        paid.assert_not_called()

    def test_unreadable_paid_cache_falls_back_without_regenerating(self):
        with (
            mock.patch.object(server, "request_tts_audio", return_value=b"wav") as tts,
            mock.patch.object(server, "request_vocab_review_audio", return_value=b"local"),
        ):
            path = vocab.vocab_review_audio_cache_path("Hallo!", "openai-shimmer", server.CACHE_DIR, "wav")
            path.mkdir(parents=True)
            result = server.request_vocab_sentence_audio("Hallo!", openai_voice="shimmer")
            self.assertEqual(result, (b"local", server.THORSTEN_AUDIO_FORMAT))
            tts.assert_not_called()
            path.rmdir()
            self.assertEqual(server.request_vocab_sentence_audio("Hallo!", openai_voice="shimmer"), (b"wav", "wav"))

    def test_sentence_audio_skips_rejected_key_until_replaced(self):
        with (
            mock.patch.object(server, "speech_connect", side_effect=InvalidStatus(Response(401, "Unauthorized", Headers()))) as send,
            mock.patch.object(server, "request_vocab_review_audio", return_value=b"local"),
        ):
            for text in ("Eins.", "Zwei."):
                result = server.request_vocab_sentence_audio(text, openai_voice="shimmer")
                self.assertEqual(result, (b"local", server.THORSTEN_AUDIO_FORMAT))
            send.assert_called_once()
            os.environ["OPENAI_API_KEY"] = "sk-replacement"
            with mock.patch.object(server, "request_tts_audio", return_value=b"wav"):
                self.assertEqual(server.request_vocab_sentence_audio("Zwei.", openai_voice="shimmer"), (b"wav", "wav"))

    def test_missing_socks_support_falls_back_without_retrying(self):
        with (
            mock.patch.object(server, "speech_connect", side_effect=ImportError("requires python-socks")) as connect,
            mock.patch.object(server, "request_vocab_review_audio", return_value=b"local"),
        ):
            result = server.request_vocab_sentence_audio("Hallo!", openai_voice="echo")
        connect.assert_called_once()
        self.assertEqual(result, (b"local", server.THORSTEN_AUDIO_FORMAT))

    def test_sentence_audio_falls_back_to_thorsten_when_openai_fails(self):
        with (
            mock.patch.object(server, "request_tts_audio", side_effect=RuntimeError("OpenAI request timed out.")),
            mock.patch.object(server, "thorsten_model_status", return_value={"installed": True, "ready": True}),
            mock.patch.object(server, "request_thorsten_audio", return_value=b"thorsten wav"),
        ):
            result = server.request_vocab_sentence_audio("Das Haus ist alt.", openai_voice="shimmer")
        self.assertEqual(result, (b"thorsten wav", server.THORSTEN_AUDIO_FORMAT))

    def test_sentence_audio_reports_both_errors_when_no_local_voice_is_installed(self):
        with (
            mock.patch.object(server, "request_tts_audio", side_effect=RuntimeError("OpenAI request timed out.")),
            mock.patch.object(server, "thorsten_model_status", return_value={"installed": False, "ready": False}),
        ):
            with self.assertRaisesRegex(RuntimeError, "OpenAI request timed out. Download Supertonic"):
                server.request_vocab_sentence_audio("Das Haus ist alt.", openai_voice="shimmer")


if __name__ == "__main__":
    unittest.main()
