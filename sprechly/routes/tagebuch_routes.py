from http import HTTPStatus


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
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "entry": entry})


def handle_tagebuch_delete_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    try:
        deleted = handler.app.delete_tagebuch_entry(payload.get("date"))
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "deleted": deleted})
