import calendar
import re
from datetime import datetime, timedelta


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_RE = re.compile(r"^\d{4}$")
WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def normalize_stats_date(value):
    candidate = str(value or "").strip()
    if not DATE_RE.fullmatch(candidate):
        raise RuntimeError("Stats date must use YYYY-MM-DD.")

    try:
        return datetime.strptime(candidate, "%Y-%m-%d").date()
    except ValueError as exc:
        raise RuntimeError("Stats date must use YYYY-MM-DD.") from exc


def coerce_non_negative_int(value, field_name):
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"{field_name} must be numeric.") from exc

    if number < 0:
        raise RuntimeError(f"{field_name} cannot be negative.")
    return number


def date_bucket_map(store):
    buckets = {}
    for key, value in (store.get("daily") or {}).items():
        if not isinstance(value, dict):
            continue
        try:
            bucket_date = normalize_stats_date(value.get("date") or key)
        except RuntimeError:
            continue
        buckets[bucket_date] = {
            "date": bucket_date.isoformat(),
            "speaking_seconds": int(value.get("speaking_seconds") or 0),
            "session_count": int(value.get("session_count") or 0),
        }
    return buckets


def normalize_stats_year(value, fallback_year):
    if value in {None, ""}:
        return fallback_year

    candidate = str(value).strip()
    if not YEAR_RE.fullmatch(candidate):
        raise RuntimeError("Stats year must use YYYY.")

    year = int(candidate)
    if year < 2000 or year > 2100:
        raise RuntimeError("Stats year is out of range.")
    return year


def normalize_stats_month(value, fallback_month):
    if value in {None, ""}:
        return fallback_month

    candidate = str(value).strip()
    if not candidate.isdigit():
        raise RuntimeError("Stats month must use MM.")

    month = int(candidate)
    if month < 1 or month > 12:
        raise RuntimeError("Stats month is out of range.")
    return month


def resolve_stats_today(value=None):
    if value in {None, ""}:
        return datetime.now().date()
    return normalize_stats_date(value)


def split_carry_over_seconds(previous_seconds, threshold_seconds, speaking_seconds):
    """Split late-night practice between the previous day and today.

    The previous day takes only what it still needs to reach its goal;
    the rest stays with today. Returns (carried, remaining).
    """
    speaking = max(0, int(speaking_seconds or 0))
    missing = max(0, int(threshold_seconds or 0) - max(0, int(previous_seconds or 0)))
    carried = min(speaking, missing)
    return carried, speaking - carried


def add_to_stats_bucket(daily, date_key, speaking_seconds, session_increment, now):
    bucket = daily.get(date_key) or {
        "date": date_key,
        "speaking_seconds": 0,
        "session_count": 0,
        "updated_at": now,
    }

    bucket["speaking_seconds"] = int(bucket.get("speaking_seconds") or 0) + speaking_seconds
    bucket["session_count"] = int(bucket.get("session_count") or 0) + session_increment
    bucket.pop("completed_windows", None)
    bucket["updated_at"] = now
    daily[date_key] = bucket
    return bucket


def merge_carry_over_into_daily(daily, log_date, speaking_seconds, session_increment, threshold_seconds, now):
    """Credit the day before log_date until it meets the goal, the rest to log_date.

    The session increment goes with the first seconds logged. Returns
    {"bucket", "carried_bucket", "carried_seconds"}; bucket is log_date's
    bucket and carried_bucket is None when nothing carried.
    """
    date_key = log_date.isoformat()
    previous_key = (log_date - timedelta(days=1)).isoformat()
    carried, remaining = split_carry_over_seconds(
        (daily.get(previous_key) or {}).get("speaking_seconds"),
        threshold_seconds,
        speaking_seconds,
    )
    carried_bucket = None
    if carried:
        carried_bucket = add_to_stats_bucket(daily, previous_key, carried, session_increment, now)
        session_increment = 0
    if remaining or not carried:
        bucket = add_to_stats_bucket(daily, date_key, remaining, session_increment, now)
    else:
        bucket = daily.get(date_key) or {"date": date_key, "speaking_seconds": 0, "session_count": 0}
    return {"bucket": bucket, "carried_bucket": carried_bucket, "carried_seconds": carried}


def bucket_for_date(buckets_by_date, bucket_date):
    bucket = buckets_by_date.get(bucket_date)
    if bucket:
        return bucket
    return {
        "date": bucket_date.isoformat(),
        "speaking_seconds": 0,
        "session_count": 0,
    }


def build_relative_day_bucket(buckets_by_date, bucket_date, today):
    bucket = bucket_for_date(buckets_by_date, bucket_date)
    return {
        "date": bucket_date.isoformat(),
        "speaking_seconds": int(bucket["speaking_seconds"]),
        "session_count": int(bucket["session_count"]),
        "is_today": bucket_date == today,
    }


def iso_week_start(day):
    return day - timedelta(days=day.weekday())


def stats_available_years(buckets_by_date, current_year, selected_year):
    years = {current_year, selected_year}
    years.update(bucket_date.year for bucket_date in buckets_by_date)
    return sorted(years, reverse=True)


def streak_lengths(buckets_by_date, today, threshold_seconds=600):
    current = 0
    probe = today
    today_bucket = buckets_by_date.get(today)

    # An unfinished day should not break an existing streak.
    if not today_bucket or today_bucket["speaking_seconds"] < threshold_seconds:
        probe = today - timedelta(days=1)

    while True:
        bucket = buckets_by_date.get(probe)
        if not bucket or bucket["speaking_seconds"] < threshold_seconds:
            break
        current += 1
        probe -= timedelta(days=1)

    longest = 0
    running = 0
    for bucket_date in sorted(buckets_by_date):
        bucket = buckets_by_date[bucket_date]
        qualifies = bucket["speaking_seconds"] >= threshold_seconds
        previous_date = bucket_date - timedelta(days=1)
        if qualifies:
            if running and previous_date in buckets_by_date and buckets_by_date[previous_date]["speaking_seconds"] >= threshold_seconds:
                running += 1
            else:
                running = 1
            longest = max(longest, running)
        else:
            running = 0

    return current, longest


def build_week_period(buckets_by_date, today):
    start = iso_week_start(today)
    days = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for offset in range(7):
        bucket_date = start + timedelta(days=offset)
        bucket = bucket_for_date(buckets_by_date, bucket_date)
        day_seconds = int(bucket["speaking_seconds"])
        speaking_seconds += day_seconds
        session_count += int(bucket["session_count"])
        if day_seconds > 0:
            active_days += 1

        days.append(
            {
                "date": bucket_date.isoformat(),
                "label": WEEKDAY_LABELS[bucket_date.weekday()],
                "short_label": WEEKDAY_LABELS[bucket_date.weekday()][0],
                "speaking_seconds": day_seconds,
                "session_count": int(bucket["session_count"]),
                "is_today": bucket_date == today,
                "in_future": bucket_date > today,
            }
        )

    return {
        "label": f"Week of {calendar.month_abbr[start.month]} {start.day}",
        "start_date": start.isoformat(),
        "end_date": (start + timedelta(days=6)).isoformat(),
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "days": days,
    }


def build_month_period(buckets_by_date, year, month, today):
    period_start = datetime(year, month, 1).date()
    days_in_month = calendar.monthrange(year, month)[1]
    days = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for day_number in range(1, days_in_month + 1):
        bucket_date = period_start.replace(day=day_number)
        bucket = bucket_for_date(buckets_by_date, bucket_date)
        day_seconds = int(bucket["speaking_seconds"])
        speaking_seconds += day_seconds
        session_count += int(bucket["session_count"])
        if day_seconds > 0:
            active_days += 1

        days.append(
            {
                "date": bucket_date.isoformat(),
                "label": str(day_number),
                "short_label": str(day_number),
                "speaking_seconds": day_seconds,
                "session_count": int(bucket["session_count"]),
                "is_today": bucket_date == today,
                "in_future": bucket_date > today,
            }
        )

    return {
        "label": f"{calendar.month_name[month]} {year}",
        "year": year,
        "month": month,
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "days": days,
    }


def build_year_period(buckets_by_date, year, today):
    months = []
    speaking_seconds = 0
    active_days = 0
    session_count = 0

    for month in range(1, 13):
        days_in_month = calendar.monthrange(year, month)[1]
        month_seconds = 0
        month_active_days = 0
        month_sessions = 0

        for day_number in range(1, days_in_month + 1):
            bucket_date = datetime(year, month, day_number).date()
            bucket = bucket_for_date(buckets_by_date, bucket_date)
            day_seconds = int(bucket["speaking_seconds"])
            month_seconds += day_seconds
            month_sessions += int(bucket["session_count"])
            if day_seconds > 0:
                month_active_days += 1

        speaking_seconds += month_seconds
        active_days += month_active_days
        session_count += month_sessions
        months.append(
            {
                "month": month,
                "label": calendar.month_name[month],
                "short_label": calendar.month_abbr[month],
                "speaking_seconds": month_seconds,
                "active_days": month_active_days,
                "session_count": month_sessions,
                "is_current_month": year == today.year and month == today.month,
                "in_future": year > today.year or (year == today.year and month > today.month),
            }
        )

    return {
        "year": year,
        "label": str(year),
        "speaking_seconds": speaking_seconds,
        "active_days": active_days,
        "session_count": session_count,
        "months": months,
    }


def build_year_heatmap(buckets_by_date, year, today, streak_threshold_seconds=600):
    year_start = datetime(year, 1, 1).date()
    year_end = datetime(year, 12, 31).date()
    grid_start = iso_week_start(year_start)
    grid_end = year_end + timedelta(days=6 - year_end.weekday())
    days = []
    cursor = grid_start

    while cursor <= grid_end:
        bucket = bucket_for_date(buckets_by_date, cursor) if cursor.year == year else None
        speaking_seconds = int(bucket["speaking_seconds"]) if bucket else 0
        days.append(
            {
                "date": cursor.isoformat(),
                "week_index": (cursor - grid_start).days // 7,
                "weekday_index": cursor.weekday(),
                "day_of_month": cursor.day,
                "month": cursor.month,
                "speaking_seconds": speaking_seconds,
                "session_count": int(bucket["session_count"]) if bucket else 0,
                "qualifies_for_streak": speaking_seconds >= streak_threshold_seconds,
                "active": speaking_seconds > 0,
                "in_year": cursor.year == year,
                "is_today": cursor == today,
            }
        )
        cursor += timedelta(days=1)

    month_labels = []
    for month in range(1, 13):
        first_day = datetime(year, month, 1).date()
        month_labels.append(
            {
                "label": calendar.month_abbr[month],
                "week_index": (first_day - grid_start).days // 7,
            }
        )

    return {
        "year": year,
        "week_count": ((grid_end - grid_start).days + 1) // 7,
        "month_labels": month_labels,
        "days": days,
    }
