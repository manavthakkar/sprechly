from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".cache"
VOICE_PREVIEW_DIR = ROOT / "assets" / "voice-previews"
LIBRARY_DIR = ROOT / "library"
APP_DATA_DIR = ROOT / ".data"
STATS_PATH = APP_DATA_DIR / "stats.json"
VOCAB_DECK_DIR = APP_DATA_DIR / "vocab_deck"
VOCAB_DECK_CARDS_DIR = VOCAB_DECK_DIR / "cards"
GERMAN_NOUNS_DIR = APP_DATA_DIR / "german-nouns"
GERMAN_NOUNS_CSV_PATH = GERMAN_NOUNS_DIR / "nouns.csv"
GERMAN_NOUNS_DB_PATH = GERMAN_NOUNS_DIR / "nouns.sqlite"
GERMAN_NOUNS_METADATA_PATH = GERMAN_NOUNS_DIR / "metadata.json"
GERMAN_NOUNS_COMMIT_SHA = "da71a2bc519b952b28c9b0b80971cff6efb508f6"
GERMAN_NOUNS_CSV_URL = (
    "https://raw.githubusercontent.com/manavthakkar/german-nouns/"
    f"{GERMAN_NOUNS_COMMIT_SHA}/german_nouns/nouns.csv"
)
GERMAN_NOUNS_FORK_URL = "https://github.com/manavthakkar/german-nouns"
GERMAN_NOUNS_UPSTREAM_URL = "https://github.com/gambolputty/german-nouns"
GERMAN_NOUNS_LICENSE = "CC BY-SA 4.0"

RESPONSES_API_URL = "https://api.openai.com/v1/responses"
SPEECH_API_URL = "https://api.openai.com/v1/audio/speech"
TEXT_MODEL = "gpt-5-nano"
VOICE_MODEL = "gpt-4o-mini-tts"
RESPONSES_API_TIMEOUT_SECONDS = 120
DEFAULT_VOICE_NAME = "alloy"
TRANSLATION_BATCH_SIZE = 10
TRANSLATION_MAX_ATTEMPTS = 2
SUPPORTED_VOICE_OPTIONS = [
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "fable",
    "nova",
    "onyx",
    "sage",
    "shimmer",
    "verse",
    "marin",
    "cedar",
]
VOICE_PREVIEW_TEMPLATE = "Hallo, Ich bin {voice_name}"
DEFAULT_VOICE_INSTRUCTIONS = (
    "Speak in clear, standard German with natural pronunciation. "
    "Use a slightly slower pace than normal conversation. "
    "Articulate each word distinctly so learners can repeat the sentence while shadowing. "
    "Maintain natural rhythm and intonation."
)
SPEECH_FORMAT = "mp3"


def ensure_data_directories():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    VOCAB_DECK_CARDS_DIR.mkdir(parents=True, exist_ok=True)
    GERMAN_NOUNS_DIR.mkdir(parents=True, exist_ok=True)
