import copy
import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from fsrs import Card, Rating, Scheduler, State

from sprechly import vocab, vocab_fsrs


class VocabFsrsTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
        self.engine = Scheduler(
            desired_retention=0.9,
            learning_steps=(timedelta(minutes=1), timedelta(minutes=10)),
            relearning_steps=(), enable_fuzzing=False,
        )

    def legacy_card(self, status="review", interval=22):
        last = self.now - timedelta(days=interval)
        card = vocab.default_vocab_card("schreien", "schrie", card_id="fsrs0001", now_iso_fn=lambda: last.isoformat())
        card["srs"].update({
            "status": status, "interval_days": interval, "ease": 2.4,
            "due_at": self.now.isoformat(), "last_reviewed_at": last.isoformat(),
            "review_count": 15, "lapse_count": 2, "last_rating": "good",
        })
        return card

    def test_reads_and_previews_preserve_legacy_progress_and_files(self):
        for status in ("new", "learning", "review", "relearning"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as tmpdir:
                cards_dir = Path(tmpdir) / "cards"
                card = self.legacy_card(status)
                card["srs"]["due_at"] = (self.now + timedelta(days=12)).isoformat()
                saved = vocab.save_vocab_deck_card(card, cards_dir=cards_dir)
                path = vocab.vocab_deck_card_path(saved["id"], cards_dir)
                before = path.read_bytes()
                payload = vocab.list_vocab_cards(cards_dir=cards_dir, utc_now_fn=lambda: self.now)
                queue = vocab.due_vocab_cards(cards_dir=cards_dir, utc_now_fn=lambda: self.now)
                self.assertEqual(payload["cards"][0]["srs"], saved["srs"])
                self.assertEqual(payload["cards"][0]["created_at"], saved["created_at"])
                self.assertEqual(payload["cards"][0]["saved_count"], saved["saved_count"])
                self.assertEqual(queue["cards"], [])
                self.assertEqual(path.read_bytes(), before)
                self.assertFalse((cards_dir.parent / "fsrs-backup-v1").exists())
                self.assertNotIn("fsrs", saved["srs"])

    @unittest.skipUnless(hasattr(time, "tzset"), "requires a process time zone")
    def test_local_date_overflow_rejected_before_review_writes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "broken.json"
            card = self.legacy_card()
            card["created_at"] = "9999-12-31T23:59:59+00:00"
            path.write_text(json.dumps(card))
            before = path.read_bytes()
            try:
                with mock.patch.dict(os.environ, TZ="CET-1"):
                    time.tzset()
                    for fn, args in ((vocab.list_vocab_cards, ()), (vocab.due_vocab_cards, ()),
                                     (vocab.submit_vocab_review, (card["key"], "good"))):
                        with self.assertRaisesRegex(RuntimeError, r"broken\.json"):
                            fn(*args, cards_dir=path.parent)
            finally:
                time.tzset()
            self.assertEqual(before, path.read_bytes())

    def test_missing_ids_are_repaired_in_place_only_on_write(self):
        for filename, edit_first in (("haus.json", False), ("alteswort.json", True), ("Übung.json", True)):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmpdir:
                cards = Path(tmpdir) / "cards"
                cards.mkdir()
                path = cards / filename
                legacy = self.legacy_card()
                del legacy["id"]
                original = json.dumps(legacy).encode()
                path.write_bytes(original)
                backup = cards.parent / "fsrs-backup-v1" / filename

                preview = vocab.list_vocab_cards(cards_dir=cards, utc_now_fn=lambda: self.now)["cards"][0]
                queue = vocab.due_vocab_cards(cards_dir=cards, utc_now_fn=lambda: self.now)["cards"]
                self.assertEqual(list(cards.iterdir()), [path])
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse(backup.exists())
                self.assertEqual(queue[0]["id"], preview["id"])
                if edit_first:
                    vocab.save_vocab_card("schreien", "schrie", "Er schrie.", cards_dir=cards)
                    self.assertEqual(backup.read_bytes(), original)
                vocab.submit_vocab_review("schreien", "good", cards_dir=cards, utc_now_fn=lambda: self.now)
                self.assertEqual(list(cards.iterdir()), [path])
                self.assertEqual(backup.read_bytes(), original)
                stored = json.loads(path.read_bytes())
                self.assertEqual(stored["id"], preview["id"])
                self.assertEqual(stored["srs"]["review_count"], 16)
                if edit_first:
                    self.assertEqual(stored["contexts"][0]["context"], "Er schrie.")

    def test_legacy_reviews_match_official_fsrs_for_every_rating(self):
        for status in ("review", "relearning"):
            for name, rating in zip(vocab_fsrs.RATING_NAMES, Rating):
                with self.subTest(status=status, rating=name):
                    card = self.legacy_card(status)
                    original = copy.deepcopy(card)
                    reference = Card(
                        card_id=0, state=State.Review, stability=22, difficulty=5,
                        due=self.now, last_review=self.now - timedelta(days=22),
                    )
                    expected, _ = self.engine.review_card(reference, rating, review_datetime=self.now)
                    reviewed = vocab.schedule_reviewed_vocab_card(card, name, utc_now_fn=lambda: self.now)
                    srs = reviewed["srs"]
                    self.assertEqual(srs["due_at"], expected.due.isoformat())
                    self.assertEqual(srs["fsrs"]["stability"], expected.stability)
                    self.assertEqual(srs["fsrs"]["difficulty"], expected.difficulty)
                    self.assertEqual(srs["fsrs"]["initialization"], "interval")
                    self.assertEqual(srs["status"], "review")
                    self.assertEqual(srs["review_count"], 16)
                    lapsed = name == "again" and status == "review"
                    self.assertEqual(srs["lapse_count"], 3 if lapsed else 2)
                    self.assertEqual(srs["ease"], original["srs"]["ease"])
                    self.assertEqual(reviewed["review_history"][0]["due_at"], srs["due_at"])
                    self.assertEqual(card, original)
                    if name == "hard":
                        self.assertGreaterEqual(srs["fsrs"]["stability"], 22)
                        self.assertGreater(srs["interval_days"], 3)

    def test_again_while_relearning_does_not_count_a_second_lapse(self):
        lapsed = vocab.schedule_reviewed_vocab_card(self.legacy_card("review"), "again", utc_now_fn=lambda: self.now)
        relearning = vocab.schedule_reviewed_vocab_card(self.legacy_card("relearning"), "again", utc_now_fn=lambda: self.now)
        self.assertEqual(lapsed["srs"]["lapse_count"], 3)
        self.assertEqual(relearning["srs"]["lapse_count"], 2)
        self.assertEqual(relearning["review_history"][0]["from_status"], "relearning")

    def test_new_words_keep_short_steps_and_graduate_using_fsrs(self):
        card = vocab.default_vocab_card("lernen", "lernt", now_iso_fn=lambda: self.now.isoformat())
        previews = vocab.serialize_vocab_card(card, utc_now_fn=lambda: self.now)["review_delays_seconds"]
        self.assertEqual(previews, {"again": 60, "hard": 330, "good": 600, "easy": 8 * 86400})
        first = vocab.schedule_reviewed_vocab_card(card, "good", utc_now_fn=lambda: self.now)
        second_time = self.now + timedelta(minutes=10)
        second = vocab.schedule_reviewed_vocab_card(first, "good", utc_now_fn=lambda: second_time)
        self.assertEqual(first["srs"]["status"], "learning")
        self.assertEqual(second["srs"]["status"], "review")
        self.assertGreaterEqual(second["srs"]["interval_days"], 1)
        self.assertEqual(second["srs"]["review_count"], 2)
        self.assertEqual(second["srs"]["lapse_count"], 0)

    def test_complete_legacy_history_reconstructs_memory_at_recorded_times(self):
        first_time = self.now - timedelta(days=30)
        second_time = self.now - timedelta(days=20)
        card = self.legacy_card()
        card["srs"].update(review_count=2, last_reviewed_at=second_time.isoformat())
        card["review_history"] = [
            {"reviewed_at": second_time.isoformat(), "rating": "easy", "from_status": "learning", "to_status": "review", "interval_days": 22},
            {"reviewed_at": first_time.isoformat(), "rating": "good", "from_status": "new", "to_status": "learning", "interval_days": 0},
        ]
        reference = Card(card_id=0, due=first_time)
        for time, rating in ((first_time, Rating.Good), (second_time, Rating.Easy)):
            reference, _ = self.engine.review_card(reference, rating, review_datetime=time)
        expected, _ = self.engine.review_card(reference, Rating.Hard, review_datetime=self.now)
        reviewed = vocab.schedule_reviewed_vocab_card(card, "hard", utc_now_fn=lambda: self.now)
        self.assertEqual(reviewed["srs"]["fsrs"]["initialization"], "history")
        self.assertEqual(reviewed["srs"]["fsrs"]["stability"], expected.stability)
        self.assertEqual(reviewed["srs"]["due_at"], expected.due.isoformat())
        self.assertEqual(reviewed["review_history"][1:], vocab.normalize_vocab_review_history(card["review_history"]))

    def test_truncated_history_uses_existing_interval_instead_of_starting_over(self):
        card = self.legacy_card(interval=54)
        card["srs"]["review_count"] = 100
        card["review_history"] = [
            {"reviewed_at": (self.now - timedelta(days=i + 54)).isoformat(), "rating": "good", "from_status": "review", "to_status": "review", "interval_days": 54}
            for i in range(60)
        ]
        memory, source = vocab_fsrs.card_for_review(card, self.now)
        self.assertEqual(source, "interval")
        self.assertEqual(memory.stability, 54)
        reviewed = vocab.schedule_reviewed_vocab_card(card, "good", utc_now_fn=lambda: self.now)
        self.assertEqual(reviewed["srs"]["review_count"], 101)
        self.assertEqual(len(reviewed["review_history"]), 61)
        self.assertGreater(reviewed["srs"]["interval_days"], 54)

    def test_first_fsrs_save_backs_up_original_once_and_round_trips_memory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            card = vocab.save_vocab_deck_card(self.legacy_card(), cards_dir=cards_dir)
            original_path = vocab.vocab_deck_card_path(card["id"], cards_dir)
            original_bytes = original_path.read_bytes()
            first = vocab.submit_vocab_review(card["key"], "hard", cards_dir=cards_dir, utc_now_fn=lambda: self.now)
            backup_path = cards_dir.parent / "fsrs-backup-v1" / original_path.name
            self.assertEqual(backup_path.read_bytes(), original_bytes)
            reloaded = vocab.load_vocab_deck_store(cards_dir=cards_dir)["cards"][card["key"]]
            self.assertEqual(reloaded["srs"], first["card"]["srs"])
            due = vocab.parse_iso_datetime(reloaded["srs"]["due_at"])
            self.assertFalse(vocab.vocab_card_is_due(reloaded, now=due - timedelta(seconds=1)))
            self.assertTrue(vocab.vocab_card_is_due(reloaded, now=due))
            second = vocab.submit_vocab_review(card["key"], "good", cards_dir=cards_dir, utc_now_fn=lambda: due)
            self.assertEqual(backup_path.read_bytes(), original_bytes)
            self.assertEqual(second["card"]["srs"]["review_count"], 17)
            self.assertEqual(second["card"]["srs"]["fsrs"]["initialization"], "interval")

    def test_backup_failure_prevents_card_overwrite(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cards_dir = Path(tmpdir) / "cards"
            card = vocab.save_vocab_deck_card(self.legacy_card(), cards_dir=cards_dir)
            path = vocab.vocab_deck_card_path(card["id"], cards_dir)
            before = path.read_bytes()
            with mock.patch.object(vocab.os, "link", side_effect=OSError("disk unavailable")):
                with self.assertRaisesRegex(OSError, "disk unavailable"):
                    vocab.submit_vocab_review(card["key"], "good", cards_dir=cards_dir, utc_now_fn=lambda: self.now)
            self.assertEqual(path.read_bytes(), before)

    def test_previews_match_scheduling_before_and_after_migration_for_all_ratings(self):
        card = self.legacy_card()
        migrated = vocab.schedule_reviewed_vocab_card(card, "good", utc_now_fn=lambda: self.now)
        next_time = vocab.parse_iso_datetime(migrated["srs"]["due_at"])
        for candidate, now in ((card, self.now), (migrated, next_time), (migrated, next_time + timedelta(days=14))):
            with self.subTest(migrated="fsrs" in candidate["srs"], now=now):
                before = copy.deepcopy(candidate)
                delays = vocab.serialize_vocab_card(candidate, utc_now_fn=lambda: now)["review_delays_seconds"]
                for rating in vocab_fsrs.RATING_NAMES:
                    scheduled = vocab.schedule_reviewed_vocab_card(candidate, rating, utc_now_fn=lambda: now)
                    expected_due = now + timedelta(seconds=delays[rating])
                    self.assertEqual(scheduled["srs"]["due_at"], expected_due.isoformat())
                self.assertEqual(candidate, before)

    def test_review_ratings_stay_a_day_apart_without_changing_memory(self):
        card = self.legacy_card(interval=5)
        card["srs"]["last_reviewed_at"] = (self.now - timedelta(days=5, hours=22)).isoformat()
        for stability, difficulty, expected in (
            (5.268327213049767, 9.950022161033006, [1, 7, 8, 9]),  # Hard and Good both round to 7
            (22, 5, None),
            (0.5, 10, None),
        ):
            with self.subTest(stability=stability):
                card["srs"]["fsrs"] = {"version": 1, "stability": stability, "difficulty": difficulty, "initialization": "history"}
                options, _ = vocab_fsrs.review_options(card, self.now)
                days = [(options[name].due - self.now).days for name in vocab_fsrs.RATING_NAMES]
                if expected:
                    self.assertEqual(days, expected)
                self.assertLess(days[1], days[2])
                self.assertLess(days[2], days[3])
                memory, _ = vocab_fsrs.card_for_review(card, self.now)
                for value, name in enumerate(vocab_fsrs.RATING_NAMES, start=1):
                    raw, _ = self.engine.review_card(memory, Rating(value), review_datetime=self.now)
                    self.assertEqual(options[name].stability, raw.stability)
                    self.assertEqual(options[name].difficulty, raw.difficulty)

    def test_invalid_memory_is_reported_instead_of_resetting_progress(self):
        for memory in ({"version": 99}, {"version": 1, "stability": float("nan"), "difficulty": 5}, {"version": 1, "stability": 22, "difficulty": 11}):
            with self.subTest(memory=memory):
                card = self.legacy_card()
                card["srs"]["fsrs"] = memory
                with self.assertRaisesRegex(RuntimeError, "FSRS"):
                    vocab.normalize_vocab_card(card)


if __name__ == "__main__":
    unittest.main()
