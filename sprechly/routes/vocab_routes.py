from http import HTTPStatus

from sprechly import vocab as vocab_service
from sprechly.routes.request_guard import (
    is_local_app_request,
    refuse_billed_text_from_other_devices,
    restrict_text_billing,
)


@restrict_text_billing
def handle_vocab_meaning_request(handler):
    if refuse_billed_text_from_other_devices(handler):
        return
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
            include_review_delays=query.get("review_delays", ["1"])[0] != "0",
            summary_only=query.get("summary_only", ["0"])[0] == "1",
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, payload)


def handle_vocab_review_queue_request(handler, query):
    try:
        payload = handler.app.due_vocab_cards(limit=query.get("limit", ["20"])[0])
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, payload)


def handle_vocab_review_audio_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    # Only this computer's own page may spend the OpenAI key; other devices get Thorsten.
    openai_voice = str(payload.get("openai_voice") or "") if is_local_app_request(handler, mutation=True) else ""
    try:
        body, audio_format = handler.app.request_vocab_sentence_audio(
            text=str(payload.get("text") or ""),
            voice=str(payload.get("voice") or ""),
            openai_voice=openai_voice,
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
        vocab_service.vocab_review_audio_content_type(audio_format),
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
    for field in ("source_slug", "source_meaning_key"):
        if field in payload:
            save_kwargs[field] = str(payload.get(field) or "")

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

    review_kwargs = {
        "card_key": str(payload.get("card_key") or ""),
        "rating": str(payload.get("rating") or ""),
    }
    if "undo_token" in payload:
        review_kwargs["undo_token"] = str(payload["undo_token"] or "")
    if "expected_updated_at" in payload:
        review_kwargs["expected_updated_at"] = str(payload["expected_updated_at"] or "")
    try:
        item = handler.app.submit_vocab_review(**review_kwargs)
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    if item is None:
        handler.respond_json(HTTPStatus.CONFLICT, {"error": "This card changed. Start a new review to see what’s due."})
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
