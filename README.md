<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/sprechly-logo-dark.svg">
    <img src="docs/media/sprechly-logo-light.svg" alt="Sprechly" width="340">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/manavthakkar/sprechly/releases"><img src="docs/media/badge-release.svg" alt="Release v0.1.0"></a>
  <img src="docs/media/badge-platform.svg" alt="Platform: Windows and Linux">
  <img src="docs/media/badge-python.svg" alt="Python 3.10 or newer">
  <a href="#run-with-docker"><img src="docs/media/badge-docker.svg" alt="Docker for amd64 and arm64"></a>
  <a href="LICENSE"><img src="docs/media/badge-license.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="https://github.com/manavthakkar/sprechly/releases"><img src="docs/media/button-windows.svg" alt="Download for Windows"></a>
  <a href="#run-from-source"><img src="docs/media/button-source.svg" alt="Run from source"></a>
  <a href="https://sprechly.github.io/"><img src="docs/media/button-browser.svg" alt="Try it in your browser"></a>
</p>

<p align="center">
  <b>Learn German by shadowing.</b><br>
  Listen, repeat and speak along with real German texts, then turn the words you look up into flashcards.
</p>

<p align="center">
  <a href="https://sprechly.github.io/sprechly-video.mp4"><img src="docs/media/sprechly-video.webp" width="100%" alt="Watch the Sprechly video (32 seconds, with sound)"></a>
</p>

Sprechly helps you practice speaking German by **shadowing**: you listen to someone speak and talk
along with them, like an echo, picking up their rhythm and pronunciation as you go.

You can also use it to read, write and build your vocabulary, but speaking comes first.

Practice starts with a text: an article, a YouTube video, a podcast episode or something you
wrote yourself. You listen and read along, repeat it sentence by sentence, then shadow the full
recording until the pace feels natural.

The other skills build on that practice. Words you look up become flashcards, scheduled for
review with spaced repetition. Short writing tasks give you a chance to use them, and the corrected
version becomes your next speaking exercise. Sprechly measures the time you spend speaking, so
progress is easy to see.

Sprechly runs on your computer and keeps your data there. Speech and translation can work offline.
AI explanations and corrections are optional and use your own paid ChatGPT plan, or an OpenAI or Anthropic API key.

[Install on Windows](#install-on-windows) · [Run from source](#run-from-source) · [Run with Docker](#run-with-docker)

<p align="center">
  <img src="docs/media/screen-speech.webp" width="100%" alt="Speech mode">
  <img src="docs/media/screen-library.webp" width="49%" alt="Library">
  <img src="docs/media/screen-repeat.webp" width="49%" alt="Repeat mode">
  <img src="docs/media/screen-vocab.webp" width="49%" alt="Vocab">
  <img src="docs/media/screen-review-back.webp" width="49%" alt="Vocab review, with the answer">
  <img src="docs/media/screen-writing.webp" width="49%" alt="Writing">
  <img src="docs/media/screen-stats.webp" width="49%" alt="Stats">
</p>

## Install on Windows

1. Download `Sprechly-Setup-<version>.exe` from the
   [Releases page](https://github.com/manavthakkar/sprechly/releases).
2. Edge and Windows warn about the installer, because it is new and not code-signed.
   In Edge, open the `...` menu next to the file, choose `Keep`, then the arrow on the
   `Delete` button and `Keep anyway`. When you open it and Windows shows "Windows
   protected your PC", click `More info`, then `Run anyway`. It can take a moment to
   appear.
3. Open Sprechly from the Start menu. It opens in your browser.

Nothing else has to be installed. Keep the small Sprechly window open while you use
the app and close it to quit. Your texts and cards are stored in
`%LOCALAPPDATA%\Sprechly`, which updating or uninstalling leaves in place.

## Run From Source

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/manavthakkar/sprechly
cd sprechly
uv sync
uv run python server.py
```

Sprechly opens in your browser. If it doesn't, open <http://127.0.0.1:8000>. To start it without opening the browser,
add `--no-browser` to the last command. For another port, put `PORT=8011` before it.
After updating, run `uv sync` again and restart.

## Run with Docker

Build from the repository root on amd64 or arm64 (including Apple Silicon).
The Bash commands below read your system time zone so Vocab counts new words from local midnight.

```bash
docker build -t sprechly:local .
docker network create sprechly

zone=${TZ:-$(readlink /etc/localtime || cat /etc/timezone)}
docker run --rm --init --network sprechly -p 127.0.0.1:8000:8000 \
  -e TZ="${zone##*zoneinfo/}" \
  -e SPRECHLY_LOCAL_PEER="$(docker network inspect sprechly --format '{{(index .IPAM.Config 0).Gateway}}')" \
  -v sprechly-data:/data sprechly:local
```

Open <http://127.0.0.1:8000>. Sprechly has no login, so keep the port bound to
localhost and the network dedicated to Sprechly. `/data` holds practice data,
downloads and saved credentials.

If your shell has neither time zone file, replace the `zone=...` line with
your time zone, for example `zone=America/Toronto`.

For another port, use it on both sides and pass it in:
`-e PORT=8011 -p 127.0.0.1:8011:8011`.

If Sprechly treats your Docker Desktop connection as remote, set
`SPRECHLY_LOCAL_PEER` to the client IP logged for your local `GET /api/status` request.

## Credits

Sprechly and its video are built on the work of these projects and people:

- **German voice:** [Thorsten-Voice](https://github.com/thorstenMueller/Thorsten-Voice) by
  Thorsten Müller, whose recordings are released under CC0, and
  [Piper](https://github.com/OHF-Voice/piper1-gpl), which turns text into speech with it.
- **German to English translation:**
  [Argos Translate](https://github.com/argosopentech/argos-translate) and
  [LibreTranslate](https://github.com/LibreTranslate/LibreTranslate). The model was
  [trained by NicoLe](https://community.libretranslate.com/t/german-model/99).
- **Sample texts:** the video in "Fünf Fakten über Hamburg (Authentic German Learning)" is
  [5 kurze, interessante Fakten über Hamburg](https://www.youtube.com/watch?v=7jLX5kxiGVA) by
  Authentic German Learning, licensed under
  [CC BY](https://creativecommons.org/licenses/by/3.0/) and bundled at a lower resolution. The video
  in "Wäsche waschen (Deutsch mit Lari)" is
  [Easy German Vlog for Absolute Beginners](https://www.youtube.com/watch?v=gl46OAObDtw) by
  Deutsch mit Lari, also licensed under [CC BY](https://creativecommons.org/licenses/by/3.0/),
  shortened to its first 3:52 and bundled at a lower resolution. The voices
  in "Im Café" are AI-generated with OpenAI TTS, and "Ein Morgen in Berlin" uses Thorsten High.
- **Video:** the music is [Happy Beats & Business Moves Vol. 12](https://ende.app/en) by Sascha Ende,
  licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), shortened and mixed. The
  voice is AI-generated with OpenAI TTS.
- **Noun list:** [german-nouns](https://github.com/gambolputty/german-nouns), compiled from the
  German [Wiktionary](https://de.wiktionary.org) and licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
