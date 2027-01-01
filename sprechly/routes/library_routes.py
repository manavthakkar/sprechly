import json
import sqlite3
import sys
from http import HTTPStatus

from sprechly.openai_client import pin_text_provider
from sprechly.routes.request_guard import (
    is_same_origin_request,
    refuse_billed_text_from_other_devices,
    require_local_app_request,
    restrict_text_billing,
)


EASY_GERMAN_MAX_UPLOAD_BYTES = 512 * 1024 * 1024


def _merge_tags_from_payload(app, payload):
    if any(key in payload for key in ("tags", "topics", "format_label", "format_key", "type")):
        return app.merge_library_tags(
            tags=payload.get("tags"),
            topics=payload.get("topics"),
            format_label=payload.get("format_label"),
            format_key=payload.get("format_key"),
            legacy_type=payload.get("type"),
        )
    return None


def _optional_index_text(value):
    # Numeric 0 is a real word position, so only None/False count as missing.
    if value is None or value is False:
        return ""
    return str(value)


def handle_library_list_request(handler):
    handler.respond_json(HTTPStatus.OK, {"items": handler.app.list_saved_items()})


def handle_text_create_progress_request(handler, query):
    operation_id = ""
    values = query.get("operation_id") or query.get("progress_id") or []
    if values:
        operation_id = str(values[0] or "")
    handler.respond_json(HTTPStatus.OK, handler.app.text_create_progress(operation_id))


def handle_youtube_import_status_request(handler, query):
    operation_id = ""
    values = query.get("operation_id") or query.get("progress_id") or []
    if values:
        operation_id = str(values[0] or "")
    handler.respond_json(HTTPStatus.OK, handler.app.youtube_import_status(operation_id))


def handle_library_preview_lines_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        preview = handler.app.preview_line_items_from_text(
            str(payload.get("text") or ""),
            conversation_enabled=payload.get("conversation_enabled"),
            line_texts=payload.get("line_texts"),
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, preview)


def _respond_with_text_create_progress(handler, payload, create_fn):
    """Run create_fn(progress_callback) while reporting to the client's progress id."""
    app = handler.app
    progress_id = str(payload.get("progress_id") or payload.get("operation_id") or "")
    if progress_id:
        app.update_text_create_progress(
            progress_id,
            active=True,
            phase="starting",
            current=0,
            total=0,
        )

    def update_progress(progress):
        if isinstance(progress, dict):
            app.update_text_create_progress(progress_id, **progress)

    try:
        item = create_fn(update_progress if progress_id else None)
    except ValueError as exc:
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=str(exc))
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=str(exc))
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except Exception as exc:
        # Anything else, e.g. a full disk while saving or a truncated audio
        # download (http.client.IncompleteRead). Never leave the progress entry
        # active, or the page would keep polling with Generate disabled.
        message = "Could not finish creating the text."
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=message)
        handler.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{message} {exc}".strip()})
        return

    if progress_id:
        app.update_text_create_progress(progress_id, active=False, phase="complete")
    handler.respond_json(HTTPStatus.OK, item)


def _without_translation(payload):
    # The German interface shows no English.
    return {"translate": False} if payload.get("language") == "de" else {}


@restrict_text_billing
def handle_text_create_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    provider = str(payload.get("provider") or "")
    if app.normalize_text_create_provider(provider) == app.TEXT_CREATE_PROVIDER_OPENAI:
        if refuse_billed_text_from_other_devices(handler):
            return

    create_kwargs = {
        "title": str(payload.get("title") or ""),
        "text": str(payload.get("text") or ""),
        "voice": str(payload.get("voice") or app.DEFAULT_VOICE_NAME),
        "secondary_voice": str(payload.get("secondary_voice") or ""),
        "conversation_enabled": payload.get("conversation_enabled"),
        "conversation_speakers": payload.get("conversation_speakers"),
        "instructions": str(payload.get("prompt") or ""),
        "source": payload.get("source") if "source" in payload else None,
        "line_texts": payload.get("line_texts"),
        "tags": _merge_tags_from_payload(app, payload),
        "replace_slug": str(payload.get("replace_slug") or ""),
        "provider": provider,
        "keep_local_conversation": payload.get("keep_local_conversation") is True,
        **_without_translation(payload),
    }

    def create(progress_callback):
        if progress_callback:
            return app.create_item_from_text(**create_kwargs, progress_callback=progress_callback)
        return app.create_item_from_text(**create_kwargs)

    _respond_with_text_create_progress(handler, payload, create)


@restrict_text_billing
def handle_description_create_request(handler):
    app = handler.app
    # Generation spends the user's ChatGPT plan and may bill OpenAI TTS, so
    # only the local app's own pages may start it.
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="AI text generation is available only from the local Sprechly app.",
    ):
        return
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Send the request as a JSON object."})
        return

    description = payload.get("description")
    provider = payload.get("provider")
    progress_id = payload.get("progress_id")
    if not isinstance(description, str):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Describe the text you want first."})
        return
    if provider is not None and not isinstance(provider, str):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Choose the audio as text."})
        return
    if progress_id is not None and not isinstance(progress_id, str):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "The progress id must be text."})
        return
    provider = provider or ""

    def create(progress_callback):
        return app.create_item_from_description(
            description, provider=provider, progress_callback=progress_callback, **_without_translation(payload),
        )

    _respond_with_text_create_progress(handler, payload, create)


def handle_speech_text_create_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = app.create_speech_text_item(
            title=str(payload.get("title") or ""),
            text=str(payload.get("text") or ""),
            source=payload.get("source") if "source" in payload else None,
            conversation_enabled=payload.get("conversation_enabled"),
            tags=_merge_tags_from_payload(app, payload),
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_youtube_import_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        download_video = payload.get("download_video", False)
        if not isinstance(download_video, bool):
            raise ValueError("download_video must be a boolean.")
        status = app.start_youtube_import_job(
            title=str(payload.get("title") or ""),
            youtube_url=str(payload.get("youtube_url") or payload.get("url") or ""),
            tags=_merge_tags_from_payload(app, payload),
            download_video=download_video,
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.ACCEPTED, status)


def handle_easy_german_import_request(handler):
    app = handler.app
    fields, files, parse_error = handler.read_multipart_form(max_bytes=EASY_GERMAN_MAX_UPLOAD_BYTES)
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        audio = files.get("audio") if isinstance(files, dict) else None
        transcript = files.get("transcript") if isinstance(files, dict) else None
        raw_tags = fields.get("tags", "") if isinstance(fields, dict) else ""
        try:
            tags = json.loads(raw_tags) if raw_tags else None
        except json.JSONDecodeError:
            handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Easy German tags."})
            return
        if tags is not None and not isinstance(tags, list):
            handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Easy German tags."})
            return

        try:
            item = app.create_easy_german_library_item(
                title=str(fields.get("title") or ""),
                audio_filename=str((audio or {}).get("filename") or ""),
                audio_bytes=None,
                transcript_filename=str((transcript or {}).get("filename") or ""),
                transcript_bytes=None,
                tags=tags,
                audio_file=(audio or {}).get("file"),
                transcript_file=(transcript or {}).get("file"),
            )
        except ValueError as exc:
            handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return
        except RuntimeError as exc:
            handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
            return
    finally:
        handler.close_multipart_files(files)

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_load_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.load_saved_item(str(payload.get("slug") or ""))
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_update_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = app.update_saved_item_metadata(
            slug=str(payload.get("slug") or ""),
            tags=_merge_tags_from_payload(app, payload),
            favorite=payload.get("favorite"),
            source=payload.get("source") if "source" in payload else None,
            title=payload.get("title") if "title" in payload else None,
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_line_note_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.update_saved_item_line_note(
            slug=str(payload.get("slug") or ""),
            line_id=payload.get("line_id"),
            note_markdown=payload.get("note_markdown"),
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_transcript_word_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.update_saved_item_transcript_word(
            slug=str(payload.get("slug") or ""),
            line_id=payload.get("line_id"),
            word_index=payload.get("word_index"),
            replacement=str(payload.get("replacement") or ""),
            expected_word=str(payload.get("expected_word") or ""),
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_speech_meaning_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.update_saved_item_speech_meaning(
            slug=str(payload.get("slug") or ""),
            line_id=payload.get("line_id"),
            key=str(payload.get("key") or ""),
            token_index=_optional_index_text(payload.get("token_index")),
            occurrence_index=_optional_index_text(payload.get("occurrence_index")),
            word=str(payload.get("word") or ""),
            surface_word=str(payload.get("surface_word") or ""),
            context=str(payload.get("context") or ""),
            lemma=str(payload.get("lemma") or ""),
            meaning_markdown=str(payload.get("meaning_markdown") or ""),
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


def handle_library_speech_mark_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        item = handler.app.update_saved_item_speech_mark(
            slug=str(payload.get("slug") or ""),
            line_id=payload.get("line_id"),
            key=str(payload.get("key") or ""),
            token_index=_optional_index_text(payload.get("token_index")),
            occurrence_index=_optional_index_text(payload.get("occurrence_index")),
            word=str(payload.get("word") or ""),
            surface_word=str(payload.get("surface_word") or ""),
            context=str(payload.get("context") or ""),
            marked=payload.get("marked") is not False,
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, item)


@restrict_text_billing
def handle_library_english_translation_request(handler):
    app = handler.app
    if refuse_billed_text_from_other_devices(handler):
        return
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return
    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return
    # The provider named in the confirmation; a different one fails before the first batch.
    pin_text_provider(payload.get("ai_provider"))

    progress_id = str(payload.get("progress_id") or "")
    if progress_id:
        app.update_text_create_progress(progress_id, active=True, phase="starting", current=0, total=0)

    def update_progress(progress):
        if progress_id and isinstance(progress, dict):
            app.update_text_create_progress(progress_id, **progress)

    try:
        item = app.translate_saved_item_english(
            str(payload.get("slug") or ""),
            progress_callback=update_progress if progress_id else None,
        )
    except ValueError as exc:
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=str(exc))
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=str(exc))
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except Exception as exc:
        # Never leave the progress entry stuck at "translating".
        message = "Could not save the English translation."
        if progress_id:
            app.update_text_create_progress(progress_id, active=False, phase="error", error=message)
        handler.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{message} {exc}".strip()})
        return

    if progress_id:
        app.update_text_create_progress(progress_id, active=False, phase="complete")
    handler.respond_json(HTTPStatus.OK, item)


def handle_library_add_samples_request(handler):
    if not is_same_origin_request(handler, mutation=True):
        handler.respond_json(HTTPStatus.FORBIDDEN, {"error": "Add sample texts from the Sprechly app."})
        return
    payload, parse_error = handler.read_json_body()
    if parse_error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error or {"error": "Send the request as a JSON object."})
        return
    try:
        result = handler.app.add_sample_items()
    except (OSError, ValueError) as exc:
        print(f"Could not add the sample texts: {exc}", file=sys.stderr)
        # str(exc) would show file paths, and a failed folder copy has no strerror.
        reason = getattr(exc, "strerror", None) or "Check free disk space and folder permissions, then try again"
        handler.respond_json(
            HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Could not add the sample texts. {reason}."}
        )
        return
    handler.respond_json(HTTPStatus.OK, result)


def handle_library_delete_request(handler):
    app = handler.app
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    slug = str(payload.get("slug") or "")
    if not app.clean_text(slug):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Choose a saved practice to delete."})
        return

    try:
        payload = app.delete_saved_item(slug)
    except RuntimeError as exc:
        status = HTTPStatus.BAD_REQUEST if str(exc) == "Saved practice slug is invalid." else HTTPStatus.NOT_FOUND
        handler.respond_json(status, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, payload)


def handle_library_practice_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    if not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "Request body must be a JSON object."})
        return
    tracking = {}
    if "log_id" in payload:
        tracking = {key: payload.get(key) for key in ("log_id", "created_at", "practiced_at")}
    try:
        item = handler.app.mark_saved_item_practiced(
            str(payload.get("slug") or ""),
            practice_seconds=payload.get("practice_seconds"),
            count_session=payload.get("count_session", True),
            **tracking,
        )
    except (OSError, sqlite3.Error, ValueError, OverflowError):
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not save practice for this text."})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    if item is None:
        handler.respond_json(HTTPStatus.OK, {"ok": True, "skipped": True})
        return
    handler.respond_json(
        HTTPStatus.OK,
        {
            "ok": True,
            "slug": item["slug"],
            "last_practiced_at": item["last_practiced_at"],
            "practice_count": item["practice_count"],
            "practice_seconds": item["practice_seconds"],
        },
    )


def handle_library_playback_progress_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        progress = handler.app.save_saved_item_playback_progress(
            str(payload.get("slug") or ""),
            word_index=payload.get("word_index"),
            total_words=payload.get("total_words"),
            position_version=payload.get("position_version"),
            created_at=payload.get("created_at"),
        )
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, {"ok": True, "playback_progress": progress})
