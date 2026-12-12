import sqlite3
from http import HTTPStatus


def _storage_error(handler):
    handler.respond_json(
        HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not read or save speaking stats. Check your stats files."},
    )


def handle_stats_summary_request(handler, query):
    try:
        selected_year = None
        selected_month = None
        today_value = None
        if query.get("year"):
            selected_year = query["year"][0]
        if query.get("month"):
            selected_month = query["month"][0]
        if query.get("today"):
            today_value = query["today"][0]
        payload = handler.app.build_stats_summary(
            selected_year=selected_year,
            selected_month=selected_month,
            today_value=today_value,
        )
    except (OSError, ValueError, TypeError, OverflowError):
        return _storage_error(handler)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, payload)


def handle_stats_log_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    try:
        date_value = payload.get("date")
        log = {
            "speaking_seconds": app.coerce_non_negative_int(payload.get("speaking_seconds"), "speaking_seconds"),
            "session_increment": app.coerce_non_negative_int(payload.get("session_increment", 0), "session_increment"),
        }
        if "log_id" in payload:
            log["log_id"] = payload["log_id"]
        if app.coerce_bool_default(payload.get("carry_over_previous_day"), False):
            result = app.merge_stats_log_with_carry_over(date_value, **log)
        else:
            result = {
                "bucket": app.merge_stats_log(date_value, **log),
                "carried_bucket": None,
                "carried_seconds": 0,
            }
    except (OSError, sqlite3.Error, ValueError, TypeError, OverflowError):
        return _storage_error(handler)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, **result})


def handle_stats_streak_goal_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        goal_minutes = app.update_stats_streak_goal(payload.get("goal_minutes"))
    except (OSError, ValueError, TypeError, OverflowError):
        return _storage_error(handler)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(
        HTTPStatus.OK,
        {
            "ok": True,
            "goal_minutes": goal_minutes,
            "threshold_seconds": goal_minutes * 60,
        },
    )
