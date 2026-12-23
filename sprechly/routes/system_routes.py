from http import HTTPStatus

from sprechly import openai_key
from sprechly.config import SETTINGS_LOCATION
from sprechly.openai_client import text_key_ready
from sprechly.routes.request_guard import is_local_app_request, require_local_app_request


def handle_status_request(handler):
    app = handler.app
    key_status = openai_key.key_status()
    local_app_request = is_local_app_request(handler)
    if not local_app_request:
        # The key's last characters stay with pages on this computer.
        key_status["api_key_hint"] = ""
    api_key_present = key_status["api_key_present"]
    try:
        chatgpt = app.get_chatgpt_auth().status()
    except (RuntimeError, OSError):
        chatgpt = {"ready": False, "connected": None}
    uses_api_key = local_app_request and text_key_ready(chatgpt["connected"], key_status)
    vocab_review_audio_voice = app.DEFAULT_THORSTEN_VOICE_NAME
    try:
        vocab_review_audio_voice = app.default_ready_thorsten_voice()
        vocab_review_audio_ready = bool(app.thorsten_model_status(vocab_review_audio_voice).get("ready"))
    except Exception:
        vocab_review_audio_ready = False
    payload = {
        "ready": True,
        **key_status,
        "ai_ready": chatgpt["ready"] or uses_api_key,
        "ai_provider": "api_key" if uses_api_key else "chatgpt",
        "chatgpt_connected": bool(chatgpt["connected"]),
        "local_app_request": local_app_request,
        "cache_dir": str(app.CACHE_DIR),
        "voice_preview_dir": str(app.VOICE_PREVIEW_DIR),
        "library_dir": str(app.LIBRARY_DIR),
        "stats_path": str(app.STATS_PATH),
        "saved_count": len(app.list_saved_items()),
        "voice_options": app.SUPPORTED_VOICE_OPTIONS,
        "retired_voice_options": app.RETIRED_VOICE_OPTIONS,
        "default_voice": app.DEFAULT_VOICE_NAME,
        "thorsten_voice_options": app.THORSTEN_VOICE_OPTIONS,
        "default_thorsten_voice": app.DEFAULT_THORSTEN_VOICE_NAME,
        "vocab_review_audio_voice": vocab_review_audio_voice,
        "vocab_review_audio_ready": vocab_review_audio_ready,
        "default_voice_prompt": app.DEFAULT_VOICE_INSTRUCTIONS,
    }
    if chatgpt["connected"] is None:
        payload["warning"] = "Could not read the saved ChatGPT connection. AI features are unavailable."
    elif not payload["ai_ready"] and local_app_request and not chatgpt["connected"]:
        payload["warning"] = (
            f"Connect ChatGPT or enable “Use my API key for AI features” in {SETTINGS_LOCATION} under AI & voice. "
            "You can still load saved practice and use Local TTS."
        )
    elif not payload["ai_ready"]:
        payload["warning"] = f"Connect ChatGPT in {SETTINGS_LOCATION} on this computer to use AI features."
    elif not api_key_present:
        payload["warning"] = (
            "No OpenAI API key is set, so OpenAI TTS is unavailable. Local TTS still works."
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
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="Local voice and translation can be set up only from the local Sprechly app.",
    ):
        return
    payload, parse_error = handler.read_json_body()
    if parse_error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, parse_error or {"error": "Expected a JSON object."})
        return

    part = payload.get("part", "")
    if part not in ("", "voice", "translation"):
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": "part must be voice or translation."})
        return

    try:
        status = handler.app.install_local_provider_voice(
            str(payload.get("voice") or ""),
            part=part,
        )
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except Exception as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return

    handler.respond_json(HTTPStatus.OK, status)


OPENAI_KEY_ROUTES = {"/api/openai-key", "/api/openai-key/delete", "/api/openai-key/text"}


def handle_openai_key_request(handler, route):
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="The OpenAI API key can be changed only from the local Sprechly app.",
    ):
        return
    payload, error = handler.read_json_body()
    if error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "Expected a JSON object."})
        return
    try:
        if route == "/api/openai-key/delete":
            openai_key.remove_api_key()
        elif route == "/api/openai-key/text":
            openai_key.set_text_enabled(payload.get("enabled"))
        else:
            openai_key.save_api_key(payload.get("api_key"))
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Could not save the OpenAI key settings. Please try again."})
        return
    handler.respond_json(HTTPStatus.OK, openai_key.key_status())


def handle_openai_key_status_request(handler):
    if not require_local_app_request(handler, error_message="The OpenAI API key is available only to the local Sprechly app."):
        return
    handler.respond_json(HTTPStatus.OK, openai_key.key_status())
