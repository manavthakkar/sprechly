"""FSRS scheduling and a read-only bridge from the legacy vocabulary state."""

import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache


FSRS_STATE_VERSION = 1
FSRS_DESIRED_RETENTION = 0.9
RATING_NAMES = ("again", "hard", "good", "easy")


@lru_cache(maxsize=1)
def scheduler():
    try:
        from fsrs import Scheduler
    except ImportError as exc:
        raise RuntimeError("Vocabulary reviews require FSRS. Run uv sync or pip install -e . and restart Sprechly.") from exc
    return Scheduler(
        desired_retention=FSRS_DESIRED_RETENTION,
        learning_steps=(timedelta(minutes=1), timedelta(minutes=10)),
        # Forgotten learned words return on another day, as requested.
        relearning_steps=(),
        # Previewing and saving a rating must give the same interval.
        enable_fuzzing=False,
    )


def parse_datetime(value):
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_fsrs_state(value):
    if not isinstance(value, dict) or value.get("version") != FSRS_STATE_VERSION:
        raise RuntimeError("Saved vocabulary FSRS state has an unsupported version.")
    try:
        stability = float(value["stability"])
        difficulty = float(value["difficulty"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Saved vocabulary FSRS memory state is invalid.") from exc
    if not math.isfinite(stability) or stability <= 0 or not math.isfinite(difficulty) or not 1 <= difficulty <= 10:
        raise RuntimeError("Saved vocabulary FSRS memory state is invalid.")
    return {
        "version": FSRS_STATE_VERSION,
        "stability": stability,
        "difficulty": difficulty,
        "initialization": str(value.get("initialization") or "interval"),
    }


def card_for_review(card, now):
    from fsrs import Card, Rating, State

    srs = card["srs"]
    due = parse_datetime(srs.get("due_at")) or now
    last_review = parse_datetime(srs.get("last_reviewed_at"))
    state = State.Learning if srs["status"] in {"new", "learning"} else State.Review
    step = min(srs.get("step_index", 0), 1) if state == State.Learning else None
    memory = srs.get("fsrs")
    if memory:
        return Card(
            card_id=0, state=state, step=step, due=due, last_review=last_review,
            stability=memory["stability"], difficulty=memory["difficulty"],
        ), memory["initialization"]
    if srs["status"] == "new":
        return Card(card_id=0, due=due), "new"

    # Reconstruct memory only when the recorded history is complete. Older decks
    # kept at most 60 reviews, so replaying a truncated tail as a new card would
    # discard progress. In that case seed stability from the established interval.
    history = list(reversed(card.get("review_history") or []))
    times = [parse_datetime(entry.get("reviewed_at")) for entry in history]
    complete = (
        bool(history) and len(history) == srs.get("review_count")
        and history[0].get("from_status") == "new"
        and all(time is not None and time <= now for time in times)
        and all(entry.get("rating") in RATING_NAMES for entry in history)
    )
    if complete:
        complete = times == sorted(times) and times[-1] == last_review
    if complete:
        replayed = Card(card_id=0, due=times[0])
        for entry, reviewed_at in zip(history, times):
            replayed, _ = scheduler().review_card(
                replayed, Rating(RATING_NAMES.index(entry["rating"]) + 1), review_datetime=reviewed_at,
            )
        replayed.state, replayed.step, replayed.due = state, step, due
        return replayed, "history"

    stability = max(1.0, srs.get("interval_days", 0))
    if last_review is None:
        last_review = min(now, due - timedelta(days=stability))
    # At 90% retention, stability is the interval in days. Difficulty has no exact
    # conversion from legacy ease; use a neutral estimate and let FSRS update it.
    return Card(
        card_id=0, state=state, step=step, due=due, last_review=last_review,
        stability=stability, difficulty=5.0,
    ), "interval"


def review_options(card, now):
    engine = scheduler()
    from fsrs import Rating, State

    fsrs_card, initialization = card_for_review(card, now)
    options = {}
    for value, name in enumerate(RATING_NAMES, start=1):
        reviewed, _ = engine.review_card(fsrs_card, Rating(value), review_datetime=now)
        options[name] = reviewed
    if fsrs_card.state == State.Review:
        # Whole-day rounding can tie ratings; like Anki, keep them a day apart.
        for easier, harder in (("good", "hard"), ("easy", "good")):
            options[easier].due = max(options[easier].due, options[harder].due + timedelta(days=1))
    return options, initialization


def schedule_card(card, rating, now):
    options, initialization = review_options(card, now)
    reviewed = options[rating]
    state = "learning" if reviewed.state.value == 1 else "review"
    delay_days = (reviewed.due - now).total_seconds() / 86400
    return {
        "status": state,
        "due_at": reviewed.due.isoformat(),
        "interval_days": round(delay_days, 2) if state == "review" else 0,
        "step_index": reviewed.step or 0,
        "fsrs": {
            "version": FSRS_STATE_VERSION,
            "stability": reviewed.stability,
            "difficulty": reviewed.difficulty,
            "initialization": initialization,
        },
    }


def review_delays_seconds(card, now):
    options, _ = review_options(card, now)
    return {name: (reviewed.due - now).total_seconds() for name, reviewed in options.items()}
