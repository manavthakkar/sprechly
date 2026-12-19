from http import HTTPStatus

from sprechly.routes.request_guard import require_local_app_request


def handle_grammar_status_request(handler):
    handler.respond_json(HTTPStatus.OK, handler.app.grammar_dictionary_status())


def handle_grammar_download_request(handler):
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="The noun list can be downloaded only from the local Sprechly app.",
    ):
        return
    try:
        status = handler.app.download_grammar_dictionary()
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, status)


def handle_grammar_reinstall_request(handler):
    handle_grammar_download_request(handler)


def handle_grammar_lookup_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        result = handler.app.lookup_grammar_dictionary_lines(payload.get("lines"))
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, result)
