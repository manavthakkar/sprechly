from pathlib import Path
from urllib.parse import quote

from sprechly.config import (
    DEFAULT_VOICE_INSTRUCTIONS,
    DEFAULT_VOICE_NAME,
    SPEECH_API_TIMEOUT_SECONDS,
    SPEECH_API_URL,
    SPEECH_FORMAT,
    SUPPORTED_VOICE_OPTIONS,
    VOICE_MODEL,
    VOICE_PREVIEW_DIR,
)
from sprechly.text_processing import clean_instructions, clean_text

VERBATIM_TTS_INSTRUCTIONS = (
    "Read the input text exactly as written, from the first word through the final punctuation. "
    "Speak every sentence once, in order. "
    "Do not omit, paraphrase, translate, summarize, add, or replace any words."
)


def _call_with_compat(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except TypeError:
        return func(*args[:1])


def normalize_voice_name(voice, supported_voice_options=SUPPORTED_VOICE_OPTIONS, default_voice=DEFAULT_VOICE_NAME):
    candidate = clean_text(voice).lower()
    if candidate in supported_voice_options:
        return candidate
    return default_voice


def resolve_voice_instructions(instructions=None, default_instructions=DEFAULT_VOICE_INSTRUCTIONS):
    candidate = clean_instructions(instructions)
    return candidate or default_instructions


def enforce_verbatim_tts_instructions(instructions):
    resolved = clean_instructions(instructions)
    if not resolved:
        return VERBATIM_TTS_INSTRUCTIONS
    return f"{resolved} {VERBATIM_TTS_INSTRUCTIONS}"


def speech_request_payload(
    text,
    voice=None,
    instructions=None,
    normalize_voice_name_fn=None,
    resolve_voice_instructions_fn=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
    default_instructions=DEFAULT_VOICE_INSTRUCTIONS,
    speech_format=SPEECH_FORMAT,
):
    normalized_text = clean_text(text)
    if not normalized_text:
        raise RuntimeError("Missing text for speech generation.")

    normalize_voice = normalize_voice_name_fn or normalize_voice_name
    resolve_instructions = resolve_voice_instructions_fn or resolve_voice_instructions
    selected_voice = _call_with_compat(
        normalize_voice,
        voice,
        supported_voice_options=supported_voice_options,
        default_voice=default_voice,
    )
    selected_instructions = _call_with_compat(
        resolve_instructions,
        instructions,
        default_instructions=default_instructions,
    )
    return {
        "text": normalized_text,
        "voice": selected_voice,
        "instructions": enforce_verbatim_tts_instructions(selected_instructions),
        "format": speech_format,
    }


def request_tts_audio(
    text,
    voice=None,
    instructions=None,
    post_json_fn=None,
    normalize_voice_name_fn=None,
    resolve_voice_instructions_fn=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
    default_instructions=DEFAULT_VOICE_INSTRUCTIONS,
    speech_api_url=SPEECH_API_URL,
    voice_model=VOICE_MODEL,
    speech_format=SPEECH_FORMAT,
    timeout_seconds=SPEECH_API_TIMEOUT_SECONDS,
):
    payload = speech_request_payload(
        text,
        voice=voice,
        instructions=instructions,
        normalize_voice_name_fn=normalize_voice_name_fn,
        resolve_voice_instructions_fn=resolve_voice_instructions_fn,
        supported_voice_options=supported_voice_options,
        default_voice=default_voice,
        default_instructions=default_instructions,
        speech_format=speech_format,
    )
    request_body = {
        "model": voice_model,
        "input": payload["text"],
        "voice": payload["voice"],
        "response_format": speech_format,
        "instructions": payload["instructions"],
    }
    if post_json_fn is None:
        raise RuntimeError("post_json_fn is required.")
    return post_json_fn(speech_api_url, request_body, timeout_seconds=timeout_seconds)


def voice_preview_asset_filename(
    voice,
    speech_format=SPEECH_FORMAT,
    normalize_voice_name_fn=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
):
    normalize_voice = normalize_voice_name_fn or normalize_voice_name
    return f"{_call_with_compat(normalize_voice, voice, supported_voice_options=supported_voice_options, default_voice=default_voice)}.{speech_format}"


def voice_preview_asset_path(
    voice,
    voice_preview_dir=VOICE_PREVIEW_DIR,
    speech_format=SPEECH_FORMAT,
    normalize_voice_name_fn=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
):
    return Path(voice_preview_dir) / voice_preview_asset_filename(
        voice,
        speech_format=speech_format,
        normalize_voice_name_fn=normalize_voice_name_fn,
        supported_voice_options=supported_voice_options,
        default_voice=default_voice,
    )


def voice_preview_asset_url(
    voice,
    speech_format=SPEECH_FORMAT,
    normalize_voice_name_fn=None,
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    default_voice=DEFAULT_VOICE_NAME,
):
    filename = voice_preview_asset_filename(
        voice,
        speech_format=speech_format,
        normalize_voice_name_fn=normalize_voice_name_fn,
        supported_voice_options=supported_voice_options,
        default_voice=default_voice,
    )
    return f"/assets/voice-previews/{quote(filename)}"


def build_voice_preview_urls(
    supported_voice_options=SUPPORTED_VOICE_OPTIONS,
    voice_preview_dir=VOICE_PREVIEW_DIR,
    speech_format=SPEECH_FORMAT,
    normalize_voice_name_fn=None,
    default_voice=DEFAULT_VOICE_NAME,
):
    preview_urls = {}
    for voice in supported_voice_options:
        path = voice_preview_asset_path(
            voice,
            voice_preview_dir=voice_preview_dir,
            speech_format=speech_format,
            normalize_voice_name_fn=normalize_voice_name_fn,
            supported_voice_options=supported_voice_options,
            default_voice=default_voice,
        )
        if not path.exists():
            raise RuntimeError(f"Voice preview asset is missing: {path.name}")
        preview_urls[voice] = voice_preview_asset_url(
            voice,
            speech_format=speech_format,
            normalize_voice_name_fn=normalize_voice_name_fn,
            supported_voice_options=supported_voice_options,
            default_voice=default_voice,
        )
    return preview_urls
