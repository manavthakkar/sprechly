<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/sprechly-logo-dark.svg">
    <img src="docs/media/sprechly-logo-light.svg" alt="Sprechly" width="340">
  </picture>
</p>

**A free, open-source app for learning to speak German.**

Many learners can read German long before they can speak it. Courses and apps teach vocabulary and
grammar, but leave little time for speaking. Sprechly makes speaking the main activity.

Every session starts with a text: an article, a YouTube video, a podcast episode or something you
wrote yourself. You first repeat it sentence by sentence, then speak along with the full recording
until the pace feels natural.

The rest of the app builds on that practice. Words you look up become flashcards, scheduled for
review with spaced repetition. Short writing tasks give you a chance to use them, and the corrected
version becomes your next speaking exercise. Sprechly measures the time you spend speaking, so
progress is easy to see.

Sprechly runs on your computer and keeps your data there. Speech and translation can work offline.
AI explanations and corrections are optional and use your own paid ChatGPT plan or OpenAI API key.

## Install on Windows

1. Download `Sprechly-Setup-<version>.exe` only from the
   [Releases page](https://github.com/manavthakkar/sprechly/releases), never from
   another site.
2. Check that the download is that file before you open it. In PowerShell, run
   `Get-FileHash $HOME\Downloads\Sprechly-Setup-<version>.exe` and compare the result
   with the `.sha256` file next to the installer on the Releases page. If they differ,
   delete the download.
3. Edge and Windows warn about the installer, because it is new and not code-signed.
   Only once the check above matches: in Edge, open the `...` menu next to the file,
   choose `Keep`, then the arrow on the `Delete` button and `Keep anyway`. When you
   open it and Windows shows "Windows protected your PC", click `More info`, then
   `Run anyway`. It can take a moment to appear.
4. Open Sprechly from the Start menu. It opens in your browser.

Nothing else has to be installed. Keep the small Sprechly window open while you use
the app and close it to quit. Your texts and cards are stored in
`%LOCALAPPDATA%\Sprechly`, which updating or uninstalling leaves in place.

## Run From Source

You need [uv](https://docs.astral.sh/uv/). From the repository folder:

```bash
uv sync
uv run python server.py
```

Then open <http://127.0.0.1:8000>. For another port, put `PORT=8011` before the second command.
After updating, run `uv sync` again and restart.

## Development

Run the tests:

```bash
uv run python -m unittest discover -s tests
```

[`AGENTS.md`](AGENTS.md) describes the code. To build the Windows installer, run this on Windows:

```powershell
winget install astral-sh.uv JRSoftware.InnoSetup
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
```

This writes `dist\Sprechly-Setup-<version>.exe`. Test it with `packaging\windows\smoke-test.ps1` on a
spare Windows, because it installs and uninstalls Sprechly for the current user.

## Credits

Sprechly's free offline features are built on the work of these projects:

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
- **Noun list:** [german-nouns](https://github.com/gambolputty/german-nouns), compiled from the
  German [Wiktionary](https://de.wiktionary.org) and licensed under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
