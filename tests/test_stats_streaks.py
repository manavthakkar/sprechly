import unittest
from datetime import date

import server
from sprechly import stats


def streak_bucket(seconds, sessions=1):
    return {
        "date": "",
        "speaking_seconds": seconds,
        "session_count": sessions,
    }


class StreakLengthsTests(unittest.TestCase):
    def test_server_keeps_stats_compatibility_imports(self):
        self.assertIs(server.streak_lengths, stats.streak_lengths)

    def test_current_streak_uses_yesterday_when_today_has_no_bucket(self):
        buckets = {
            date(2026, 4, 12): streak_bucket(12 * 60),
        }

        current, longest = stats.streak_lengths(buckets, date(2026, 4, 13))

        self.assertEqual(current, 1)
        self.assertEqual(longest, 1)

    def test_current_streak_uses_yesterday_when_today_is_incomplete(self):
        buckets = {
            date(2026, 4, 12): streak_bucket(12 * 60),
            date(2026, 4, 13): streak_bucket(5 * 60),
        }

        current, longest = stats.streak_lengths(buckets, date(2026, 4, 13))

        self.assertEqual(current, 1)
        self.assertEqual(longest, 1)

    def test_current_streak_counts_today_after_threshold_is_met(self):
        buckets = {
            date(2026, 4, 12): streak_bucket(12 * 60),
            date(2026, 4, 13): streak_bucket(11 * 60),
        }

        current, longest = stats.streak_lengths(buckets, date(2026, 4, 13))

        self.assertEqual(current, 2)
        self.assertEqual(longest, 2)


if __name__ == "__main__":
    unittest.main()
