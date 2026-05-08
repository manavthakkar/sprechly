# Sprechly Modularization Plan

This document is the handoff file for multi-session modularization work. Every session should read this file first, update the status section before and after changes, and leave the repo in a passing, runnable state.

## Current Status

- Overall status: Planned modularization is complete. Phase 7 cleanup was reviewed, committed, and pushed as `24d39f8`, and the user completed the final manual browser smoke on 2026-05-09. Phase 6 CSS modularization extraction is complete and visual/manual smoke was user-approved; CSS entrypoint, theme tokens, base/reset rules, app-level layout chrome/hero typography, shared components, Library, Practice, Speech, Vocab, and Stats styles are extracted under `static/css/`. The old root `styles.css` file has been removed from the CSS import chain and deleted. The root legacy `app.js` file has been replaced by the module entrypoint pair `static/js/main.js` and `static/js/app.js`, frontend `window.sprechly*` bridge globals and bridge installers have been removed, and the app module imports extracted frontend modules directly. Unused pure backend wrapper re-exports for vocab/TTS/library-tag helpers have been removed from `server.py`; remaining server-level names are active route/runtime/test patch points rather than dead compatibility code. Post-completion frontend asset tests now guard the final JS/CSS entrypoints and import graphs.
- Last updated: 2026-05-09.
- Current phase: Modularization complete; post-cleanup maintenance.
- Active branch/worktree note: the repo had an unrelated untracked `.codex` entry when this plan was created. Do not remove or rewrite user changes.
- Last completed step: user manually verified the app in the browser after Phase 7 and reported that everything looks good and works smoothly.
- Current session intended step: none; modularization, automated smoke, API contract smoke, and manual browser smoke are complete.
- Next recommended step: review, then commit and push this post-cleanup guardrail if accepted.
- Required baseline test command: `python3 -m unittest discover -s tests`.
- Last known focused test result: `python3 -m unittest tests.test_api_contract_smoke` passed on 2026-05-08 after adding the HTTP API contract smoke; 1 test ran in 0.641s.
- Last known full test result: `python3 -m unittest discover -s tests` passed on 2026-05-08 after adding the HTTP API contract smoke; 109 tests ran in 0.832s.
- Last server startup smoke result: `env PORT=8025 python3 server.py` started successfully on 2026-05-08 after Phase 7 completion; headless Chrome loaded `/`, fetched `static/js/main.js`, `static/js/app.js`, all imported JS modules, and all CSS modules, and startup APIs returned 200 for status, voice previews, library list, vocab deck/review, and stats summary. The only non-OK request was the existing `/favicon.ico` 404. The temporary server process was stopped after the smoke.

## Session Protocol

At the start of every future session:

1. Read this file completely.
2. Run `git status --short` and do not overwrite unrelated user changes.
3. Check the "Current Status", "Phase Checklist", and "Open Questions / Risks" sections.
4. Pick exactly one small migration step unless the user asks for broader work.
5. Before editing code, update "Current Status" with the intended step.
6. After editing code, run the relevant tests from "Test Plan".
7. Update "Current Status", "Completed Log", and any phase checkboxes before ending.

Rules for every migration step:

- Preserve public behavior and existing local data formats.
- Keep each commit/session small enough to review manually.
- Prefer moving code over rewriting code.
- Add compatibility wrappers when a test or route still imports from an old location.
- Do not rename API endpoints, DOM IDs, CSS class names, saved JSON fields, or localStorage keys unless a dedicated compatibility step is planned.
- Do not combine modularization with visual redesign, feature work, dependency upgrades, or broad formatting.
- If tests fail and the cause is not obvious, stop and document the failure here instead of continuing with more extraction.

## Current Architecture Snapshot

The app is now modularized with the migration compatibility bridges removed:

- `index.html`: static app shell, DOM IDs, dialogs, tab panels, a theme bootstrap script, `static/css/main.css`, and a module entrypoint: `<script type="module" src="./static/js/main.js"></script>`.
- `static/js/main.js`: minimal module entrypoint that imports `static/js/app.js`.
- `static/js/app.js`: final startup/orchestration module. It imports extracted frontend modules directly and binds cross-feature workflow events.
- `static/js/**`: extracted API, DOM, state, navigation, markdown, library, practice, speech, vocab, stats, and audio modules.
- `static/css/**`: extracted CSS entrypoint, tokens, base/layout styles, shared components, and feature styles. The old root `styles.css` file has been deleted.
- `sprechly/**`: extracted backend config, HTTP handler, route modules, OpenAI/TTS helpers, text processing, grammar, library, stats, and vocab services.
- `server.py`: executable entrypoint and runtime facade for routes/tests; it retains active workflow functions and patch points used by route modules and integration tests.

Existing tests are Python unit tests. Most module behavior is tested directly through `sprechly`, and route, wrapper, and integration tests import `server` for runtime wiring and patch points.

## Target Architecture

The goal is modular code with stable public behavior, not a rewrite.

### Backend Target

Proposed package layout:

```text
sprechly/
  __init__.py
  config.py
  http_handler.py
  openai_client.py
  text_processing.py
  grammar.py
  library.py
  stats.py
  vocab.py
  tts.py
  routes/
    __init__.py
    library_routes.py
    stats_routes.py
    vocab_routes.py
    system_routes.py
server.py
```

Backend module responsibilities:

- `config.py`: root paths, data directories, constants, voice lists, default voice instructions.
- `text_processing.py`: text cleanup, sentence splitting, conversation parsing, title/slug helpers when not storage-bound.
- `grammar.py`: grammar tokenization, annotation normalization, import parsing, speech annotation distribution.
- `library.py`: saved item normalization, persistence, audio URL/path helpers, metadata updates, speech item operations.
- `stats.py`: stats store, period summaries, streaks, heatmap, logging.
- `vocab.py`: vocab card normalization, persistence, SRS scheduling, search, export.
- `tts.py`: voice normalization, preview asset helpers, TTS request payloads/audio generation.
- `openai_client.py`: API key checks, HTTP JSON/text helpers, Responses API calls, response cleanup.
- `http_handler.py`: `SprechlyHandler`, request parsing, response helpers, dispatch.
- `routes/*`: optional second step after service extraction; keeps HTTP endpoint handlers thin.
- `server.py`: compatibility entry point with `main()` plus re-exports used by existing tests during migration.

### Frontend Target

Proposed module layout:

```text
static/
  js/
    main.js
    app.js
    dom.js
    state.js
    api.js
    preferences.js
    tabs.js
    markdown.js
    library/
      create.js
      saved.js
      tags.js
      preview.js
    practice/
      index.js
      playback.js
      transcript.js
      notes.js
      recording.js
      grammar.js
      word-help.js
    speech/
      index.js
      playback.js
      recording.js
      meanings.js
    vocab/
      index.js
      review.js
      browser.js
    stats/
      index.js
      charts.js
    audio/
      voice-previews.js
      media.js
```

Frontend module responsibilities:

- `main.js`: minimal module entrypoint.
- `app.js`: startup/orchestration only; imports modules directly and binds cross-feature event listeners.
- `dom.js`: all DOM queries and null-tolerant element grouping.
- `state.js`: shared state object and narrow state helpers.
- `api.js`: `fetchJson`, endpoint wrappers, error normalization.
- `preferences.js`: theme/localStorage/settings helpers.
- `tabs.js`: tab state, activation, keyboard navigation, session preservation on tab switch.
- `library/*`: create form, speech text create form, saved library list/preview/edit/delete, tag editors.
- `practice/*`: audio practice session, transcript, notes, recordings, grammar hints, word-help popovers.
- `speech/*`: speech-mode script playback, autoscroll, recording, speech word meanings.
- `vocab/*`: deck summary, browse/search/filter, review queue, export.
- `stats/*`: stats load, period navigation, charts and heatmap rendering.

Frontend migration switched `index.html` from the old classic script to the module entrypoint:

```html
<script type="module" src="./static/js/main.js"></script>
```

### CSS Target

CSS should be modularized after major JS/backend boundaries are stable.

Proposed layout:

```text
static/
  css/
    main.css
    tokens.css
    base.css
    layout.css
    components/
      buttons.css
      dialogs.css
      forms.css
      chips.css
      tabs.css
    features/
      library.css
      practice.css
      speech.css
      vocab.css
      stats.css
```

CSS migration should be last because visual regressions are harder to catch with the current automated tests.

## Phase Checklist

### Phase 0 - Baseline and Safety Rails

- [x] Create this migration plan.
- [x] Run baseline Python tests and record exact command/output summary.
- [x] Add or document a manual smoke test checklist for browser workflows.
- [x] Decide whether future sessions should use `python3 -m unittest discover -s tests` or `python3 -m pytest` as the required baseline command.
- [x] Confirm app startup command and default port still work: `python3 server.py`, `http://127.0.0.1:8000`. Verified with `env PORT=8025 python3 server.py` in Codex using elevated localhost permission; `GET /api/status`, `/`, `/styles.css`, and `/app.js` returned 200.

Exit criteria:

- Baseline tests pass before code movement starts.
- This file has a current, reliable "Last known test result".

### Phase 1 - Backend Pure Module Extraction

Goal: move pure, easily tested backend functions out of `server.py` while keeping all existing tests passing through `server` re-exports.

Recommended order:

- [x] Create `sprechly/__init__.py`.
- [x] Create `sprechly/config.py` for constants and path setup.
- [x] Extract pure stats/date/chart helpers into `sprechly/stats.py`. Stats storage functions remain in `server.py` until config/path handling is extracted.
- [x] Extract pure grammar annotation functions into `sprechly/grammar.py`. Annotation import parsing and saved-item annotation updates remain in `server.py`.
- [x] Extract text cleanup/splitting/conversation parsing into `sprechly/text_processing.py`.
- [x] Keep `server.py` importing and re-exporting moved names needed by existing tests for completed extractions.
- [x] Update tests only when the compatibility layer is stable.

Safety notes:

- Start with stats because `tests/test_stats_streaks.py` is small and pure.
- Avoid moving functions that rely on mutable globals until config handling is clear.
- When moving path constants, preserve test patch points like `server.LIBRARY_DIR` and `server.VOCAB_DECK_CARDS_DIR` until tests are migrated.

Exit criteria:

- All existing tests pass.
- `server.py` remains executable as `python3 server.py`.
- No API endpoint behavior changes.
- Phase 1 status: complete; user review was completed on 2026-04-25 and Phase 2 proceeded.

### Phase 2 - Backend Storage and Domain Services

Goal: move persistence-heavy domains into modules with explicit dependencies.

Recommended order:

- [x] Extract library storage and saved item normalization into `sprechly/library.py`.
  - [x] Extract library path/audio URL helpers with injectable path roots and server wrappers preserving `server.LIBRARY_DIR` patch behavior.
  - [x] Extract pure library tag normalization/catalog helpers, keeping storage-backed `library_tag_catalog()` in `server.py`.
  - [x] Extract saved-item dependency helpers: saved delete slug validation and default coercion wrappers.
  - [x] Extract secondary voice normalization with explicit voice option/default dependencies and a `server.py` compatibility wrapper.
  - [x] Extract saved-item content fallback builder used by `normalize_saved_item()`.
  - [x] Extract saved-item line normalization with explicit callbacks for server-owned voice and speech-meaning normalization.
  - [x] Extract line-level speech meaning normalization with explicit callbacks for server-owned vocab and timestamp helpers.
  - [x] Extract saved-item scalar metadata preparation with explicit callbacks for server-owned voice, prompt, and timestamp helpers.
- [x] Extract vocab/SRS storage into `sprechly/vocab.py`.
- [x] Extract TTS and voice preview helpers into `sprechly/tts.py`.
- [x] Extract OpenAI request helpers into `sprechly/openai_client.py`.
- [x] Add focused tests for module APIs when moving behavior currently uncovered.
- [x] Update existing tests to import direct modules after re-export compatibility has proven stable.

Safety notes:

- Preserve saved library JSON shape exactly.
- Preserve vocab card JSON shape exactly.
- Preserve generated audio path and URL formats.
- Keep tests patching storage directories isolated with `TemporaryDirectory`.

Exit criteria:

- All existing tests pass.
- New module-level tests cover moved persistence logic.
- Manual smoke tests for library create/load/update/delete and vocab save/review/export pass.
- Phase 2 status: complete for backend module extraction; route-era live smoke has covered vocab save/review/export, while broader library workflow smoke remains tracked in the manual checklist.

### Phase 3 - Backend HTTP Handler and Routes

Goal: make HTTP routing thin while preserving endpoint contracts.

Recommended order:

- [x] Move `SprechlyHandler` into `sprechly/http_handler.py`.
- [x] Keep `server.py` as the executable entry point importing `SprechlyHandler`.
- [x] Split system route handlers into `sprechly/routes/system_routes.py`.
- [x] Split stats route handlers into `sprechly/routes/stats_routes.py`.
- [x] Split vocab route handlers into `sprechly/routes/vocab_routes.py`.
- [x] Split library route handlers into `sprechly/routes/library_routes.py`.
- [x] Add handler-level tests for route dispatch and status codes where practical.
- [x] Add focused route-module tests for system, stats, and vocab route handlers.
- [x] Add focused route-module tests for library route handlers when split.

Endpoints that must remain compatible:

- `GET /api/status`
- `GET /api/stats/summary`
- `GET /api/voice-previews`
- `GET /api/vocab/deck`
- `GET /api/vocab/review`
- `GET /api/vocab/export`
- `POST /api/stats/log`
- `POST /api/library/list`
- `POST /api/library/preview-lines`
- `POST /api/library/from-text`
- `POST /api/library/speech-text`
- `POST /api/library/load`
- `POST /api/library/update`
- `POST /api/library/line-note`
- `POST /api/library/speech-meaning`
- `POST /api/library/annotations/import`
- `POST /api/library/delete`
- `POST /api/library/practice`
- `POST /api/vocab/meaning`
- `POST /api/vocab/save`
- `POST /api/vocab/review`

Exit criteria:

- All tests pass.
- Server starts and serves `index.html`, `static/css/main.css`, and frontend JS.
- Manual smoke tests for every major API-backed workflow pass.

### Phase 4 - Frontend Bootstrap and API Module

Goal: introduce ES modules with the smallest possible behavior change.

Recommended order:

- [x] Create `static/js/main.js`.
- [x] Create `static/js/api.js` and move `fetchJson`.
- [x] Add endpoint-specific API wrappers and replace direct endpoint call sites.
- [x] Create `static/js/dom.js` for DOM query exports.
- [x] Create `static/js/state.js` for the shared state object.
- [x] Switch `index.html` to load `static/js/main.js` with `type="module"` only after the bootstrap works.
- [x] Remove the old root `app.js` after the module entry fully replaces it.

Safety notes:

- ES modules are deferred by default; verify startup order carefully.
- Top-level function declarations in modules are not globals. All event binding must import what it uses.
- Browser console must be checked after the first module switch.

Exit criteria:

- App loads without console errors.
- Basic tab navigation works.
- Library list loads.
- Existing Python tests still pass.

### Phase 5 - Frontend Feature Modules

Goal: move one frontend feature area at a time.

Recommended order:

- [x] Extract preferences/theme helpers.
- [x] Extract tabs/navigation/session preservation.
- [x] Extract saved library browsing and preview.
- [x] Extract create forms and tag editors.
- [x] Extract vocab deck, browser, and review UI.
- [x] Extract stats rendering.
- [x] Extract practice playback.
- [x] Extract notes and grammar UI.
- [x] Extract recording/media helpers.
- [x] Extract speech mode.
- [x] Extract word-help and speech meanings.

Safety notes:

- Prefer moving a cohesive block and wiring imports over rewriting internals.
- After each extraction, run browser smoke tests for the moved area and any area that imports it.
- Keep shared helpers in `state`, `dom`, `api`, or small utility modules, not circular feature imports.

Exit criteria:

- `app.js` is removed or reduced to a compatibility stub with no production behavior.
- App loads entirely through `static/js/main.js`.
- Manual smoke tests pass.

### Phase 6 - CSS Modularization

Goal: split CSS into feature files without changing visual behavior.

Recommended order:

- [x] Create `static/css/main.css`.
- [x] Move theme custom properties into `tokens.css`.
- [x] Move base/reset/body rules into `base.css`.
- [x] Move app shell, panels, and responsive grid into `layout.css`.
- [x] Move shared component styles into `components/*`.
- [x] Move feature styles into `features/*`.
- [x] Update `index.html` to load `static/css/main.css`.

Safety notes:

- Preserve selector specificity unless deliberately tested.
- Avoid visual redesign.
- Use browser screenshots or manual before/after checks for practice, library, vocab, stats, and dialogs.

Exit criteria:

- App visual layout is equivalent across desktop and mobile widths.
- Existing tests pass.
- Manual smoke tests pass.

### Phase 7 - Cleanup

Goal: remove temporary compatibility layers after all imports and tests use the new modules.

- [x] Remove backend re-exports from `server.py` that are no longer needed. Active route/runtime/test patch points remain.
- [x] Remove unused frontend globals and compatibility stubs.
- [x] Remove dead CSS selectors only after confirming matching markup is gone.
- [x] Update `README.md` with the final project structure and run/test commands.
- [x] Keep this file as historical migration documentation or replace it with a shorter architecture note. Decision: keep this file as historical migration documentation after Phase 7 completion.

Exit criteria:

- No dead compatibility code remains.
- README reflects the new structure.
- All tests and manual smoke tests pass.

## Test Plan

### Required Automated Tests

Run before and after each backend or shared behavior extraction:

```bash
python3 -m unittest discover -s tests
```

If `pytest` is available and the project standardizes on it, this may also be run:

```bash
python3 -m pytest
```

Record the exact command and short result in "Current Status" and "Completed Log".

### Focused Backend Checks

Run these after touching the related backend area:

```bash
python3 -m unittest tests.test_stats_streaks
python3 -m unittest tests.test_grammar_annotations
python3 -m unittest tests.test_vocab_meaning
python3 -m unittest tests.test_library_speech
```

Area mapping:

- Stats changes: `tests.test_stats_streaks`
- Grammar import/annotation changes: `tests.test_grammar_annotations`
- Vocab/SRS/export changes: `tests.test_vocab_meaning`
- Library/speech saved item changes: `tests.test_library_speech`

### Server Startup Smoke Test

Run after HTTP handler, path, static asset, or frontend entrypoint changes:

```bash
python3 server.py
```

Then open:

```text
http://127.0.0.1:8000
```

If port 8000 is busy:

```bash
PORT=8011 python3 server.py
```

Minimum checks:

- `GET /api/status` returns JSON.
- The page loads without a blank screen.
- Browser console has no module/import/runtime errors.
- `static/css/main.css` loads successfully.

### Manual Browser Smoke Checklist

Run this after frontend, route, storage, or CSS changes. Checked items below reflect the user manual browser smoke completed on 2026-05-09 after Phase 7 cleanup and post-cleanup guardrail tests.

- [x] App loads at `/`.
- [x] Theme buttons switch `Sky`, `Classic`, and `Dark`.
- [x] Library tab loads saved items without console errors.
- [x] Saved search, tag filter, and sort controls respond.
- [x] Saved preview opens from click and keyboard.
- [x] Saved metadata edit can be opened and canceled without data loss.
- [x] Create `Audio + Text` view validates title/text/voice.
- [x] Preview lines works for plain text and conversation mode if API key-dependent calls are not required.
- [x] Create `Text for Speech mode` saves a speech item.
- [x] Practice tab opens a saved item with audio.
- [x] Previous, play/pause, next, restart, and end controls respond.
- [x] Notes can be edited, previewed, saved, and cleared.
- [x] Grammar hints dialog opens and import validation still works.
- [x] Recording toggle fails gracefully if browser permission is denied.
- [x] Speech mode opens a saved speech item.
- [x] Speech play/pause, speed, autoscroll, recording toggle, and end controls respond.
- [x] Word meaning popovers open from practice and speech text.
- [x] Vocab deck summary loads.
- [x] Vocab search/filter/review/reveal/rating works with existing local cards.
- [x] Vocab CSV export downloads or navigates to `/api/vocab/export`.
- [x] Stats tab loads summary, month navigation, year selector, charts, and heatmap.
- [x] Layout remains usable at mobile width and desktop width.

### API Contract Smoke Checklist

Use browser devtools, `curl`, or `tests/test_api_contract_smoke.py` when route behavior changes. Checked items below reflect route smoke checks completed during the backend modularization work plus the post-Phase 7 HTTP API contract smoke. The automated smoke uses temporary data directories and patches OpenAI/TTS calls for external-service-dependent endpoints, so it validates app routing, payload handling, storage mutations, and response contracts without mutating local user data or spending API calls.

- [x] `/api/status`
- [x] `/api/library/list`
- [x] `/api/library/preview-lines`
- [x] `/api/library/from-text`
- [x] `/api/library/speech-text`
- [x] `/api/library/load`
- [x] `/api/library/update`
- [x] `/api/library/delete`
- [x] `/api/library/line-note`
- [x] `/api/library/speech-meaning`
- [x] `/api/library/annotations/import`
- [x] `/api/library/practice`
- [x] `/api/stats/summary`
- [x] `/api/stats/log`
- [x] `/api/vocab/deck`
- [x] `/api/vocab/review`
- [x] `/api/vocab/save`
- [x] `/api/vocab/export`
- [x] `/api/vocab/meaning`
- [x] `/api/voice-previews`

## Migration Patterns

### Backend Extraction Pattern

Use this pattern for each backend move:

1. Create the new module.
2. Move a small group of related functions unchanged.
3. Import those functions back into `server.py`.
4. Keep old names available from `server.py` if tests or routes still use them.
5. Run the focused tests.
6. Run the full test suite.
7. Update this file.

Example compatibility shape:

```python
from sprechly.stats import (
    build_stats_summary,
    streak_lengths,
)
```

Do not silently break tests that patch `server.LIBRARY_DIR` or `server.VOCAB_DECK_CARDS_DIR`. Either keep those patch points working or migrate the tests in the same small step.

### Frontend Extraction Pattern

Use this pattern for each frontend move:

1. Identify one feature block and its direct dependencies.
2. Move DOM lookups first only if the feature can import them cleanly.
3. Move API wrappers before moving UI code that calls them.
4. Export the feature's `init...()` function and call it from `main.js`.
5. Avoid circular imports by moving shared state/actions to neutral modules.
6. Check browser console and manual smoke tests for the touched feature.
7. Update this file.

### CSS Extraction Pattern

Use this pattern for CSS:

1. Move one selector group at a time.
2. Preserve order through `@import` or a single main stylesheet.
3. Compare before/after in browser.
4. Keep class names stable.
5. Update this file.

## Open Questions / Risks

- There are no frontend automated tests yet. Browser smoke testing is required after JS/CSS changes.
- ES module migration can change execution timing and global scope. Keep the first module switch small.
- Some wrapper and integration tests still import `server`, so aggressive removal of names from `server.py` should wait for a dedicated compatibility cleanup.
- Local saved data compatibility is important. Any schema cleanup needs a separate migration plan.
- OpenAI/API-key-dependent workflows may not be fully testable in every session. Mock or isolate these paths for automated coverage.

## Completed Log

- 2026-04-25: Created `MODULARIZATION_PLAN.md` with architecture snapshot, target modules, migration phases, test plan, and session protocol.
- 2026-04-25: Ran `python3 -m unittest discover -s tests`; 25 tests passed in 0.060s.
- 2026-04-25: Attempted `env PORT=8025 python3 server.py` for a local startup smoke check; sandbox blocked socket creation with `PermissionError: [Errno 1] Operation not permitted`, so server startup remains unchecked.
- 2026-04-25: Completed localhost startup smoke with elevated localhost permission. `env PORT=8025 python3 server.py` started; `GET /api/status`, `GET /`, `GET /styles.css`, and `GET /app.js` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Created `sprechly/__init__.py` and extracted pure stats/date/chart helpers from `server.py` into `sprechly/stats.py`. `server.py` imports those helpers to preserve existing test and route names.
- 2026-04-25: Ran `python3 -m unittest tests.test_stats_streaks`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 25 tests passed in 0.094s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted pure text-processing helpers from `server.py` into `sprechly/text_processing.py`: cleanup helpers, sentence splitting, conversation parsing, speaker-slot normalization, and slug generation. `server.py` imports those helpers to preserve existing names.
- 2026-04-25: Added `tests/test_text_processing.py` covering direct module behavior and `server.py` compatibility imports. Ran `python3 -m unittest tests.test_text_processing`; 4 tests passed. Ran `python3 -m unittest discover -s tests`; 29 tests passed in 0.062s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted pure grammar tokenization and annotation normalization helpers from `server.py` into `sprechly/grammar.py`. `server.py` imports those helpers and grammar constants to preserve existing names. Left `parse_annotation_import_payload` and saved-item annotation update functions in `server.py`.
- 2026-04-25: Added `tests/test_grammar_module.py` covering direct grammar module behavior and `server.py` compatibility imports. Ran `python3 -m unittest tests.test_grammar_module`; 3 tests passed. Ran `python3 -m unittest tests.test_grammar_annotations`; 11 tests passed. Ran `python3 -m unittest discover -s tests`; 32 tests passed in 0.060s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Created `sprechly/config.py` for root paths, directory setup, API/model constants, voice constants, and batch sizes. `server.py` imports those values and calls `ensure_data_directories()` on import, preserving current startup behavior and server-level patch points.
- 2026-04-25: Added `tests/test_config.py` covering config re-exports and `server.LIBRARY_DIR` / `server.VOCAB_DECK_CARDS_DIR` patch points. Ran `python3 -m unittest tests.test_config`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 35 tests passed in 0.061s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Closed out Phase 1 by migrating `tests/test_stats_streaks.py` to call `sprechly.stats.streak_lengths` directly and adding explicit `server.streak_lengths` compatibility coverage. Ran `python3 -m unittest tests.test_stats_streaks`; 4 tests passed. Ran `python3 -m unittest discover -s tests`; 36 tests passed in 0.077s. Final Phase 1 `env PORT=8025 python3 server.py` smoke passed with `GET /api/status` returning 200; server was stopped with Ctrl-C. Phase 2 was deferred until user review, which was later completed on 2026-04-25.
- 2026-04-25: User approved continuing past the Phase 1 review checkpoint. Started Phase 2 with a narrow library helper extraction.
- 2026-04-25: Created `sprechly/library.py` and extracted library path/audio helpers: saved item paths, audio filenames, audio URLs, existence checks, and audio URL-to-storage-path resolution. `server.py` keeps wrappers that pass `server.LIBRARY_DIR` and `server.SPEECH_FORMAT` so existing patch points remain stable.
- 2026-04-25: Added `tests/test_library_module.py` covering direct library helper behavior and server wrapper patch points. Ran `python3 -m unittest tests.test_library_module`; 4 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 40 tests passed in 0.071s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted pure library tag helpers into `sprechly/library.py`: tag keys, tag normalization, tag catalog building, canonicalization, legacy format tag migration, and tag merging. `server.py` keeps wrappers for compatibility and keeps the storage-backed `library_tag_catalog()` function.
- 2026-04-25: Expanded `tests/test_library_module.py` for tag helper behavior and server compatibility wrappers. Ran `python3 -m unittest tests.test_library_module`; 8 tests passed. Ran `python3 -m unittest discover -s tests`; 44 tests passed in 0.064s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted saved-item dependency helpers into `sprechly/library.py`: saved delete slug validation and default coercion helpers. `server.py` keeps wrappers for compatibility with existing routes and tests.
- 2026-04-25: Expanded `tests/test_library_module.py` for saved delete slug validation, default coercion behavior, and server compatibility wrappers. Ran `python3 -m unittest tests.test_library_module`; 11 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 47 tests passed in 0.087s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted secondary voice normalization into `sprechly/library.py` with explicit supported/default voice dependencies. `server.py` keeps a wrapper that passes the current server-level voice constants to preserve patch behavior.
- 2026-04-25: Expanded `tests/test_library_module.py` for secondary voice normalization and server wrapper patch points. Ran `python3 -m unittest tests.test_library_module`; 13 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 49 tests passed in 0.082s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted the saved-item content fallback builder used by `normalize_saved_item()` into `sprechly/library.py`. `server.py` now delegates fallback content assembly to the library module while keeping `normalize_saved_item()` in place.
- 2026-04-25: Expanded `tests/test_library_module.py` for manual fallback content, speech newline preservation, and the server `normalize_saved_item()` fallback path. Ran `python3 -m unittest tests.test_library_module`; 16 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 52 tests passed in 0.084s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted `normalize_saved_item_lines()` into `sprechly/library.py`. `server.py` keeps a wrapper that passes `normalize_voice_name()` and `normalize_line_speech_meanings()` callbacks so server-owned behavior remains injectable and unchanged.
- 2026-04-25: Expanded `tests/test_library_module.py` for direct line normalization, speech-format preservation, and server wrapper dependency injection. Ran `python3 -m unittest tests.test_library_module`; 19 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 55 tests passed in 0.091s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted `normalize_line_speech_meanings()` into `sprechly/library.py`. `server.py` keeps a wrapper that passes vocab lemma cleanup, markdown lemma extraction, response-copy cleanup, and timestamp callbacks so server-owned behavior remains injectable and unchanged.
- 2026-04-25: Expanded `tests/test_library_module.py` for direct speech meaning normalization and server wrapper dependency injection. Ran `python3 -m unittest tests.test_library_module`; 21 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 57 tests passed in 0.130s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted scalar metadata preparation from `normalize_saved_item()` into `sprechly/library.py`. `server.py` still owns the full saved-item normalizer and passes voice normalization, secondary voice normalization, prompt resolution, and timestamp callbacks into the library helper.
- 2026-04-25: Expanded `tests/test_library_module.py` for direct scalar metadata normalization and server dependency injection through `normalize_saved_item()`. Ran `python3 -m unittest tests.test_library_module`; 23 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 59 tests passed in 0.126s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Moved the full saved-item normalizer into `sprechly/library.py` with explicit callbacks for timestamp, voice normalization, secondary voice normalization, prompt resolution, and line speech-meaning normalization. `server.py` now keeps a thin compatibility wrapper that forwards those callbacks into the library module. Added a direct module-level normalization test in `tests/test_library_module.py`.
- 2026-04-25: Ran `python3 -m unittest tests.test_library_module`; 24 tests passed. Ran `python3 -m unittest tests.test_library_speech`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 60 tests passed in 0.106s.
- 2026-04-25: Extracted vocab/SRS storage logic into `sprechly/vocab.py`: vocab lemma cleanup, card identity normalization, context/history normalization, card path helpers, deck loading/saving, browse summary assembly, save/review scheduling, and CSV export. `server.py` keeps wrappers that pass `server.VOCAB_DECK_CARDS_DIR` and retain the existing route entry points.
- 2026-04-25: Added module-level vocab coverage in `tests/test_vocab_meaning.py` for injected path roots, persistence, and SRS scheduling. Ran `python3 -m unittest tests.test_vocab_meaning`; 10 tests passed. Ran `python3 -m unittest discover -s tests`; 62 tests passed in 0.089s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted TTS and voice preview helpers into `sprechly/tts.py`: voice normalization, voice instruction resolution, speech request payload creation, TTS request dispatch, voice preview filenames/paths/URLs, and voice preview URL enumeration. `server.py` keeps wrappers for the existing helper names and route handlers.
- 2026-04-25: Added module-level TTS coverage in `tests/test_tts_module.py` for injected path roots, payload shaping, preview URL generation, and server wrapper patch points. Ran `python3 -m unittest tests.test_tts_module`; 3 tests passed. Ran `python3 -m unittest discover -s tests`; 65 tests passed in 0.100s. Post-extraction `env PORT=8025 python3 server.py` started and both `GET /api/status` and `GET /api/voice-previews` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Extracted OpenAI request helpers into `sprechly/openai_client.py`: API-key lookup, response text extraction, JSON object extraction, POST helper, and Responses API helpers. `server.py` keeps wrappers for those names and continues to provide the existing shared helper entry points for grammar and vocab generation.
- 2026-04-25: Added module-level OpenAI coverage in `tests/test_openai_client_module.py` for environment handling, response parsing, injected transport, and server wrapper compatibility. Ran `python3 -m unittest tests.test_openai_client_module`; 4 tests passed. Ran `python3 -m unittest discover -s tests`; 69 tests passed in 0.118s. Post-extraction `env PORT=8025 python3 server.py` started and both `GET /api/status` and `GET /api/voice-previews` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Moved `generate_vocab_meaning_markdown()` into `sprechly.openai_client` and kept `server.py` as a compatibility wrapper over the new helper. Added direct module-level coverage for the new helper and a server compatibility assertion in the existing vocab meaning tests.
- 2026-04-25: Ran `python3 -m unittest tests.test_openai_client_module`; 5 tests passed. Ran `python3 -m unittest tests.test_vocab_meaning`; 11 tests passed. Ran `python3 -m unittest discover -s tests`; 71 tests passed in 0.106s. Post-extraction `env PORT=8025 python3 server.py` started and `GET /api/status` and `GET /api/voice-previews` returned 200; server was stopped with Ctrl-C.
- 2026-04-25: Migrated module-facing tests off `server.py` compatibility imports where the extracted `sprechly` modules are the behavior under test: stats, text processing, grammar helpers, grammar annotation normalization, vocab storage/export helpers, and saved-item audio presence normalization. Kept `server` imports only for wrapper patch points and higher-level integration helpers. Ran `python3 -m unittest discover -s tests`; 68 tests passed in 0.118s. No server smoke was rerun because runtime code did not change.
- 2026-04-25: Extracted `SprechlyHandler` from `server.py` into `sprechly/http_handler.py`. `server.py` now imports the handler, configures it with the executing server module to preserve existing server-level wrappers and patch points, and remains the executable entry point. Ran `python3 -m py_compile server.py sprechly/http_handler.py`; passed. Ran `python3 -m unittest discover -s tests`; 68 tests passed in 0.095s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /api/status`, `GET /api/voice-previews`, `GET /`, `GET /app.js`, and `GET /styles.css` returning 200; server was stopped with Ctrl-C.
- 2026-04-25: Added `tests/test_http_handler_module.py` with focused coverage for extracted handler runtime wiring, GET route dispatch, POST route dispatch, JSON 404 handling, non-API POST 404 handling, and JSON body parsing. Ran `python3 -m unittest tests.test_http_handler_module`; 6 tests passed. Ran `python3 -m py_compile server.py sprechly/http_handler.py tests/test_http_handler_module.py`; passed. Ran `python3 -m unittest discover -s tests`; 74 tests passed in 0.145s. No server smoke was rerun because runtime code did not change.
- 2026-04-25: Created `sprechly/routes/` and split system route response handlers into `sprechly/routes/system_routes.py` for `/api/status` and `/api/voice-previews`; `sprechly.http_handler.SprechlyHandler` now delegates those methods to the route module. Added `tests/test_system_routes.py` for status payloads, API-key warning behavior, voice preview payloads, and voice preview errors. Ran `python3 -m unittest tests.test_system_routes tests.test_http_handler_module`; 10 tests passed. Ran `python3 -m py_compile server.py sprechly/http_handler.py sprechly/routes/system_routes.py tests/test_system_routes.py`; passed. Ran `python3 -m unittest discover -s tests`; 78 tests passed in 0.100s. Post-split `env PORT=8025 python3 server.py` smoke passed with `GET /api/status`, `GET /api/voice-previews`, `GET /`, `GET /app.js`, and `GET /styles.css` returning 200; server was stopped with Ctrl-C.
- 2026-04-25: Split stats route response handlers into `sprechly/routes/stats_routes.py` for `/api/stats/summary` and `/api/stats/log`; `sprechly.http_handler.SprechlyHandler` now delegates those methods to the route module. Added `tests/test_stats_routes.py` for summary query forwarding/errors, stats log payload coercion/merge behavior, parse errors, and runtime errors without mutating local stats data. Ran `python3 -m unittest tests.test_stats_routes tests.test_http_handler_module tests.test_stats_streaks`; 14 tests passed. Ran `python3 -m py_compile server.py sprechly/http_handler.py sprechly/routes/stats_routes.py tests/test_stats_routes.py`; passed. Ran `python3 -m unittest discover -s tests`; 83 tests passed in 0.198s. Post-split `env PORT=8025 python3 server.py` smoke passed with `GET /api/stats/summary?year=2026`, `GET /`, `GET /app.js`, and `GET /styles.css` returning 200. `POST /api/stats/log` with `speaking_seconds: 0` and `session_increment: 0` returned 200 with `ok: true`; totals were preserved while the bucket timestamp was updated. The server was stopped with Ctrl-C.
- 2026-04-25: Split vocab route response handlers into `sprechly/routes/vocab_routes.py` for `/api/vocab/deck`, `/api/vocab/review`, `/api/vocab/export`, `/api/vocab/meaning`, `/api/vocab/save`, and `/api/vocab/review` POST; `sprechly.http_handler.SprechlyHandler` now delegates those methods to the route module. Added `tests/test_vocab_routes.py` for deck query forwarding/errors, review queue limits, CSV export headers/errors, meaning payloads and error mapping, save payloads/errors, and review submit payloads/errors. Ran `python3 -m unittest tests.test_vocab_routes tests.test_http_handler_module tests.test_vocab_meaning`; 25 tests passed. Ran `python3 -m py_compile server.py sprechly/http_handler.py sprechly/routes/vocab_routes.py tests/test_vocab_routes.py`; passed. Ran `python3 -m unittest discover -s tests`; 91 tests passed in 0.109s. Post-split `env PORT=8025 python3 server.py` smoke passed with `GET /api/vocab/deck?bucket=all`, `GET /api/vocab/review?limit=3`, `GET /api/vocab/export`, `GET /`, `GET /app.js`, and `GET /styles.css` returning 200; server was stopped with Ctrl-C. Follow-up live vocab smoke passed with `POST /api/vocab/save` for `Rauchtestwort-20260425`, `POST /api/vocab/review` with `rating: good`, and `GET /api/vocab/deck?q=Rauchtestwort-20260425` returning 200; server was stopped with Ctrl-C. `POST /api/vocab/meaning` was not live-smoked because it calls the OpenAI API.
- 2026-04-25: Split library route response handlers into `sprechly/routes/library_routes.py` for `/api/library/list`, `/api/library/preview-lines`, `/api/library/from-text`, `/api/library/speech-text`, `/api/library/load`, `/api/library/update`, `/api/library/line-note`, `/api/library/speech-meaning`, `/api/library/annotations/import`, `/api/library/delete`, and `/api/library/practice`; `sprechly.http_handler.SprechlyHandler` now delegates those methods to the route module. Added `tests/test_library_routes.py` for saved list responses, preview payloads/errors, create payloads/tag merging/error mapping, load/update/line-note payloads/errors, speech meaning and annotation import payloads, and delete/practice status mapping. Ran `python3 -m unittest tests.test_library_routes tests.test_http_handler_module tests.test_library_module tests.test_library_speech`; 41 tests passed. Ran `python3 -m py_compile server.py sprechly/http_handler.py sprechly/routes/library_routes.py tests/test_library_routes.py`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.077s. Post-split `env PORT=8025 python3 server.py` smoke passed with `GET /api/library/list`, `POST /api/library/preview-lines`, `POST /api/library/load`, `GET /`, `GET /app.js`, and `GET /styles.css` returning 200; server was stopped with Ctrl-C after smoke checks. Mutating library workflow routes were unit-tested but not live-smoked.
- 2026-04-25: Started Phase 4 by creating `static/js/main.js` as a module bootstrap that dynamically loads the existing `app.js` as a classic script, preserving legacy script semantics while moving `index.html` to `<script type="module" src="./static/js/main.js"></script>`. Ran baseline `python3 -m unittest discover -s tests` before editing; 99 tests passed in 0.140s. Ran `node --check /tmp/sprechly-main-check.mjs` after copying `static/js/main.js` to an `.mjs` path for ESM syntax checking; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.126s. Post-bootstrap `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /app.js`, `GET /styles.css`, and `GET /api/library/list` returning 200. Headless Chrome loaded `/`, fetched `static/js/main.js`, appended the legacy `app.js` script, and rendered saved library entries; server was stopped with Ctrl-C.
- 2026-04-26: Created `static/js/api.js` and moved the shared `fetchJson()` implementation into it. `static/js/main.js` imports the API module, installs a narrow `window.sprechlyApi` bridge, and then loads legacy `app.js`; the legacy `app.js` `fetchJson()` function now delegates to the bridge so existing call sites keep working. Ran baseline `python3 -m unittest discover -s tests` before editing; 99 tests passed in 0.126s. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-api-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.122s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, and `GET /api/library/list` returning 200. Headless Chrome loaded `/`, fetched `static/js/main.js`, `static/js/api.js`, and `app.js`, then completed startup API calls for status, voice previews, library list, vocab review/deck, and stats summary; server was stopped with Ctrl-C.
- 2026-04-27: Added endpoint-specific API wrappers to `static/js/api.js` for system, stats, library, vocab, and voice preview endpoints; the `window.sprechlyApi` bridge now exposes those wrappers alongside `fetchJson()`. Replaced legacy `app.js` direct endpoint call sites with wrapper calls and kept the generic `fetchJson()` compatibility helper. A DevTools smoke initially exposed a classic-script global collision where a local `sprechlyApi()` helper overwrote `window.sprechlyApi`; fixed by renaming the local helper to `getSprechlyApi()`. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-api-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.101s. Post-migration `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, `GET /app.js`, and `GET /api/library/list` returning 200. DevTools-based headless Chrome confirmed the bridge exposed all wrapper keys, rendered saved library rows, cleared source/vocab/stats startup errors, and completed startup API calls for status, voice previews, library list, vocab review/deck, and stats summary. The only logged browser error was the existing missing `/favicon.ico` 404.
- 2026-04-27: Created `static/js/dom.js` for shared DOM reference queries and added `installDomBridge()` so `static/js/main.js` installs `window.sprechlyDom` before loading legacy `app.js`. Moved the legacy `app.js` top-level `document.querySelector()` / `querySelectorAll()` declarations to destructure that bridge. A first DevTools smoke reused a stale Chrome profile and saw an old cached `main.js` without the DOM bridge; reran with a fresh profile and random debug port. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, and `node --check /tmp/sprechly-dom-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.093s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, `GET /static/js/dom.js`, `GET /app.js`, and `GET /api/library/list` returning 200. Fresh-profile DevTools-based headless Chrome confirmed both bridges loaded, `window.sprechlyDom` exposed 220 refs, saved library rows rendered, source/vocab/stats startup errors cleared, and startup API calls completed. The only logged browser error was the existing missing `/favicon.ico` 404.
- 2026-04-28: Created `static/js/state.js` for the shared frontend state object, state constants, calendar helpers, stats summary factory, and vocab meaning state factory. `static/js/main.js` now installs `window.sprechlyState` after the DOM bridge and before loading legacy `app.js`; `app.js` destructures the state bridge instead of constructing shared state inline. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, `node --check /tmp/sprechly-dom-check.mjs`, and `node --check /tmp/sprechly-state-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.106s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, `GET /static/js/dom.js`, `GET /static/js/state.js`, and `GET /app.js` returning 200. Fresh-profile headless Chrome loaded `/`, fetched the module bootstrap plus API/DOM/state modules and legacy `app.js`, rendered saved library rows and stats UI, and completed startup API calls for status, voice previews, library list, vocab deck/review, and stats summary. The only logged browser error was the existing missing `/favicon.ico` 404.
- 2026-04-28: Created `static/js/preferences.js` for theme/localStorage preference keys, theme normalization, persisted theme reads/writes, persisted grammar hint reads/writes, and `installPreferencesBridge()`. `static/js/state.js` now imports the default theme from the preferences module, `static/js/main.js` installs `window.sprechlyPreferences` before loading legacy `app.js`, and `app.js` consumes the preferences bridge instead of owning those helpers inline. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, `node --check /tmp/sprechly-dom-check.mjs`, `node --check /tmp/sprechly-state-check.mjs`, and `node --check /tmp/sprechly-preferences-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.085s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, `GET /static/js/dom.js`, `GET /static/js/preferences.js`, `GET /static/js/state.js`, and `GET /app.js` returning 200. Fresh-profile headless Chrome loaded `/`, fetched all bootstrap modules plus legacy `app.js`, rendered saved library rows, kept the Sky theme active, and completed startup API calls for status, voice previews, library list, vocab deck/review, and stats summary. The only logged browser error was the existing missing `/favicon.ico` 404.
- 2026-04-28: Created `static/js/navigation.js` for tab state, tab UI synchronization, keyboard tab navigation, tab activation, and preserving/pausing active practice activity when leaving Practice. `static/js/main.js` now installs `window.sprechlyNavigation` before loading legacy `app.js`; `app.js` creates a navigation controller with existing DOM refs and callbacks instead of owning tab orchestration inline. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, `node --check /tmp/sprechly-dom-check.mjs`, `node --check /tmp/sprechly-state-check.mjs`, `node --check /tmp/sprechly-preferences-check.mjs`, and `node --check /tmp/sprechly-navigation-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.082s. Post-extraction `env PORT=8025 python3 server.py` smoke passed with `GET /`, `GET /static/js/main.js`, `GET /static/js/api.js`, `GET /static/js/dom.js`, `GET /static/js/navigation.js`, `GET /static/js/preferences.js`, `GET /static/js/state.js`, and `GET /app.js` returning 200. Fresh-profile headless Chrome loaded `/`, fetched all bootstrap modules plus legacy `app.js`, rendered saved library rows, and completed startup API calls for status, voice previews, library list, vocab deck/review, and stats summary. DevTools-based tab smoke clicked Practice, Vocab, Stats, and Library and confirmed the active button, visible panel, `aria-selected`, and `tabIndex` state for each. The only logged browser error was the existing missing `/favicon.ico` 404.
- 2026-04-29: Created `static/js/library/saved.js` for saved library browsing and preview: item normalization, saved search/tag/sort controls, saved list rendering, preview loading, source/tag edit state, favorite updates, delete/discard dialogs, and saved-library event binding. `static/js/main.js` now installs `window.sprechlySavedLibrary`; `app.js` creates the saved library controller and keeps only cross-feature compatibility method references for create/practice/notes/speech flows. Added `.gitignore` exceptions for `static/js/library/**` because the root `library/` saved-data ignore rule also matched nested frontend folders. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, `node --check /tmp/sprechly-dom-check.mjs`, `node --check /tmp/sprechly-state-check.mjs`, `node --check /tmp/sprechly-preferences-check.mjs`, `node --check /tmp/sprechly-navigation-check.mjs`, and `node --check /tmp/sprechly-saved-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.191s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for the root page, static module assets including `/static/js/library/saved.js`, startup APIs, and saved preview loading. Headless Chrome confirmed the saved bridge and module loaded, rendered 26 saved rows, and opened the first saved preview via click with no runtime, console, or non-favicon network errors; server was stopped with Ctrl-C.
- 2026-04-29: Created `static/js/library/tags.js` for shared library tag normalization, tag catalog building, suggested-tag picker rendering, chip rendering, and create/speech/saved-preview tag editor operations. `static/js/main.js` now installs `window.sprechlyLibraryTags`; `app.js` creates a tag controller and passes its methods into the saved-library controller through the existing callback boundary. Ran pre-extraction `python3 -m unittest discover -s tests`; 99 tests passed in 0.075s. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-api-check.mjs`, `node --check /tmp/sprechly-dom-check.mjs`, `node --check /tmp/sprechly-state-check.mjs`, `node --check /tmp/sprechly-preferences-check.mjs`, `node --check /tmp/sprechly-navigation-check.mjs`, `node --check /tmp/sprechly-saved-check.mjs`, and `node --check /tmp/sprechly-tags-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.066s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for the root page, bootstrap/static modules including `/static/js/library/tags.js`, startup APIs, and saved preview loading. Headless Chrome confirmed `window.sprechlyLibraryTags`, rendered 25 saved rows, opened the first saved preview, and verified create, speech, and saved-preview tag add/remove interactions with no runtime, console, or non-favicon network errors; server was stopped with Ctrl-C.
- 2026-04-29: Created `static/js/library/create.js` for the Audio + Text create composer: create preview line normalization/rendering, preview debounce, merge/undo, conversation preview state, submit handling, composer reset, button state, and create-form event binding. `static/js/main.js` now installs `window.sprechlyLibraryCreate`; `app.js` creates the create controller and delegates create-specific behavior through callbacks to the saved-library, tag, navigation, and practice boundaries. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-create-check.mjs`, and `node --check /tmp/sprechly-tags-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.094s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for the root page, bootstrap/static modules including `/static/js/library/create.js`, startup APIs, and `POST /api/library/preview-lines`. Headless Chrome confirmed `window.sprechlyLibraryCreate`, opened the create form, previewed plain text into 2 lines, merged and undid a line merge, previewed 2 conversation turns with speaker badges, and verified create-form custom tag add/remove plus suggested tag add with no runtime, console, or non-favicon network errors; server was stopped with Ctrl-C.
- 2026-04-29: Created `static/js/library/speech-create.js` for the Text for Speech mode composer: CRLF-to-LF speech draft normalization, status and button synchronization, speech item save orchestration, composer reset, and speech create-form tag event binding. `static/js/main.js` now installs `window.sprechlyLibrarySpeechCreate`; `app.js` creates the speech create controller and keeps only a narrow `syncSpeechComposer()` wrapper for existing cross-module callbacks. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-speech-create-check.mjs`, and `node --check /tmp/sprechly-create-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.129s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for the root page, bootstrap/static modules including `/static/js/library/speech-create.js`, and startup APIs. Headless Chrome confirmed `window.sprechlyLibrarySpeechCreate`, opened the speech create form, normalized CRLF draft text to LF, verified speech create-form custom tag add/remove plus suggested tag add, and exercised the save/start flow with an in-page stubbed `createLibrarySpeechText` response so no saved library data was created. The stubbed speech item loaded into Practice with `practiceSessionType: "speech"` and no runtime, console, or non-favicon network errors; server was stopped with Ctrl-C.
- 2026-04-29: Created `static/js/vocab/deck.js` for vocab deck helper behavior: bucket labels, summary/card/context normalization, due and source metadata formatting, markdown meaning previews, and review-section element creation. `static/js/main.js` now installs `window.sprechlyVocabDeck`; `app.js` consumes the bridge and keeps vocab render/load/review orchestration in place for the next extraction. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-vocab-deck-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.152s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for the root page, `/static/js/main.js`, `/static/js/vocab/deck.js`, and `/api/vocab/deck`. Headless Chrome confirmed `window.sprechlyVocabDeck`, opened Vocab, switched the Due filter, and exercised debounced search for `Rauchtestwort` without mutating saved data; server was stopped with Ctrl-C.
- 2026-04-29: Extended `static/js/vocab/deck.js` with `createVocabDeckRenderer()` for vocab deck UI rendering: status, summary counters, review card, browse list, filter active state, review control state, and review-session helpers. `app.js` now keeps thin compatibility wrappers plus API loading/review submit/event orchestration for the next extraction. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-vocab-deck-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.098s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/vocab/deck.js`, `/api/vocab/deck`, and `/api/vocab/review`. Headless Chrome confirmed the renderer bridge, rendered Vocab summary/list, switched Due filter, searched `Rauchtestwort`, started/revealed/ended a review session through GET-only review loading, and rendered one markdown meaning block with rating controls visible; server was stopped with Ctrl-C.
- 2026-04-29: Extended `static/js/vocab/deck.js` with `createVocabDeckController()` for vocab deck API loading, review submit, search/filter event binding, refresh/export/start/reveal/end review actions, and debounce orchestration. `app.js` now creates the controller and keeps thin compatibility wrappers for cross-feature callers. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-vocab-deck-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.106s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/vocab/deck.js`, `/api/vocab/deck`, and `/api/vocab/review`. Headless Chrome confirmed the controller bridge, switched Due filter, searched `Rauchtestwort`, started/revealed review, submitted an in-page stubbed Good rating without mutating saved data, refreshed deck/review state, and ended with deck status empty; server was stopped with Ctrl-C.
- 2026-04-29: Created `static/js/stats/dashboard.js` for stats summary normalization, date/month helpers, month selection/navigation, chart and heatmap rendering, stats API refresh, and stats year/month event binding. `static/js/main.js` now installs `window.sprechlyStatsDashboard`; `app.js` creates the stats dashboard controller and keeps thin compatibility wrappers for speech-session logging and navigation callbacks. Ran baseline `python3 -m unittest discover -s tests`; 99 tests passed in 0.105s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-stats-dashboard-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.134s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/stats/dashboard.js`, and `/api/stats/summary?year=2026&month=4&today=2026-04-29`. Headless Chrome confirmed the stats bridge, opened Stats, navigated to the previous month, rendered March 2026 with 31 monthly bars, 12 yearly bars, 371 heatmap cells, 12 heatmap month labels, no stats error text, and an updated-at label; server was stopped with Ctrl-C.
- 2026-04-30: Created `static/js/practice/playback.js` for practice playback helper behavior: repeat-window timing, partial repeat-window accounting, repeat duration calculation, audio stop state, line audio playback/highlight handling, and loop interruption. `static/js/main.js` now installs `window.sprechlyPracticePlayback`; `app.js` creates the playback controller and keeps thin compatibility wrappers for existing transport, recording, navigation, and run-loop callers. Ran baseline `python3 -m unittest discover -s tests`; 99 tests passed in 0.087s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-practice-playback-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.128s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/practice/playback.js`, and `/api/library/list`. Headless Chrome confirmed the practice playback bridge, exercised a synthetic controller with fake media playback, verified repeat duration and interrupted-window accounting, and confirmed stop/interruption callbacks and state transitions; server was stopped with Ctrl-C.
- 2026-04-30: Extended `static/js/practice/playback.js` with saved-practice run-loop orchestration and transport actions for previous/play-pause/next/restart/pause/end. `app.js` now keeps thin compatibility wrappers while speech mode and session-recording playback remain behind callback boundaries for later modules. Ran baseline `python3 -m unittest discover -s tests`; 99 tests passed in 0.076s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-practice-playback-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.085s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/practice/playback.js`, and `/api/library/list`. Headless Chrome confirmed the practice playback bridge and exercised a synthetic controller through `handlePlayPauseAction()`, `handleNextAction()`, `restartSessionFromBeginning()`, and `pauseCurrentSession()`, including completion/finalization, restart-to-first-line behavior, recording callbacks, and ready/ended status transitions; server was stopped with Ctrl-C.
- 2026-04-30: Created `static/js/practice/notes.js` for practice notes behavior: note markdown normalization, sentence-note prompt generation, current-line draft cache, note editor rendering, clear-note dialog handling, save/clear/copy actions, and notes event binding. `static/js/main.js` now installs `window.sprechlyPracticeNotes`; `app.js` delegates notes behavior through the notes controller while keeping thin wrappers for cross-feature practice calls. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-practice-notes-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.093s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/practice/notes.js`, and `/api/library/list`. Headless Chrome confirmed the notes bridge, loaded a synthetic practice item, opened the notes panel, verified saved-note preview mode, edited a draft with unsaved status and enabled save state, rendered preview markdown, and confirmed an empty draft disables save while leaving Clear note available; server was stopped with Ctrl-C.
- 2026-05-01: Created `static/js/practice/grammar.js` for grammar UI behavior: grammar availability helpers, annotation prompt building, grammar dialog rendering, copy/import actions, persisted main/transcript hint toggles, and grammar event binding. `static/js/main.js` now installs `window.sprechlyPracticeGrammar`; `app.js` delegates grammar UI behavior through the grammar controller while keeping shared token rendering and compatibility wrappers in place. Ran baseline `python3 -m unittest discover -s tests`; 99 tests passed in 0.074s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-practice-grammar-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.090s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/practice/grammar.js`, and `/api/library/list`. Headless Chrome confirmed the grammar bridge, loaded a synthetic annotated practice item, opened the grammar dialog, copied an annotation prompt with expected sentence and JSON request content, toggled main grammar hints off/on with sentence-card token rendering updated, toggled transcript hints off/on, and rendered a stubbed annotation import error in the dialog; server was stopped with Ctrl-C.
- 2026-05-01: Created `static/js/audio/media.js` for recording/media helpers: recorder MIME option selection, audio buffer trimming, audio buffer merging, WAV blob encoding, and recorded-line segment generation. `static/js/main.js` now installs `window.sprechlyAudioMedia`; `app.js` consumes the bridge and keeps the recording workflows in place. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.076s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-audio-media-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/audio/media.js`, and `/api/library/list`. Headless Chrome confirmed the audio media bridge and verified MIME option selection, buffer trim/merge behavior, WAV blob generation, and segment creation; server was stopped with Ctrl-C.
- 2026-05-01: Created `static/js/speech/playback.js` for the first speech mode helper slice: speech speed constants/clamping, word counting through the existing tokenizer, word progress calculation, highlight interval timing, and completion checks. `static/js/main.js` now installs `window.sprechlySpeechPlayback`; `app.js` consumes the bridge while keeping speech playback workflow, scrolling, controls, and recording in place for later extraction. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.091s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-speech-playback-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, and `/api/library/list`. Headless Chrome confirmed the speech playback bridge and verified helper outputs for word counts, progress, timing, completion, and speed clamping; server was stopped with Ctrl-C.
- 2026-05-01: Extended `static/js/speech/playback.js` with `createSpeechPlaybackController()` for speech word highlighting and autoscroll behavior: sentence word DOM lookup, active/spoken class updates, autoscroll state, scroll padding, focus-word centering, continuous scroll animation, scroll reset, and highlight cleanup. `app.js` now creates the controller and keeps thin wrapper functions for existing speech workflow callers. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.078s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-speech-playback-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, and `/api/library/list`. Headless Chrome confirmed the speech playback controller and verified word count/progress/timing helpers, active/spoken class updates, autoscroll padding, animation frame scheduling/canceling, highlight cleanup, and reset-scroll behavior; server was stopped with Ctrl-C.
- 2026-05-01: Extended `static/js/speech/playback.js` with speech speed/autoscroll controls: speed control rendering, autoscroll toggle rendering, speed adjustment timing preservation, autoscroll enable/focus behavior, and speed/autoscroll button event binding. `app.js` delegates those controls through the speech playback controller while keeping recording mode, end/reset, and playback workflow behavior in place. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.096s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-speech-playback-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, and `/api/library/list`. Headless Chrome confirmed speed/autoscroll control rendering, click handling, timer callback integration, and busy/finalizing disabled states through a synthetic speech playback controller; server was stopped with Ctrl-C.
- 2026-05-01: Created `static/js/speech/recording.js` for speech recording controls: recording mode normalization, mode labels, next-mode transitions, status text, draft/video/review/active state helpers, recording-toggle rendering, and recording-toggle event binding. `static/js/main.js` now installs `window.sprechlySpeechRecording`; `app.js` creates the recording controller and keeps thin compatibility wrappers while actual media recording start/stop/finalize behavior remains in `app.js`. Ran `python3 -m unittest discover -s tests`; 99 tests passed in 0.076s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-speech-playback-check.mjs`, and `node --check /tmp/sprechly-speech-recording-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, `/static/js/speech/recording.js`, and `/api/library/list`. Headless Chrome confirmed the speech recording bridge and verified mode helpers, recording-toggle rendering/click handling, draft/review/active helpers, and disabled states; server was stopped with Ctrl-C.
- 2026-05-01: Extended `static/js/speech/playback.js` so `createSpeechPlaybackController()` owns speech play/pause, exit, and end button state rendering plus event binding. `app.js` now passes the workflow functions as callbacks and keeps thin wrappers for compatibility with existing speech playback and practice callers. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.102s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-speech-playback-check.mjs`, and `node --check /tmp/sprechly-speech-recording-check.mjs`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, `/api/status`, and `/api/library/list`. Headless Chrome loaded `/` with `google-chrome --headless=new --dump-dom`; the temporary server process was stopped after the smoke.
- 2026-05-01: Extended `static/js/speech/playback.js` so `createSpeechPlaybackController()` owns the remaining speech word-playback workflow: speech phase text, highlight timer scheduling, playback state reset, start/pause/reset/advance word playback, playback completion, recording finalization handoff, and background pause behavior. `app.js` now keeps thin wrappers for existing callers and passes app-specific recording/stat/UI callbacks into the controller. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.106s. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-speech-playback-check.mjs`, and `node --check /tmp/sprechly-speech-recording-check.mjs`; passed. Post-extraction `env PORT=8026 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, and `/api/status`. Headless Chrome loaded `/` with `google-chrome --headless=new --dump-dom`; the temporary server process was stopped after the smoke.
- 2026-05-05: Extended `static/js/speech/recording.js` so `createSpeechRecordingController()` owns speech recording preview sync/minimize binding, draft clearing, audio/video take result assembly, speech take finalization, speech recording pause/resume/start/stop behavior, and recording mode cycling. `app.js` now passes shared media/session callbacks into the recording controller and keeps thin wrappers for existing speech playback and practice callers. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, `node --check /tmp/sprechly-speech-playback-check.mjs`, and `node --check /tmp/sprechly-speech-recording-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.134s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/playback.js`, `/static/js/speech/recording.js`, and `/api/status`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom`; the temporary server process was stopped after the smoke.
- 2026-05-05: Created `static/js/speech/meanings.js` for speech meaning prompt generation, lemma extraction from meaning Markdown, speech meaning token/occurrence/context/key helpers, saved line speech-meaning normalization, occurrence calculations, and sentence render lookup behavior. `static/js/main.js` now installs `window.sprechlySpeechMeanings`; `app.js` creates the speech meaning helper set and keeps thin wrappers for current word-help, save, AI, and sidebar callers. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-speech-meanings-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.128s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/meanings.js`, and `/api/status`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom`; the temporary server process was stopped after the smoke.
- 2026-05-05: Extended `static/js/speech/meanings.js` with `createSpeechMeaningsController()` for speech meaning save/clear persistence, AI meaning requests, draft restore, request watching, sidebar and vocab panel rendering, header controls, transport controls, and word-help activation. `app.js` now creates the controller and keeps thin wrappers for existing callers. This completes the Phase 5 feature-module checklist, with `app.js` compatibility/orchestration cleanup deferred. Ran `git diff --check`, `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-speech-meanings-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.126s. Post-extraction `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/js/main.js`, `/static/js/speech/meanings.js`, and `/api/status`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom` and fetched the frontend modules; the temporary server process was stopped after the smoke.
- 2026-05-06: Started Phase 6 CSS modularization by creating `static/css/main.css`, moving the theme custom-property blocks into `static/css/tokens.css`, keeping the remaining base/layout/component/feature CSS in root `styles.css`, and updating `index.html` to load the new CSS entrypoint. `main.css` imports `tokens.css` before the remaining root stylesheet to preserve selector order. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.108s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/tokens.css`, and `/styles.css`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom` and fetched the new CSS entrypoint, token CSS, remaining root stylesheet, and frontend modules; the temporary server process was stopped after the smoke.
- 2026-05-06: Moved base/reset CSS into `static/css/base.css`: universal `box-sizing`, body typography/background, and generic form-control font inheritance. `static/css/main.css` now imports `tokens.css`, then `base.css`, then the remaining root `styles.css` to preserve selector order. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.112s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/tokens.css`, `/static/css/base.css`, and `/styles.css`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom` and fetched the updated CSS import chain plus frontend modules; the temporary server process was stopped after the smoke.
- 2026-05-06: Moved app-level layout CSS into `static/css/layout.css`: app shell, header, brand, main tabs, theme switcher, generic tab/panel visibility, generic panel styles, and matching app-chrome responsive rules. `static/css/main.css` now imports `tokens.css`, `base.css`, `layout.css`, then the remaining root `styles.css` to preserve selector order. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.114s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/tokens.css`, `/static/css/base.css`, `/static/css/layout.css`, and `/styles.css`. Headless Chrome captured desktop and mobile screenshots and fetched the CSS import chain plus frontend modules. Compared the mobile screenshot with an original monolithic-stylesheet reference; the tight mobile header crop was pre-existing rather than introduced by this move. The temporary server process was stopped after the smoke.
- 2026-05-06: Moved generic form/action component CSS into `static/css/components/forms.css`: labels, required indicator, text inputs, selects, textareas, prompt textarea sizing, input grids, full-width grid helper, inline action rows, controls/action rows, generic buttons including primary/danger/loading variants, preload status, and status rows. `static/css/main.css` imports this component file after layout and before the remaining root `styles.css`. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.159s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/layout.css`, `/static/css/components/forms.css`, and `/styles.css`. Headless Chrome loaded `/` with `google-chrome --headless=new --no-sandbox --disable-gpu --dump-dom` and fetched the CSS import chain plus frontend modules; the temporary server process was stopped after the smoke. Visual check is recommended for app chrome, library search/create fields, buttons, and mobile spacing before the next CSS slice.
- 2026-05-06: Fixed review-found CSS cascade regressions from the layout/forms split. Moved `.practice-panel` into `static/css/layout.css` before `.panel` so `.panel` again wins the equal-specificity `margin-bottom` cascade as it did in the monolithic stylesheet. Moved `.saved-actions` and `.saved-preview-status` into `static/css/components/forms.css` before the generic `.controls` and `.preload-status` rules so saved-library action/status spacing keeps the old cascade. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.117s. Post-fix `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/layout.css`, `/static/css/components/forms.css`, and `/styles.css`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules; the temporary server process was stopped after the smoke.
- 2026-05-06: Moved chip/tag editor CSS into `static/css/components/chips.css`: chip editor grid, chip input rows, chip list empty state, topic chips, and chip remove buttons. `static/css/main.css` imports this component file after forms and before the remaining root `styles.css` to preserve selector order. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.103s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/components/chips.css`, `/static/css/components/forms.css`, and `/styles.css`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules; the temporary server process was stopped after the smoke.
- 2026-05-06: Moved shared dialog shell CSS into `static/css/components/dialogs.css`: app dialog frame/backdrop/card text/status/actions and create-choice dialog actions, including matching mobile rules. Grammar-specific dialog content styles remain in `styles.css`. `static/css/main.css` imports this component file after chips and before the remaining root `styles.css` to preserve selector order. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.106s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/components/dialogs.css`, `/static/css/components/chips.css`, `/static/css/components/forms.css`, and `/styles.css`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules; the temporary server process was stopped after the smoke. Code review is needed before moving into broader feature CSS extraction.
- 2026-05-07: Moved main tab navigation CSS from `static/css/layout.css` into `static/css/components/tabs.css`: tab list, tab buttons, tab panel visibility, and matching mobile rules. `static/css/main.css` imports this component file after layout and before forms to preserve the existing component cascade position. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.130s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/components/tabs.css`, and `/api/status`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules, including `static/css/components/tabs.css`; the temporary server process was stopped after the smoke. Code review and visual checks are needed before moving into broader feature CSS extraction.
- 2026-05-07: Moved top-level practice layout CSS from `styles.css` into `static/css/features/practice.css`: practice tab panel sizing, practice layout flex behavior, reading/control column sizing, and control-column overflow. Later practice responsive overrides remain in `styles.css` for a separate step. `static/css/main.css` imports this feature file after component CSS and before the remaining root `styles.css` to preserve the current cascade position. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.133s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/practice.css`, and `/api/status`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules, including `static/css/features/practice.css`; the temporary server process was stopped after the smoke. Code review is needed before moving additional practice feature styles.
- 2026-05-07: Moved full Library feature CSS from `styles.css` into `static/css/features/library.css`: saved library toolbar/layout, create forms, conversation controls, line preview, saved list, saved preview/edit, saved action buttons, and matching desktop/mobile responsive overrides. Mixed mobile rules in `styles.css` were split so shared component, practice, vocab, and stats rules stayed in the root stylesheet. `static/css/main.css` imports `library.css` after component CSS and before `practice.css` and the remaining root `styles.css`. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.219s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/library.css`, and `/api/status`. Headless Chrome loaded `/` and fetched the CSS import chain plus frontend modules, including `static/css/features/library.css` and `static/css/features/practice.css`; the temporary server process was stopped after the smoke. Code review and visual checks are needed before moving another feature area.
- 2026-05-07: Moved Stats feature CSS from `styles.css` into `static/css/features/stats.css`: stats panel layout, cards, summary grid, month/year charts, heatmap, month navigation, legend, and matching desktop/mobile responsive overrides. `static/css/main.css` imports this feature file after `practice.css` and before the remaining root `styles.css`. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.090s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/stats.css`, and `/api/status`; the temporary server process was stopped after the smoke. Desktop/mobile visual checks are needed before moving another feature area.
- 2026-05-07: Completed Stats desktop/mobile visual checks after the CSS split. Headless Chrome opened the Stats tab at 1440x1000 and 390x844, fetched the CSS import chain including `static/css/features/stats.css`, rendered 7 stats cards, 31 monthly bars, 12 yearly bars, and 371 heatmap cells, and reported no non-favicon browser errors or document-level horizontal overflow. Screenshots were written to `/tmp/sprechly-stats-desktop.png` and `/tmp/sprechly-stats-mobile.png`; the temporary server and browser processes were stopped after the smoke.
- 2026-05-07: Moved Vocab feature CSS from `styles.css` into `static/css/features/vocab.css`: practice word-help Vocab header/content styles, review markdown/content blocks, Vocab deck summary/review/browser/card/filter styles, and matching responsive overrides. `static/css/main.css` imports this feature file after `practice.css` and before `stats.css` and the remaining root `styles.css`. Found and fixed two mobile visual issues during the smoke: the practice word-help transcript panel was collapsed by the mobile practice flex layout, and the Vocab word-help header could horizontally scroll/clip controls on mobile. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.150s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/vocab.css`, `/static/css/features/stats.css`, `/styles.css`, and startup API calls. Headless Chrome opened the Vocab tab and practice word-help Vocab panel at desktop/mobile sizes, reported no non-favicon browser errors, no document-level horizontal overflow, and no measured text overflow after the fixes. Screenshots were written to `/tmp/sprechly-vocab-desktop-tab.png`, `/tmp/sprechly-vocab-desktop-wordhelp.png`, `/tmp/sprechly-vocab-mobile-tab-final.png`, `/tmp/sprechly-vocab-mobile-wordhelp-final-top.png`, and `/tmp/sprechly-vocab-mobile-wordhelp-final-panel.png`; the temporary server and browser processes were stopped after the smoke. Code review is recommended before moving the remaining practice/speech/control-panel CSS.
- 2026-05-07: Moved the early Practice reader/transcript CSS from `styles.css` into `static/css/features/practice.css`: practice status row, sentence and translation cards, grammar hint dialog/legend/token styles, compare button, sentence word states, turn progress, transcript panel/list/line styles, recording indicator animation, and matching practice-specific desktop/mobile responsive rules. Speech meaning, notes, control panel, transport controls, session recording, and speech recording styles remain in root `styles.css` for later slices. Ran `git diff --check`; passed. Ran brace-count checks on `styles.css`, `static/css/features/practice.css`, and `static/css/main.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.101s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/practice.css`, and `/api/status`. Headless Chrome opened Practice at 1440x1000 and 390x844 with a synthetic grammar-annotated practice item, checked the base Practice view, grammar dialog, and word-help transcript panel, and reported no document-level horizontal overflow or measured text overflow. Screenshots were written to `/tmp/sprechly-practice-desktop-practice.png`, `/tmp/sprechly-practice-desktop-grammar-dialog.png`, `/tmp/sprechly-practice-desktop-wordhelp.png`, `/tmp/sprechly-practice-mobile-practice.png`, `/tmp/sprechly-practice-mobile-grammar-dialog.png`, and `/tmp/sprechly-practice-mobile-wordhelp.png`; the only browser signal was the existing missing favicon 404. Code review is recommended before moving the remaining control-panel/speech CSS.
- 2026-05-07: Moved the small leftover app hero/eyebrow/lede/H1 typography block from `styles.css` into `static/css/layout.css`. Root `styles.css` now starts at the remaining speech meaning/control panel CSS. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.115s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/layout.css`, and `/api/status`; the temporary server process was stopped after the smoke. Code review is needed before moving the remaining control-panel, notes, speech recording, or speech meaning CSS.
- 2026-05-07: Moved the initial shared speech meaning CSS group from `styles.css` into new `static/css/features/speech.css`, imported after `stats.css` and immediately before the remaining root `styles.css` to preserve cascade order. Root `styles.css` now starts at `.control-panel`. Ran `git diff --check`; passed. Ran brace-count checks on `styles.css`, `static/css/main.css`, and `static/css/features/speech.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.207s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/speech.css`, and `/api/status`; the temporary server process was stopped after the smoke. Code review is needed before moving the remaining control-panel, notes, transport, session recording, speech recording, or speech control CSS.
- 2026-05-07: Moved speech-specific control panel and speech recording preview CSS from `styles.css` into `static/css/features/speech.css`: speech control panel visibility/layout, speech recording preview card/video, speech speed controls, speech action bar, speech meaning-mode transport/action overrides, speech play/pause icon state, and matching mobile speech action override. Shared `.control-panel`, transport, notes, and session recording styles remain in root `styles.css`. Ran `git diff --check`; passed. Ran brace-count checks on `styles.css`, `static/css/main.css`, and `static/css/features/speech.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.095s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/features/speech.css`, and `/api/status`; the temporary server process was stopped after the smoke. Visual feedback is recommended for desktop/mobile Speech mode controls before moving the remaining shared control-panel/notes/session recording CSS.
- 2026-05-07: Completed the root CSS split. Moved shared notes/markdown preview CSS into new `static/css/components/notes.css`; moved shared control-panel, transport, and session recording CSS into new `static/css/components/controls.css`; moved generic mobile form/status/button rules into `static/css/components/forms.css`; moved generic mobile chip input rules into `static/css/components/chips.css`; moved speech-specific notes action overrides into `static/css/features/speech.css`; removed the `../../styles.css` import from `static/css/main.css`; and deleted root `styles.css`. Ran `git diff --check`; passed. Ran brace-count checks on `static/css/main.css`, component CSS files, and `static/css/features/speech.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.099s. Post-split `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/main.css`, `/static/css/components/controls.css`, `/static/css/components/notes.css`, and `/api/status`; the temporary server process was stopped after the smoke. Final visual/manual smoke is recommended before Phase 7 cleanup.
- 2026-05-07: User visually checked the completed Phase 6 CSS split and reported it looks good. Started Phase 7 docs cleanup by updating `README.md` with the current backend package, frontend module, CSS module structure, startup command, and required unittest command. Marked the README Phase 7 checklist item complete. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.083s.
- 2026-05-07: Removed dead `.hero` and `.lede` selectors from `static/css/layout.css` after confirming no markup or JS references remain. `.eyebrow` stayed because it is used by the Vocab deck hero. Ran `git diff --check`; passed.
- 2026-05-07: Fixed review-found cascade regressions from the final CSS split. Added a mobile `.practice-status-row { align-items: stretch; }` override in `static/css/features/practice.css` so Practice status rows keep the old mobile stretch behavior despite `forms.css` loading earlier. Added responsive non-meaning-mode `.speech-transport-button` height overrides in `static/css/features/speech.css` so the Speech play/pause button keeps the old 60px tablet and 58px mobile heights. Ran `git diff --check`; passed. Ran brace-count checks on `static/css/features/practice.css` and `static/css/features/speech.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.103s. Post-fix `env PORT=8025 python3 server.py` smoke passed for `/`, `/static/css/features/practice.css`, `/static/css/features/speech.css`, and `/api/status`; the temporary server process was stopped after the smoke.
- 2026-05-07: Removed unused pure backend compatibility imports from `server.py`: unreferenced config path aliases, grammar constants/helpers, and a text-processing helper that were no longer used by tests, routes, or runtime code. Kept dynamic route/runtime attributes such as `ROOT`, `VOICE_PREVIEW_TEMPLATE`, and stats coercion available. Ran `git diff --check`; passed. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.093s.
- 2026-05-07: Refreshed the active architecture snapshot and server startup smoke checklist in this plan to describe the current `static/js/main.js` module entrypoint, remaining `app.js` legacy/orchestration layer, extracted `static/js/**` modules, extracted `static/css/**` modules, deleted root `styles.css`, extracted `sprechly/**` backend modules, and `server.py` runtime facade. Historical completed-log entries were left intact. Ran `git diff --check`; passed.
- 2026-05-07: Removed clearly dead CSS selectors after confirming they were not referenced by `index.html`, `app.js`, or extracted frontend modules: old collapsible panel summary selectors, `.saved-panel-heading`, `.inline-action`, `.video-title`, unused speech meaning save/nav selectors, `.stats-subtitle`, and `.stats-bar-value`. Ran `git diff --check`; passed. Ran brace-count checks on touched CSS files; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.092s. Post-cleanup `env PORT=8025 python3 server.py` smoke passed for `/static/css/main.css`, `/static/css/layout.css`, and `/api/status`; the temporary server process was stopped after the smoke.
- 2026-05-07: Removed old unreferenced structured Vocab meaning/review CSS selectors from `static/css/features/vocab.css`, while preserving classes still emitted by current Vocab deck and speech-meaning renderers. A follow-up selector scan now reports only dynamically generated grammar gender and stats intensity classes as plain-text unmatched. Ran `git diff --check`; passed. Ran brace-count checks on `static/css/features/vocab.css` and `static/css/main.css`; counts matched. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.110s. Post-cleanup `env PORT=8025 python3 server.py` smoke passed for `/static/css/main.css`, `/static/css/features/vocab.css`, and `/api/status`; the temporary server process was stopped after the smoke.
- 2026-05-08: Removed stale custom properties left behind by prior dead selector cleanup: old structured Vocab tab/form/usage token definitions from all theme blocks in `static/css/tokens.css`, the unused `--stats-accent-mid` theme token, and the unused `--stats-accent` local alias in `static/css/features/stats.css`. A follow-up CSS custom-property scan reported 0 unreferenced variables. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.083s.
- 2026-05-08: Removed dead `server.annotate_practice_lines()` automatic annotation generation code and the now-unused `GRAMMAR_ANNOTATION_*` config imports plus `normalize_line_annotations` import from `server.py`. Runtime text creation no longer called this function; the only reference was a test patch asserting that annotation generation was skipped, so the test now verifies the current no-annotations line blueprint directly. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest tests.test_grammar_annotations`; 12 tests passed in 0.023s. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.132s. Ran `git diff --check`; passed.
- 2026-05-08: Removed unused frontend compatibility globals from module bridge objects while keeping their named module exports intact: unconsumed helper constants/functions were dropped from `window.sprechlyLibraryCreate`, `window.sprechlyLibraryTags`, `window.sprechlyPracticeNotes`, `window.sprechlyPracticePlayback`, `window.sprechlyPreferences`, `window.sprechlySpeechPlayback`, `window.sprechlyState`, `window.sprechlyStatsDashboard`, and `window.sprechlyVocabDeck`. A follow-up bridge scan now reports only `window.sprechlyApi` methods that are consumed through the injected API object by feature controllers. Ran `node --check app.js`; passed. Ran Node module syntax checks for touched `static/js/**` files via `node --input-type=module --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.125s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed with headless Chrome loading `/`, fetching all CSS/JS modules plus `app.js`, and startup APIs returning 200; only the existing `/favicon.ico` 404 remained. The temporary server process was stopped after the smoke.
- 2026-05-08: Removed the dead `.session-recording-panel.speech-hidden` selector from `static/css/components/controls.css` after confirming no markup or JS applied `speech-hidden`. A follow-up selector scan reported 0 unmatched classes after accounting for dynamically generated grammar and stats classes. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.066s.
- 2026-05-08: Removed stale backend imports from `server.py` left behind by earlier vocab/OpenAI extraction: `csv`, `io`, `uuid`, `SocketTimeout`, `HTTPError`, `URLError`, and `Request`. Kept `urlopen` because `server.post_json()` still injects it into the OpenAI client helper as an active patch point. Ran `python3 -m py_compile server.py`; passed. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.070s.
- 2026-05-08: Extracted the remaining Markdown preview renderer from `app.js` into new `static/js/markdown.js`, imported the existing practice note normalizers there, installed `window.sprechlyMarkdown` from `static/js/main.js`, updated `app.js` to consume the bridge, and refreshed the README shared-helper list. The dead, unreferenced `stripMarkdownOuterWrappers()` helper was not carried over. Ran `node --check app.js`, `node --check /tmp/sprechly-main-check.mjs`, and `node --check /tmp/sprechly-markdown-check.mjs`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.066s. Ran `git diff --check`; passed. Post-extraction `env PORT=8025 python3 server.py` smoke passed with headless Chrome loading `/`, fetching all CSS/JS modules including `static/js/markdown.js` plus `app.js`, and startup APIs returning 200 for status, voice previews, library list, vocab deck/review, and stats summary. The only non-OK request was the existing `/favicon.ico` 404. The temporary server process was stopped after the smoke.
- 2026-05-08: Kept `MODULARIZATION_PLAN.md` as historical migration documentation rather than replacing it with a shorter architecture note, marked the Phase 7 docs decision complete, and refreshed the architecture snapshot to include `static/js/markdown.js`. Ran `git diff --check`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.071s. No server smoke was rerun because only documentation changed.
- 2026-05-08: Removed unused pure backend wrapper re-exports from `server.py` that had no route, runtime, or test references. The removed wrappers delegated to already-extracted vocab/TTS module helpers such as speech request payload shaping, vocab card normalization/query helpers, deck store helpers, and voice preview path/URL helpers. Active patch points and route-facing wrappers were preserved. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.148s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed for `/api/status`, `/api/voice-previews`, and `/api/vocab/deck`; the temporary server process was stopped after the smoke.
- 2026-05-08: Removed the now-unused local `fetchJson()` compatibility stub from `app.js`; all active callers use `getSprechlyApi()` or injected API objects, and the `window.sprechlyApi` bridge remains intact. Ran `node --check app.js`; passed. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.089s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed with headless Chrome loading `/`, fetching all CSS/JS modules including `static/js/markdown.js` plus `app.js`, and startup APIs returning 200 for status, voice previews, library list, vocab deck/review, and stats summary. The only non-OK request was the existing `/favicon.ico` 404. The temporary server process was stopped after the smoke.
- 2026-05-08: Removed the dead duplicate server-side vocab review scheduler and stale server-level vocab constants from `server.py`; active review submission now relies solely on `sprechly.vocab.submit_vocab_review()` and the existing route patch points remain in place. Removed the now-unused `re` import. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.133s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed for `/api/status`, `/api/voice-previews`, `/api/vocab/deck`, and `/api/vocab/review?limit=2`; the temporary server process was stopped after the smoke.
- 2026-05-08: Trimmed unused helper properties from frontend module bridge objects while preserving the named module exports and the active controller/helper properties consumed by `app.js`: `window.sprechlyLibraryCreate`, `window.sprechlyLibraryTags`, `window.sprechlySpeechMeanings`, `window.sprechlySpeechPlayback`, and `window.sprechlySpeechRecording` now expose only their active bridge surface. Ran `node --check app.js`; passed. Ran `node --input-type=module --check < ...` for `static/js/main.js`, `static/js/library/create.js`, `static/js/library/tags.js`, `static/js/speech/playback.js`, `static/js/speech/meanings.js`, and `static/js/speech/recording.js`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.142s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed with headless Chrome loading `/`, fetching all CSS/JS modules plus `app.js`, and startup APIs returning 200 for status, voice previews, library list, vocab deck/review, and stats summary. The only non-OK request was the existing `/favicon.ico` 404. The temporary server process was stopped after the smoke.
- 2026-05-08: Removed unused pure library tag wrapper re-exports from `server.py`: `library_tag_key()` and `legacy_library_tag()`. These helpers remain directly tested in `sprechly.library`; active `server.py` tag wrappers used by routes and tests were preserved. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.097s. Ran `rg` to confirm the removed `server.py` wrapper names are now only present in `sprechly.library` and its direct tests. Ran `git diff --check`; passed. No server smoke was rerun because only unreferenced pure wrapper definitions were removed.
- 2026-05-08: Completed Phase 7 cleanup. Moved the root legacy `app.js` into `static/js/app.js` as a direct ES module, simplified `static/js/main.js` to import it, removed all frontend `window.sprechly*` bridge installer exports and bridge globals, updated `README.md` and this plan for the final frontend layout, and kept only active `server.py` route/runtime/test patch points after removing unused library-tag wrappers. Ran Node ES module syntax checks for all `static/js/**/*.js`; passed. Ran `python3 -m py_compile server.py`; passed. Ran `python3 -m unittest discover -s tests`; 104 tests passed in 0.120s. Ran `git diff --check`; passed. Post-cleanup `env PORT=8025 python3 server.py` smoke passed with headless Chrome loading `/`, fetching `static/js/main.js`, `static/js/app.js`, all imported JS modules, all CSS modules, and startup APIs returning 200 for status, voice previews, library list, vocab deck/review, and stats summary. The only non-OK request was the existing `/favicon.ico` 404. The temporary server process was stopped after the smoke. Code review is recommended before commit because this was the broad frontend bootstrap removal.
- 2026-05-08: Phase 7 cleanup was reviewed, committed, and pushed as `24d39f8` (`Complete phase 7 modularization cleanup`). Added `tests/test_frontend_assets.py` as a post-cleanup guardrail for the final static frontend shape: it verifies `index.html` uses `static/js/main.js` and `static/css/main.css`, recursively resolves JS and CSS import graphs, checks every static JS/CSS file is reachable from the entrypoint, and prevents reintroducing `window.sprechly*` bridge globals or `install*Bridge` helpers. Updated `README.md` and this plan to mention the guardrail. Ran `python3 -m unittest tests.test_frontend_assets`; 4 tests passed in 0.055s. Ran `python3 -m unittest discover -s tests`; 108 tests passed in 0.154s. Ran `git diff --check`; passed.
- 2026-05-08: Added `tests/test_api_contract_smoke.py` to exercise the complete API contract smoke checklist through a real localhost `ThreadingHTTPServer` using temporary library, vocab, cache, and stats data. The smoke creates audio and speech library items, patches translation/TTS and vocab meaning generation to avoid external API calls, loads/updates/annotates/practices/deletes temporary library items, logs and summarizes stats, saves/reviews/exports vocab cards, and checks status plus voice previews. Marked every API Contract Smoke Checklist endpoint complete. Ran `python3 -m unittest tests.test_api_contract_smoke`; 1 test passed in 0.641s. Ran `python3 -m unittest discover -s tests`; 109 tests passed in 0.832s.
- 2026-05-09: User completed the final manual browser smoke after Phase 7 cleanup and post-cleanup guardrail tests, reporting that everything looks good and works smoothly. Marked every item in the Manual Browser Smoke Checklist complete. No automated tests were rerun because this was a documentation-only update recording manual verification.
