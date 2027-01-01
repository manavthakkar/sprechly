from http import HTTPStatus

from sprechly.routes.request_guard import is_same_origin_request

# 30 minutes at 16 kHz and 16 bits, plus the form around them.
MAX_RECORDING_BYTES = 30 * 60 * 16000 * 2 + 64 * 1024


def handle_recognize_request(handler):
    if not is_same_origin_request(handler):
        handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Recordings are accepted only from Sprechly pages."})
        return
    fields, files, parse_error = handler.read_multipart_form(
        max_bytes=MAX_RECORDING_BYTES, too_large="The recording is too long.",
    )
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    try:
        if "audio" not in files:
            raise ValueError("The recording is missing.")
        result = handler.app.recognise_speech(files["audio"]["file"], fields.get("expected", ""))
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    finally:
        handler.close_multipart_files(files)
    handler.respond_json(HTTPStatus.OK, result)
