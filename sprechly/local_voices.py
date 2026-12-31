"""The Supertonic voices: who speaks which role, and how a sentence is spoken and checked."""
from sprechly.speech_compare import compare_speech, missed_words
from sprechly.speech_engine import SPEECH_RATE, SpeechEngineError, wav_bytes
from sprechly.spoken_text import pronounceable, spoken_parts
from sprechly.text_processing import clean_text

SUPERTONIC_MODEL = "supertonic-3"
# Voice name: speaker in the model and speed. The first one is the default, a conversation takes them in this order.
SUPERTONIC_VOICES = {
    "supertonic-woman": (2, 1.0), "supertonic-man": (5, 1.0),
    "supertonic-woman-2": (1, 0.85), "supertonic-man-2": (9, 1.0),
    "supertonic-woman-3": (4, 0.9), "supertonic-man-3": (8, 0.9),
}
SUPERTONIC_AUDIO_FORMAT = "wav"
PAUSE_SECONDS = 0.35
# The voices speak better when a text goes on. This sentence is cut away again, and they pause well before it.
NEXT_SENTENCE = "Wir gehen jetzt los."
SHORTEST_ALONE_WORDS = 5


def speaker_voices(names, asked, main_voice, ready_voices):
    """The voice asked for by name, or by position when the row has no name. Everyone else gets a free one."""
    rows = [row for row in asked if isinstance(row, dict)] if isinstance(asked, list) else []
    by_name = {}
    for row in rows:
        by_name.setdefault(clean_text(row.get("name")).casefold(), row.get("voice"))
    unnamed = iter([row.get("voice") for row in rows if not clean_text(row.get("name"))])
    chosen = []
    for name in names:
        key = clean_text(name).casefold()
        chosen.append(by_name[key] if key in by_name else next(unnamed, ""))
    pool = list(dict.fromkeys([main_voice, *SUPERTONIC_VOICES]))
    for index, voice in enumerate(chosen):
        if voice not in ready_voices:
            chosen[index] = next((other for other in pool if other not in chosen), pool[index % len(pool)])
    return chosen


def speak(engine, text, voice, *, folder, check=None):
    """A WAV file. `check` names the recogniser that listens to each part."""
    speaker, speed = SUPERTONIC_VOICES[voice]
    request = {"task": "speak", "folder": str(folder), "speaker": speaker, "speed": speed}
    sounds = [_best_attempt(engine, request, part, check) for part in spoken_parts(text)]
    if not sounds:
        return wav_bytes(bytes(SPEECH_RATE))  # Half a second for a line such as "…".
    rate = sounds[0][1]
    return wav_bytes(bytes(int(PAUSE_SECONDS * rate) * 2).join(sound for sound, _rate in sounds), rate)


def _best_attempt(engine, request, text, check):
    """The voice sounds a little different each time, so a sentence that was not understood is said again."""
    alone = {**request, "text": pronounceable(text)}
    ended = text if text[-1] in ".!?…" else f"{text.rstrip(',;:')}."
    followed = {**request, "text": pronounceable(f"{ended} {NEXT_SENTENCE}"), "first_sentence": True}
    attempts = [alone, followed, followed]
    if check and len(text.split()) < SHORTEST_ALONE_WORDS:
        attempts = [followed, followed, alone]
    best = fewest = None
    for attempt in attempts:
        try:
            reply, sound = engine.request({**attempt, "check": check})
        except SpeechEngineError:
            if best:
                break
            if not check:
                raise
            # The check must never keep a sentence from being spoken.
            check = None
            reply, sound = engine.request({**alone, "check": None})
        heard = " ".join(word["word"] for word in reply["words"]) if check else text
        words = compare_speech(text, heard)
        missed = sum(not word["understood"] for word in words)
        if attempt is followed and not (words[-1]["understood"] and len(missed_words(heard, text)) <= missed):
            continue  # The cut may be in the wrong place.
        if best is None or missed < fewest:
            best, fewest = (sound, reply["rate"]), missed
        if not missed:
            break
    return best
