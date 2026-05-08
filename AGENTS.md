# AGENTS.md

## Project

Sprechly is a Python stdlib web app for German speaking practice. It serves a static browser app from `server.py`, stores local practice/vocab/stats data on disk, and uses OpenAI-backed workflows for generated text, meanings, translation, and speech audio when `OPENAI_API_KEY` is set.

## Instruction Scope

This root `AGENTS.md` applies to the entire repository. If a future subdirectory needs different rules, add a more specific `AGENTS.md` or `AGENTS.override.md` in that subtree and keep this root file focused on repo-wide guidance.

## Architecture

- `server.py`: executable entrypoint and runtime facade. Keep it runnable with `python3 server.py`; route modules and integration tests still use it as the runtime/patch point.
- `sprechly/config.py`: paths, constants, voice options, and defaults.
- `sprechly/http_handler.py`: `SprechlyHandler`, static file serving, request parsing, response helpers, and route dispatch.
- `sprechly/routes/`: thin HTTP route handlers for system, stats, vocab, and library endpoints.
- `sprechly/*.py`: domain services for library storage, vocab/SRS, stats, grammar, text processing, TTS, and OpenAI client helpers.
- `static/js/main.js`: browser module entrypoint.
- `static/js/app.js`: app startup/orchestration and cross-feature event wiring.
- `static/js/**`: feature modules for library, practice, speech, vocab, stats, shared API/DOM/state/preferences/markdown/audio helpers.
- `static/css/main.css`: CSS entrypoint.
- `static/css/tokens.css`, `base.css`, `layout.css`, `components/`, `features/`: theme tokens, base rules, app shell, shared components, and feature styles.

## Commands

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

- Run `python3 -m unittest discover -s tests` after code changes.
- Run `tests.test_frontend_assets` after touching `index.html`, `static/js/**`, or `static/css/**`.
- Run `tests.test_api_contract_smoke` after touching route dispatch, endpoint payload handling, storage paths, API wrappers, or `server.py` runtime wiring. This test starts a localhost server with temporary data and patches OpenAI/TTS calls.
- Run a manual browser smoke after frontend, CSS, or workflow changes. Check app load, theme switching, Library, Practice, Speech, Vocab, Stats, and mobile/desktop layout.
- For docs-only changes, run `git diff --check`; run the full suite too if the docs change commands, contracts, or expected behavior.

## Done Means

- The implementation follows the existing module boundaries and public contracts.
- Relevant automated tests pass, or any skipped checks are explicitly called out with the reason.
- Frontend/CSS/workflow changes have an appropriate browser smoke recommendation or result.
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

## Maintenance

Keep this file short, accurate, and practical. Update it when a change affects future coding sessions: architecture, commands, tests, startup flow, persistent data formats, public API/DOM/CSS contracts, or repo workflow expectations. Do not use it as a changelog.
