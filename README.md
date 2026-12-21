# Sprechly

Sprechly is a German speaking-practice app. You paste German text, turn it into line-by-line practice with audio and English translations, record yourself while shadowing, save useful words, and track how much speaking you are doing over time.

## What You Can Do

- Turn any German text into a reusable practice set.
- Listen to each line, repeat it aloud, and control your speaking pace.
- Record your spoken takes and build a full session recording.
- Click words during practice to open Word Help.
- Save words into a review deck and come back to them later.
- Track daily speaking time, streaks, and activity history.
- Switch between `Sky`, `Classic`, and `Dark` themes.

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

The rest of this page up to `How To Use Sprechly` is for running from source.

## Before You Start

You need:

- Python 3
- a dependency environment from `uv`, a virtual environment, or an installed
  Sprechly package, so the app can find its Python dependencies
- a connected ChatGPT plan or an OpenAI API key allowed for AI features, for
  text generation, meanings, translations and Writing feedback
- Local TTS for audio without API billing, or an optional `OPENAI_API_KEY` for
  the separately billed OpenAI TTS voices

## Start the App From a Checkout

If you use `uv`, this is the shortest path:

```bash
cd sprechly
uv sync
uv run python server.py
```

`uv sync` installs the exact dependency versions recorded in `uv.lock`.

Without `uv`, create and activate a virtual environment first:

```bash
cd sprechly
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .
python3 server.py
```

The `From YouTube` creator uses the Python packages installed by `uv sync` or
`pip install -e .`, including `youtube-transcript-api`, `yt-dlp[default]` (with
YouTube's JavaScript challenge solver), and Deno. No separate JavaScript runtime
installation is needed. From a source checkout, run it with `uv run python server.py` or
activate the same virtual environment before running `python3 server.py`.
After updating the app, run `uv sync` and restart the server to use the updated
YouTube downloader and its dependencies.

Then open:

```text
http://127.0.0.1:8000
```

If you want to run it on another port:

```bash
PORT=8011 python3 server.py
```

### Connect Your ChatGPT Plan

Click the Sprechly logo to open Settings, choose **AI & voice**, then
**Continue with ChatGPT**. Sign in and allow **Use your ChatGPT plan**. Return
to Sprechly after the connection succeeds. Choose an available AI model in the
same panel; **Manage usage** opens your ChatGPT usage settings. If you signed in
without plan access, **Allow plan access** asks again. Sprechly uses one account
at a time: to switch, choose **Disconnect** and sign in with the other account.

While ChatGPT is connected, AI text requests use your subscription allowance.
When the allowance runs out or access is removed, Sprechly
shows an error so you can manage your usage or reconnect. The integration uses
OpenAI's [Sign in with ChatGPT plan usage](https://developers.openai.com/siwc/token-sharing-open-source)
preview for locally hosted apps.

Credentials are stored on the server with owner-only file permissions, under
`.data/chatgpt/` in a checkout or `chatgpt/` in the configured data directory.
This directory is blocked from static HTTP access. Sign-in uses a loopback
callback at `127.0.0.1` on the app's port, so connect from a browser on the same
computer as Sprechly. Tokens refresh automatically. **Disconnect** clears local
tokens and attempts to revoke the session while retaining the registration and
host ID for future sign-ins.

### Optional OpenAI API Key

Save a key in **Settings → AI & voice** or set `OPENAI_API_KEY` before starting
the server. The environment variable takes priority. By default, the key is
only used for **OpenAI TTS**. Audio requests use separate API billing.
Choose **Local TTS** for audio without API charges. Sprechly stops waiting after
120 seconds of network inactivity and does not automatically retry the speech
request.

To pay for AI features when ChatGPT is disconnected, turn on **Use my API key for
AI features** in the same card. OpenAI bills each request. The server remembers
this choice for the current key. A different key needs its own opt-in.
Only browsers on the computer running Sprechly can use the key for AI features.
Turning the switch off keeps OpenAI TTS available.

### Local TTS Mode

The `Local TTS` library creator uses local providers instead of
OpenAI for translation and speech. Start Sprechly normally with `uv` so the app
can install optional local tools when you ask it to:

```bash
uv run python server.py
```

Open `Settings → Downloads` and press `Download all` to get the voice (Thorsten High), the
translation and the noun list in one place.

Or open `Library`, press `New`, choose `Local TTS`, select
`Thorsten Low`, `Thorsten Medium`, or `Thorsten High`, and use the setup button
shown in the form to download any missing local models. The selected Thorsten
voice model, the German-to-English translation model, and the local tool cache
are stored under `.data/local-providers` in a source checkout.

The first run can take a while because it installs the optional provider tools
through `uv` and downloads the local language and voice models (about 900 MB in
total). After that, local audio and translation work without internet. The exact
versions are listed in `sprechly/local_downloads.py`.

The explicit helper is still available if you want a one-command local-provider
launcher:

```bash
python3 scripts/run_local_thorsten.py --port 8025 --quality medium
```

## Install From Source

From the repository root:

```bash
python3 -m pip install .
sprechly
```

If you already use `uv`, you can install the checkout as a tool:

```bash
uv tool install .
```

You can also choose a port when using the installed command:

```bash
sprechly --port 8011
```

Sprechly binds to `127.0.0.1` by default. To bind to another interface, pass
`--host` explicitly:

```bash
sprechly --host 0.0.0.0 --port 8011
```

After Sprechly is published on PyPI, the install command will become:

```bash
python3 -m pip install sprechly
```

## Development

Run the test suite in the synced dependency environment (or an activated virtual environment) with:

```bash
uv run python -m unittest discover -s tests
```

The test suite includes frontend asset checks that verify `index.html` points at
the final JS/CSS entrypoints and that the static JS/CSS import graphs resolve.
It also includes an HTTP API contract smoke test that starts a temporary
localhost server, uses temporary app data, and patches OpenAI/TTS calls.

The app is served by `server.py`, with backend behavior split into the `sprechly/`
package. Route handlers live in `sprechly/routes/`, while domain modules such as
`library.py`, `vocab.py`, `stats.py`, `grammar.py`, `tts.py`, and `openai_client.py`
hold the reusable application logic.

The browser entrypoint is `static/js/main.js`, which imports the app module at
`static/js/app.js`. Feature code is split under `static/js/library/`,
`static/js/practice/`, `static/js/speech/`, `static/js/vocab/`, and
`static/js/stats/`, with shared helpers in files such as `api.js`, `dom.js`,
`state.js`, `preferences.js`, and `markdown.js`.

CSS is loaded through `static/css/main.css`. Shared styles live in
`static/css/components/`, app shell styles live in `static/css/layout.css`, theme
tokens live in `static/css/tokens.css`, and feature styles live in
`static/css/features/`.

### Build the Windows Installer

On Windows, from the repository root:

```powershell
winget install astral-sh.uv JRSoftware.InnoSetup
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
```

This writes `dist\Sprechly-Setup-<version>.exe`, with the version from `pyproject.toml`.

To check that installer before you publish it, run
`packaging\windows\smoke-test.ps1` the same way. It installs, starts, updates,
uninstalls and reinstalls Sprechly for the current Windows user, and stops any running
Sprechly, so run it on a spare Windows such as a virtual machine.

## How To Use Sprechly

### 1. Create or Open a Text

Go to `Library`.

When creating a text `From YouTube`, choose whether to download the video.
`Yes` saves a small video with the text for local playback; `No` uses the
YouTube embed. The video button in the control panel's top-right corner shows
a muted video synchronized with speech playback and becomes a small downward
triangle to hide the video. If a download or local video fails,
playback falls back to YouTube with a notice.
Opening word help hides the video until you return to the controls.
In Speech mode, drag or click the grip above the controls to swap the text and controls
columns on desktop. Sprechly remembers your layout choice.
For YouTube texts on desktop, drag the divider between the columns to widen
the control panel and video from their original width up to an equal 50/50 split.
Double-click the divider or focus it and press End for equal widths; arrow keys adjust it.
The chosen width is remembered and applies only to YouTube texts.

You can:

- press `New` and choose `OpenAI TTS`, `Local TTS`,
  `Text for Speech mode`, `From YouTube`, or `From Easy German Podcast`
- add the five sample texts with `Add sample texts` while the library is empty
- create a new Repeat mode text by adding:
  - a title
  - a voice
  - a German text
  - an optional source
  - an optional speech prompt
- create a local-provider Repeat mode text by adding:
  - a title
  - a Thorsten voice
  - a local model download when the selected voice or translation model is not installed yet
  - a German text
  - optional tags
  - an optional source
- create a speech-mode text by adding:
  - a title
  - optional tags
  - an optional source
  - a German text
- import an Easy German Podcast member episode by selecting its MP3 and timestamped HTML transcript; Sprechly reads the episode title from the transcript and keeps it editable before import
- open a saved practice text from the saved list

When you select a saved text, Sprechly shows a preview first. Press the play button to open it
in Repeat mode, or `Speech` to open it in Speech mode. Texts without audio can only be
opened in Speech mode.

### 2. Practice Line by Line

Go to `Practice`.

If no text is loaded, choose `Open Library` to select or create one. Once a text is loaded,
returning to `Practice` keeps its current mode and position.

In Speech and Repeat mode, use `Show English` or press E to show or hide the translation.

Turn on `Listening mode` to pause speaking-time tracking. For YouTube texts, use the
headphones button beside the video button. For other texts, use the switch beside `Recording`.
The headphones on the Practice tab remind you that tracking is paused.
The setting stays on across texts and modes until you turn it off.

Select **ⓘ** to the left of the Practice progress counter to see the noun colour key
with examples or download the noun list. You can also manage it in
`Settings → General → Practice → Noun genders`.
Use `Colour nouns` to toggle underlines. Repeat mode has separate switches for
the sentence and transcript.

For each line, you can:

- listen to the German line
- see the English translation
- repeat it aloud
- move backward or forward through the text
- restart the session
- end the session early

You can also adjust:

- playback speed
- speaking time
- play twice
- word highlight
- recording
- autoplay

If you leave `Practice` and open another tab, your session pauses instead of ending. When you return, you can continue from where you left off.

### 3. Record Your Speaking

If `Recording` is on, Sprechly captures your spoken takes while you practice.

At the end of a session, you can:

- play the stitched session recording
- save it
- discard it
- go back to a line and revise it

If you revise a line after finishing, Sprechly updates the session recording for you.

### 4. Save Words While You Practice

While practicing, click a word in the current sentence to open `Word Help`.

There you can see:

- an editable meaning field with a prompt-copy icon
- `Ask AI`, which generates the dictionary form, meaning, and examples, saves the
  meaning to the practice text, and focuses `Save as card`

If a word is useful, press `Save as card` to add it to your vocab deck.

In Speech mode, click a word to open `Meaning`. You can write a Markdown meaning yourself,
copy the same prompt used by `Ask AI`, or ask AI to generate and save the meaning
automatically. Creating a card still takes a separate click. Saved
cards use the dictionary form, such as `sagen`, while keeping
the clicked form, such as `gesagt`, as context. Speech texts and their word meanings are saved
in the library so they can be reopened in later sessions.

#### Collect Words While You Browse

The `browser-extension/` folder holds a small browser extension for words you meet
outside Sprechly, in emails or articles.

- In Firefox, open `about:addons`, click the gear, choose `Install Add-on From File…`,
  and select [`assets/browser-extension/sprechly-basket-0.1.4.xpi`](assets/browser-extension/sprechly-basket-0.1.4.xpi).
  Use the same steps to update an older installation. This Mozilla-signed version
  captures the selected sentence when a word also appears in a hidden email
  preview and retries sentence removals after a lost reply.
- Chrome (not yet tried there): open `chrome://extensions`, turn on `Developer mode`, choose
  `Load unpacked`, and pick the `browser-extension` folder.

- Select a word, right-click, and open `Sprechly Basket`. `Save "…"` keeps just the
  word (`Alt+Shift+J`); `Save "…" with its sentence` also keeps the sentence around
  it (`Alt+Shift+K`).
- Click the extension icon to see the waiting words, type one in, remove one, or
  drop a saved sentence. It also lists the two shortcuts.
- To fill in a missing sentence, select the same word in the original text and
  save it with its sentence again. This updates the existing basket entry.
- Words wait in the browser. As soon as Sprechly is running, they move to its
  vocabulary basket on their own, where you can turn them into cards.

If Sprechly runs on another port, set it under `Sprechly address` in the popup.

### 5. Review Saved Vocabulary

Go to `Vocab`.

There you can:

- start a review session
- toggle audio autoplay with the icon beside `Exit review`
- reveal the answer
- rate each card with `Again`, `Hard`, `Good`, or `Easy`
- browse saved cards
- search cards
- filter by `All`, `Due`, `New`, `Learning`, or `Review`

Vocabulary reviews use FSRS-6 via the `fsrs` Python package, with its default
model parameters and a 90% desired retention target. New words use short learning
steps (1 and 10 minutes); forgotten learned words are scheduled on later days.
`Hard` means you remembered with difficulty, and `Again` means you forgot.
The button intervals come from the same server scheduler that saves your rating.

Existing cards keep their due dates, review counts, and history until their next
rating. At that point, FSRS initializes memory from complete recorded history, or
uses the saved interval as an estimate when history is incomplete. The original
card file is backed up once in `fsrs-backup-v1` beside the `cards` directory
(normally `.data/vocab_deck/fsrs-backup-v1` in a checkout). If a card has a missing
or invalid ID, its first edit or rating backs up the file and repairs it in place.
Reading the deck leaves the files and schedules unchanged. Each card keeps its
24 most recent examples. Future review history is retained without the
previous 60-entry limit. Model parameter optimization is not currently exposed.

If a damaged card blocks browsing or review, the error names the JSON file in
the deck's `cards` directory. Sprechly leaves the file untouched.

### 6. Track Your Speaking

Go to `Stats`.

If the connection drops, Sprechly keeps pending speaking time in browser storage
and retries automatically, including when you reopen the app at the same address.
Retries use the original date and count each speaking window once in Stats and
on its Library text. Deleting a text keeps the overall time. A new text with the
same name starts with its own practice counts.

You can see:

- lifetime speaking time
- today
- yesterday
- this week
- current streak
- longest streak
- month and year charts
- yearly activity heatmap

## Where Your Data Goes

When running from a source checkout with `python3 server.py`, Sprechly keeps the
existing local project-folder data layout. When running as an installed app,
Sprechly stores user data in the normal per-user application data location for
your operating system.

You can choose the data directory explicitly:

```bash
SPRECHLY_DATA_DIR=/path/to/sprechly-data sprechly
```

That includes:

- saved practice texts
- saved practice audio
- bundled voice previews
- cached word-help lookups
- speaking stats
- your vocab deck and review progress, stored as one JSON file per saved card

For backups, stop Sprechly and copy the whole data directory. Keep
`stats.receipts.sqlite3` and each `item.receipts.sqlite3` alongside their JSON
files when present. These indexes let Sprechly recognize old retries without
rewriting every past practice ID. Sprechly creates them automatically as you
practice. If an index goes missing, restore the matching backup so queued
practice can sync again.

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
