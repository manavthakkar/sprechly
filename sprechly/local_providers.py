import base64
import json
import os
import subprocess
import tempfile
from pathlib import Path
from socket import timeout as SocketTimeout
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sprechly.config import (
    DEFAULT_THORSTEN_VOICE_NAME,
    LIBRETRANSLATE_API_KEY,
    LIBRETRANSLATE_API_URL,
    LIBRETRANSLATE_TIMEOUT_SECONDS,
    THORSTEN_PIPER_BIN,
    THORSTEN_PIPER_CONFIG,
    THORSTEN_PIPER_MODEL,
    THORSTEN_PIPER_MODEL_HIGH,
    THORSTEN_PIPER_MODEL_LOW,
    THORSTEN_PIPER_MODEL_MEDIUM,
    THORSTEN_TTS_TIMEOUT_SECONDS,
    THORSTEN_TTS_URL,
    THORSTEN_VOICE_OPTIONS,
)
from sprechly.text_processing import clean_text, normalize_translation_text


THORSTEN_VOICE_NAME = "thorsten"
THORSTEN_PIPER_MODEL_BY_VOICE = {
    "thorsten-low": THORSTEN_PIPER_MODEL_LOW,
    "thorsten-medium": THORSTEN_PIPER_MODEL_MEDIUM,
    "thorsten-high": THORSTEN_PIPER_MODEL_HIGH,
}


def _read_http_error(exc):
    try:
        return exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""


def _urlopen_request(request, timeout_seconds, urlopen_fn=None, provider_name="Local provider"):
    opener = urlopen_fn or urlopen
    try:
        with opener(request, timeout=timeout_seconds) as response:
            return response.read()
    except SocketTimeout as exc:
        raise RuntimeError(f"{provider_name} request timed out.") from exc
    except HTTPError as exc:
        detail = _read_http_error(exc)
        raise RuntimeError(detail or f"{provider_name} request failed.") from exc
    except URLError as exc:
        reason = getattr(exc, "reason", None)
        if isinstance(reason, SocketTimeout):
            raise RuntimeError(f"{provider_name} request timed out.") from exc
        url = getattr(request, "full_url", "")
        detail = f" at {url}" if url else ""
        raise RuntimeError(f"Could not reach {provider_name}{detail}.") from exc


def normalize_libretranslate_url(url):
    base = clean_text(url)
    if not base:
        return LIBRETRANSLATE_API_URL
    trimmed = base.rstrip("/")
    return trimmed if trimmed.endswith("/translate") else f"{trimmed}/translate"


def normalize_thorsten_voice_name(
    voice,
    voice_options=THORSTEN_VOICE_OPTIONS,
    default_voice=DEFAULT_THORSTEN_VOICE_NAME,
):
    candidate = clean_text(voice).lower()
    if candidate == THORSTEN_VOICE_NAME:
        return default_voice
    if candidate in voice_options:
        return candidate
    return default_voice


def parse_libretranslate_response(payload, expected_count):
    if not isinstance(payload, dict):
        return None
    translated = payload.get("translatedText")
    if isinstance(translated, list):
        values = [normalize_translation_text(item) for item in translated]
    elif expected_count == 1:
        values = [normalize_translation_text(translated)]
    else:
        return None
    if len(values) != expected_count or any(not value for value in values):
        return None
    return values


def translate_sentences_with_libretranslate(
    sentences,
    api_url=LIBRETRANSLATE_API_URL,
    api_key=LIBRETRANSLATE_API_KEY,
    source_language="de",
    target_language="en",
    timeout_seconds=LIBRETRANSLATE_TIMEOUT_SECONDS,
    urlopen_fn=None,
):
    batch = [clean_text(sentence) for sentence in sentences or [] if clean_text(sentence)]
    if not batch:
        return []

    fields = {
        "q": batch,
        "source": source_language,
        "target": target_language,
        "format": "text",
    }
    if clean_text(api_key):
        fields["api_key"] = clean_text(api_key)
    request = Request(
        normalize_libretranslate_url(api_url),
        data=urlencode(fields, doseq=True).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    raw = _urlopen_request(
        request,
        timeout_seconds,
        urlopen_fn=urlopen_fn,
        provider_name="LibreTranslate",
    )
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("LibreTranslate returned invalid JSON.") from exc
    translations = parse_libretranslate_response(payload, len(batch))
    if translations is None and len(batch) > 1:
        recovered = []
        for sentence in batch:
            recovered.extend(
                translate_sentences_with_libretranslate(
                    [sentence],
                    api_url=api_url,
                    api_key=api_key,
                    source_language=source_language,
                    target_language=target_language,
                    timeout_seconds=timeout_seconds,
                    urlopen_fn=urlopen_fn,
                )
            )
        return recovered
    if translations is None:
        raise RuntimeError("LibreTranslate response did not match the sentence count.")
    return translations


def thorsten_audio_from_http(
    text,
    voice=None,
    tts_url=THORSTEN_TTS_URL,
    timeout_seconds=THORSTEN_TTS_TIMEOUT_SECONDS,
    voice_options=THORSTEN_VOICE_OPTIONS,
    default_voice=DEFAULT_THORSTEN_VOICE_NAME,
    urlopen_fn=None,
):
    endpoint = clean_text(tts_url)
    if not endpoint:
        return None
    request = Request(
        endpoint,
        data=json.dumps({
            "text": clean_text(text),
            "voice": normalize_thorsten_voice_name(
                voice,
                voice_options=voice_options,
                default_voice=default_voice,
            ),
        }).encode("utf-8"),
        headers={
            "Accept": "audio/wav, audio/mpeg, application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    raw = _urlopen_request(
        request,
        timeout_seconds,
        urlopen_fn=urlopen_fn,
        provider_name="Thorsten TTS",
    )
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return raw
    encoded_audio = clean_text(payload.get("audio") or payload.get("audioContent"))
    if not encoded_audio:
        raise RuntimeError("Thorsten TTS response did not include audio.")
    try:
        return base64.b64decode(encoded_audio)
    except ValueError as exc:
        raise RuntimeError("Thorsten TTS response included invalid audio.") from exc


def thorsten_audio_from_piper(
    text,
    voice=None,
    piper_model=THORSTEN_PIPER_MODEL,
    piper_models=None,
    piper_bin=THORSTEN_PIPER_BIN,
    piper_config=THORSTEN_PIPER_CONFIG,
    timeout_seconds=THORSTEN_TTS_TIMEOUT_SECONDS,
    voice_options=THORSTEN_VOICE_OPTIONS,
    default_voice=DEFAULT_THORSTEN_VOICE_NAME,
    run_fn=None,
):
    selected_voice = normalize_thorsten_voice_name(
        voice,
        voice_options=voice_options,
        default_voice=default_voice,
    )
    models_by_voice = {
        **THORSTEN_PIPER_MODEL_BY_VOICE,
        **(piper_models if isinstance(piper_models, dict) else {}),
    }
    model = clean_text(models_by_voice.get(selected_voice)) or clean_text(piper_model)
    if not model:
        return None
    runner = run_fn or subprocess.run
    with tempfile.TemporaryDirectory(prefix="sprechly-thorsten-") as temp_dir:
        output_path = Path(temp_dir) / "speech.wav"
        command = [
            clean_text(piper_bin) or "piper",
            "--model",
            model,
            "--output_file",
            str(output_path),
        ]
        config = clean_text(piper_config)
        if config:
            command.extend(["--config", config])
        try:
            completed = runner(
                command,
                input=f"{clean_text(text)}\n",
                # Windows would use its regional encoding on both sides, which lacks letters such as ř.
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"},
                capture_output=True,
                check=False,
                timeout=timeout_seconds,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(f"Thorsten Piper binary was not found: {command[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Thorsten Piper TTS timed out.") from exc
        if completed.returncode != 0:
            detail = clean_text(completed.stderr) or clean_text(completed.stdout)
            raise RuntimeError(detail or "Thorsten Piper TTS failed.")
        if not output_path.is_file():
            raise RuntimeError("Thorsten Piper TTS did not create audio.")
        return output_path.read_bytes()


def request_thorsten_audio(
    text,
    voice=None,
    tts_url=THORSTEN_TTS_URL,
    piper_model=THORSTEN_PIPER_MODEL,
    piper_models=None,
    piper_bin=THORSTEN_PIPER_BIN,
    piper_config=THORSTEN_PIPER_CONFIG,
    timeout_seconds=THORSTEN_TTS_TIMEOUT_SECONDS,
    voice_options=THORSTEN_VOICE_OPTIONS,
    default_voice=DEFAULT_THORSTEN_VOICE_NAME,
    urlopen_fn=None,
    run_fn=None,
):
    normalized_text = clean_text(text)
    if not normalized_text:
        raise RuntimeError("Missing text for Thorsten speech generation.")

    audio = thorsten_audio_from_http(
        normalized_text,
        voice=voice,
        tts_url=tts_url,
        timeout_seconds=timeout_seconds,
        voice_options=voice_options,
        default_voice=default_voice,
        urlopen_fn=urlopen_fn,
    )
    if audio is not None:
        return audio

    audio = thorsten_audio_from_piper(
        normalized_text,
        voice=voice,
        piper_model=piper_model,
        piper_models=piper_models,
        piper_bin=piper_bin,
        piper_config=piper_config,
        timeout_seconds=timeout_seconds,
        voice_options=voice_options,
        default_voice=default_voice,
        run_fn=run_fn,
    )
    if audio is not None:
        return audio

    raise RuntimeError(
        "Thorsten TTS is not configured. Set SPRECHLY_THORSTEN_TTS_URL or SPRECHLY_THORSTEN_PIPER_MODEL."
    )
