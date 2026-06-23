import os
from http import HTTPStatus


def handle_status_request(handler):
    app = handler.app
    api_key_present = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    payload = {
        "ready": True,
        "api_key_present": api_key_present,
        "cache_dir": str(app.CACHE_DIR),
        "voice_preview_dir": str(app.VOICE_PREVIEW_DIR),
        "library_dir": str(app.LIBRARY_DIR),
        "stats_path": str(app.STATS_PATH),
        "saved_count": len(app.list_saved_items()),
        "voice_options": app.SUPPORTED_VOICE_OPTIONS,
        "default_voice": app.DEFAULT_VOICE_NAME,
        "thorsten_voice_options": app.THORSTEN_VOICE_OPTIONS,
        "default_thorsten_voice": app.DEFAULT_THORSTEN_VOICE_NAME,
        "default_voice_prompt": app.DEFAULT_VOICE_INSTRUCTIONS,
    }
    if not api_key_present:
        payload["warning"] = "OPENAI_API_KEY is not set. You can still load saved practice."
    handler.respond_json(HTTPStatus.OK, payload)


def handle_voice_previews_request(handler):
    try:
        preview_urls = handler.app.build_voice_preview_urls()
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(
        HTTPStatus.OK,
        {
            "preview_text_template": handler.app.VOICE_PREVIEW_TEMPLATE,
            "preview_urls": preview_urls,
        },
    )
