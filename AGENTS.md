# AGENTS.md

Sprechly is a Python stdlib web app for German speaking practice. It serves a static browser app from `server.py`, stores practice/vocab/stats data on disk, and uses a connected ChatGPT plan for AI text, meanings, and translation. Audio uses Local TTS or optional, separately billed OpenAI TTS with `OPENAI_API_KEY`.

## Instruction Scope

This root `AGENTS.md` applies to the entire repository. If a future subdirectory needs different rules, add a more specific `AGENTS.md` or `AGENTS.override.md` in that subtree and keep this root file focused on repo-wide guidance.

## Architecture

- `server.py`: executable entrypoint and runtime facade. Keep it runnable with `python3 server.py`; route modules and integration tests still use it as the runtime/patch point.
- `sprechly/config.py`: paths, constants, voice options, and defaults.
- `sprechly/http_handler.py`: `SprechlyHandler`, static file serving, request parsing, response helpers, and route dispatch.
- `sprechly/routes/`: thin HTTP route handlers for system, stats, vocab, library, and tagebuch endpoints.
- `sprechly/chatgpt_auth.py`, `sprechly/routes/chatgpt_routes.py`, and `static/js/chatgpt.js`: native ChatGPT plan sign-in, account/model controls in Settings, and serialized token refresh. Protected credentials live in `APP_DATA_DIR/chatgpt/accounts.json` (never served statically or exposed to JS); retain registrations and the host ID on disconnect. Settings shows one account at a time; signing in again reuses the saved account's registration, keeping its model for the same person and saving a different person as a new account (a signed-in account must not change identity). An optional private `unverified_client_id` retains an issued registration before token exchange so retries (including after restart) reuse it without activating an unverified account; successful identity validation clears it. `/api/chatgpt/status|models` (models are cached in memory; `?refresh=1` refetches), `/api/chatgpt/connect|cancel|disconnect|model`, and `/auth/chatgpt/authorize|callback` are loopback-only. Text uses OAuth with streaming Responses (`store: false`, `instructions`), waits for `response.completed`, and never falls back to API-key billing. `/api/status` adds `ai_ready`, `ai_provider`, and `chatgpt_connected`; `api_key_present` still means optional paid speech access. JWT verification uses PyJWT with cryptography.
- `sprechly/*.py`: domain services for library storage, vocab/SRS, stats, tagebuch entries, grammar, text processing, TTS, and OpenAI client helpers. `sprechly/file_storage.py` holds the shared atomic file write.
- `sprechly/vocab_fsrs.py`: FSRS-6 scheduling at 90% retention. Legacy cards migrate on rating, with original-file backups; deck reads preserve existing schedules. Server-provided `review_delays_seconds` drives button labels.
- `static/js/main.js`: frontend module entrypoint.
- `static/js/app.js`: cross-feature startup/orchestration.
- `static/js/**`: feature modules and shared frontend helpers.
- The vocabulary basket (`sprechly/vocab_basket.py`, `static/js/vocab/basket.js`) holds words saved for later without a meaning, in `vocab_deck/basket.json` (`{version, items: [{id, word, sentence, created_at}]}`, newest first) via `GET /api/vocab/basket` and `POST /api/vocab/basket/add|delete`; `add` takes optional `replace_ids` (items to drop if their word was edited away in the same write) and `sentences` paired with `words`; `delete` takes `ids` (or a single `id`). The frontend sends basket writes one at a time. The add form at the top of the basket dialog fills it (a sentence only with one word); the add-card dialog has no "Save for later". "Make card" (one word) or ticking several and "Create card" opens the add-card dialog prefilled and copies the AI prompt; with several words each saved sentence goes into the copied prompt and onto its card, and every created card removes its item.
- Vocabulary card previews remember their autoplay setting in browser localStorage (off by default); enabling it plays sentence audio half a second after a preview opens, and closing the preview cancels playback.
- Practice shows a neutral empty state with an Open Library action until a text is loaded; returning to a loaded session preserves its mode and position.
- YouTube imports offer an optional video download, saved under the item's `video/` directory with `video_url` in item JSON. Practice prefers that local video and falls back to YouTube; videos stay muted and synchronized to source audio. Visibility is stored in browser localStorage.
- Timed transcripts (YouTube imports) can store optional per-line `english_snippets` (`{start, end, text}`). They are made only on request: the EN button left of the column swap confirms first, then `POST /api/library/english-translation` translates the German sentence by sentence through the connected ChatGPT plan (`sprechly/speech_translation.py` splits and times the sentences) and reports progress through the text-create progress store. Without `ai_ready` the button is greyed out. In speech mode a fixed three-line pane under the script shows the English sentence for the current word; E shows or hides it (never starts a translation), and its visibility is stored in browser localStorage.
- YouTube downloads use `yt-dlp[default]` with its matching JavaScript challenge solver and the packaged Deno runtime, resolved from the active Python environment.
- Speech mode can mark words for later (M key or the meaning-panel flag). Marks persist as optional per-line `speech_marks` next to `speech_meanings`, keyed the same way, via `POST /api/library/speech-mark`; saving a meaning for the word clears its mark.
- `Ask AI` in Word Help/Meaning saves a successful answer through the existing meaning-save workflow, opens its preview, and focuses `Save as Flashcard`; creating the card remains explicit. Failed saves retain the draft for retry. Answers for a word that is no longer active are cached and saved when that word's request resumes.
- Speech mode stores one checkpoint per text in browser localStorage; click left of a line, or press C to set or remove it on the current word's line.
- Q expands or collapses the speech text.
- The Settings dialog (`#appInfoDialog`, opened from the logo) has sidebar tabs, General and AI & voice (`static/js/settings-tabs.js`, styles in `static/css/components/settings-dialog.css`). The sidebar's ChatGPT summary and the plan card follow the controller's connection state (`ready`, `pending`, `attention`, `disconnected`).
- The Settings dialog's "Auto-hide top bar" setting (off by default, browser localStorage, `static/js/header-autohide.js`) hides the app header until the pointer reaches the top edge; it only applies with a hovering pointer.
- Paused speech practice uses Left/Right to select adjacent words and M to mark or unmark the selection; playback resumes from that word with source audio and video synchronized.
- Full item responses include server-derived `speech_word_state` with pending targets, stale marks, and resolved word flags; Library summaries expose its `pending_meaning_count`. These fields are cached for unchanged items and never persisted. Practice uses the same targets for its inline count, highlighting, and navigation; marks that no longer match the text are left out silently.
- Meaning-panel sentences over 12 words get a two-thumb word-range slider beside the Sentence label. The trim feeds the meaning prompt, AI request, and saved card context (and so its audio); it is remembered per word for the session only, never persisted; `state.vocab.context` stays whole for meaning keys.
- For YouTube imports, the meaning prompt asks for a `**Corrected sentence:**` line that fixes only speech-recognition errors in the (trimmed) sentence. When it stays close to the source (`minorSentenceCorrection`), the saved card uses it as its context and surface word, and so its audio; review cards hide the line.
- Full item responses also give each line with stored audio a server-derived `audio_version` (the audio file's mtime, size and inode, never persisted). The frontend uses it as the line's `audio_cache_key`, so item edits that leave the audio alone keep its URL. The item's `updated_at` is only a fallback.
- Shared transcript tokenization lives in `sprechly/text_processing.py`; `sprechly/speech_words.py` resolves stored annotations against the current script.
- Tagebuch keeps pending drafts in browser localStorage until acknowledged by the server and restores them on reopening.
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
