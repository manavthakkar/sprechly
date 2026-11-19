"""Write a German practice text from a learner's description.

The connected ChatGPT plan writes the text; this module builds the prompt,
validates the reply, and picks speaker voices for generated conversations.
"""

import json

from sprechly.openai_client import InvalidModelJSONError
from sprechly.text_processing import SPEAKER_PREFIX_RE, clean_multiline_text, clean_text, parse_conversation_turns

AUDIO_PROVIDER_OPENAI = "openai"
AUDIO_PROVIDER_LOCAL = "thorsten_libretranslate"
AUDIO_PROVIDER_NONE = "none"

DESCRIPTION_MAX_CHARS = 1000
GENERATION_MAX_ATTEMPTS = 2
TITLE_MAX_CHARS = 80

FEMALE_VOICE_POOL = ["coral", "nova", "shimmer", "sage", "marin"]
MALE_VOICE_POOL = ["ash", "echo", "onyx", "verse", "cedar", "ballad"]

SYSTEM_PROMPT = (
    "You write natural, idiomatic German practice texts for language learners. "
    "Follow the learner's description closely. Return JSON only."
)


def normalize_description(description):
    text = clean_multiline_text(description)
    if not text:
        raise ValueError("Describe the text you want first.")
    if len(text) > DESCRIPTION_MAX_CHARS:
        raise ValueError(f"Keep the description under {DESCRIPTION_MAX_CHARS} characters.")
    return text


def build_generation_prompt(description, retry_reason=""):
    payload = {
        "task": "Write a German practice text that matches the learner's description.",
        "description": description,
        "requirements": [
            "Write the text in German. Follow the topic, CEFR level, vocabulary, and length the description asks for.",
            "If the description gives no level, write at about B1. If it gives no length, write 150 to 300 words.",
            "Set conversation to true only when the description asks for a conversation, dialogue, or several people talking.",
            "For a conversation: put each turn on its own line as 'Name: what they say'. Use 2 to 6 speakers with "
            "short German first names starting with a capital letter. Every line must start with a speaker name. "
            "Do not add narration, stage directions, or headings.",
            "For a conversation, list every speaker once in speakers with gender 'female' or 'male'.",
            "For a plain text: separate paragraphs with a blank line, use no speaker labels, and return an empty speakers list.",
            "Give the text a short German title of at most 8 words.",
        ],
        "output_format": {
            "title": "...",
            "conversation": False,
            "speakers": [{"name": "Anna", "gender": "female"}],
            "text": "...",
        },
    }
    if retry_reason:
        payload["retry_reason"] = retry_reason
    return json.dumps(payload, ensure_ascii=False)


def _speaker_genders(raw_speakers):
    """Map each listed speaker name (casefolded) to 'female', 'male' or ''.
    The first entry for a name wins. Types are checked in validate_generated_text."""
    genders = {}
    for item in raw_speakers or []:
        key = clean_text(item.get("name")).casefold()
        if not key or key in genders:
            continue
        gender = clean_text(item.get("gender")).lower()
        genders[key] = gender if gender in {"female", "male"} else ""
    return genders


def validate_generated_text(payload):
    """Return the normalized generation, or raise ValueError with a retry reason."""
    if not isinstance(payload, dict):
        raise ValueError("The reply was not a JSON object.")
    # Check types before cleaning: cleaning turns any value into a string, so
    # a list or object would otherwise be saved as its printed form.
    if not isinstance(payload.get("text"), str):
        raise ValueError("text must be a string.")
    if payload.get("title") is not None and not isinstance(payload.get("title"), str):
        raise ValueError("title must be a string.")
    if not isinstance(payload.get("conversation"), bool):
        raise ValueError("conversation must be true or false.")
    raw_speakers = payload.get("speakers")
    if raw_speakers is not None and not (
        isinstance(raw_speakers, list)
        and all(
            isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and (item.get("gender") is None or isinstance(item.get("gender"), str))
            for item in raw_speakers
        )
    ):
        raise ValueError("speakers must be a list of {name, gender} objects with string values.")
    text = clean_multiline_text(payload.get("text"))
    if not text:
        raise ValueError("The reply had no text.")
    title = clean_text(payload.get("title"))[:TITLE_MAX_CHARS].strip()
    conversation = payload.get("conversation") is True
    speakers = []

    if conversation:
        try:
            parsed = parse_conversation_turns(text)
        except ValueError as exc:
            raise ValueError(
                f"The conversation could not be read ({exc}). Start every line with 'Name: '."
            ) from exc
        # The parser is lenient for hand-written scripts: it accepts narration
        # and speaker names on their own line, which can fold the next line
        # (even "Ben: ...") into the previous speaker's turn. A generated
        # dialogue must be exactly one "Name: text" turn per line.
        if any(turn.get("speaker_slot") is None for turn in parsed["turns"]):
            raise ValueError("Some lines had no speaker. Start every line with 'Name: '.")
        line_speakers = []
        for line in (line for line in text.split("\n") if line.strip()):
            match = SPEAKER_PREFIX_RE.match(line)
            if not match or not match.group(2).strip():
                raise ValueError("Put each turn on one line as 'Name: what they say', with the text after the name.")
            line_speakers.append(clean_text(match.group(1)).casefold())
        turn_speakers = [
            clean_text(parsed["speakers"][turn["speaker_slot"]]).casefold() for turn in parsed["turns"]
        ]
        if turn_speakers != line_speakers:
            raise ValueError("Put each turn on one line as 'Name: what they say'.")
        genders = _speaker_genders(raw_speakers)
        speakers = [
            {"name": name, "gender": genders.get(name.casefold(), "")}
            for name in parsed["speakers"]
        ]

    return {"title": title, "conversation": conversation, "speakers": speakers, "text": text}


def generate_german_text_from_description(description, call_responses_json_fn):
    """Ask ChatGPT for a text matching a description from normalize_description.

    Returns {title, conversation, speakers: [{name, gender}], text}. A reply
    that is not readable JSON, or not a usable text, is retried once with the
    reason, then raises RuntimeError. Connection and auth errors are not
    retried.
    """
    retry_reason = ""
    for _attempt in range(GENERATION_MAX_ATTEMPTS):
        try:
            payload = call_responses_json_fn(SYSTEM_PROMPT, build_generation_prompt(description, retry_reason))
        except (InvalidModelJSONError, json.JSONDecodeError):
            retry_reason = "The previous reply was not a valid JSON object. Return only the JSON object."
            continue
        try:
            return validate_generated_text(payload)
        except ValueError as exc:
            retry_reason = str(exc)
    raise RuntimeError("ChatGPT did not return a usable text. Please try again.")


def assign_conversation_voices(speakers, voice_options):
    """Give each speaker a distinct voice that matches their gender when possible."""
    options = [voice for voice in (voice_options or []) if voice]
    available = set(options)
    used = set()
    assigned = []

    def take(pool):
        for voice in pool:
            if voice in available and voice not in used:
                return voice
        return ""

    for speaker in speakers or []:
        gender = speaker.get("gender")
        if gender == "female":
            preferred = FEMALE_VOICE_POOL
        elif gender == "male":
            preferred = MALE_VOICE_POOL
        else:
            preferred = []
        voice = take(preferred) or take(options) or (options[len(assigned) % len(options)] if options else "")
        used.add(voice)
        assigned.append({"name": speaker.get("name", ""), "voice": voice})
    return assigned


def normalize_audio_provider(provider, normalize_text_create_provider_fn):
    """Only an explicit OpenAI or local choice gets audio; anything else,
    including a missing or misspelled provider, saves without audio."""
    candidate = clean_text(provider).lower().replace("-", "_")
    if candidate == AUDIO_PROVIDER_OPENAI:
        return AUDIO_PROVIDER_OPENAI
    if candidate and normalize_text_create_provider_fn(candidate) == AUDIO_PROVIDER_LOCAL:
        return AUDIO_PROVIDER_LOCAL
    return AUDIO_PROVIDER_NONE


def plan_audio_voices(generated, provider, local_voice, voice_options, default_voice):
    """Return (main_voice, conversation_speakers) for a generated text.

    Local audio reads every turn in local_voice; its speaker configs only name
    each speaker so conversations with more than two people resolve. OpenAI
    audio gives each speaker a gender-matched voice, and the main voice is the
    first speaker's, so the item lists only voices that actually speak.
    """
    if provider == AUDIO_PROVIDER_LOCAL:
        speakers = [{"name": speaker["name"]} for speaker in generated["speakers"]]
        return local_voice, (speakers if generated["conversation"] else None)
    if not generated["conversation"]:
        return default_voice, None
    speakers = assign_conversation_voices(generated["speakers"], voice_options)
    main_voice = speakers[0]["voice"] if speakers and speakers[0]["voice"] else default_voice
    return main_voice, speakers
