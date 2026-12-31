from http import HTTPStatus

from sprechly.api_keys import anthropic_key, openai_key
from sprechly.config import ANTHROPIC_TEXT_MODEL, SETTINGS_LOCATION
from sprechly.local_downloads import SPEECH_MODELS
from sprechly.openai_client import text_key_provider
from sprechly.routes.request_guard import is_local_app_request, is_phone_request, require_local_app_request


def handle_status_request(handler):
    app = handler.app
    key_status = all_key_status()
    local_app_request = is_local_app_request(handler)
    if not local_app_request:
        # The key's last characters stay with pages on this computer.
        key_status["api_key_hint"] = key_status["anthropic_key_hint"] = ""
    api_key_present = key_status["api_key_present"]
    try:
        chatgpt = app.get_chatgpt_auth().status()
    except (RuntimeError, OSError):
        chatgpt = {"ready": False, "connected": None}
    key_provider = text_key_provider(chatgpt["connected"], key_status) if local_app_request else ""
    vocab_review_audio_voice = app.DEFAULT_THORSTEN_VOICE_NAME
    try:
        vocab_review_audio_voice = app.default_local_voice()
        vocab_review_audio_ready = bool(app.local_voice_status(vocab_review_audio_voice).get("ready"))
    except Exception:
        vocab_review_audio_ready = False
    payload = {
        "ready": True,
        **key_status,
        "ai_ready": bool(chatgpt["ready"] or key_provider),
        "ai_provider": key_provider or "chatgpt",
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
        # Every local voice. The names are from when Thorsten was the only one.
        "thorsten_voice_options": app.local_voice_options(),
        "default_thorsten_voice": app.preferred_local_voice(),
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
    payload["phone_connection"] = is_phone_request(handler)
    if payload["phone_connection"]:
        # Keys, accounts and folder names of this computer stay on it.
        payload.pop("warning", None)
        payload.update((field, type(payload[field])()) for field in (
            *key_status, "ai_ready", "chatgpt_connected", "cache_dir", "voice_preview_dir", "library_dir", "stats_path",
        ))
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
    status = handler.app.local_provider_status()
    if is_phone_request(handler):
        # The rest names folders and services of this computer.
        status = {
            "recognition": status["recognition"],
            "voices": [{"voice": voice["voice"], "ready": voice["ready"]} for voice in status["voices"]],
        }
    handler.respond_json(HTTPStatus.OK, status)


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
    if part not in ("", "voice", "translation", *SPEECH_MODELS):
        *names, last = SPEECH_MODELS
        handler.respond_json(HTTPStatus.BAD_REQUEST, {
            "error": f"part must be voice, translation, {', '.join(names)} or {last}.",
        })
        return

    try:
        if part in SPEECH_MODELS:
            status = handler.app.install_speech_part(part)
        else:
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


API_KEY_ROUTES = {
    "/api/openai-key", "/api/openai-key/delete", "/api/openai-key/text",
    "/api/anthropic-key", "/api/anthropic-key/delete", "/api/anthropic-key/text", "/api/anthropic-key/model",
}


def all_key_status():
    return {**openai_key.key_status(), **anthropic_key.key_status()}


def handle_openai_key_request(handler, route):
    if not require_local_app_request(
        handler,
        mutation=True,
        error_message="API keys can be changed only from the local Sprechly app.",
    ):
        return
    payload, error = handler.read_json_body()
    if error or not isinstance(payload, dict):
        handler.respond_json(HTTPStatus.BAD_REQUEST, error or {"error": "Expected a JSON object."})
        return
    key = anthropic_key if route.startswith("/api/anthropic-key") else openai_key
    try:
        if route.endswith("/delete"):
            key.remove_api_key()
        elif route.endswith("/text"):
            key.set_text_enabled(payload.get("enabled"))
        elif route.endswith("/model"):
            key.choose_model(payload.get("model"))
        else:
            key.save_api_key(payload.get("api_key"))
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return
    except RuntimeError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except OSError:
        handler.respond_json(HTTPStatus.SERVICE_UNAVAILABLE,
                             {"error": f"Could not save the {key.name} key settings. Please try again."})
        return
    handler.respond_json(HTTPStatus.OK, all_key_status())


def handle_openai_key_status_request(handler):
    if not require_local_app_request(handler, error_message="API keys are available only to the local Sprechly app."):
        return
    handler.respond_json(HTTPStatus.OK, all_key_status())


def handle_anthropic_models_request(handler):
    """The Claude models the key may use, the saved choice ("" is automatic) and the one in use."""
    if not require_local_app_request(handler, error_message="API keys are available only to the local Sprechly app."):
        return
    try:
        models = anthropic_key.models(refresh=True)
        active_model = anthropic_key.text_model()
    except ValueError as exc:
        handler.respond_json(HTTPStatus.BAD_GATEWAY, {"error": str(exc)})
        return
    except RuntimeError:
        # Without the list, still show the saved choice, which AI requests keep using.
        models, active_model = [], anthropic_key.chosen_model() or ANTHROPIC_TEXT_MODEL
    handler.respond_json(HTTPStatus.OK, {
        "models": models, "model": anthropic_key.chosen_model(), "active_model": active_model,
    })
