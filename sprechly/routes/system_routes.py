import os
from http import HTTPStatus

from sprechly.config import SETTINGS_LOCATION
from sprechly.routes.request_guard import is_local_app_request


def handle_status_request(handler):
    app = handler.app
    api_key_present = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    try:
        chatgpt = app.get_chatgpt_auth().status()
    except (RuntimeError, OSError):
        chatgpt = {"ready": False, "connected": False}
    vocab_review_audio_voice = app.DEFAULT_THORSTEN_VOICE_NAME
    try:
        vocab_review_audio_ready = bool(app.thorsten_model_status(vocab_review_audio_voice).get("ready"))
    except Exception:
        vocab_review_audio_ready = False
    payload = {
        "ready": True,
        "api_key_present": api_key_present,
        "ai_ready": chatgpt["ready"],
        "ai_provider": "chatgpt",
        "chatgpt_connected": chatgpt["connected"],
        # Whether this page may start loopback-only actions such as AI text
        # generation. ai_ready only says the plan is connected; a page opened
        # over the LAN is still refused.
        "local_app_request": is_local_app_request(handler),
        "cache_dir": str(app.CACHE_DIR),
        "voice_preview_dir": str(app.VOICE_PREVIEW_DIR),
        "library_dir": str(app.LIBRARY_DIR),
        "stats_path": str(app.STATS_PATH),
        "saved_count": len(app.list_saved_items()),
        "voice_options": app.SUPPORTED_VOICE_OPTIONS,
        "default_voice": app.DEFAULT_VOICE_NAME,
        "thorsten_voice_options": app.THORSTEN_VOICE_OPTIONS,
        "default_thorsten_voice": app.DEFAULT_THORSTEN_VOICE_NAME,
        "vocab_review_audio_voice": vocab_review_audio_voice,
        "vocab_review_audio_ready": vocab_review_audio_ready,
        "default_voice_prompt": app.DEFAULT_VOICE_INSTRUCTIONS,
    }
    if not chatgpt["ready"]:
        payload["warning"] = (
            f"Continue with ChatGPT in {SETTINGS_LOCATION} to use AI features. "
            "You can still load saved practice and use Local TTS."
        )
    elif not api_key_present:
        payload["warning"] = (
            "OPENAI_API_KEY is not set, so OpenAI TTS is unavailable. Local TTS still works."
        )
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


def handle_local_provider_status_request(handler):
    handler.respond_json(HTTPStatus.OK, handler.app.local_provider_status())


def handle_local_provider_install_request(handler):
    payload, parse_error = handler.read_json_body()
    if parse_error:
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error)
        return

    try:
        status = handler.app.install_local_provider_voice(
            str(payload.get("voice") or ""),
            force=bool(payload.get("force")),
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except Exception as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, status)
