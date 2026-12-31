import json
from http import HTTPStatus

from sprechly.routes.request_guard import is_same_origin_request, require_local_app_request
from sprechly.routes.speech_routes import MAX_RECORDING_BYTES


def _answer(handler, action):
    try:
        result = action()
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not read or save your speaking practice."})
    else:
        handler.respond_json(HTTPStatus.OK, result)


def _json_action(handler, action):
    if not is_same_origin_request(handler, mutation=True):
        handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Only Sprechly pages can change your speaking practice."})
        return
    payload, error = handler.read_json_body()
    if error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, error)
        return
    _answer(handler, lambda: action(payload))


def _upload_action(handler, action):
    if not is_same_origin_request(handler):
        handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Recordings are accepted only from Sprechly pages."})
        return
    fields, files, error = handler.read_multipart_form(
        max_bytes=MAX_RECORDING_BYTES, too_large="The recording is too long.",
    )
    if error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, error)
        return
    try:
        if "audio" not in files:
            handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "The recording is missing."})
            return
        _answer(handler, lambda: action(fields, files["audio"]))
    finally:
        handler.close_multipart_files(files)


def handle_topics_request(handler):
    _answer(handler, lambda: {"topics": handler.app.speaking_topics()})


def handle_topic_save_request(handler):
    _json_action(handler, lambda payload: {"topic": handler.app.save_speaking_topic(payload)})


def handle_topic_delete_request(handler):
    def delete(payload):
        handler.app.delete_speaking_topic(payload.get("id"))
        return {"ok": True}

    _json_action(handler, delete)


def handle_recording_request(handler, query):
    _answer(handler, lambda: handler.app.speaking_recording(
        query.get("topic_id", [""])[0], query.get("id", [""])[0],
    ))


def handle_recording_save_request(handler):
    def save(fields, audio):
        return {"recording": handler.app.add_speaking_recording(
            fields.get("topic_id"), audio["file"], audio["content_type"],
            seconds=json.loads(fields.get("duration_seconds", "null")), turns=json.loads(fields.get("turns", "[]")),
        )}

    _upload_action(handler, save)


def handle_evaluate_request(handler):
    _upload_action(handler, lambda fields, audio: handler.app.evaluate_speaking_recording(
        fields.get("topic_id"), fields.get("id"), audio["file"],
    ))


def handle_recording_delete_request(handler):
    def delete(payload):
        handler.app.delete_speaking_recording(payload.get("topic_id"), payload.get("id"))
        return {"ok": True}

    _json_action(handler, delete)


def handle_feedback_request(handler):
    # Feedback spends the learner's own AI plan.
    if not require_local_app_request(handler, mutation=True):
        return
    _json_action(handler, lambda payload: handler.app.create_speaking_feedback(payload.get("topic_id"), payload.get("id")))


def handle_say_request(handler):
    if not is_same_origin_request(handler, mutation=True):
        handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "The voice speaks only for Sprechly pages."})
        return
    payload, error = handler.read_json_body()
    if error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, error)
        return
    try:
        audio = handler.app.say_speaking_prompt(payload.get("text"))
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    handler.respond_bytes(HTTPStatus.OK, audio, "audio/wav")
