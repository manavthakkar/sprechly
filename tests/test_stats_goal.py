import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import server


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


if __name__ == "__main__":
    unittest.main()
