# Sprechly Distribution Plan

Created: 2026-05-27

This plan exists so packaging and distribution work can be completed across multiple sessions without losing context. Update this file whenever a step is started, completed, blocked, or materially changed. Each session should update the checklist and append a short status log entry before handing off.

## Goal

Make Sprechly easier for users to install and run while preserving the current developer workflow:

- `python3 server.py` continues to work from the repository.
- Users can install an app command such as `sprechly`.
- Runtime remains Python stdlib-only unless a dependency is clearly justified.
- `uv` can be documented as an optional convenience, but should not become required.
- User data is stored outside the installed package by default.

## Current Assessment

Sprechly currently runs directly from the repository root. That is simple for development, but installed packages are usually placed in read-only or tool-managed locations. The key distribution risk is that `sprechly/config.py` currently stores local data under the project root:

- `.cache`
- `.data`
- `library`

Before Sprechly is treated as an installable app, user-writable data should move to a configurable user-data directory while keeping compatibility for existing repo-based users.

## Proposed Phases

### Phase 1: Packaging Metadata

Status: Completed

- [x] Add `pyproject.toml` using standard Python packaging metadata.
- [x] Define a console script entry point, likely `sprechly = "server:main"` or a small package-level CLI wrapper.
- [x] Include Python version metadata.
- [x] Include package data for `index.html`, `static/**`, and bundled voice previews.
- [x] Keep `server.py` executable with `python3 server.py`.

### Phase 2: Runtime Paths

Status: Completed

- [x] Add a `SPRECHLY_DATA_DIR` environment variable.
- [x] Choose a sensible default user-data location for installed use.
- [x] Preserve repo-local paths for current source-tree development if that is still desired.
- [x] Make static asset paths explicit so they work both from a repo checkout and from an installed package.
- [x] Update tests that patch storage paths so they continue to use temporary directories.

### Phase 3: CLI Behavior

Status: Completed

- [x] Add or refactor a CLI startup function with clear arguments or environment support.
- [x] Preserve `PORT=8011 python3 server.py`.
- [x] Consider supporting `--port`, `--host`, and `--data-dir` if the implementation stays small.
- [x] Print the resolved app URL and data directories at startup.

Note: `--port` and `--host` were added. `--data-dir` was not added because the
runtime paths are resolved during import; use `SPRECHLY_DATA_DIR` instead.
The default bind host remains `127.0.0.1`; use `--host` or `SPRECHLY_HOST` for
broader binds.

### Phase 4: Tests

Status: Completed

- [x] Add focused tests for path resolution and data-directory overrides.
- [x] Add a packaging smoke test if practical.
- [x] Run `python3 -m unittest tests.test_api_contract_smoke` after route/runtime path changes.
- [x] Run `python3 -m unittest discover -s tests` before handoff after backend/runtime changes.

Note: packaging was verified with a local wheel build and temporary virtualenv
install rather than a committed automated packaging test.

### Phase 5: Documentation

Status: Completed

- [x] Update README with install-from-source instructions.
- [x] Document `OPENAI_API_KEY`.
- [x] Document `SPRECHLY_DATA_DIR`.
- [x] Document optional `uv` usage without making it required.
- [x] Keep the direct development command documented.

### Phase 6: PyPI Release

Status: In progress

- [x] Create a PyPI account.
- [x] Enable 2FA on the PyPI account.
- [x] Run a basic secret scan over files intended for publication.
- [x] Choose a license, add `LICENSE`, and update package metadata.
- [x] Decide how the README logo should render on PyPI while the GitHub repo is private.
- [x] Build release artifacts into `dist/`.
- [x] Inspect the wheel and source distribution contents before upload.
- [x] Run `twine check dist/*`.
- [x] Check current PyPI name availability.
- [ ] Re-confirm the `sprechly` package name is available on PyPI immediately before the first upload.
- [ ] Create a PyPI project for Sprechly by publishing the first release.
- [ ] Publish both source distribution and wheel artifacts.
- [ ] Document the user install command:

```bash
python3 -m pip install sprechly
```

- [ ] Document the app startup command after install:

```bash
sprechly
```

- [ ] Consider a TestPyPI dry run before publishing to PyPI.

## Next Release Steps

Status: Ready for owner action

These steps require PyPI/TestPyPI credentials or a final release decision:

1. Create a TestPyPI account and enable 2FA if doing the dry run.
2. Create a TestPyPI API token if doing the dry run.
3. Upload the current `dist/` artifacts to TestPyPI.
4. Install from TestPyPI in a clean virtual environment and run `sprechly --help`.
5. Re-confirm `sprechly` is still available on real PyPI immediately before upload.
6. Create a real PyPI API token. For the first upload, use an account-scoped token because the project does not exist yet.
7. Upload both artifacts from `dist/` to real PyPI.
8. Install from real PyPI in a clean virtual environment and run `sprechly --help`.
9. Update this plan and README after the first successful PyPI release.

Recommended commands:

```bash
/tmp/sprechly-release-tools/bin/python -m twine upload --repository testpypi dist/*
python3 -m venv /tmp/sprechly-testpypi-smoke
/tmp/sprechly-testpypi-smoke/bin/python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ sprechly
/tmp/sprechly-testpypi-smoke/bin/sprechly --help
curl -L -s -o /tmp/pypi-sprechly-check.json -w '%{http_code}' https://pypi.org/pypi/sprechly/json
/tmp/sprechly-release-tools/bin/python -m twine upload dist/*
python3 -m venv /tmp/sprechly-pypi-smoke
/tmp/sprechly-pypi-smoke/bin/python -m pip install sprechly
/tmp/sprechly-pypi-smoke/bin/sprechly --help
```

Do not upload if the PyPI name check returns anything other than `404`.
After a successful upload, the exact version `0.1.0` cannot be replaced; publish
`0.1.1` for any fixes.

## Recommended Install Documentation Shape

Prefer standard Python commands first:

```bash
python3 -m pip install .
sprechly
```

After the project is published on PyPI, users should be able to install it with:

```bash
python3 -m pip install sprechly
```

`pip install sprechly` and `pip3 install sprechly` are user-facing variants of
the same idea, but docs should prefer `python3 -m pip install sprechly` because it
more clearly targets the Python interpreter being used.

Optional tool-style installs can come later:

```bash
pipx install .
```

Optional `uv` example:

```bash
uv tool install .
```

## Handoff Rules

Each session working on this plan should:

- Update the phase status when work starts or finishes.
- Check off completed items.
- Add a dated entry to the session log.
- Mention verification performed or skipped.
- Keep this file as a plan and progress tracker, not a changelog for unrelated work.

## Session Log

### 2026-05-27

- Created this distribution plan.
- No implementation changes made yet.
- Added explicit PyPI release phase and documented the desired `pip install sprechly` path.
- PyPI account created and 2FA enabled.
- Added packaging metadata, console command, install-aware asset/data path resolution, CLI host/port flags, README install docs, and focused tests.
- Verified with focused unit tests, full unit test suite, local wheel build, temporary virtualenv install, and source-server static/API smoke.
- PyPI upload is still pending; confirm the package name immediately before publishing.
- Ran a release-readiness pass: basic secret scan found only expected references, built wheel and source distribution into `dist/`, inspected artifact contents, ran `twine check dist/*`, and verified a fresh wheel install from `dist/`.
- Current PyPI JSON check for `sprechly` returned 404 on 2026-05-27, but this must be re-checked immediately before upload.
- Remaining release work: re-check PyPI name availability, optionally dry-run on TestPyPI, then upload to PyPI.
- Added MIT license metadata. Removed the relative README logo so the PyPI project description does not show a broken private-repo image.
- Rebuilt artifacts after switching to SPDX license metadata; `twine check dist/*` passed and the wheel metadata reports `License-Expression: MIT`.
- Added ordered next-release steps for TestPyPI, final PyPI upload, and post-release verification.
- Fixed review findings before release: asset lookup now checks user-scheme install data under the Python user base and prefers it when imported from a user install, and library audio static serving now rejects unsafe segments and only serves existing files directly inside the expected item `audio/` directory.
- Rebuilt `dist/` after the review fixes, ran `twine check dist/*`, verified a normal venv wheel install, and verified a `pip install --user` smoke with `PYTHONUSERBASE` under `/tmp`.
- Fixed follow-up review findings: installed assets now build under `share/sprechly-assets` so they cannot collide with the default Linux user data directory, and server startup ignores generic `HOST` while allowing explicit `--host` or `SPRECHLY_HOST`.
- Rebuilt `dist/` after the follow-up fixes, ran `twine check dist/*`, verified a normal venv install, and verified a user-scheme install where `ASSET_ROOT` resolves to `.local/share/sprechly-assets` while `DATA_DIR` resolves to `.local/share/sprechly`.

### 2026-05-28

- Fixed final review findings: library audio URLs now reject drive-qualified segments such as encoded `D:foo`, and the resolved audio file must remain under `LIBRARY_DIR`.
- Fixed asset lookup for pipx/uv-style tool environments under the Python user base: the active venv/tool asset directory now wins over stale user-scheme assets.
- Rebuilt `dist/`, ran `twine check dist/*`, and verified a tool-venv install under a temporary `PYTHONUSERBASE` prefers its own `share/sprechly-assets` over stale user-scheme assets.
- Verified with `python3 -m unittest tests.test_config tests.test_http_handler_module tests.test_library_module tests.test_api_contract_smoke` and `python3 -m unittest discover -s tests`.
