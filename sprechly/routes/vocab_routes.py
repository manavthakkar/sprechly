from http import HTTPStatus

from sprechly import vocab as vocab_service


def handle_vocab_meaning_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.create_vocab_meaning(
            word=str(payload.get("word") or ""),
            surface_word=str(payload.get("surface_word") or ""),
            context=str(payload.get("context") or ""),
            prompt=str(payload.get("prompt") or ""),
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_vocab_deck_request(handler, query):
    try:
        payload = handler.app.list_vocab_cards(
            query=query.get("q", [""])[0],
            bucket=query.get("bucket", ["all"])[0],
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, payload)


def handle_vocab_review_queue_request(handler, query):
    payload = handler.app.due_vocab_cards(limit=query.get("limit", ["20"])[0])
    handler.respond_json(HTTPStatus.OK, payload)


def handle_vocab_review_audio_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        body = handler.app.request_vocab_review_audio(
            text=str(payload.get("text") or ""),
            voice=str(payload.get("voice") or ""),
        )
    except RuntimeError as exc:
        message = str(exc)
        status = (
            HTTPStatus.BAD_REQUEST
            if message == "Vocabulary review sentence is required."
            else HTTPStatus.BAD_GATEWAY
        )
        handler.respond_json(status, {"error": message})
        return

    handler.respond_bytes(
        HTTPStatus.OK,
        body,
        vocab_service.vocab_review_audio_content_type(
            getattr(handler.app, "THORSTEN_AUDIO_FORMAT", "wav")
        ),
    )


def handle_vocab_export_request(handler):
    try:
        body, filename = handler.app.export_vocab_cards_csv()
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_bytes(
        HTTPStatus.OK,
        body,
        "text/csv; charset=utf-8",
        extra_headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def handle_vocab_save_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    save_kwargs = {
        "word": str(payload.get("word") or ""),
        "surface_word": str(payload.get("surface_word") or ""),
        "context": str(payload.get("context") or ""),
        "source_title": str(payload.get("source_title") or ""),
        "meaning_markdown": str(payload.get("meaning_markdown") or ""),
    }
    if "context_hidden" in payload:
        save_kwargs["context_hidden"] = payload.get("context_hidden")

    try:
        item = handler.app.save_vocab_card(**save_kwargs)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_vocab_review_submit_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.submit_vocab_review(
            card_key=str(payload.get("card_key") or ""),
            rating=str(payload.get("rating") or ""),
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_vocab_delete_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    card_key = str(payload.get("card_key") or "")
    try:
        item = handler.app.delete_vocab_card(card_key)
    except RuntimeError as exc:
        status = HTTPStatus.BAD_REQUEST if str(exc) == "Choose a vocabulary card to delete." else HTTPStatus.NOT_FOUND
        handler.respond_json(status, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_vocab_basket_request(handler):
    try:
        items = handler.app.list_vocab_basket()
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"items": items})


def handle_vocab_basket_add_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    try:
        replace_ids = payload.get("replace_ids")
        sentences = payload.get("sentences")
        items, added = handler.app.add_vocab_basket_items(
            payload.get("words"),
            str(payload.get("sentence") or ""),
            replace_ids if isinstance(replace_ids, list) else [],
            [str(sentence or "") for sentence in sentences] if isinstance(sentences, list) else None,
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "items": items, "added": added})


def handle_vocab_basket_delete_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return

    try:
        ids = payload.get("ids")
        if not isinstance(ids, list):
            ids = [payload.get("id")]
        items, deleted = handler.app.delete_vocab_basket_items([str(item_id or "") for item_id in ids])
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "items": items, "deleted": deleted})
