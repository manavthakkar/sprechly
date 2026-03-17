# Sprechly

Sprechly is a German shadowing app built around saved practice sets, English translations, and cached OpenAI speech.

## Features

- Paste your own German text and save it under a title.
- Choose a voice before saving: `alloy` or `echo`.
- Translate each German line into English.
- Generate and cache audio once for every line.
- Save the title, content, translations, and audio references locally for future practice.
- Reopen saved titles later without calling the API again for that saved practice.
- Practice with browser-side playback speed control and an optional second replay after your repeat window.

## Getting Started

```bash
cd sprechly
export OPENAI_API_KEY=your_key_here
python3 server.py
```

Then open `http://127.0.0.1:8000` in your browser.

## How It Works

1. Enter a title and paste German text.
2. Save the practice set.
3. The app splits the text into sentence-sized lines, translates them into English, and generates speech once.
4. The generated metadata and audio are stored locally for reuse.
5. Later practice sessions reopen the saved title without regenerating the same content.

## Configuration

- Voice settings are hard-coded in `server.py`:
  - text model: `gpt-5-nano`
  - speech model: `gpt-4o-mini-tts`
  - selectable voices in the UI: `alloy`, `echo`
  - default voice: `alloy`
  - instructions: clear, standard German, slightly slower than normal conversation, distinct articulation, natural rhythm and intonation

## Storage

- Saved practice items live in `library/`.
- Cached speech files live in `.cache/speech/`.

## Notes

- The playback slider changes browser playback speed only. It does not regenerate audio and does not trigger new API calls.
- The `Replay Audio` toggle controls whether the line is played a second time after your repeat window.
- Once a title has been created and saved, reopening it uses the saved JSON plus cached audio files instead of calling the API again.
