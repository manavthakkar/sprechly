# AGENTS.md

Sprechly is a Python stdlib web app for German speaking practice. It serves a static browser app from `server.py`, stores practice/vocab/stats data on disk, and uses a connected ChatGPT plan for AI text, meanings, and translation, or, with explicit opt-in while no plan is connected, the OpenAI API key (billed per request). Audio uses Local TTS or optional, separately billed OpenAI TTS with `OPENAI_API_KEY`.

## Instruction Scope

This root `AGENTS.md` applies to the entire repository. If a future subdirectory needs different rules, add a more specific `AGENTS.md` or `AGENTS.override.md` in that subtree and keep this root file focused on repo-wide guidance.

## Architecture

- `server.py`: executable entrypoint and runtime facade. Keep it runnable with `python3 server.py`; route modules and integration tests still use it as the runtime/patch point.
- `sprechly/config.py`: paths, constants, voice options, and defaults.
- `sprechly/http_handler.py`: `SprechlyHandler`, static file serving, request parsing, response helpers, and route dispatch. The page, JS and CSS are served `no-cache`, so browsers revalidate them on every load and never mix versions.
- `sprechly/routes/`: thin HTTP route handlers for system, stats, vocab, library, and tagebuch endpoints.
- `sprechly/chatgpt_auth.py`, `sprechly/routes/chatgpt_routes.py`, and `static/js/chatgpt.js`: ChatGPT plan sign-in, account/model controls in Settings, and serialized token refresh. Credentials live in `APP_DATA_DIR/chatgpt/accounts.json`, never served statically or exposed to JS; disconnecting keeps registrations and the host ID. Signing in again reuses the saved registration, and a signed-in account must not change identity (a different person is saved as a new account). A private `unverified_client_id` keeps an issued registration across retries and restarts until identity validation succeeds, without activating the account. `/api/chatgpt/*` and `/auth/chatgpt/*` are loopback-only. Text uses OAuth with streaming Responses (`store: false`, `instructions`) and waits for `response.completed`. Billed text requires an explicitly disconnected account, a usable API key and opt-in for that key (`openai_client.text_uses_api_key`). Unreadable connection state disables AI text. Key requests use the caller's model and require non-streaming `status: "completed"`.
- For AI text routes open to other devices, `refuse_billed_text_from_other_devices` returns 403 when the key would pay. Both guards use the mutation checks of `is_local_app_request`. `restrict_text_billing` carries the restriction through every batch and retry in `post_json` and pins the provider of the request's first text call; English translation pins the confirmed `ai_provider` it receives (missing or invalid means `chatgpt`), so a provider change fails before anything is charged. Interrupted OpenAI replies become a `RuntimeError` and are not retried. Local translation stays available. `/api/status` reports `ai_ready` (plan ready, or that key rule for a local page), `ai_provider` (`chatgpt` or `api_key`), `chatgpt_connected`, and `local_app_request` (whether the page may use loopback-only actions); `api_key_present` means a key for paid speech is set, and `api_key_source` says where the key came from (`environment`, `saved` or empty).
- `sprechly/openai_key.py` and `static/js/openai-key.js` manage the key for OpenAI TTS. `OPENAI_API_KEY` wins over `APP_DATA_DIR/openai/api_key.json` (0600). Paid AI text defaults off for existing and new keys. The Settings switch saves only the current key’s hash in the same private directory (`text_key.sha256`, 0600). Loopback-only `POST /api/openai-key/text` takes `{enabled: boolean}`. It, `GET /api/openai-key`, `POST /api/openai-key` (`{api_key}`, checked against OpenAI's model list before saving) and `POST /api/openai-key/delete` return `api_key_present`, `api_key_source`, `api_key_text_enabled`, `api_key_rejected` (401 since server start) and `api_key_hint` (last 4 characters, blank in `/api/status` for other devices). Never send the key or hash to the page.
- `sprechly/*.py`: domain services for library storage, vocab/SRS, stats, tagebuch entries, grammar, text processing, TTS, and OpenAI client helpers. `sprechly/file_storage.py` holds the shared atomic file write.
- The server and launcher share `sprechly/local_downloads.py` for tool versions, file URLs and SHA-256 checks on new and cached files (the noun list's pins are in `config.py`). The server accepts custom voice paths without requiring a built-in voice's hash. `install_local_tool` installs Piper and LibreTranslate once with `uv tool install` under `local-providers/`, so starting them needs no internet. Change a pin only after testing a setup from an empty data folder and an offline restart.
- The translation model and Thorsten Medium have a `backup_url` in the `models-v1` GitHub release, tried only when the original fails or no longer matches its hash, but not after a local disk error (it needs a public repository). Keep those release files. If Thorsten High cannot be downloaded, Settings → Downloads installs Medium. New uses a ready voice if the default is missing and preserves an explicit choice. High has no copy there because its licence is unclear.
- Settings → Downloads (`static/js/downloads.js`) installs the voice (Thorsten High unless another is already installed), the translation and the noun list one after another. Loopback-only `POST /api/local-provider/install` takes an optional `part` (`voice` or `translation`; without it, both are set up and LibreTranslate is started). `downloads` in the local provider status is true for a part only when its models and its pinned program are all installed.
- `sprechly/noun_dictionary.py` finds noun-gender hints in the downloaded noun index; `sprechly/noun_hint_rules.py` holds the word lists that hide wrong ones (names, sentence openings, infinitives, English phrases). The rules apply at lookup, so the installed index needs no rebuild; prefer no hint over a wrong one.
- `sprechly/vocab_fsrs.py` schedules FSRS-6 reviews at 90% retention. For cards in review, Good is at least one day after Hard and Easy one day after Good, as in Anki. Deck reads leave files unchanged. Deck and review requests report damaged cards with HTTP 400 and a JSON error naming only the filename. Back up the original before the first ID repair or FSRS migration. Keep the 24 most recent examples.
- Browsing uses `GET /api/vocab/deck?review_delays=0` to skip rating previews. The default still includes `review_delays_seconds`. Apply numeric limits before computing previews. Matching browse requests share a pending read until a newer result or write supersedes it. Start review defers any pending search across tab switches while loading the complete due queue. On exit, refresh the current filter if the search or deck changed. If that read fails after a saved rating, retry the read on return to Vocab. The shared summary's `next_due_at` triggers a refresh without resetting a review. Only the current review request may advance its session.
- Vocab card sentence audio (`POST /api/vocab/review-audio`) takes optional `openai_voice`, set by Settings → AI & voice → Card sentence voice (`static/js/vocab/card-voice.js`, localStorage `sprechly-vocab-card-openai-voice`, shared across tabs). Only the local page can request paid audio. `request_vocab_sentence_audio` caches mp3 under `openai-<voice>` and falls back to Thorsten on rejected keys or OpenAI errors. Matching requests share generation per server process. An unreadable cache entry must never trigger paid regeneration. Saving a card pre-generates Thorsten audio only.
- `static/js/main.js`: frontend module entrypoint.
- `static/js/app.js`: cross-feature startup/orchestration.
- `static/js/**`: feature modules and shared frontend helpers.
- `static/js/server-status.js` shows the header's Offline pill (`#serverOfflineIndicator`) while requests get no answer at all, as reported by `fromServer` in `static/js/api.js`; it also asks `/api/status` when the window regains focus, retries every 5 seconds while offline, and any answer hides it.
- `static/js/select-menu.js` draws the app's themed dropdown (button and `saved-library-menu` list) over a hidden native `<select>`, which keeps the value and fires `change`. Library, Writing, Stats and the Settings AI model and card voice pickers use it; after setting a select's value in code, call the returned `sync()`.
- The vocabulary basket (`sprechly/vocab_basket.py`, `static/js/vocab/basket.js`) holds words saved for later without a meaning, in `vocab_deck/basket.json` (`{version, items: [{id, word, sentence, created_at}]}`, newest first), via `GET /api/vocab/basket` and `POST /api/vocab/basket/add|delete`. `add` takes `words` with optional paired `sentences` and `replace_ids` (items to drop if their word was edited away in the same write). `delete` takes `ids` or a single `id`. The frontend sends basket writes one at a time. Creating cards removes their basket items. A removal warning clears when a successful basket response confirms all affected IDs are gone.
- `browser-extension/` is a separate Firefox/Chrome extension (Manifest V3, not part of the Python package) that collects words while browsing and posts them to the basket once Sprechly is running. It relies on `GET /api/vocab/basket` and `POST /api/vocab/basket/add` (paired `words`/`sentences`) on a loopback address accepting requests without an `Origin` check. Users install the Mozilla-signed `assets/browser-extension/sprechly-basket-<version>.xpi`, so an extension change reaches them only after the manifest `version` is raised and the maintainer signs and replaces that file.
- Extension sync checks the returned basket before removing queued edits. A stored sentence hash and server address let a clear recover the matching basket ID for `replace_ids` after a lost reply. A word-only save preserves existing context.
- Browser localStorage holds per-browser preferences: card-preview autoplay (off by default), the "Auto-hide top bar" setting (off by default, `static/js/header-autohide.js`; it only applies with a hovering pointer, since touch users could not reveal the header), whether the top bar is collapsed by hand (its tab or the T key; ignored while auto-hide is active), "Full width" (on by default, `static/js/shell-resize.js`: zooms the shell to the window and disables edge dragging; the inline script in `index.html` applies the zoom before first paint and repeats the desktop shell width from `layout.css`), YouTube video and English-pane visibility, Repeat mode's English card (Show English or E, on by default; off hides `#translationCard` so the transcript takes its space), Speech mode speaker names on conversation turns (on by default, `static/js/speech/speaker-names.js`; its Speakers switch shows only when turns have names), "Late-night carry-over" (off by default), the Writing column order when a text has feedback (`sprechly-writing-columns-swapped`; the grip on either column drags or clicks them into the other order, reusing `static/js/speech/column-drag.js`), and one speech checkpoint per text.
- Late-night carry-over (`static/js/stats/carry-over.js`): with it on, practice from 00:00 to 01:00 local time is logged with `carry_over_previous_day: true` on `POST /api/stats/log`. The server (`merge_stats_log_with_carry_over`) credits the previous day until it reaches the goal and the rest to the given date, and the response adds `carried_seconds` and `carried_bucket`. Speech time is split at 01:00 as well as at midnight. `static/js/stats/log-queue.js` sends stats logs in order, but at once when the page closes.
- Stats and Library practice share one `log_id` per speaking window. The queue retains `sprechly-stats-log-<id>` in localStorage until both writes succeed. `/api/library/practice` accepts optional `log_id`, `created_at` and `practiced_at` and skips deleted or replaced texts. Older clients without IDs still increment on every request.
- `sprechly/log_receipts.py` keeps up to 64 recent IDs in `log_receipts` with each JSON counter write. It archives committed batches in the adjacent `*.receipts.sqlite3` before dropping them from JSON. Preserve `log_archive` and `log_receipts` on item edits and audio replacement. Storage failures return 503 for retry.
- Practice shows a neutral empty state with an Open Library action until a text is loaded; returning to a loaded session preserves its mode and position.
- Practice controls include Show English and noun colours in both modes (E toggles English in either). Speech and Repeat share the main text preference, with a separate Repeat transcript preference. The info button beside the Practice counter and Settings → General → Practice open the same Noun genders dialog (`static/js/practice/grammar.js`).
- Audio generation runs once per saved slug per server process. Legacy texts use the file modification time until the first write persists `created_at`. Recheck identity and text under the update lock and preserve concurrent metadata edits. The manual editor stays locked during creation and recovery. Manual audio and AI creation share lost-reply checks in `static/js/library/text-create-progress.js`.
- YouTube imports offer an optional video download, saved under the item's `video/` directory with `video_url` in item JSON. Practice prefers that local video and falls back to YouTube; videos stay muted and synchronized to source audio.
- Timed transcripts (YouTube imports) can store optional per-line `english_snippets` (`{start, end, text}`). They are made only on request: `POST /api/library/english-translation` translates sentence by sentence (`sprechly/speech_translation.py` splits and times the sentences) and reports progress through the text-create progress store. It needs `ai_ready`. The confirmation names the billing provider from `ai_provider`. Showing or hiding the English pane never starts a translation. Other texts whose lines have saved `english` (such as grammar explainers) show the current line's English in the same Speech mode pane; it is only shown or hidden, never translated. `static/js/speech/line-english.js` splits a long line into sentences when its German and English sentences pair up by count and length; the pane needs at least two pieces of English, and English that still does not fit scrolls.
- YouTube downloads use `yt-dlp[default]` with its matching JavaScript challenge solver and the packaged Deno runtime, resolved from the active Python environment.
- Speech mode can mark words for later (M key or the meaning-panel flag). Marks persist as optional per-line `speech_marks` next to `speech_meanings`, keyed the same way, via `POST /api/library/speech-mark`; saving a meaning for the word clears its mark.
- `Ask AI` in Word Help/Meaning saves a successful answer through the existing meaning-save workflow, opens its preview, and focuses `Save as card`; creating the card remains explicit. Failed saves retain the draft for retry. Answers for a word that is no longer active are cached and saved when that word's request resumes.
- `Generate with AI` (`sprechly/ai_text_generation.py`, `static/js/library/ai-create.js`) writes a German text or conversation from a description via `POST /api/library/from-description` (`{description, provider: openai|thorsten_libretranslate|none, progress_id}`; a missing or unknown provider saves without audio; same-origin JSON requests only, via `sprechly/routes/request_guard.py`), then saves it through the regular text or speech-text creation. Conversation speakers get gender-matched OpenAI voices; with Local TTS they keep their turns but share the one Thorsten voice (`keep_local_conversation`, which the text create route also accepts so Local TTS audio for a saved conversation keeps its turns unless the learner turns `Keep speaker turns` off, which also leaves the saved speakers' names out of the text); no audio saves a speech-mode item. The result opens in Practice only if the learner is still on that screen. If the create response is lost, the client checks that request's progress before offering a retry.
- The Add vocabulary card dialog makes a meaning with `Ask AI` (the default when `ai_ready`) or `Write it myself`. A generated meaning is shown for review and only `Save card` creates cards; it asks once if the word or sentence changed after generating, even when the answer was edited; an answer emptied or replaced as a whole is the learner's own text. Closing the dialog lets generating or saving continue in the background while the page stays open; a generated meaning waits as a draft, and reopening resumes it. Text the learner typed is kept the same way: the close button, Escape and a click outside hide the dialog and reopening resumes it; a waiting draft shows as a dot on the add button (`has-draft`), not as a status line; words filled in from the basket and left unchanged are not kept. Only Cancel discards a draft or a failed job; the button reads Close while a job runs and briefly after, and then never discards. AI requests reuse the manual prompt, including basket sentences; failed saves retain the generated draft for manual retry, even while the dialog is closed. The word field's language badge (`#addVocabLanguageButton`, DE/EN, resets to DE on open) takes English words in EN: it forces Ask AI, the prompt asks for the most common German word, and the answer's `**Dictionary form:**` line becomes each card's German word, filled back into the field (now DE) for review before saving; basket items follow their entries. A single entry's sentence is always German: an English sentence is translated (in EN as the example sentence, in DE through a `**German sentence:**` line that replaces the field), and one still in English is refused. "Seen as" shows only forms saved from a text (a `source_title`), never for cards made here. `vocabDeckRefs` in `static/js/app.js` must list every dialog element.
- Speech mode keys: C sets or removes the checkpoint on the current word's line, Q expands or collapses the text, E shows or hides the English pane (in Repeat mode, the English card), and M marks a word. While paused, Left/Right select adjacent words and playback resumes from the selection with source audio and video synchronized.
- The Settings dialog (`#appInfoDialog`, opened from the logo) has sidebar tabs for General, Background, AI & voice, Downloads, Shortcuts and Guide (`static/js/settings-tabs.js`, styles in `static/css/components/settings-dialog.css`). Background, ambient motion and window opacity are saved per browser (`static/js/backgrounds.js`). Window opacity (`sprechly-window-opacity`, 40–100%, default 100% = unchanged) thins the top bar and `.panel` fill via `--window-opacity` and adds a stronger blur through `data-window-glass`; the inline script in `index.html` applies it before first paint. Card shadows (`sprechly-card-shadows`, `data-card-shadows`, off by default) lift the cards and clear the box behind the Vocab and Writing lists, only while window opacity is below 100%. Motion is off by default and pauses in Practice and while a dialog is open. The sidebar's ChatGPT summary and the plan card follow the controller's connection state (`ready`, `pending`, `attention`, `disconnected`).
- Full item responses include server-derived `speech_word_state` with pending targets, stale marks and resolved word flags. Library summaries expose its `pending_meaning_count`. These fields are never persisted. Library listings reuse normalized items while file identity, size and timestamps are unchanged. Practice uses the same targets for its inline count, highlighting and navigation. Marks that no longer match the text are left out silently.
- Meaning-panel sentences over 12 words get a two-thumb word-range slider beside the Sentence label. The trim feeds the meaning prompt, AI request, and saved card context (and so its audio); it is remembered per word for the session only, never persisted; `state.vocab.context` stays whole for meaning keys.
- For YouTube imports, the meaning prompt asks for a `**Corrected sentence:**` line that fixes only speech-recognition errors in the (trimmed) sentence. When it stays close to the source (`minorSentenceCorrection`), the saved card uses it as its context and surface word, and so its audio; review cards hide the line.
- Full item responses also give each line with stored audio a server-derived `audio_version` (the audio file's mtime, size and inode, never persisted). The frontend uses it as the line's `audio_cache_key`, so item edits that leave the audio alone keep its URL. The item's `updated_at` is only a fallback.
- Shared transcript tokenization lives in `sprechly/text_processing.py`; `sprechly/speech_words.py` resolves stored annotations against the current script.
- Writing retains the Tagebuch routes, DOM IDs and draft recovery key. New attempts have a local calendar `date` and an `id` (`YYYY-MM-DD-<16 lowercase hex digits>`), used as the file stem, entry/delete/speech request `date` and speech ownership key. Date-only entries remain Daily Diary. Each attempt snapshots its `topic` (title, task, english, level, tags). Preserve unreadable entries, recovered drafts and the previous audio until the new item JSON commits.
- Writing loads only summaries at startup for the tab reminder and the word total, streak and week bar in My writing. Recover drafts on opening Writing and skip the recovered save or deletion if another tab changed or cleared the recovery copy. Any nonempty saved attempt counts on its date. Built-ins live in `static/js/tagebuch/topics.js`. Reusable topics use GET/POST `/api/tagebuch/topics` and `entries/topics/saved.json`; POST `/api/tagebuch/topics/delete` takes the topic and refuses one that no longer matches. Edits include the original topic as `previous`. Entry reads supply missing `topic_english` from a unique title, task and level match without rewriting attempts. Local-only POST `/api/tagebuch/generate-topic` takes category and level, and returns an AI-generated draft.
- Writing `Get feedback` (local app with `ai_ready`) flushes the draft and sends `{prompt, date, updated_at}` to `POST /api/tagebuch/feedback`. The server requests AI feedback outside the writing lock, then saves the reply only if the submitted attempt is unchanged. The result includes the saved `entry` or null for a changed or deleted attempt. Prompt-only requests still return just `raw_response`. The editor tracks pending requests by attempt across navigation.
- Writing `Practice in Speech mode` (`POST /api/tagebuch/speech`) takes a local or OpenAI `voice`. Only the local page can request an OpenAI voice (403 otherwise). Paid generation requires the saved better text to match before billing and at commit. Audio repairs preserve annotations. Empty cache files fail without a new charge. With `existing_only: true` it returns `{item}` (the saved audio for that exact text, or null) and creates nothing; the app opens that at once and otherwise asks in `#tagebuchVoiceDialog`, where paid audio needs a confirmation. OpenAI sentences go through `request_cached_openai_audio` with one cache folder per writing, so retries and voice switches are not billed again. Deleting a writing stops its requests and deletes that folder; cache writes and deletion share `TAGEBUCH_LOCK`, and `TAGEBUCH_SPEECH_DELETIONS` keeps earlier requests from caching. Writing summaries carry a server-derived `speech_voice` (never persisted) while saved audio matches the current better version. `openAiSpeechAvailable` in `static/js/openai-key.js` decides for both this menu and the card voice setting.
- `static/css/main.css`: CSS entrypoint.
- `static/css/**`: theme tokens, base rules, layout, shared components, and feature styles.

## Commands

Run `uv sync` first and use `uv run python` in place of `python3` below, or activate the synced virtual environment. Vocabulary scheduling requires the `fsrs` dependency.

Run the full test suite:

```bash
python3 -m unittest discover -s tests
```

Run focused guardrail tests:

```bash
python3 -m unittest tests.test_frontend_assets
python3 -m unittest tests.test_api_contract_smoke
```

Start the app:

```bash
python3 server.py
```

Use another port:

```bash
PORT=8011 python3 server.py
```

## Testing Expectations

- Match verification effort to the size and risk of the change.
- For tiny, localized edits such as copy changes, CSS-only tweaks, comments, or simple default value updates, avoid running the full suite unless shared behavior or contracts are affected.
- Run `tests.test_frontend_assets` after touching `index.html`, `static/js/**`, or `static/css/**` when the change could affect asset loading, imports, selectors, or CSS structure.
- Run `tests.test_api_contract_smoke` after touching route dispatch, endpoint payload handling, storage paths, API wrappers, or `server.py` runtime wiring. This test starts a localhost server with temporary data and patches OpenAI/TTS calls.
- Run `python3 -m unittest discover -s tests` after backend/domain changes, API/storage changes, cross-feature workflow changes, or before larger handoffs.
- Run a manual browser smoke after meaningful frontend, CSS, or workflow changes. For tiny visual tweaks, describing the expected visual result is sufficient.
- For docs-only changes, run `git diff --check`; run tests only if the docs change commands, contracts, or expected behavior.

## Done Means

- The implementation follows the existing module boundaries and public contracts.
- Relevant verification was performed for the size and risk of the change, or skipped checks are briefly explained.
- Frontend/CSS/workflow changes include an appropriate browser smoke recommendation or result when relevant.
- The final response summarizes changed files, verification, and any residual risk.

## Change Guidelines

- Preserve public behavior and local data compatibility unless a deliberate migration is requested.
- Do not rename API endpoints, DOM IDs, saved JSON fields, localStorage keys, or established CSS class contracts without a compatibility plan.
- Keep HTTP route handlers thin; put reusable backend behavior in `sprechly/*` domain modules.
- Keep `server.py` as the runnable facade and preserve active route/runtime/test patch points.
- Add frontend feature behavior in the relevant `static/js/<feature>/` module when practical. Avoid growing `static/js/app.js` unless the change is truly cross-feature orchestration.
- Add CSS in the relevant component or feature stylesheet. Avoid reintroducing a root monolithic stylesheet.
- Use temporary directories in tests for library, vocab, cache, and stats data. Do not rely on or mutate user data in automated tests.
- Patch OpenAI/TTS calls in tests unless the task explicitly requires a live external API check.
- Keep changes scoped and reviewable; avoid combining feature work with broad refactors or formatting churn.

## Stability Boundaries

Treat these as stable integration surfaces unless explicitly changing them:

- HTTP endpoint paths and payload formats
- Persisted JSON schemas and storage formats
- localStorage keys
- DOM IDs and JS-dependent CSS selectors/classes
- Public helper APIs used across modules

## Implementation Style

- Prefer small, focused changes over broad refactors.
- Match existing patterns before introducing new abstractions.
- Prefer explicit, readable code over cleverness.
- Avoid adding dependencies unless clearly justified.

## Maintenance

Keep this file short, accurate, and practical. Update it when architecture, workflows, commands, tests, startup flow, persistent formats, or public contracts materially change. Do not use it as a changelog.
