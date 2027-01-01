import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sprechly import tagebuch


class TagebuchModuleTests(unittest.TestCase):
    def setUp(self):
        self._temp_dir = TemporaryDirectory()
        self.addCleanup(self._temp_dir.cleanup)
        self.entries_dir = Path(self._temp_dir.name) / "entries"

    def save(self, payload, now_iso="2026-09-10T08:00:00+00:00"):
        return tagebuch.save_tagebuch_entry(
            payload,
            entries_dir=self.entries_dir,
            now_iso_fn=lambda: now_iso,
        )

    def test_normalize_tagebuch_date_rejects_bad_values(self):
        self.assertEqual(tagebuch.normalize_tagebuch_date("2026-09-10"), "2026-09-10")
        for value in ["", None, "10.09.2026", "2026-13-01", "2026-9-10"]:
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    tagebuch.normalize_tagebuch_date(value)

    def test_invalid_attempt_ids_and_topics_cannot_replace_entries(self):
        for key in ("2026-09-10-../file", "2026-09-10-123", "2026-09-11-0123456789abcdef"):
            with self.assertRaises(RuntimeError):
                self.save({"id": key, "date": "2026-09-10", "entry_text": "Text"})
        for topic in ({"title": "Test", "level": "A9"}, {"title": "Test", "tags": "Card"}, {}):
            with self.assertRaises(RuntimeError):
                tagebuch.writing_topics(self.entries_dir, topic)
        with self.assertRaises(RuntimeError):
            tagebuch.generate_writing_topic("Letter", "A2", lambda *_: {"title": "Letter"})
        self.assertFalse(self.entries_dir.exists())

    def test_a_save_with_an_expected_version_never_replaces_a_newer_one(self):
        draft = {"date": "2026-09-10", "entry_text": "Text"}
        first = self.save({**draft, "expected_updated_at": ""})
        newer = self.save({**draft, "entry_text": "Newer"}, now_iso="2026-09-10T09:00:00+00:00")
        for stale in (first["updated_at"], ""):
            self.assertIsNone(self.save({**draft, "expected_updated_at": stale}))
        self.assertEqual(tagebuch.load_tagebuch_entry("2026-09-10", self.entries_dir), newer)
        saved = self.save({**draft, "expected_updated_at": newer["updated_at"]})
        self.assertEqual(saved["entry_text"], "Text")
        self.assertNotIn("expected_updated_at", saved)
        # Deleted meanwhile: there is nothing newer to protect, so the text is saved again.
        tagebuch.delete_tagebuch_entry("2026-09-10", self.entries_dir)
        self.assertIsNotNone(self.save({**draft, "expected_updated_at": newer["updated_at"]}))

    def test_hints_stay_with_the_writing_and_never_block_saving(self):
        hint = {"german": "deshalb", "note": "therefore"}
        hints = {group: [hint] for group in tagebuch.HINT_GROUPS}
        draft = {"date": "2026-09-10", "entry_text": "Text"}
        self.assertEqual(self.save({**draft, "topic_hints": hints})["topic_hints"], hints)
        # Another tab saves without them, or with damaged ones.
        self.assertEqual(self.save(draft)["topic_hints"], hints)
        self.assertEqual(self.save({**draft, "topic_hints": {"words": [1, {"german": ""}]}})["topic_hints"], hints)
        self.assertNotIn("topic_hints", self.save({"date": "2026-09-11", "entry_text": "Text", "topic_hints": "x"}))

    def test_bad_unicode_in_hints_does_not_block_the_writing_or_valid_hints(self):
        good = {"german": "schön", "note": "beautiful 🌻"}
        hints = {"words": [{**good, "german": "\ud800"}, {**good, "note": "\udfff"}, good]}
        entry = self.save({"date": "2026-09-10", "entry_text": "Schön!", "topic_hints": hints})
        self.assertEqual(entry["topic_hints"]["words"], [good])
        self.assertEqual(tagebuch.load_tagebuch_entry(entry["date"], self.entries_dir), entry)

    def test_legacy_diary_hints_require_the_default_task_level_and_tags(self):
        draft = {"date": "2026-09-10", "entry_text": "Heute."}
        self.save(draft)
        patch = {"date": draft["date"], "hints_only": True,
                 "topic_hints": {"words": [{"german": "heute", "note": "today"}]}}
        for change in ({"task": "Schreib einen Brief."}, {"level": "C2"}, {"tags": ["Formal"]}):
            self.assertIsNone(self.save({**patch, "topic": {**tagebuch.DAILY_DIARY, **change}}))
        self.assertTrue(tagebuch.same_hint_task(
            {**tagebuch.DAILY_DIARY, "tags": ["A", "B"]}, {**tagebuch.DAILY_DIARY, "tags": ["B", "A"]}))
        saved = self.save({**patch, "topic": tagebuch.DAILY_DIARY})
        self.assertIn("topic_hints", saved)
        self.assertNotIn("topic_hints", self.save({**draft, "topic": {**tagebuch.DAILY_DIARY, "level": "C2"}}))

    def test_generated_hints_may_miss_a_group_but_not_all(self):
        hints = {group: [{"german": "deshalb", "note": "therefore"}] for group in tagebuch.HINT_GROUPS}
        topic = {"title": "Letter", "task": "Schreib einen Brief.", "level": "B1"}
        self.assertEqual(tagebuch.generate_writing_hints(topic, lambda *_: hints), hints)
        partial = {**hints, "grammar": []}
        self.assertEqual(tagebuch.generate_writing_hints(topic, lambda *_: partial), partial)
        for reply in ([], {"words": []}):
            with self.assertRaises(RuntimeError):
                tagebuch.generate_writing_hints(topic, lambda *_: reply)
        with self.assertRaises(ValueError):
            tagebuch.generate_writing_hints(None, lambda *_: hints)

    def test_the_german_interface_gets_exercises_and_hints_without_english(self):
        asked = []

        def answer(reply):
            return lambda instructions, _input: asked.append(instructions) or reply

        exercise = {"title": "Ein nasser Tag", "task": "Erzähl vom Regen."}
        topic = tagebuch.generate_writing_topic("Wetter", "A2", answer(exercise), "de")
        self.assertEqual((topic["title"], topic["task"], topic["english"]), ("Ein nasser Tag", "Erzähl vom Regen.", ""))
        hints = {"words": [{"german": "nass", "note": "voll Wasser"}]}
        self.assertEqual(tagebuch.generate_writing_hints(topic, answer(hints), "de")["words"], hints["words"])
        for instructions in asked:
            self.assertIn("never ß", instructions)
            self.assertNotIn("English translation", instructions)
        # The English interface still needs the translation.
        with self.assertRaises(RuntimeError):
            tagebuch.generate_writing_topic("Wetter", "A2", answer(exercise))
        self.assertIn("English translation", asked[-1])

    def test_long_tags_are_trimmed_so_the_writing_still_saves(self):
        entry = self.save({
            "id": "2026-09-10-0123456789abcdef", "date": "2026-09-10", "entry_text": "Text",
            "topic": {"title": "Letter", "tags": ["x" * 80, " Work "]},
        })
        self.assertEqual(entry["topic"]["tags"], ["x" * 50, "Work"])

    def test_edit_only_replaces_the_original_and_rejects_stale_or_duplicate_edits(self):
        def save(topic):
            return tagebuch.writing_topics(self.entries_dir, topic)

        original = save({"title": "Letter"})[0]
        other = save({"title": "Card"})[0]
        edited = {**original, "title": "Formal letter", "level": "B2", "tags": ["Work"]}
        self.assertEqual(save({**edited, "previous": original}), [other, edited])
        with self.assertRaises(RuntimeError):
            save({**original, "previous": original})
        with self.assertRaises(RuntimeError):
            save({**other, "previous": edited})
        self.assertEqual(tagebuch.writing_topics(self.entries_dir), [other, edited])

    def test_save_and_load_round_trip_preserves_german_characters(self):
        entry_text = "Heute war es draußen sehr schön und ich habe viel geübt."
        saved = self.save(
            {
                "date": "2026-09-10",
                "entry_text": entry_text,
                "corrected_text": "Heute war es draußen sehr schön und ich habe viel geübt.",
                "notes_markdown": "- Alles korrekt.",
                "raw_response": "## Korrigierter Text\n...",
            }
        )

        self.assertEqual(saved["entry_text"], entry_text)
        path = tagebuch.tagebuch_entry_path("2026-09-10", entries_dir=self.entries_dir)
        self.assertIn("draußen", path.read_text(encoding="utf-8"))

        loaded = tagebuch.load_tagebuch_entry("2026-09-10", entries_dir=self.entries_dir)
        self.assertEqual(loaded, saved)

    def test_load_returns_none_for_missing_day(self):
        self.assertIsNone(tagebuch.load_tagebuch_entry("2026-09-10", entries_dir=self.entries_dir))

    def test_save_requires_entry_text(self):
        with self.assertRaises(RuntimeError):
            self.save({"date": "2026-09-10", "entry_text": "   "})

    def test_overwrite_preserves_created_at_and_advances_updated_at(self):
        first = self.save({"date": "2026-09-10", "entry_text": "Erster Versuch."})
        second = self.save(
            {"date": "2026-09-10", "entry_text": "Zweiter Versuch."},
            now_iso="2026-09-10T20:30:00+00:00",
        )

        self.assertEqual(second["created_at"], first["created_at"])
        self.assertEqual(second["updated_at"], "2026-09-10T20:30:00+00:00")
        self.assertEqual(second["entry_text"], "Zweiter Versuch.")

    def test_list_entries_is_newest_first_with_summaries(self):
        self.save({"date": "2026-09-08", "entry_text": "Ein zwei drei"})
        self.save(
            {
                "date": "2026-09-10",
                "entry_text": "Vier fünf",
                "notes_markdown": "- Kasus",
            }
        )

        summaries = tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir)

        self.assertEqual([summary["date"] for summary in summaries], ["2026-09-10", "2026-09-08"])
        self.assertTrue(summaries[0]["has_correction"])
        self.assertFalse(summaries[1]["has_correction"])
        self.assertEqual(summaries[0]["word_count"], 2)
        self.assertEqual(summaries[1]["preview"], "Ein zwei drei")

    def test_list_entries_skips_unreadable_files(self):
        self.save({"date": "2026-09-10", "entry_text": "Gut."})
        self.entries_dir.joinpath("2026-09-09.json").write_text("{ not json", encoding="utf-8")

        summaries = tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir)

        self.assertEqual([summary["date"] for summary in summaries], ["2026-09-10"])

    def test_save_keeps_an_unreadable_entry_intact(self):
        self.entries_dir.mkdir()
        path = self.entries_dir / "2026-09-10.json"
        for original in (b'{invalid', b'\xff', b'{"date":"2026-09-10"}'):
            with self.subTest(original=original):
                path.write_bytes(original)
                with self.assertRaises(RuntimeError):
                    self.save({"date": "2026-09-10", "entry_text": "Neu."})
                self.assertEqual(path.read_bytes(), original)

    def test_list_entries_skips_files_that_are_not_utf8(self):
        self.save({"date": "2026-09-10", "entry_text": "Gut."})
        self.entries_dir.joinpath("2026-09-09.json").write_bytes(b'{"entry_text": "\xff\xfe"}')

        summaries = tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir)

        self.assertEqual([summary["date"] for summary in summaries], ["2026-09-10"])
        with self.assertRaises(RuntimeError):
            tagebuch.load_tagebuch_entry("2026-09-09", entries_dir=self.entries_dir)

    def test_long_preview_is_truncated(self):
        self.save({"date": "2026-09-10", "entry_text": "wort " * 60})

        summary = tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir)[0]

        self.assertTrue(summary["preview"].endswith("..."))
        self.assertLessEqual(len(summary["preview"]), tagebuch.PREVIEW_LENGTH + 3)

    def test_delete_removes_the_entry_file(self):
        self.save({"date": "2026-09-10", "entry_text": "Gut."})

        self.assertTrue(tagebuch.delete_tagebuch_entry("2026-09-10", entries_dir=self.entries_dir))
        self.assertFalse(tagebuch.delete_tagebuch_entry("2026-09-10", entries_dir=self.entries_dir))
        self.assertEqual(tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir), [])

    def test_better_text_round_trips_and_older_entries_load_without_it(self):
        self.save({"date": "2026-09-10", "entry_text": "Gut.", "better_text": "Sehr gut."})
        loaded = tagebuch.load_tagebuch_entry("2026-09-10", entries_dir=self.entries_dir)
        self.assertEqual(loaded["better_text"], "Sehr gut.")

        summary = tagebuch.list_tagebuch_entries(entries_dir=self.entries_dir)[0]
        self.assertTrue(summary["has_correction"])
        self.assertIn("Sehr gut.", summary["search_text"])

        # A file saved before the field existed loads with it empty.
        older = self.entries_dir / "2026-09-09.json"
        older.write_text(json.dumps({"version": 1, "date": "2026-09-09", "entry_text": "Alt."}), encoding="utf-8")
        self.assertEqual(
            tagebuch.load_tagebuch_entry("2026-09-09", entries_dir=self.entries_dir)["better_text"],
            "",
        )

    def test_saved_payload_uses_the_documented_schema(self):
        self.save({"date": "2026-09-10", "entry_text": "Gut."})
        path = tagebuch.tagebuch_entry_path("2026-09-10", entries_dir=self.entries_dir)
        payload = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(
            sorted(payload),
            [
                "better_text",
                "corrected_text",
                "created_at",
                "date",
                "entry_text",
                "notes_markdown",
                "raw_response",
                "updated_at",
                "version",
            ],
        )
        self.assertEqual(payload["version"], tagebuch.TAGEBUCH_ENTRY_VERSION)


if __name__ == "__main__":
    unittest.main()
