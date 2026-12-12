import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server
from sprechly.stats import split_carry_over_seconds


class StatsGoalTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.stats_path = Path(self.tmpdir.name) / "stats.json"
        self.patch = mock.patch.object(server, "STATS_PATH", self.stats_path)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmpdir.cleanup()

    def write_stats_store(self, payload):
        self.stats_path.write_text(json.dumps(payload), encoding="utf-8")

    def read_stats_store(self):
        return json.loads(self.stats_path.read_text(encoding="utf-8"))

    def test_interrupted_log_keeps_previous_stats(self):
        server.merge_stats_log("2026-05-07", 600)
        before = self.stats_path.read_bytes()
        with mock.patch("sprechly.file_storage.os.fsync", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                server.merge_stats_log("2026-05-08", 30)
        self.assertEqual(self.stats_path.read_bytes(), before)

    def test_log_retry_credits_seconds_and_session_once_even_after_more_logs(self):
        server.merge_stats_log("2026-05-07", 560, 1, log_id="first")
        for _ in range(2):
            server.merge_stats_log("2026-05-07", 10, 0)
        first = server.merge_stats_log_with_carry_over("2026-05-08", 30, 1, log_id="second")
        self.assertEqual(first["carried_seconds"], 20)
        before = self.stats_path.read_bytes()
        server.merge_stats_log("2026-05-07", 560, 1, log_id="first")
        repeat = server.merge_stats_log_with_carry_over("2026-05-08", 30, 1, log_id="second")
        self.assertEqual(repeat, first)
        self.assertEqual(self.stats_path.read_bytes(), before)
        self.assertEqual(repeat["carried_bucket"]["session_count"], 2)

    def test_earliest_carry_destination_does_not_break_streaks(self):
        server.merge_stats_log_with_carry_over("0001-01-02", 1200, 1)
        summary = server.build_stats_summary(today_value="2026-03-05")
        self.assertEqual(summary["streaks"]["longest_days"], 2)

    def test_failed_write_does_not_consume_log_id(self):
        with mock.patch.object(server, "write_file_atomic", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                server.merge_stats_log("2026-05-07", 30, 1, log_id="retry")
        saved = server.merge_stats_log("2026-05-07", 30, 1, log_id="retry")
        self.assertEqual(saved["speaking_seconds"], 30)

    def test_receipt_archive_preserves_carry_over_and_survives_interrupted_rollover(self):
        server.merge_stats_log("2026-05-07", 580, 1, log_id="first")
        original = server.merge_stats_log_with_carry_over("2026-05-08", 30, 1, log_id="split")
        self.assertEqual(original["carried_seconds"], 20)
        store = self.read_stats_store()
        store["log_receipts"].update({f"old-{i}": 0 for i in range(1000)})
        self.write_stats_store(store)
        with mock.patch.object(server, "write_file_atomic", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                server.merge_stats_log("2026-05-08", 12, log_id="new")
        self.assertEqual(self.read_stats_store(), store)
        self.assertEqual(server.merge_stats_log("2026-05-08", 12, log_id="new")["speaking_seconds"], 22)
        archived = self.read_stats_store()
        self.assertEqual(archived["log_receipts"], {"new": 0})
        self.assertEqual(server.merge_stats_log("2026-05-07", 580, 1, log_id="first")["session_count"], 2)
        retry = server.merge_stats_log_with_carry_over("2026-05-08", 30, 1, log_id="split")
        self.assertEqual(retry["carried_seconds"], 20)
        self.assertEqual(self.read_stats_store(), archived)
        self.stats_path.with_suffix(".receipts.sqlite3").rename(self.stats_path.with_suffix(".backup"))
        with self.assertRaises(sqlite3.OperationalError):
            server.merge_stats_log("2026-05-08", 12, log_id="first")
        self.assertEqual(self.read_stats_store(), archived)

    def test_default_goal_remains_ten_minutes_when_setting_is_missing(self):
        summary = server.build_stats_summary(
            selected_year="2026",
            selected_month="05",
            today_value="2026-05-08",
        )

        self.assertEqual(summary["streaks"]["threshold_seconds"], 600)

    def test_update_goal_persists_and_recalculates_streaks(self):
        self.write_stats_store(
            {
                "version": 1,
                "created_at": "2026-05-08T00:00:00+00:00",
                "updated_at": "2026-05-08T00:00:00+00:00",
                "daily": {
                    "2026-05-07": {
                        "date": "2026-05-07",
                        "speaking_seconds": 300,
                        "session_count": 1,
                    },
                    "2026-05-08": {
                        "date": "2026-05-08",
                        "speaking_seconds": 300,
                        "session_count": 1,
                    },
                },
            }
        )

        goal_minutes = server.update_stats_streak_goal(5)
        summary = server.build_stats_summary(
            selected_year="2026",
            selected_month="05",
            today_value="2026-05-08",
        )

        self.assertEqual(goal_minutes, 5)
        self.assertEqual(self.read_stats_store()["streak_threshold_seconds"], 300)
        self.assertEqual(summary["streaks"]["threshold_seconds"], 300)
        self.assertEqual(summary["streaks"]["current_days"], 2)
        self.assertEqual(summary["streaks"]["longest_days"], 2)
        self.assertTrue(
            next(day for day in summary["heatmap"]["days"] if day["date"] == "2026-05-08")[
                "qualifies_for_streak"
            ]
        )

    def test_update_goal_rejects_invalid_values(self):
        invalid_values = [0, 125, 12, "nope", 10.5, True]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(RuntimeError):
                    server.update_stats_streak_goal(value)



class SplitCarryOverSecondsTests(unittest.TestCase):
    def test_previous_day_takes_only_what_it_needs(self):
        self.assertEqual(split_carry_over_seconds(660, 1200, 300), (300, 0))
        self.assertEqual(split_carry_over_seconds(660, 1200, 900), (540, 360))

    def test_met_or_missing_goal_keeps_everything_today(self):
        self.assertEqual(split_carry_over_seconds(1200, 1200, 300), (0, 300))
        self.assertEqual(split_carry_over_seconds(1500, 1200, 300), (0, 300))
        self.assertEqual(split_carry_over_seconds(0, 0, 300), (0, 300))

    def test_untracked_previous_day_can_still_be_filled(self):
        self.assertEqual(split_carry_over_seconds(None, 600, 900), (600, 300))


class CarryOverStatsLogTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.stats_path = Path(self.tmpdir.name) / "stats.json"
        self.patch = mock.patch.object(server, "STATS_PATH", self.stats_path)
        self.patch.start()
        self.stats_path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "streak_threshold_seconds": 1200,
                    "daily": {
                        "2026-05-07": {"date": "2026-05-07", "speaking_seconds": 660, "session_count": 1},
                    },
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        self.patch.stop()
        self.tmpdir.cleanup()

    def daily(self):
        return json.loads(self.stats_path.read_text(encoding="utf-8"))["daily"]

    def test_fills_previous_day_then_today(self):
        result = server.merge_stats_log_with_carry_over("2026-05-08", 900, session_increment=1)

        self.assertEqual(result["carried_seconds"], 540)
        self.assertEqual(result["carried_bucket"]["speaking_seconds"], 1200)
        self.assertEqual(result["carried_bucket"]["session_count"], 2)
        self.assertEqual(result["bucket"]["speaking_seconds"], 360)
        self.assertEqual(result["bucket"]["session_count"], 0)
        daily = self.daily()
        self.assertEqual(daily["2026-05-07"]["speaking_seconds"], 1200)
        self.assertEqual(daily["2026-05-08"]["speaking_seconds"], 360)

    def test_fully_carried_time_does_not_create_an_empty_today(self):
        result = server.merge_stats_log_with_carry_over("2026-05-08", 120, session_increment=1)

        self.assertEqual(result["carried_seconds"], 120)
        self.assertEqual(result["bucket"]["speaking_seconds"], 0)
        self.assertNotIn("2026-05-08", self.daily())

    def test_met_previous_day_keeps_time_and_session_today(self):
        server.merge_stats_log("2026-05-07", 600)
        result = server.merge_stats_log_with_carry_over("2026-05-08", 120, session_increment=1)

        self.assertEqual(result["carried_seconds"], 0)
        self.assertIsNone(result["carried_bucket"])
        self.assertEqual(result["bucket"]["speaking_seconds"], 120)
        self.assertEqual(result["bucket"]["session_count"], 1)


if __name__ == "__main__":
    unittest.main()
