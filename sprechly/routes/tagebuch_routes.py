from http import HTTPStatus

from sprechly.routes.request_guard import require_local_app_request


def handle_topics_request(handler, *, save=False, delete=False):
    topic = None
    if save or delete:
        topic, error = handler.read_json_body()
        if error or not isinstance(topic, dict):
            handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "A topic is required."})
            return
    try:
        topics = handler.app.delete_writing_topic(topic) if delete else handler.app.writing_topics(topic)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not save writing topics."})
        return
    handler.respond_json(HTTPStatus.OK, {"topics": topics})


def handle_generate_topic_request(handler):
    if not require_local_app_request(handler, mutation=True):
        return
    payload, error = handler.read_json_body()
    if error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "A category and level are required."})
        return
    try:
        topic = handler.app.generate_writing_topic(
            payload.get("category"), payload.get("level"), payload.get("language"),
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    handler.respond_json(HTTPStatus.OK, {"topic": topic})


def handle_hints_request(handler):
    if not require_local_app_request(handler, mutation=True):
        return
    payload, error = handler.read_json_body()
    if error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "A topic is required."})
        return
    try:
        hints = handler.app.generate_writing_hints(payload.get("topic"), payload.get("language"))
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    handler.respond_json(HTTPStatus.OK, {"hints": hints})


def handle_tagebuch_entries_request(handler):
    try:
        entries = handler.app.list_tagebuch_entries()
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"entries": entries})


def handle_tagebuch_entry_request(handler, query):
    date_value = query["date"][0] if query.get("date") else ""
    try:
        entry = handler.app.load_tagebuch_entry(date_value)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"entry": entry})


def handle_tagebuch_save_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        entry = handler.app.save_tagebuch_entry(payload)
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not save this writing."})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "entry": entry})


def handle_tagebuch_feedback_request(handler):
    # Feedback spends the user's ChatGPT plan, so only the local app's own
    # pages may ask for it.
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="Writing feedback is available only from the local Sprechly app.",
    ):
        return
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return
    prompt = str(payload.get("prompt") or "")
    try:
        if "date" in payload or "updated_at" in payload:
            if not payload.get("date") or not payload.get("updated_at"):
                raise ValueError("Feedback requires a saved writing and its version.")
            result = handler.app.create_tagebuch_feedback(
                prompt, date_value=payload["date"], updated_at=payload["updated_at"],
            )
        else:
            result = handler.app.create_tagebuch_feedback(prompt)
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not save writing feedback."})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, result)


def handle_tagebuch_delete_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    try:
        deleted = handler.app.delete_tagebuch_entry(payload.get("date"), payload.get("expected_updated_at"))
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "deleted": deleted})


def handle_tagebuch_speech_voices_request(handler):
    handler.respond_json(HTTPStatus.OK, {
        "voices": handler.app.ready_thorsten_voices(),
        "default_voice": handler.app.DEFAULT_THORSTEN_VOICE_NAME,
    })


def handle_tagebuch_speech_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    if payload.get("existing_only") is True:
        try:
            item = handler.app.find_tagebuch_speech_item(payload.get("date"), str(payload.get("text") or ""))
        except ValueError as exc:
            handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        handler.respond_json(HTTPStatus.OK, {"item": item})
        return

    voice = str(payload.get("voice") or "").strip().lower()
    # Only this computer's own page may spend the OpenAI key.
    if voice in handler.app.SUPPORTED_VOICE_OPTIONS and not require_local_app_request(handler, mutation=True):
        return

    try:
        item = handler.app.create_tagebuch_speech_item(
            payload.get("date"),
            str(payload.get("text") or ""),
            voice=voice,
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)
