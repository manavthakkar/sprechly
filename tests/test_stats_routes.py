import unittest
from http import HTTPStatus

from sprechly.routes import stats_routes


class FakeStatsApp:
    def __init__(self, summary_error=None, coerce_error=None, merge_error=None, streak_goal_error=None):
        self.summary_error = summary_error
        self.coerce_error = coerce_error
        self.merge_error = merge_error
        self.streak_goal_error = streak_goal_error
        self.summary_calls = []
        self.merge_calls = []
        self.carry_over_calls = []
        self.streak_goal_calls = []

    def build_stats_summary(self, **kwargs):
        self.summary_calls.append(kwargs)
        if self.summary_error:
            raise RuntimeError(self.summary_error)
        return {"summary": kwargs}

    def coerce_non_negative_int(self, value, field_name):
        if self.coerce_error:
            raise RuntimeError(self.coerce_error)
        return int(value)

    def merge_stats_log(self, date_value, speaking_seconds, session_increment=0):
        self.merge_calls.append(
            {
                "date_value": date_value,
                "speaking_seconds": speaking_seconds,
                "session_increment": session_increment,
            }
        )
        if self.merge_error:
            raise RuntimeError(self.merge_error)
        return {"date": date_value, "speaking_seconds": speaking_seconds, "session_count": session_increment}

    def coerce_bool_default(self, value, default=False):
        if value is None:
            return default
        return value is True or str(value).strip().lower() in {"true", "1", "yes", "on"}

    def merge_stats_log_with_carry_over(self, date_value, speaking_seconds, session_increment=0):
        self.carry_over_calls.append(
            {
                "date_value": date_value,
                "speaking_seconds": speaking_seconds,
                "session_increment": session_increment,
            }
        )
        return {
            "bucket": {"date": date_value, "speaking_seconds": 0, "session_count": 0},
            "carried_bucket": {"date": "2026-04-24", "speaking_seconds": speaking_seconds, "session_count": 1},
            "carried_seconds": speaking_seconds,
        }

    def update_stats_streak_goal(self, goal_minutes):
        self.streak_goal_calls.append(goal_minutes)
        if self.streak_goal_error:
            raise RuntimeError(self.streak_goal_error)
        return int(goal_minutes)


class FakeStatsHandler:
    def __init__(self, app=None, body=None, parse_error=None):
        self.app = app or FakeStatsApp()
        self.body = body if body is not None else {}
        self.parse_error = parse_error
        self.responses = []

    def read_json_body(self):
        if self.parse_error:
            return None, self.parse_error
        return self.body, None

    def respond_json(self, status, payload):
        self.responses.append((status, payload))


class StatsRoutesTests(unittest.TestCase):
    def test_summary_route_forwards_query_values_to_runtime_app(self):
        app = FakeStatsApp()
        handler = FakeStatsHandler(app)

        stats_routes.handle_stats_summary_request(
            handler,
            {"year": ["2026"], "month": ["04"], "today": ["2026-04-25"]},
        )

        self.assertEqual(
            app.summary_calls,
            [
                {
                    "selected_year": "2026",
                    "selected_month": "04",
                    "today_value": "2026-04-25",
                }
            ],
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "summary": {
                            "selected_year": "2026",
                            "selected_month": "04",
                            "today_value": "2026-04-25",
                        }
                    },
                )
            ],
        )

    def test_summary_route_reports_runtime_errors(self):
        handler = FakeStatsHandler(FakeStatsApp(summary_error="bad stats query"))

        stats_routes.handle_stats_summary_request(handler, {})

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "bad stats query"})])

    def test_log_route_coerces_payload_and_merges_runtime_stats(self):
        app = FakeStatsApp()
        handler = FakeStatsHandler(
            app,
            {
                "date": "2026-04-25",
                "speaking_seconds": "600",
                "session_increment": "1",
            },
        )

        stats_routes.handle_stats_log_request(handler)

        self.assertEqual(
            app.merge_calls,
            [
                {
                    "date_value": "2026-04-25",
                    "speaking_seconds": 600,
                    "session_increment": 1,
                }
            ],
        )
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "bucket": {
                            "date": "2026-04-25",
                            "speaking_seconds": 600,
                            "session_count": 1,
                        },
                        "carried_bucket": None,
                        "carried_seconds": 0,
                    },
                )
            ],
        )
        self.assertEqual(app.carry_over_calls, [])

    def test_log_route_uses_carry_over_when_requested(self):
        app = FakeStatsApp()
        handler = FakeStatsHandler(
            app,
            {
                "date": "2026-04-25",
                "speaking_seconds": "120",
                "session_increment": "1",
                "carry_over_previous_day": True,
            },
        )

        stats_routes.handle_stats_log_request(handler)

        self.assertEqual(app.merge_calls, [])
        self.assertEqual(
            app.carry_over_calls,
            [{"date_value": "2026-04-25", "speaking_seconds": 120, "session_increment": 1}],
        )
        status, payload = handler.responses[0]
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["carried_seconds"], 120)
        self.assertEqual(payload["carried_bucket"]["date"], "2026-04-24")

    def test_log_route_reports_parse_errors(self):
        handler = FakeStatsHandler(parse_error={"error": "Invalid JSON body."})

        stats_routes.handle_stats_log_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

    def test_log_route_reports_runtime_errors(self):
        handler = FakeStatsHandler(FakeStatsApp(coerce_error="seconds bad"), {"speaking_seconds": "-1"})

        stats_routes.handle_stats_log_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "seconds bad"})])

    def test_streak_goal_route_updates_runtime_app(self):
        app = FakeStatsApp()
        handler = FakeStatsHandler(app, {"goal_minutes": "15"})

        stats_routes.handle_stats_streak_goal_request(handler)

        self.assertEqual(app.streak_goal_calls, ["15"])
        self.assertEqual(
            handler.responses,
            [
                (
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "goal_minutes": 15,
                        "threshold_seconds": 900,
                    },
                )
            ],
        )

    def test_streak_goal_route_reports_parse_errors(self):
        handler = FakeStatsHandler(parse_error={"error": "Invalid JSON body."})

        stats_routes.handle_stats_streak_goal_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON body."})])

    def test_streak_goal_route_reports_runtime_errors(self):
        handler = FakeStatsHandler(FakeStatsApp(streak_goal_error="goal bad"), {"goal_minutes": "12"})

        stats_routes.handle_stats_streak_goal_request(handler)

        self.assertEqual(handler.responses, [(HTTPStatus.BAD_REQUEST, {"error": "goal bad"})])


if __name__ == "__main__":
    unittest.main()
