import os
import site
import sys
import sysconfig
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INSTALLED_ASSET_DIR_NAME = "sprechly-assets"
# Where user-facing messages send people to connect ChatGPT or pick a model.
SETTINGS_LOCATION = "Sprechly settings"


def add_bundled_certificates(environ=None, os_name=None):
    """Let HTTPS work on a fresh Windows, which adds a root certificate only once
    one of its own programs needs it. Python still reads the Windows ones too."""
    environ = os.environ if environ is None else environ
    if (os.name if os_name is None else os_name) == "nt":
        import certifi

        environ.setdefault("SSL_CERT_FILE", certifi.where())


def source_assets_available(source_root=ROOT):
    return (
        (source_root / "index.html").is_file()
        and (source_root / "static" / "js" / "main.js").is_file()
        and (source_root / "static" / "css" / "main.css").is_file()
        and (source_root / "assets" / "voice-previews").is_dir()
    )


def path_is_relative_to(path, parent):
    try:
        Path(path).expanduser().resolve().relative_to(Path(parent).expanduser().resolve())
    except (OSError, RuntimeError, ValueError):
        return False
    return True


def installed_asset_root_candidates(data_root=None, user_base=None, prefix=None, source_root=ROOT):
    candidates = []
    resolved_data_root = data_root if data_root is not None else sysconfig.get_path("data")
    resolved_prefix = prefix if prefix is not None else sys.prefix
    resolved_user_base = user_base if user_base is not None else site.getuserbase()

    roots = [resolved_data_root, resolved_prefix, resolved_user_base]
    source_under_prefix = (
        bool(resolved_prefix) and source_root and path_is_relative_to(source_root, resolved_prefix)
    )
    source_under_user_base = (
        bool(resolved_user_base) and source_root and path_is_relative_to(source_root, resolved_user_base)
    )
    if source_under_user_base and not source_under_prefix:
        roots = [resolved_user_base, resolved_data_root, resolved_prefix]

    for root in roots:
        if not root:
            continue
        candidate = Path(root).expanduser() / "share" / INSTALLED_ASSET_DIR_NAME
        if candidate not in candidates:
            candidates.append(candidate)

    return candidates


def resolve_asset_root(environ=None, source_root=ROOT, data_root=None, user_base=None, prefix=None):
    environ = os.environ if environ is None else environ
    configured = (environ.get("SPRECHLY_ASSET_DIR") or "").strip()
    if configured:
        return Path(configured).expanduser()
    if source_assets_available(source_root):
        return source_root

    candidates = installed_asset_root_candidates(
        data_root=data_root,
        user_base=user_base,
        prefix=prefix,
        source_root=source_root,
    )
    for candidate in candidates:
        if source_assets_available(candidate):
            return candidate
    return candidates[0]


def resolve_user_data_dir(environ=None, home=None, platform=None, os_name=None):
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    platform = sys.platform if platform is None else platform
    os_name = os.name if os_name is None else os_name

    configured = (environ.get("SPRECHLY_DATA_DIR") or "").strip()
    if configured:
        return Path(configured).expanduser()

    if platform == "darwin":
        return home / "Library" / "Application Support" / "Sprechly"
    if os_name == "nt":
        base = Path((environ.get("LOCALAPPDATA") or "").strip() or home / "AppData" / "Local")
        return base / "Sprechly"

    xdg_data_home = (environ.get("XDG_DATA_HOME") or "").strip()
    if xdg_data_home:
        return Path(xdg_data_home).expanduser() / "sprechly"
    return home / ".local" / "share" / "sprechly"


def source_data_layout_enabled(environ=None, source_root=ROOT):
    environ = os.environ if environ is None else environ
    return not (environ.get("SPRECHLY_DATA_DIR") or "").strip() and source_assets_available(source_root)


def resolve_data_paths(environ=None, source_root=ROOT):
    environ = os.environ if environ is None else environ
    if source_data_layout_enabled(environ=environ, source_root=source_root):
        return {
            "data_dir": source_root,
            "cache_dir": source_root / ".cache",
            "library_dir": source_root / "library",
            "app_data_dir": source_root / ".data",
        }

    data_dir = resolve_user_data_dir(environ=environ)
    return {
        "data_dir": data_dir,
        "cache_dir": data_dir / "cache",
        "library_dir": data_dir / "library",
        "app_data_dir": data_dir,
    }


ASSET_ROOT = resolve_asset_root()
_DATA_PATHS = resolve_data_paths()
DATA_DIR = _DATA_PATHS["data_dir"]
CACHE_DIR = _DATA_PATHS["cache_dir"]
VOICE_PREVIEW_DIR = ASSET_ROOT / "assets" / "voice-previews"
SPEECH_LEAD_IN_PATH = ASSET_ROOT / "assets" / "speech" / "lead-in.wav"
SAMPLE_LIBRARY_DIR = ASSET_ROOT / "assets" / "library-samples"
LIBRARY_DIR = _DATA_PATHS["library_dir"]
APP_DATA_DIR = _DATA_PATHS["app_data_dir"]
CHATGPT_AUTH_DIR = APP_DATA_DIR / "chatgpt"
OPENAI_KEY_PATH = APP_DATA_DIR / "openai" / "api_key.json"
ANTHROPIC_KEY_PATH = APP_DATA_DIR / "anthropic" / "api_key.json"
# Holds the private key as well.
PHONE_CERTIFICATE_PATH = APP_DATA_DIR / "phone" / "certificate.pem"
STATS_PATH = APP_DATA_DIR / "stats.json"
VOCAB_DECK_DIR = APP_DATA_DIR / "vocab_deck"
VOCAB_DECK_CARDS_DIR = VOCAB_DECK_DIR / "cards"
VOCAB_BASKET_PATH = VOCAB_DECK_DIR / "basket.json"
SPEAKING_DIR = APP_DATA_DIR / "speaking"
TAGEBUCH_DIR = APP_DATA_DIR / "tagebuch"
TAGEBUCH_ENTRIES_DIR = TAGEBUCH_DIR / "entries"
GERMAN_NOUNS_DIR = APP_DATA_DIR / "german-nouns"
LOCAL_PROVIDERS_DIR = APP_DATA_DIR / "local-providers"
INSTANCE_LOCK_PATH = APP_DATA_DIR / "running-app.lock"
# Also locked: another layout can share the library but not the data folder.
LIBRARY_LOCK_PATH = LIBRARY_DIR / ".running-app.lock"
# The port the Windows launcher always tries first: the browser keeps drafts per port.
BROWSER_PORT_PATH = APP_DATA_DIR / "browser-port"
# Where phone access listens while it is switched on. If the port is taken, the next free one is used.
PHONE_HOST = os.environ.get("SPRECHLY_PHONE_HOST", "").strip() or "0.0.0.0"
PHONE_PORT = int(os.environ.get("SPRECHLY_PHONE_PORT", "").strip() or 8484)
THORSTEN_MODELS_DIR = LOCAL_PROVIDERS_DIR / "thorsten"
SPEECH_MODELS_DIR = LOCAL_PROVIDERS_DIR / "speech"
LIBRETRANSLATE_DATA_DIR = LOCAL_PROVIDERS_DIR / "libretranslate"
LIBRETRANSLATE_MODELS_DIR = LIBRETRANSLATE_DATA_DIR / "packages"
LIBRETRANSLATE_CACHE_DIR = LIBRETRANSLATE_DATA_DIR / "cache"
LIBRETRANSLATE_CONFIG_DIR = LIBRETRANSLATE_DATA_DIR / "config"
GERMAN_NOUNS_CSV_PATH = GERMAN_NOUNS_DIR / "nouns.csv"
GERMAN_NOUNS_DB_PATH = GERMAN_NOUNS_DIR / "nouns.sqlite"
GERMAN_NOUNS_METADATA_PATH = GERMAN_NOUNS_DIR / "metadata.json"
GERMAN_NOUNS_COMMIT_SHA = "da71a2bc519b952b28c9b0b80971cff6efb508f6"
GERMAN_NOUNS_CSV_URL = (
    "https://raw.githubusercontent.com/manavthakkar/german-nouns/"
    f"{GERMAN_NOUNS_COMMIT_SHA}/german_nouns/nouns.csv"
)
GERMAN_NOUNS_CSV_SHA256 = "7b34ca76bb753fa5d3d2b683ecc987824ae874b375ac999a797074fafba2768e"
GERMAN_NOUNS_FORK_URL = "https://github.com/manavthakkar/german-nouns"
GERMAN_NOUNS_UPSTREAM_URL = "https://github.com/gambolputty/german-nouns"
GERMAN_NOUNS_LICENSE = "CC BY-SA 4.0"

RESPONSES_API_URL = "https://api.openai.com/v1/responses"
SPEECH_API_URL = "wss://api.openai.com/v1/realtime"
_LIBRETRANSLATE_CONFIGURED_URL = os.environ.get(
    "SPRECHLY_LIBRETRANSLATE_URL",
    "http://127.0.0.1:5000",
).strip().rstrip("/")
LIBRETRANSLATE_MANAGED = not bool(os.environ.get("SPRECHLY_LIBRETRANSLATE_URL", "").strip())
LIBRETRANSLATE_API_URL = (
    _LIBRETRANSLATE_CONFIGURED_URL
    if _LIBRETRANSLATE_CONFIGURED_URL.endswith("/translate")
    else f"{_LIBRETRANSLATE_CONFIGURED_URL}/translate"
)
LIBRETRANSLATE_API_KEY = os.environ.get("SPRECHLY_LIBRETRANSLATE_API_KEY", "").strip()
TEXT_MODEL = "gpt-6-luna"
# Used only when Anthropic does not list its models; otherwise the newest Sonnet or the learner's choice.
ANTHROPIC_TEXT_MODEL = "claude-sonnet-5-6"
ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2026-10-21"
ANTHROPIC_MAX_TOKENS = 16000
VOICE_MODEL = "gpt-realtime-2.1-mini"
RESPONSES_API_TIMEOUT_SECONDS = 120
SPEECH_API_TIMEOUT_SECONDS = 120
LIBRETRANSLATE_TIMEOUT_SECONDS = 60
THORSTEN_TTS_URL = os.environ.get("SPRECHLY_THORSTEN_TTS_URL", "").strip()
THORSTEN_TTS_TIMEOUT_SECONDS = 120
THORSTEN_PIPER_BIN = (
    os.environ.get("SPRECHLY_THORSTEN_PIPER_BIN", "").strip()
    or str(LOCAL_PROVIDERS_DIR / "bin" / "piper")
)
_CONFIGURED_THORSTEN_PIPER_MODEL = os.environ.get("SPRECHLY_THORSTEN_PIPER_MODEL", "").strip()
_DEFAULT_THORSTEN_PIPER_MODEL_LOW = str(THORSTEN_MODELS_DIR / "de_DE-thorsten-low.onnx")
_DEFAULT_THORSTEN_PIPER_MODEL_MEDIUM = str(THORSTEN_MODELS_DIR / "de_DE-thorsten-medium.onnx")
_DEFAULT_THORSTEN_PIPER_MODEL_HIGH = str(THORSTEN_MODELS_DIR / "de_DE-thorsten-high.onnx")
THORSTEN_PIPER_MODEL = _CONFIGURED_THORSTEN_PIPER_MODEL or _DEFAULT_THORSTEN_PIPER_MODEL_MEDIUM
THORSTEN_PIPER_MODEL_LOW = (
    os.environ.get("SPRECHLY_THORSTEN_PIPER_MODEL_LOW", "").strip()
    or _CONFIGURED_THORSTEN_PIPER_MODEL
    or _DEFAULT_THORSTEN_PIPER_MODEL_LOW
)
THORSTEN_PIPER_MODEL_MEDIUM = (
    os.environ.get("SPRECHLY_THORSTEN_PIPER_MODEL_MEDIUM", "").strip()
    or THORSTEN_PIPER_MODEL
)
THORSTEN_PIPER_MODEL_HIGH = (
    os.environ.get("SPRECHLY_THORSTEN_PIPER_MODEL_HIGH", "").strip()
    or _CONFIGURED_THORSTEN_PIPER_MODEL
    or _DEFAULT_THORSTEN_PIPER_MODEL_HIGH
)
THORSTEN_PIPER_CONFIG = os.environ.get("SPRECHLY_THORSTEN_PIPER_CONFIG", "").strip()
THORSTEN_AUDIO_FORMAT = os.environ.get("SPRECHLY_THORSTEN_AUDIO_FORMAT", "wav").strip().lower() or "wav"
DEFAULT_VOICE_NAME = "alloy"
DEFAULT_THORSTEN_VOICE_OPTIONS = [
    "thorsten-low",
    "thorsten-medium",
    "thorsten-high",
]
_CONFIGURED_THORSTEN_VOICE_OPTIONS = [
    voice.strip().lower()
    for voice in os.environ.get("SPRECHLY_THORSTEN_VOICE_OPTIONS", "").split(",")
    if voice.strip()
]
THORSTEN_VOICE_OPTIONS = [
    voice
    for voice in (_CONFIGURED_THORSTEN_VOICE_OPTIONS or DEFAULT_THORSTEN_VOICE_OPTIONS)
    if voice in DEFAULT_THORSTEN_VOICE_OPTIONS
]
if not THORSTEN_VOICE_OPTIONS:
    THORSTEN_VOICE_OPTIONS = list(DEFAULT_THORSTEN_VOICE_OPTIONS)
DEFAULT_THORSTEN_VOICE_NAME = (
    os.environ.get("SPRECHLY_THORSTEN_VOICE", "thorsten-high").strip().lower()
    or "thorsten-high"
)
if DEFAULT_THORSTEN_VOICE_NAME not in THORSTEN_VOICE_OPTIONS:
    DEFAULT_THORSTEN_VOICE_NAME = THORSTEN_VOICE_OPTIONS[0]
TRANSLATION_BATCH_SIZE = 10
TRANSLATION_MAX_ATTEMPTS = 2
SUPPORTED_VOICE_OPTIONS = [
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "sage",
    "shimmer",
    "verse",
    "marin",
    "cedar",
]
# Not offered by the current model. Audio already saved in them keeps its label.
RETIRED_VOICE_OPTIONS = ["fable", "nova", "onyx"]
VOICE_PREVIEW_TEMPLATE = "Hallo, Ich bin {voice_name}"
DEFAULT_VOICE_INSTRUCTIONS = (
    "Speak in clear, standard German with natural pronunciation. "
    "Use a slightly slower pace than normal conversation. "
    "Articulate each word distinctly so learners can repeat the sentence while shadowing. "
    "Maintain natural rhythm and intonation."
)
# The realtime model sends raw audio, saved as WAV like the local voices.
SPEECH_FORMAT = "wav"
VOICE_PREVIEW_FORMAT = "mp3"


def ensure_data_directories():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOCAB_DECK_CARDS_DIR.mkdir(parents=True, exist_ok=True)
    TAGEBUCH_ENTRIES_DIR.mkdir(parents=True, exist_ok=True)
    GERMAN_NOUNS_DIR.mkdir(parents=True, exist_ok=True)
    LOCAL_PROVIDERS_DIR.mkdir(parents=True, exist_ok=True)
    THORSTEN_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LIBRETRANSLATE_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
