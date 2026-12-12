# Sprechly audit log

The 2026-12-11 audit reviewed `8a471ba` for one learner running a local server with overlapping tabs, background jobs and a growing collection. All 845 existing tests passed. The cases below came from code review and extra checks with temporary data and mocked providers.

Keep the numbers stable. Mark an item fixed after its regression check passes and record the verification below.

**19 of 20 fixed.** Only #20 remains open.

The [follow-up code review](#follow-up-code-review) has its own numbering. All nine findings are fixed. The bundled Firefox extension includes the fixes for review #2 and #7.

The [final focused review](#final-focused-review) found two more issues in practice tracking. Both are fixed.

## Must fix

| # | Status | Finding and acceptance check | Where |
|---|---|---|---|
| 1 | Fixed | An interrupted stats save must leave the previous history readable. | `server.py` · `save_stats_store` |
| 2 | Fixed | An old audio job must leave a deleted and recreated text alone and preserve concurrent title, tag and source edits. | `server.py` · `save_replacement_practice_item` |
| 3 | Fixed | Reading cards without valid IDs must leave files unchanged. The first write must preserve the original bytes and avoid duplicates. | `sprechly/vocab.py` · `load_vocab_deck_store` |
| 4 | Fixed | Saving example 25 must keep the newest 24. A capitalization change must update the meaning. | `sprechly/vocab.py` · `merge_vocab_contexts` |
| 5 | Fixed | A failed library refresh or lost creation reply must not invite a second paid request for a successful save. | `static/js/library/create.js` · `createFromText` |
| 6 | Fixed | Two tabs generating audio for the same saved text must start only one translation and speech job. | `server.py` · `create_item_from_text` |
| 7 | Fixed | Clear the LibreTranslate startup state after success or failure so Generate becomes available again. | `server.py` · `ensure_libretranslate_running` |
| 8 | Fixed | Failed diary audio replacement must keep the old recording paired with its text. | `server.py` · `write_saved_item` |
| 9 | Fixed | Refuse to overwrite an existing diary entry if reading it failed. | `sprechly/tagebuch.py` · `save_tagebuch_entry` |
| 10 | Fixed | Keep unacknowledged speaking time through a network failure and prevent double counting on retry. | `static/js/app.js` · `logSpeakingWindow` |
| 11 | Fixed | A late rating response must leave a new session's cards and progress untouched. | `static/js/vocab/deck.js` · `submitReview` |
| 12 | Fixed | Show newly due cards and enable Start review within the same day. | `static/js/app.js` · `syncVocabDeckClock` |
| 13 | Fixed | Keep a sentence edited during extension sync until that version is acknowledged. Bump the extension version and replace the signed package for release. | `browser-extension/background.js` · `sendPending` |

## Should fix

| # | Status | Finding and acceptance check | Where |
|---|---|---|---|
| 14 | Fixed | Recheck the account under the credential lock before saving a model selection. | `sprechly/chatgpt_auth.py` · `set_model` |
| 15 | Fixed | Give paid speech requests a finite timeout so a stalled provider cannot block creation indefinitely. | `sprechly/tts.py` · `request_tts_audio` |
| 16 | Fixed | Report a damaged card by name in both deck and review responses, including invalid history values. | `sprechly/vocab.py`, `sprechly/routes/vocab_routes.py` |
| 17 | Fixed | Avoid loading the deck twice and computing all 1,000 scheduling previews for a 20-card queue. | `sprechly/vocab.py` · `due_vocab_cards`, `static/js/vocab/deck.js` · `refreshData` |
| 18 | Fixed | A practice update reread 50 MB across 100 synthetic items. Avoid reading unchanged files to check the cache. | `server.py` · `load_saved_library_entries` |
| 19 | Fixed | Register cleanup as each test patch starts so a failed socket bind cannot contaminate later tests. | `tests/test_api_contract_smoke.py` · `setUp` |

## Nice to have

| # | Status | Finding and acceptance check | Where |
|---|---|---|---|
| 20 | Open | Recheck callers and remove 12 unused functions, about 107 lines including blank lines. | `static/js/app.js` |

The candidates for #20 are `buildSpeechPracticeItem`, `speechFullscreenActive`, `setSpeechFullscreen`, `currentVocabReviewCard`, `endVocabReviewSession`, `syncVocabFilterUi`, `loadVocabDeck`, `loadVocabReviewQueue`, `submitCurrentVocabReview`, `normalizeVocabTextList`, `currentVocabRequestMatches` and `ensureSpeechCaptureStream`.

## Work history

- 2026-12-11 — Recorded all 20 findings and started #1–6. The original audit used synthetic performance data and did not exercise live providers, physical recording devices or every stylesheet.

### 2026-12-11 — Fixed #1–6

- **#1** Stats now use the shared atomic writer. A simulated disk failure left the previous file byte-for-byte intact.
- **#2 and #6** Each server permits one audio job per saved text. Before saving, it rechecks the creation time and content and keeps concurrent metadata edits. A three-thread check blocked a duplicate before translation, allowed another text to finish and preserved edits to the first. A failed job released its slot for retry.
- **#3** Deck reads leave legacy files untouched. An edit or rating repairs the ID in the original file after backing up its bytes in `fsrs-backup-v1`. Existing duplicate files were left alone.
- **#4** Example matching ignores capitalization in both the sentence and source title. A new or edited example is merged and sorted before the 24-example limit applies.
- **#5** The audio form checks the original operation after a missing reply. A confirmed save clears the draft even when opening the item fails. If the result is unknown, the draft stays and the form advises checking the Library.

**Verification** — All 853 tests passed with `.venv/bin/python -m unittest discover -s tests`, including API and frontend checks. `git diff --check` passed. The interactive browser was unavailable. A headless Chrome component test used the real form, controller and HTTP routes with temporary data and mocked providers. A failed refresh, an empty creation reply and a normal save each produced exactly one item. No paid provider calls were made.

### 2026-12-11 — Fixed #7–12 and prepared #13 for signing

- **#7** Only explicit installation reports setup progress. On-demand LibreTranslate startup shares the install lock and leaves Generate available after success, process launch failure or readiness timeout.
- **#8** Replacement audio uses fresh filenames when old files are still in use. The previous recording stays in place until the new JSON commits. Tests covered a failed replacement, retry after a failed first save and a second-line move failure.
- **#9** Saving stops if the existing diary entry cannot be read, decoded or validated. A permission failure and three damaged file formats left the original bytes intact.
- **#10** Each speaking window has a stable ID. The browser retries interrupted logs and restores pending requests on reload. The server saves receipts with the daily totals and preserves the original carry-over split. Sixteen simultaneous submissions of one log credited exactly one session. With browser storage blocked, retries last only as long as the page stays open. Receipts stay in the stats file so even a late retry is recognized.
- **#11** A second click cannot submit another rating while one is pending. Late success and error replies leave the next review session untouched.
- **#12** The server reports the next due time across the entire deck. The browser checks the clock every five seconds and on focus or return, refreshing the list and counts without replacing an active review.
- **#13** Extension source 0.1.2 keeps edited or cleared sentences queued after an older reply. The extension tests simulate edits during a POST. Prepared `dist/sprechly-basket-0.1.2-unsigned.zip` for Mozilla signing.

**Verification** — All 862 tests passed with `.venv/bin/python -m unittest discover -s tests`. `git diff --check` passed. The interactive browser was unavailable. Headless Chrome exercised the real review controls and HTTP routes with temporary data, including Start review at the due time, a delayed rating and a lost stats reply. The retry credited 32 seconds and one session. Provider calls were mocked. The packaged extension was checked against all ten source files and was not installed or published.

### 2026-12-12 — Fixed #14–16

- **#14** Before saving a model, Sprechly locks the credentials and checks that the account that supplied the model list is still connected and active. A second instance switched accounts or disconnected during lookup. Both late writes were rejected and the credentials file stayed byte-for-byte unchanged.
- **#15** Paid speech requests time out after 120 seconds of network inactivity, matching the existing text and local speech settings. A local server sent one byte and stalled. With a 0.1-second test timeout, the client reported the timeout after exactly one POST. The saved text stayed intact and an explicit retry succeeded.
- **#16** Deck and review both return HTTP 400 with a JSON error naming the damaged card file. Tests covered unreadable files, invalid JSON and encoding, bad scheduling data, invalid history entries and date overflows. A failed rating left the original bytes intact. Legacy histories still accept omitted intervals and numeric strings.

**Verification** — All 867 tests passed with `.venv/bin/python -m unittest discover -s tests`, including API smoke tests. `git diff --check` passed. The checks used temporary data, mocked providers and a local speech server. No paid calls were made. Browser testing was skipped because this batch changed only backend behavior.

### 2026-12-12 — Closed #13

Replaced the bundled Firefox 0.1.1 package with Sprechly Basket 0.1.2 and updated the README. The signed file came from the existing Firefox installation, which was left unchanged.

**Verification** — Verified the signature against Firefox's built-in Mozilla production root, the signer ID `basket@sprechly.local` and the SHA-256 digests of the packaged files. All ten extension files matched the submitted ZIP and source apart from whitespace in `manifest.json`. Both extension tests passed. The sync test also passed against the packaged `background.js`, including edits and clears during a pending request.

### 2026-12-12 — Email sentence capture follow-up to #13

The reported word was already missing its sentence in the waiting list, before sync. In Firefox, HTML line breaks disappeared and hidden text could push a short sentence past the capture limit. Version 0.1.3 reads rendered lines, tracks the selected instance of a repeated word and keeps a short excerpt for unusually long passages. If the menu selection disappears, the reader only uses a unique match in the focused element. Saving the same word again can fill in a missing sentence.

**Verification** — 37 focused tests passed. A temporary Firefox profile exercised 14 synthetic email examples, including a layout based on SOGo's message viewer. The popup showed the sentence and the test basket stored it with the word. No private mailbox was accessed. The packaged script also passed the extension tests.

**Resolved** — The user confirmed that saving a word with its sentence works in SOGo. Replaced the bundled 0.1.2 package with Sprechly Basket 0.1.3 from the user's Firefox installation and updated the README. Verified Mozilla's signature, the extension ID and all file digests. All ten extension files matched the submitted ZIP and source apart from manifest formatting. The packaged script passed the capture and sync tests, and all 37 focused tests passed again.

## Follow-up code review

2026-12-12 — Uncommitted changes after audit #1–16

| Review | Status | Fix and regression check |
|---|---|---|
| 1 | Fixed | The manual editor stays locked during audio generation and lost-reply checks. The progress display stays visible and a failed refresh releases the editor. |
| 2 | Fixed | A lost basket reply preserves enough information to retry a sentence removal. Only a matching sentence can be cleared. A different returned sentence keeps the word queued. |
| 3 | Fixed | Damaged stats storage returns 503, so a valid 45-second log survives and counts once after repair. Invalid request dates still return 400. |
| 4 | Fixed | Invalid dates and local time zone overflow identify the card file before a rating can change it. |
| 5 | Fixed | A legacy text without a creation date keeps its identity through concurrent practice and audio replacement. |
| 6 | Fixed | A rating that succeeds after Exit refreshes the counts and next due time. A newer review session stays untouched. |
| 7 | Fixed | The selected occurrence of a repeated word ignores extra copies in hidden email previews. |
| 8 | Fixed | Restore retries both practice writes with the original ID, item identity, session flag and practice time. A replacement text receives no old credit. |
| 9 | Fixed | Each JSON file keeps up to 64 current receipts. SQLite indexes older IDs and their carry-over amounts. An interrupted archive transfer still allows a safe retry. |

**Verification** — All 872 tests passed with `.venv/bin/python -B -m unittest discover -s tests`, including the frontend and API checks. `git diff --check` passed.

**Browser and storage checks** — Isolated Firefox profiles passed 14 synthetic email layouts, popup and basket sync, the editor lock, Exit during a pending rating and two reloads of a 34-second log. Eight workers sent 66 windows three times, then retried two after replacing audio. Stats and the item both recorded 132 seconds and one session. All provider calls used test doubles.

**Timing** — With 109,500 synthetic receipts, the first write archived old IDs in about 739 ms. The next 129 writes had a median of 4.8 ms, down from 225 ms in the review. The archive grows with history. Back it up alongside its JSON file.

**2026-12-12 — Firefox 0.1.4 bundled.** Copied the signed [Sprechly Basket 0.1.4](../assets/browser-extension/sprechly-basket-0.1.4.xpi) from the Firefox installation and updated the README. Verified the signature against Firefox's Mozilla production root, the signer ID `basket@sprechly.local` and all 12 SHA-256 digests. All ten extension files matched the submitted ZIP and source apart from manifest formatting. The signed package's background script passed the capture and sync regression tests. All 24 focused extension and basket tests passed.

## Final focused review

2026-12-12 — Checked the fixes for one learner with overlapping tabs, delayed responses and pending practice logs. The original audit items #17–20 were still open at this point.

1. **Fixed double counting on screen.** Refreshing Stats during a delayed Library save could show one 34-second session as 68 seconds and two sessions. The server had stored the right totals. The header now clears pending time when Stats confirms the write. Today and yesterday use the same server counts, and late replies cannot add the same seconds again or move a day backwards. The browser keeps the record until the Library write finishes.
2. **Fixed retries for invalid logs.** An overflowing duration or a carry-over date without a previous day could block the next valid log. The server now reports bad input as HTTP 400 and keeps HTTP 503 for retryable storage errors. An invalid practice timestamp uses the existing fallback to server time. Streak calculations also handle the earliest valid carry-over destination.

**Firefox** — With a temporary profile, the header showed 34 seconds during and after a delayed Library write. A reload skipped a corrupt duration and credited the following 34 seconds exactly once in Stats and the Library. Two more reloads verified lost replies. The editor lock and a rating that finished after Exit also passed. All provider calls used test doubles.

**Additional checks** — Each window counted once on retries around the 64- and 128-record archive boundaries. All 48 combinations of reordered carry-over replies and refreshes passed. Streaks matched the expected result for 16,384 seven-day histories across leap day, covering missing days and 599, 600 and 601 seconds against a ten-minute goal.

**Extension** — The bundled 0.1.4 file still has the signed package's SHA-256 digest. All ten source files match apart from manifest formatting. The packaged script passed the capture and sync tests.

**Verification** — All 876 tests passed with `.venv/bin/python -B -m unittest discover -s tests`, including API and frontend checks. `git diff --check` passed.

## 2026-12-12 — Fixed audit #17–19

- **#17** Browsing makes one deck request and skips rating previews. Start review still loads all due cards. With 1,000 due cards, a 20-card request computed 20 previews, down from 1,000, and returned the same first 20 cards and full summary. One timestamp keeps due counts, cards and labels consistent. Checked 12 limit values and all five browse filters.
- **#18** A warm Library checks file identity, size and timestamps before reading an item. With 100 synthetic 500 KB files, a practice save read 0.5 MB instead of 50.5 MB. Listing unchanged items read no JSON. Checks covered atomic replacement, an in-place edit with the old modification time, deletion, damage and repair.
- **#19** The API smoke tests register cleanup as each resource is acquired. Simulated failures during the fifth patch, socket binding and thread startup restored the original runtime and removed temporary data. The thread failure also closed the listener without waiting for a thread that never started.

**Firefox** — An isolated profile made one deck request at startup. Searching for one word then starting review opened all 23 due cards. Space revealed all four rating intervals, 3 advanced one card, and Exit restored the filter. The remaining count was 22. Providers were mocked.

**Verification** — All 882 tests passed with `.venv/bin/python -B -m unittest discover -s tests`, including the frontend asset and API smoke tests. `git diff --check` passed.

### 2026-12-12 — Review of #17–19

1. **Fixed stale due counts.** Browse and review now share an order for summary updates. If a newer result has already arrived, the older read retries so its rows and the counts agree. In Firefox, another client rated the last due card while a search was pending. The badge stayed hidden and Start review stayed disabled after the late reply and the next clock check.
2. **Fixed duplicate startup reads.** Opening Vocab during a delayed startup request now shares that request. Firefox made one deck request. Tests also covered changes to search and filters, a save during a pending read, and recovery after a failed request.
3. **Removed duplicate card processing.** The deck and queue reuse validated cards. Browsing 1,000 synthetic cards with three examples and twelve reviews each made 1,000 normalization calls, down from 2,000. In four runs per version, median time fell from 302 ms to 221 ms with identical responses. A 20-card queue still checked the full deck and returned 20 cards.
4. **Fixed the midnight test.** Both deck requests in the API comparison share one clock value. With the simulated local clock crossing midnight between requests, both responses used the same date and the comparison passed.

**Basket warning** — The full suite caught a deck refresh clearing a newer warning when a card was saved but its basket entry could not be removed. The refresh now preserves that message. With removal forced to fail in Firefox, the saved card appeared, the basket still held one word and the warning stayed visible after the delayed refresh.

**Verification** — All 885 tests passed with `.venv/bin/python -B -m unittest discover -s tests`. The filtered 23-card review, keyboard shortcuts and Exit passed again in an isolated Firefox profile with temporary data and mocked providers. `git diff --check` passed.

### 2026-12-12 — Final review of #17–19

1. **Fixed stale card labels.** If the review queue reports changed cards or counts, returning to browse refreshes the current search and filter. This also covers a review that closes immediately because nothing is due. With another client rating the last card, Firefox showed zero due and “Due in 10m” in both reply orders.
2. **Kept basket warnings visible.** Background refreshes and retries leave the save action's warning alone. In Firefox the message survived a delayed deck reply, an automatic retry and Exit. The card was saved and the basket still held the word.
3. **Removed the duplicate review request.** Start review cancels the pending search timer. Exit applies the search if it still needs a refresh. In Firefox, one click with 120 due cards made one queue request and calculated 120 previews, down from two requests and 240 previews.

**Additional checks** — An unchanged deck needed no extra read on Exit. Checks also passed when a card became due, a card changed or was deleted, review was canceled while loading, a rating refreshed the pending search, or Exit shared an unfinished read.

**Verification** — All 887 tests passed with `.venv/bin/python -B -m unittest discover -s tests`. Isolated Firefox profiles with temporary data and mocked providers passed all three cases and the filtered 23-card keyboard review. `git diff --check` passed.

### 2026-12-12 — Retry and tab-switch checks for #17–19

1. **Recovered after a failed deck refresh.** When a rating finishes after Exit, the confirmed counts apply unless a newer result arrived. In Firefox the due count stayed at zero after a failed read. Returning to Vocab reloaded the list and showed “Due in 10m”. The server recorded one rating.
2. **Cleared resolved basket warnings.** A successful basket read or write clears the warning once all affected IDs are gone. Firefox confirmed that a manual removal cleared the warning and a later search left it hidden. A two-word check kept the warning through a partial retry, an outdated empty response and a failed read, then cleared it with an unrelated word still in the basket. A newer error stayed visible.
3. **Kept the pending search through tab switches.** In Firefox, leaving and returning to Vocab while review loaded made one queue request with 120 previews for 120 cards. Exit applied the original search once. The filtered 23-card keyboard review also passed.

**Verification** — All 888 tests passed with `.venv/bin/python -B -m unittest discover -s tests`. The browser checks used isolated Firefox profiles, temporary data and mocked providers. `git diff --check` passed.
