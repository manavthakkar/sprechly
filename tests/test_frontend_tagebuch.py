import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendTagebuchTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the Tagebuch controller")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")

            completed = subprocess.run(
                ["node", "--input-type=module", "-e", script],
                cwd=temp_root,
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def run_persistence_script(self, script):
        return self.run_node_script("""
            globalThis.HTMLElement = class HTMLElement {
              constructor() { this.listeners = {}; this.classList = { toggle() {} }; }
              addEventListener(name, fn) { this.listeners[name] = fn; }
              setAttribute() {}
              focus() {}
            };
            globalThis.HTMLButtonElement = class extends HTMLElement {};
            globalThis.HTMLTextAreaElement = class extends HTMLElement {};
            const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");
            const { TAGEBUCH_DRAFT_STORAGE_KEY: key } = await import("./static/js/preferences.js");
            const storage = new Map();
            const localStorage = {
              getItem(k) { return storage.get(k) ?? null; },
              setItem(k, v) { storage.set(k, v); },
              removeItem(k) { storage.delete(k); },
            };
            const tick = () => new Promise(resolve => setTimeout(resolve, 0));
            function make(api, selectedDate = "2026-09-10", openInSpeechMode = () => {}, nodes = {}) {
              const state = { activeTab: "tagebuch", tagebuch: {
                selectedDate, entries: [], pending: false, error: "", status: "",
                face: "write", reviewVersion: "better",
                draft: { entryText: "Original", correctedText: "", betterText: "Besser.",
                         notesMarkdown: "", rawResponse: "" },
              } };
              const root = new HTMLElement();
              root.getElementById = id => nodes[id];
              const input = new HTMLTextAreaElement();
              const confirm = new HTMLButtonElement();
              const saveState = new HTMLElement();
              const feedbackButton = new HTMLButtonElement();
              const speakButton = new HTMLButtonElement();
              const speakClasses = new Set();
              speakButton.classList = { toggle(name, on) { speakClasses[on ? "add" : "delete"](name); } };
              const controller = createTagebuchController({ state, api,
                refs: { tagebuchEntryInput: input, confirmDeleteTagebuchButton: confirm,
                        deleteTagebuchDialog: nodes.deleteTagebuchDialog, deleteTagebuchDialogText: nodes.deleteTagebuchDialogText,
                        tagebuchToggleEntriesButton: new HTMLButtonElement(),
                        tagebuchSaveState: saveState, tagebuchAskChatgptButton: feedbackButton,
                        tagebuchSpeakButton: speakButton },
                root, windowRef: { localStorage }, openInSpeechMode, unsavedPracticeWork: () => state.unsavedWork,
              });
              controller.bindEvents();
              return { state, root, input, confirm, controller, saveState, feedbackButton, speakClasses,
                type(text) { input.value = text; input.listeners.input(); },
                hide() { root.visibilityState = "hidden"; root.listeners.visibilitychange(); },
              };
            }
        """ + script)

    def test_clearing_practiced_writing_asks_before_queuing_a_deletion(self):
        result = self.run_persistence_script("""
            globalThis.HTMLDialogElement = class extends HTMLElement {
              showModal() { this.open = true; }
              close() { this.open = false; }
            };
            const dialog = new HTMLDialogElement(), text = new HTMLElement(), deleted = [];
            const date = "2026-09-10-0123456789abcdef";
            const app = make({
              async deleteTagebuchEntry(id) { deleted.push(id); return { deleted: true }; },
              async listTagebuchEntries() { return { entries: [] }; },
            }, date, undefined, { deleteTagebuchDialog: dialog, deleteTagebuchDialogText: text });
            app.input.select = () => {};
            app.state.currentItem = { tagebuch_date: date };
            app.state.unsavedWork = "recording";
            app.type(" ");
            const warning = dialog.open && text.textContent;
            dialog.close();
            app.hide();
            await app.controller.flushAutosave();
            const cancelled = [app.input.value, deleted.length, localStorage.getItem(key)];
            app.type("");
            app.confirm.listeners.click();
            await tick();
            console.log(JSON.stringify({ warning, cancelled, deleted }));
        """)
        self.assertIn("discard your recording", result["warning"])
        self.assertEqual(result["cancelled"], ["Original", 0, None])
        self.assertEqual(result["deleted"], ["2026-09-10-0123456789abcdef"])

    def test_hidden_draft_is_recovered_without_waiting_for_in_flight_network(self):
        result = self.run_persistence_script("""
            const first = make({ saveTagebuchEntry() { return new Promise(() => {}); } });
            first.type("First revision");
            void first.controller.saveEntry();
            await tick();
            first.type("Latest revision");
            first.hide();
            // No network promise has settled, but teardown can already recover this.
            const storedOnHide = JSON.parse(localStorage.getItem(key));
            const saves = [];
            const reopened = make({
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: "Old server text" } }; },
              async saveTagebuchEntry(payload) { saves.push(payload); },
            }, "");
            await reopened.controller.refreshEntries();
            const recovered = { ...reopened.state.tagebuch.draft };
            await reopened.controller.flushAutosave();
            console.log(JSON.stringify({ storedOnHide, recovered, saves, remaining: localStorage.getItem(key) }));
        """)
        self.assertEqual(result["storedOnHide"]["entry_text"], "Latest revision")
        self.assertEqual(result["recovered"]["entryText"], "Latest revision")
        self.assertEqual(result["saves"][0]["date"], "2026-09-10")
        self.assertEqual(result["saves"][0]["entry_text"], "Latest revision")
        self.assertIsNone(result["remaining"])

    def test_startup_only_loads_summaries_and_recovery_cannot_replay_another_tabs_draft(self):
        result = self.run_persistence_script("""
            const writes = [];
            const api = {
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { return { entry: null }; },
              async saveTagebuchEntry(payload) { writes.push(payload.entry_text); },
              async deleteTagebuchEntry() { writes.push("deleted"); },
            };
            const first = make(api, "");
            await first.controller.startNewEntry();
            first.type("Heute");
            const second = make(api, "");
            await second.controller.refreshSummaries();
            const startup = second.state.tagebuch.selectedDate;
            await second.controller.refreshEntries();
            const recovered = second.input.value;
            first.type("Heute war ein guter Tag.");
            await first.controller.flushAutosave();
            await second.controller.flushAutosave();

            first.type("");
            const third = make(api, "");
            await third.controller.refreshEntries();
            first.type("Noch besser.");
            third.hide();
            await tick();
            const pending = JSON.parse(storage.get(key)).entry_text;
            await first.controller.flushAutosave();
            console.log(JSON.stringify({ startup, recovered, writes, pending }));
        """)
        self.assertEqual(result, {
            "startup": "", "recovered": "Heute", "pending": "Noch besser.",
            "writes": ["Heute war ein guter Tag.", "Noch besser."],
        })

    def test_the_page_header_says_saving_then_saved(self):
        result = self.run_persistence_script("""
            let release, fail;
            const page = make({
              saveTagebuchEntry() { return new Promise((resolve, reject) => { release = resolve; fail = reject; }); },
              async listTagebuchEntries() { return { entries: [] }; },
            });
            const read = () => ({ text: page.saveState.textContent, hidden: page.saveState.hidden });
            page.type("Heute war gut.");
            const saving = page.controller.saveEntry();
            await tick();
            const during = read();
            release(); await saving;
            const after = read();
            page.type("Heute war sehr gut.");
            const failing = page.controller.saveEntry();
            await tick();
            fail(new Error("Offline.")); await failing;
            const failed = { ...read(), error: page.state.tagebuch.error };
            console.log(JSON.stringify({ during, after, failed }));
        """)
        self.assertEqual(result["during"], {"text": "Saving…", "hidden": False})
        self.assertEqual(result["after"], {"text": "Saved", "hidden": False})
        self.assertEqual(result["failed"], {"text": "", "hidden": True, "error": "Offline."})

    def test_get_feedback_applies_the_plan_reply_unless_the_text_changed(self):
        result = self.run_persistence_script("""
            const reply = "## Korrigierter Text\\nHeute bin ich müde.\\n\\n## Bessere Version\\nHeute bin ich ziemlich müde.\\n\\n## Anmerkungen\\n- Keine Fehler.";
            let release, fail;
            const prompts = [];
            const page = make({
              getTagebuchFeedback(prompt) {
                prompts.push(prompt);
                return new Promise((resolve, reject) => { release = resolve; fail = reject; });
              },
              async saveTagebuchEntry() {},
              async listTagebuchEntries() { return { entries: [] }; },
            });
            page.type("Heute ich bin müde.");
            const asking = page.controller.askChatgptFeedback();
            await tick();
            release({ raw_response: reply }); await asking;
            const applied = {
              corrected: page.state.tagebuch.draft.correctedText,
              better: page.state.tagebuch.draft.betterText,
              promptHasEntry: prompts[0].includes("Heute ich bin müde."),
            };
            const second = page.controller.askChatgptFeedback();
            await tick();
            page.type("Heute ich bin sehr müde.");
            release({ raw_response: "## Korrigierter Text\\nAnders." }); await second;
            const changed = { corrected: page.state.tagebuch.draft.correctedText, status: page.state.tagebuch.status };
            const third = page.controller.askChatgptFeedback();
            await tick();
            fail(new Error("ChatGPT is not connected.")); await third;
            const error = page.state.tagebuch.error;

            // A reply pasted by hand while the request ran is kept.
            const pasted = page.controller.askChatgptFeedback();
            page.state.tagebuch.draft.rawResponse = "## Korrigierter Text\\nMeine Version.";
            release({ raw_response: "## Korrigierter Text\\nServer." }); await pasted;
            const keptPaste = page.state.tagebuch.draft.rawResponse;

            // A day that is still loading when the reply comes is not written over.
            const loading = page.controller.askChatgptFeedback();
            page.state.tagebuch.pending = true;
            release({ raw_response: "## Korrigierter Text\\nServer." }); await loading;
            page.state.tagebuch.pending = false;
            const loadingStatus = page.state.tagebuch.status;

            // Shown only with AI ready on this computer.
            page.controller.renderFeedbackButton();
            const hiddenWithoutStatus = page.feedbackButton.hidden;
            page.state.serverStatus = { ai_ready: true, local_app_request: true };
            page.controller.renderFeedbackButton();
            const shownWhenReady = !page.feedbackButton.hidden;
            const planTitle = page.feedbackButton.title;
            page.state.serverStatus.ai_provider = "api_key";
            page.controller.renderFeedbackButton();
            const keyTitle = page.feedbackButton.title;
            page.state.serverStatus = { ai_ready: true, local_app_request: false };
            page.controller.renderFeedbackButton();
            const hiddenOverLan = page.feedbackButton.hidden;
            console.log(JSON.stringify({ applied, changed, error, keptPaste, loadingStatus,
              hiddenWithoutStatus, shownWhenReady, hiddenOverLan, planTitle, keyTitle }));
        """)
        self.assertEqual(result["applied"], {
            "corrected": "Heute bin ich müde.", "better": "Heute bin ich ziemlich müde.", "promptHasEntry": True,
        })
        self.assertEqual(result["changed"]["corrected"], "Heute bin ich müde.")
        self.assertIn("page changed", result["changed"]["status"])
        self.assertEqual(result["error"], "ChatGPT is not connected.")
        self.assertEqual(result["keptPaste"], "## Korrigierter Text\nMeine Version.")
        self.assertIn("page changed", result["loadingStatus"])
        self.assertTrue(result["hiddenWithoutStatus"])
        self.assertTrue(result["shownWhenReady"])
        self.assertIn("ChatGPT plan", result["planTitle"])
        self.assertIn("OpenAI bills", result["keyTitle"])
        self.assertTrue(result["hiddenOverLan"])

    def test_switching_days_waits_for_queued_saves_and_keeps_failed_drafts(self):
        result = self.run_persistence_script("""
            const results = [];
            for (const failLatest of [false, true]) {
              const writes = [], reads = [];
              let releaseFirst, releaseLatest;
              const app = make({
                saveTagebuchEntry(payload) {
                  writes.push(payload);
                  if (writes.length === 1) {
                    return new Promise(resolve => { releaseFirst = resolve; });
                  }
                  if (writes.length === 2) {
                    return new Promise((resolve, reject) => {
                      releaseLatest = () => failLatest ? reject(new Error("Save offline")) : resolve();
                    });
                  }
                  throw new Error("Save offline");
                },
                async listTagebuchEntries() { return { entries: [] }; },
                async getTagebuchEntry(date) { reads.push(date); return { entry: null }; },
              });
              app.type("First revision");
              const first = app.controller.saveEntry();
              await tick();
              app.type("Latest revision");
              // The same queue position as an autosave whose timer fired during the first write.
              const queued = app.controller.saveEntry();
              const switching = app.controller.openEntry("2026-09-11");
              releaseFirst();
              await tick();
              const whileQueued = {
                date: app.state.tagebuch.selectedDate, pending: app.state.tagebuch.pending,
                reads: [...reads], recovery: JSON.parse(localStorage.getItem(key)),
              };
              releaseLatest();
              await Promise.all([first, queued, switching]);
              const afterSwitch = {
                date: app.state.tagebuch.selectedDate, error: app.state.tagebuch.error,
                recovery: JSON.parse(localStorage.getItem(key)),
              };
              // Stop timers without retrying the failed draft again.
              app.state.tagebuch.selectedDate = "";
              await app.controller.flushAutosave();
              results.push({ failLatest, whileQueued, afterSwitch, writes });
            }
            console.log(JSON.stringify(results));
        """)
        for case in result:
            self.assertEqual(case["whileQueued"]["date"], "2026-09-10")
            self.assertTrue(case["whileQueued"]["pending"])
            self.assertEqual(case["whileQueued"]["reads"], [])
            self.assertEqual(case["whileQueued"]["recovery"]["entry_text"], "Latest revision")
            self.assertTrue(all(write["date"] == "2026-09-10" for write in case["writes"]))
        self.assertEqual(result[0]["afterSwitch"]["date"], "2026-09-11")
        self.assertIsNone(result[0]["afterSwitch"]["recovery"])
        self.assertEqual(result[1]["afterSwitch"]["date"], "2026-09-10")
        self.assertEqual(result[1]["afterSwitch"]["error"], "Save offline")
        self.assertEqual(result[1]["afterSwitch"]["recovery"]["entry_text"], "Latest revision")

    def test_failed_deletion_saves_dirty_edits_before_switching_days(self):
        result = self.run_persistence_script("""
            const results = [];
            for (const inFlight of [false, true]) {
              const writes = [];
              let release, failDelete;
              const app = make({
                saveTagebuchEntry(payload) {
                  writes.push(payload);
                  if (inFlight && writes.length === 1) {
                    return new Promise(resolve => { release = resolve; });
                  }
                },
                deleteTagebuchEntry() {
                  return new Promise((resolve, reject) => {
                    failDelete = () => reject(new Error("Delete offline"));
                  });
                },
                async listTagebuchEntries() { return { entries: [] }; },
                async getTagebuchEntry() { return { entry: null }; },
              });
              let saving;
              if (inFlight) {
                app.type("Earlier revision");
                saving = app.controller.saveEntry();
                await tick();
              }
              app.type("Edits before deletion");
              app.confirm.listeners.click();
              if (inFlight) { release(); await saving; }
              await tick();
              app.hide();
              await tick();
              const writesDuringDelete = writes.length;
              failDelete();
              await tick();
              const afterDelete = {
                date: app.state.tagebuch.selectedDate, error: app.state.tagebuch.error,
                recovery: JSON.parse(localStorage.getItem(key)),
              };
              await app.controller.openEntry("2026-09-11");
              const afterSwitch = app.state.tagebuch.selectedDate;
              app.type("Next day");
              await app.controller.flushAutosave();
              results.push({ afterDelete, afterSwitch, writes, writesDuringDelete, inFlight });
            }
            console.log(JSON.stringify(results));
        """)
        for case in result:
            self.assertEqual(case["writesDuringDelete"], 1 if case["inFlight"] else 0)
            self.assertEqual(case["afterDelete"]["date"], "2026-09-10")
            self.assertEqual(case["afterDelete"]["error"], "Delete offline")
            self.assertEqual(case["afterDelete"]["recovery"]["entry_text"], "Edits before deletion")
            self.assertEqual(case["afterSwitch"], "2026-09-11")
            self.assertGreaterEqual(len(case["writes"]), 2)
            self.assertEqual(case["writes"][-2]["date"], "2026-09-10")
            self.assertEqual(case["writes"][-2]["entry_text"], "Edits before deletion")
            self.assertEqual(case["writes"][-1]["date"], "2026-09-11")

    def test_leaving_writing_ignores_late_speech_results(self):
        result = self.run_persistence_script("""
            const opened = [], created = [];
            for (const stage of ["lookup", "voices", "generation"]) {
              let release;
              const pause = () => new Promise(resolve => { release = resolve; });
              const app = make({
                async findTagebuchSpeech() {
                  if (stage === "lookup") { await pause(); return { item: { slug: "old" } }; }
                  return { item: null };
                },
                async listTagebuchSpeechVoices() {
                  if (stage === "voices") await pause();
                  return { voices: ["thorsten-medium"] };
                },
                async createTagebuchSpeech() {
                  created.push(stage);
                  if (stage === "generation") await pause();
                  return { slug: "new" };
                },
              }, "2026-09-10", item => opened.push(item.slug));
              const speaking = app.controller.speakBetterVersion();
              await tick();
              app.state.activeTab = "vocab";
              release();
              await speaking;
            }
            console.log(JSON.stringify({ opened, created }));
        """)
        self.assertEqual(result, {"opened": [], "created": ["generation"]})

    def test_updated_feedback_invalidates_pending_speech(self):
        result = self.run_persistence_script("""
            const results = [];
            for (const blockSave of [false, true]) {
              const opened = [], speech = [], writes = [];
              let release;
              const app = make({
                saveTagebuchEntry(payload) {
                  writes.push(payload);
                  if (blockSave && writes.length === 1) {
                    return new Promise(resolve => { release = resolve; });
                  }
                },
                createTagebuchSpeech(payload) {
                  speech.push(payload);
                  return new Promise(resolve => { release = () => resolve({ slug: "old-audio" }); });
                },
                async listTagebuchEntries() { return { entries: [] }; },
              }, "2026-09-10", item => { opened.push(item); });
              if (blockSave) app.type("Pending save");
              const speaking = app.controller.startSpeech("thorsten-medium");
              await tick();
              app.state.tagebuch.draft.rawResponse = [
                "## Korrigierter Text", "Korrigiert.", "## Bessere Version", "Neue Version.",
                "## Anmerkungen", "- Keine Fehler.",
              ].join("\\n");
              app.controller.applyPastedResponse();
              if (!blockSave) await app.controller.flushAutosave();
              release();
              await speaking;
              await app.controller.flushAutosave();
              results.push({ opened, speech, writes, speaking: app.state.tagebuch.speaking,
                             error: app.state.tagebuch.error });
            }
            console.log(JSON.stringify(results));
        """)
        for case in result:
            self.assertEqual(case["opened"], [])
            self.assertFalse(case["speaking"])
            self.assertEqual(case["error"], "")
            self.assertEqual(case["writes"][-1]["better_text"], "Neue Version.")
        self.assertEqual(result[0]["speech"][0]["text"], "Besser.")
        self.assertEqual(result[1]["speech"], [])

    def test_deleting_a_day_only_resets_practice_owned_by_that_day(self):
        result = self.run_node_script(r"""
            const { readFileSync } = await import("node:fs");
            const { runInNewContext } = await import("node:vm");
            const { createSavedLibraryController } = await import("./static/js/library/saved.js");
            const saved = createSavedLibraryController({
              state: { savedLibrary: { items: [] } }, root: {}, viewport: {},
              callbacks: {
                buildLibraryTagCatalog() { return []; },
                canonicalizeLibraryTags(tags) { return tags; },
                legacyLibraryTagFromItem() { return ""; },
                normalizeLibraryTags(tags) { return tags; },
                normalizePracticeLines(lines) { return lines || []; },
                normalizeSourceText(source) { return source || ""; },
              },
            });
            const source = readFileSync("./static/js/app.js", "utf8");
            const callback = source.match(/^function closeDeletedTagebuchSpeechItem\(date\) \{[\s\S]*?^\}/m)[0];
            const results = [];
            for (const owner of [undefined, "2026-09-09", "2026-09-10"]) {
              const item = saved.normalizeSavedPreviewItem({
                slug: "tagebuch-2026-09-10", title: "Tagebuch 2026-09-10", tagebuch_date: owner,
              });
              // Practice normalizes the item again before loading it.
              const state = { currentItem: saved.normalizeSavedPreviewItem(item), recordings: ["session"] };
              const messages = [];
              runInNewContext(callback + '; closeDeletedTagebuchSpeechItem("2026-09-10");', {
                state, resetLoadedPracticeItem(message) {
                  messages.push(message); state.currentItem = null; state.recordings = [];
                },
              });
              results.push({ owner: owner || "", item, state, messages });
            }
            console.log(JSON.stringify(results));
        """)
        for case in result[:2]:
            self.assertIsNotNone(case["state"]["currentItem"])
            self.assertEqual(case["state"]["recordings"], ["session"])
            self.assertEqual(case["messages"], [])
        self.assertEqual(result[1]["item"]["tagebuch_date"], "2026-09-09")
        self.assertEqual(result[2]["item"]["tagebuch_date"], "2026-09-10")
        self.assertIsNone(result[2]["state"]["currentItem"])
        self.assertEqual(result[2]["state"]["recordings"], [])
        self.assertEqual(result[2]["messages"], ["This writing was deleted."])

    def test_older_save_cannot_clear_newer_recovery_copy_and_empty_draft_recovers(self):
        result = self.run_persistence_script("""
            let release;
            const first = make({
              saveTagebuchEntry() { return new Promise(resolve => { release = resolve; }); },
              async listTagebuchEntries() { return { entries: [] }; },
            });
            first.type("First revision");
            const saving = first.controller.saveEntry();
            await tick();
            first.type("");
            release();
            await saving;
            const afterOlderSave = JSON.parse(localStorage.getItem(key));
            // Simulate teardown without letting the old controller dispatch another save.
            const deleted = [];
            const reopened = make({
              async listTagebuchEntries() { throw new Error("List offline"); },
              async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: "First revision" } }; },
              async deleteTagebuchEntry(date) { deleted.push(date); },
            }, "");
            await reopened.controller.refreshEntries();
            const recovered = reopened.state.tagebuch.draft.entryText;
            await reopened.controller.flushAutosave();
            // Stop the first controller's pending timer (without another network call).
            first.state.tagebuch.selectedDate = "";
            await first.controller.flushAutosave();
            console.log(JSON.stringify({ afterOlderSave, recovered, deleted, remaining: localStorage.getItem(key) }));
        """)
        self.assertEqual(result["afterOlderSave"]["entry_text"], "")
        self.assertEqual(result["recovered"], "")
        self.assertEqual(result["deleted"], ["2026-09-10"])
        self.assertIsNone(result["remaining"])

    def test_restore_prevents_unopened_writing_edits_and_deletions_from_replaying(self):
        result = self.run_persistence_script("""
            const { TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY: aside } = await import("./static/js/preferences.js");
            const writes = [];
            const api = {
              async getTagebuchEntry() { return { entry: {date:"2026-09-10", entry_text:"Original"} }; },
              async saveTagebuchEntry() { writes.push("saved"); },
              async deleteTagebuchEntry() { writes.push("deleted"); },
            };
            const resumed = [];
            for (const text of ["", "Not yet saved"]) {
              const first = make(api);
              first.type(text);
              first.state.tagebuch.selectedDate = "";
              await first.controller.flushAutosave();
              const backup = make(api, "").controller;
              const resume = backup.setAsideForRestore();
              if (storage.has(key)) throw Error("draft still pending");
              resume();
              resumed.push(JSON.parse(storage.get(key)).entry_text);
              backup.setAsideForRestore();
              const reopened = make(api, "").controller;
              await reopened.refreshEntries();
              await reopened.flushAutosave();
            }
            console.log(JSON.stringify({writes, resumed, kept: JSON.parse(storage.get(aside)).map(d => d.entry_text)}));
        """)
        self.assertEqual(result, {"writes": [], "resumed": ["", "Not yet saved"], "kept": ["Not yet saved"]})

    def test_restore_keeps_damaged_pending_writing_verbatim(self):
        result = self.run_persistence_script("""
            const backup = make({}, "").controller;
            const saved = [];
            for (const raw of ["{broken", "{}", ""]) {
              storage.set(key, raw);
              const resume = backup.setAsideForRestore();
              if (storage.has(key)) throw Error("still pending");
              resume();
              if (storage.size !== 1 || storage.get(key) !== raw) throw Error("resume failed");
              backup.setAsideForRestore();
              saved.push(...storage.values());
              storage.clear();
            }
            storage.set(key, "{bad");
            localStorage.setItem = () => { throw Error("quota"); };
            try { backup.setAsideForRestore(); } catch (error) { saved.push(storage.get(key)); }
            console.log(JSON.stringify(saved));
        """)
        self.assertEqual(result, ["{broken", "{}", "", "{bad"])

    def test_draft_typed_over_an_older_version_never_replaces_newer_writing(self):
        result = self.run_persistence_script("""
            const { TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY: asideKey } = await import("./static/js/preferences.js");
            const results = {};
            for (const [name, text] of [["overwrite", "Old unsaved draft"], ["delete", ""]]) {
              storage.clear();
              // Typed on another port over the version saved at 10:00, never sent.
              const first = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                   async listTagebuchEntries() { return { entries: [] }; } });
              first.state.tagebuch.draft.updatedAt = "2026-09-10T10:00:00Z";
              first.type(text);
              first.state.tagebuch.selectedDate = "";
              const saved = [], deleted = [];
              // Meanwhile this writing was saved again at 11:00.
              const reopened = make({
                async listTagebuchEntries() { return { entries: [] }; },
                async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: "Newer saved text",
                                                             updated_at: "2026-09-10T11:00:00Z" } }; },
                async saveTagebuchEntry(payload) { saved.push(payload); return { entry: payload }; },
                async deleteTagebuchEntry(date) { deleted.push(date); },
              }, "");
              await reopened.controller.refreshEntries();
              await reopened.controller.flushAutosave();
              results[name] = { shown: reopened.state.tagebuch.draft.entryText, saved, deleted,
                                pending: localStorage.getItem(key),
                                aside: JSON.parse(localStorage.getItem(asideKey) || "[]").map(draft => draft.entry_text) };
            }
            // Later conflicts add to the set-aside drafts, keeping the last five.
            localStorage.setItem(asideKey, JSON.stringify(["1", "2", "3", "4", "5"].map(n => ({ entry_text: n }))));
            const crowded = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                   async listTagebuchEntries() { return { entries: [] }; } });
            crowded.state.tagebuch.draft.updatedAt = "2026-09-10T10:00:00Z";
            crowded.type("Sixth");
            crowded.state.tagebuch.selectedDate = "";
            await make({
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: "Newer",
                                                           updated_at: "2026-09-10T11:00:00Z" } }; },
            }, "").controller.refreshEntries();
            results.crowded = JSON.parse(localStorage.getItem(asideKey)).map(draft => draft.entry_text);
            // Over the version still saved, the draft is recovered and saved, without its version field.
            storage.clear();
            const first = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                 async listTagebuchEntries() { return { entries: [] }; } });
            first.state.tagebuch.draft.updatedAt = "2026-09-10T10:00:00Z";
            first.type("Unsaved but current");
            first.state.tagebuch.selectedDate = "";
            const saved = [];
            const reopened = make({
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: "Saved",
                                                           updated_at: "2026-09-10T10:00:00Z" } }; },
              async saveTagebuchEntry(payload) { saved.push(payload); return { entry: payload }; },
            }, "");
            await reopened.controller.refreshEntries();
            await reopened.controller.flushAutosave();
            results.current = { shown: reopened.state.tagebuch.draft.entryText, saved };
            console.log(JSON.stringify(results));
        """)
        # A blank draft is dropped: it is never offered, and could push out one with text.
        for name, aside in (("overwrite", ["Old unsaved draft"]), ("delete", [])):
            with self.subTest(name):
                case = result[name]
                self.assertEqual(case["shown"], "Newer saved text")
                self.assertEqual((case["saved"], case["deleted"]), ([], []))
                self.assertIsNone(case["pending"])
                self.assertEqual(case["aside"], aside)
        self.assertEqual(result["crowded"], ["2", "3", "4", "5", "Sixth"])
        self.assertEqual(result["current"]["shown"], "Unsaved but current")
        self.assertEqual([payload["entry_text"] for payload in result["current"]["saved"]], ["Unsaved but current"])
        self.assertNotIn("base_updated_at", result["current"]["saved"][0])

    def test_a_save_whose_reply_was_lost_is_not_mistaken_for_newer_writing(self):
        result = self.run_persistence_script("""
            const { TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY: asideKey } = await import("./static/js/preferences.js");
            const results = {};
            // "closed": the last save reached the server, then the tab closed before its reply.
            // "typing": more was typed while that save was on its way, then the tab closed.
            for (const [name, sentText, finalText] of [["closed", "Final text", "Final text"],
                                                       ["typing", "First part", "First part, and more"]]) {
              storage.clear();
              const first = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                   async listTagebuchEntries() { return { entries: [] }; } });
              first.state.tagebuch.draft.updatedAt = "2026-09-10T10:00:00Z";
              first.type(sentText);
              void first.controller.flushAutosave({ keepalive: true });
              await tick();
              if (finalText !== sentText) first.type(finalText);
              first.state.tagebuch.selectedDate = "";
              const saved = [];
              const reopened = make({
                async listTagebuchEntries() { return { entries: [] }; },
                async getTagebuchEntry() { return { entry: { date: "2026-09-10", entry_text: sentText, better_text: "Besser.",
                                                             updated_at: "2026-09-10T11:00:00Z" } }; },
                async saveTagebuchEntry(payload) { saved.push(payload); return { entry: payload }; },
              }, "");
              await reopened.controller.refreshEntries();
              await reopened.controller.flushAutosave();
              results[name] = { shown: reopened.state.tagebuch.draft.entryText,
                                saved: saved.map(payload => payload.entry_text),
                                sentField: saved.some(payload => "sent" in payload),
                                aside: localStorage.getItem(asideKey) };
            }
            console.log(JSON.stringify(results));
        """)
        for name, text in (("closed", "Final text"), ("typing", "First part, and more")):
            with self.subTest(name):
                case = result[name]
                self.assertEqual(case["shown"], text)
                self.assertEqual(case["saved"], [text])
                self.assertFalse(case["sentField"])
                self.assertIsNone(case["aside"])

    def run_set_aside_script(self, script):
        # A server that checks versions, and tabs that share it and the browser storage.
        return self.run_persistence_script("""
            const { TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY: asideKey } = await import("./static/js/preferences.js");
            const day = "2026-09-10";
            const draft = (date, entry_text) => ({ date, entry_text, corrected_text: "", better_text: "Alt.",
                                                   notes_markdown: "", raw_response: "" });
            const keep = (...drafts) => localStorage.setItem(asideKey, JSON.stringify(drafts));
            const kept = () => JSON.parse(localStorage.getItem(asideKey)).map(item => item.entry_text);
            const server = { entry: null, version: 0, offline: false };
            const api = {
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() {
                if (server.unreadable) throw new Error("Offline");
                return { entry: server.entry };
              },
              async saveTagebuchEntry({ expected_updated_at: expected, ...payload }) {
                if (server.offline) throw new Error("Offline");
                if (expected !== undefined && server.entry && server.entry.updated_at !== expected) return { entry: null };
                server.entry = { ...payload, updated_at: `v${++server.version}` };
                return { entry: server.entry };
              },
              async deleteTagebuchEntry(date, { expected_updated_at: expected } = {}) {
                if (server.offline) throw new Error("Offline");
                if (expected !== undefined && server.entry && server.entry.updated_at !== expected) return { deleted: null };
                server.entry = null;
                return { deleted: true };
              },
            };
            function tab(selectedDate = day) {
              const nodes = Object.fromEntries(["writingSetAsideButton", "writingSetAsideDialog", "writingSetAsideText",
                "closeWritingSetAsideButton", "useWritingSetAsideButton", "discardWritingSetAsideButton",
              ].map(id => [id, new HTMLElement()]));
              const dialog = Object.assign(nodes.writingSetAsideDialog, {
                open: false, showModal() { this.open = true; }, close() { this.open = false; } });
              const app = make(api, selectedDate, () => {}, nodes);
              const act = async (id) => {
                if (!dialog.open) throw new Error("The dialog is closed");
                nodes[id].listeners.click();
                for (let i = 0; i < 5; i += 1) await tick();
              };
              return { ...app, nodes,
                open() { nodes.writingSetAsideButton.listeners.click(); return nodes.writingSetAsideText.textContent; },
                use: () => act("useWritingSetAsideButton"), discard: () => act("discardWritingSetAsideButton"),
                async save(text) { app.type(text); await app.controller.flushAutosave(); },
                shown: () => app.state.tagebuch.draft.entryText, error: () => app.state.tagebuch.error,
              };
            }
        """ + script)

    def test_kept_draft_missing_from_restored_library_needs_explicit_recovery(self):
        result = self.run_set_aside_script("""
            const id = day + "-0123456789abcdef";
            const results = [];
            for (const conflict of [false, true]) {
              server.entry = null;
              keep({ ...draft(day, "Unsaved"), id }, draft(day, "Already listed"));
              const app = tab("");
              app.state.tagebuch.entries = [{date: day}];
              const buttons = [];
              app.nodes.writingKeptDrafts = {
                replaceChildren() { buttons.length = 0; }, append(b) { buttons.push(b); },
                get childElementCount() { return buttons.length; },
              };
              app.root.createElement = () => new HTMLButtonElement();
              app.controller.renderPanel();
              if (buttons.length !== 1 || app.nodes.writingKeptDrafts.hidden) throw Error("missing draft");
              buttons[0].listeners.click();
              if (server.entry || app.nodes.writingSetAsideText.textContent !== "Unsaved") throw Error("preview");
              server.offline = true;
              await app.use();
              if (kept().length !== 2 || !app.error()) throw Error("lost on failure");
              server.offline = false;
              buttons[0].listeners.click();
              if (conflict) server.entry = { date: day, id, entry_text: "Newer", updated_at: "new" };
              await app.use();
              results.push([server.entry.id, server.entry.entry_text, app.shown(), kept()]);
            }
            console.log(JSON.stringify(results));
        """)
        key = "2026-09-10-0123456789abcdef"
        self.assertEqual(result, [[key, "Unsaved", "Unsaved", ["Already listed"]],
                                  [key, "Newer", "Newer", ["Unsaved", "Already listed"]]])

    def test_a_set_aside_draft_can_be_used_or_discarded(self):
        result = self.run_set_aside_script("""
            keep(draft("2026-09-09", "Other day"), draft(day, "Set aside"), draft(day, ""));
            const app = tab();
            const results = {};
            await app.save("On the page");
            results.offered = !app.nodes.writingSetAsideButton.hidden;
            results.text = app.open();
            await app.use();
            results.used = [server.entry.entry_text, server.entry.better_text, app.input.value, app.state.tagebuch.pending];
            results.swapped = kept();
            // Full storage: nothing changes, so neither text is lost.
            const setItem = localStorage.setItem;
            localStorage.setItem = () => { throw new Error("QuotaExceededError"); };
            results.full = [];
            for (const action of ["use", "discard"]) {
              app.state.tagebuch.error = "";
              app.open();
              await app[action]();
              results.full.push([app.input.value, server.entry.entry_text, kept(), app.error().includes("storage")]);
            }
            localStorage.setItem = setItem;
            app.open();
            await app.discard();
            results.discarded = [app.input.value, kept(), app.nodes.writingSetAsideButton.hidden];
            console.log(JSON.stringify(results));
        """)
        self.assertTrue(result["offered"])
        self.assertEqual(result["text"], "Set aside")
        self.assertEqual(result["used"], ["Set aside", "Alt.", "Set aside", False])
        self.assertEqual(result["swapped"], ["Other day", "", "On the page"])
        self.assertEqual(result["full"], [["Set aside", "Set aside", ["Other day", "", "On the page"], True]] * 2)
        self.assertEqual(result["discarded"], ["Set aside", ["Other day", ""], True])

    def test_only_the_previewed_draft_is_used_or_discarded(self):
        result = self.run_set_aside_script("""
            const results = {};
            for (const action of ["use", "discard"]) {
              server.entry = null;
              keep(draft(day, "Set aside"));
              const first = tab();
              await first.save("On the page");
              const second = tab("");
              await second.controller.openEntry(day);
              first.open();
              second.open();
              await second.use();
              await first[action]();
              results[action] = { kept: kept(), saved: server.entry.entry_text, error: first.error() };
            }
            console.log(JSON.stringify(results));
        """)
        for action in ("use", "discard"):
            with self.subTest(action):
                self.assertEqual(result[action]["kept"], ["On the page"])
                self.assertEqual(result[action]["saved"], "Set aside")
                self.assertIn("another tab", result[action]["error"])

    def test_using_a_set_aside_draft_never_replaces_newer_saved_writing(self):
        result = self.run_set_aside_script("""
            const results = {};
            for (const unsaved of [false, true]) {
              server.entry = null;
              storage.clear();
              keep(draft(day, "Set aside"));
              const first = tab();
              await first.save("On the page");
              const second = tab("");
              await second.controller.openEntry(day);
              first.open();
              await second.save("Newer in the other tab");
              if (unsaved) first.type("Not saved yet");
              await first.use();
              await first.controller.flushAutosave();
              const refused = { saved: server.entry.entry_text, shown: first.shown(), kept: kept(),
                                recovery: localStorage.getItem(key), pending: first.state.tagebuch.pending,
                                status: first.state.tagebuch.status };
              // The page has the newer version now, so the same draft can be used.
              const offered = first.open();
              await first.use();
              results[unsaved] = { ...refused, offered, then: server.entry.entry_text, keptThen: kept() };
            }
            console.log(JSON.stringify(results));
        """)
        for unsaved, page in (("false", "On the page"), ("true", "Not saved yet")):
            with self.subTest(unsaved=unsaved):
                case = result[unsaved]
                self.assertEqual((case["saved"], case["shown"]), ("Newer in the other tab",) * 2)
                self.assertEqual(case["kept"], [page, "Set aside"])
                self.assertIsNone(case["recovery"])
                self.assertFalse(case["pending"])
                self.assertIn("another tab", case["status"])
                self.assertEqual((case["offered"], case["then"]), ("Set aside", "Set aside"))
                self.assertEqual(case["keptThen"], [page, "Newer in the other tab"])

    def test_a_failed_restore_keeps_both_texts(self):
        result = self.run_set_aside_script("""
            keep(draft(day, "Set aside"));
            const app = tab();
            await app.save("On the page");
            // Only the first write fits, and the server cannot be reached.
            const setItem = localStorage.setItem;
            let writes = 0;
            localStorage.setItem = (...args) => {
              if (++writes > 1) throw new Error("QuotaExceededError");
              setItem(...args);
            };
            server.offline = true;
            app.open();
            await app.use();
            const failed = { kept: kept(), shown: app.shown(), saved: server.entry.entry_text, error: app.error() };
            const reopened = tab("");
            await reopened.controller.openEntry(day);
            const offered = reopened.open();
            // Trying again does not keep the page's text twice.
            await reopened.use();
            const again = kept();
            localStorage.setItem = setItem;
            server.offline = false;
            reopened.open();
            await reopened.use();
            console.log(JSON.stringify({ failed, offered, again, saved: server.entry.entry_text, kept: kept() }));
        """)
        self.assertEqual(result["failed"], {"kept": ["On the page", "Set aside"], "shown": "On the page",
                                            "saved": "On the page", "error": "Offline"})
        self.assertEqual(result["offered"], "Set aside")
        self.assertIn("On the page", result["again"])
        self.assertIn("Set aside", result["again"])
        self.assertEqual(result["saved"], "Set aside")
        self.assertNotIn("Set aside", result["kept"])
        self.assertIn("On the page", result["kept"])

    def test_saving_after_a_failed_restore_never_replaces_or_deletes_newer_writing(self):
        result = self.run_set_aside_script("""
            const results = {};
            for (const text of ["Not saved yet", ""]) {
              server.entry = null;
              storage.clear();
              keep(draft(day, "Set aside"));
              const first = tab();
              await first.save("On the page");
              const second = tab("");
              await second.controller.openEntry(day);
              first.open();
              first.type(text);
              await second.save("Newer in the other tab");
              server.offline = true;
              await first.use();
              const failed = [first.shown(), first.error()];
              server.offline = false;
              // What the rescheduled autosave does.
              await first.controller.flushAutosave();
              const refused = { failed, saved: server.entry?.entry_text, shown: first.shown(), kept: kept(),
                                recovery: localStorage.getItem(key), pending: first.state.tagebuch.pending };
              // The page has seen the newer version now, so it saves normally again.
              await first.save("Typed over the newer text");
              results[text] = { ...refused, then: server.entry.entry_text };
            }
            // Nothing newer was saved: the retry goes through.
            keep(draft(day, "Set aside"));
            const alone = tab();
            await alone.save("On the page");
            alone.open();
            alone.type("Edited");
            server.offline = true;
            await alone.use();
            server.offline = false;
            await alone.controller.flushAutosave();
            const retried = server.entry.entry_text;
            alone.type("");
            await alone.controller.flushAutosave();
            console.log(JSON.stringify({ results, retried, deleted: server.entry === null }));
        """)
        for text, kept in (("Not saved yet", ["Set aside", "Not saved yet"]), ("", ["Set aside"])):
            with self.subTest(text=text):
                case = result["results"][text]
                self.assertEqual(case["failed"], [text, "Offline"])
                self.assertEqual((case["saved"], case["shown"]), ("Newer in the other tab",) * 2)
                self.assertEqual(case["kept"], kept)
                self.assertIsNone(case["recovery"])
                self.assertFalse(case["pending"])
                self.assertEqual(case["then"], "Typed over the newer text")
        self.assertEqual(result["retried"], "Edited")
        self.assertTrue(result["deleted"])

    def test_no_save_or_deletion_replaces_a_version_the_page_has_not_seen(self):
        result = self.run_set_aside_script("""
            const results = {};
            async function start() {
              server.entry = null;
              storage.clear();
              keep(draft(day, "Set aside"));
              const first = tab();
              await first.save("On the page");
              const second = tab("");
              await second.controller.openEntry(day);
              return [first, second];
            }
            const outcome = first => ({ saved: server.entry?.entry_text, shown: first.shown(), kept: kept(),
                                        pending: first.state.tagebuch.pending, status: first.state.tagebuch.status });
            const settle = async () => { for (let i = 0; i < 10; i += 1) await tick(); };
            // The newer version cannot be loaded after the refusal; then the page is edited or cleared.
            for (const text of ["Edited", ""]) {
              const [first, second] = await start();
              await second.save("Newer");
              first.open();
              server.unreadable = true;
              await first.use();
              await first.save(text);
              results[`unreadable:${text}`] = { saved: server.entry?.entry_text };
              server.unreadable = false;
              await first.controller.flushAutosave();
              results[`reload:${text}`] = outcome(first);
            }
            // The Delete button, on a saved page and with unsaved text.
            for (const text of [null, "Unsaved"]) {
              const [first, second] = await start();
              await second.save("Newer");
              if (text) first.type(text);
              first.confirm.listeners.click();
              await settle();
              results[`button:${text}`] = outcome(first);
              if (text) continue;
              first.confirm.listeners.click();
              await settle();
              results.deleted = server.entry === null;
            }
            // A restore or deletion queued behind an autosave that finds the newer version.
            for (const action of ["use", "delete"]) {
              const [first, second] = await start();
              await second.save("Newer");
              first.open();
              first.type("Unsaved");
              void first.controller.saveEntry();
              if (action === "use") await first.use(); else first.confirm.listeners.click();
              await settle();
              results[`queued:${action}`] = outcome(first);
            }
            // The autosave runs while the dialog is open.
            const [first, second] = await start();
            first.type("Unsaved");
            first.open();
            await second.save("Newer");
            await first.controller.flushAutosave();
            results.dialog = { ...outcome(first), open: first.nodes.writingSetAsideDialog.open };
            console.log(JSON.stringify(results));
        """)
        for text in ("Edited", ""):
            self.assertEqual(result[f"unreadable:{text}"]["saved"], "Newer")
        self.assertTrue(result["deleted"])
        self.assertFalse(result["dialog"]["open"])
        for name, texts in (("reload:Edited", {"Edited", "Set aside"}), ("reload:", {"Set aside"}),
                            ("button:null", {"Set aside"}), ("button:Unsaved", {"Unsaved", "Set aside"}),
                            ("queued:use", {"Unsaved", "Set aside"}), ("queued:delete", {"Unsaved", "Set aside"}),
                            ("dialog", {"Unsaved", "Set aside"})):
            with self.subTest(name):
                case = result[name]
                self.assertEqual((case["saved"], case["shown"]), ("Newer", "Newer"))
                self.assertLessEqual(texts, set(case["kept"]))
                self.assertFalse(case["pending"])
                self.assertIn("another tab", case["status"])

    def test_the_pages_own_version_is_not_mistaken_for_another_tabs(self):
        result = self.run_set_aside_script("""
            const results = {};
            const app = tab();
            await app.save("First");
            // The server saves the text (trimmed), but the reply is lost.
            const save = api.saveTagebuchEntry;
            api.saveTagebuchEntry = async payload => {
              await save({ ...payload, entry_text: payload.entry_text.trim() });
              throw new Error("Reply lost");
            };
            await app.save("Second ");
            api.saveTagebuchEntry = save;
            await app.save("Second and third");
            results.lost = [server.entry.entry_text, app.shown(), app.error(), localStorage.getItem(asideKey)];
            // Typing goes on while the requested feedback is saved. Its reply arrives while the
            // refused save looks at the newer version, or before the save.
            for (const early of [true, false]) {
              let reply;
              api.getTagebuchFeedback = () => new Promise(resolve => {
                server.entry = { ...server.entry, corrected_text: "Korrigiert.", updated_at: `v${++server.version}` };
                reply = () => resolve({ raw_response: "Reply", entry: server.entry });
              });
              app.feedbackButton.listeners.click();
              for (let i = 0; i < 5; i += 1) await tick();
              app.type(`Typed on ${early}`);
              const read = api.getTagebuchEntry;
              if (early) {
                api.getTagebuchEntry = async () => { reply(); await tick(); return read(); };
                await app.controller.flushAutosave();
                api.getTagebuchEntry = read;
              }
              reply();
              for (let i = 0; i < 5; i += 1) await tick();
              await app.controller.flushAutosave();
              results[early] = [server.entry.entry_text, app.shown(), localStorage.getItem(asideKey)];
            }
            console.log(JSON.stringify(results));
        """)
        self.assertEqual(result["lost"], ["Second and third", "Second and third", "", None])
        for early in ("true", "false"):
            self.assertEqual(result[early], [f"Typed on {early}", f"Typed on {early}", None])

    def test_typing_right_after_a_newer_version_loads_edits_that_version(self):
        result = self.run_set_aside_script("""
            const app = tab();
            await app.save("On the page");
            server.entry = { ...server.entry, entry_text: "Newer", updated_at: "other tab" };
            app.type("Edits");
            // The refreshed list has not arrived yet.
            let listed;
            api.listTagebuchEntries = () => new Promise(resolve => { listed = () => resolve({ entries: [] }); });
            void app.controller.saveEntry();
            for (let i = 0; i < 5; i += 1) await tick();
            const visible = app.input.value;
            listed();
            console.log(JSON.stringify({ visible, shown: app.shown(), kept: kept() }));
        """)
        self.assertEqual(result, {"visible": "Newer", "shown": "Newer", "kept": ["Edits"]})

    def test_equal_text_alone_does_not_make_a_version_the_pages_own(self):
        result = self.run_set_aside_script("""
            const results = {};
            const settle = async () => { for (let i = 0; i < 10; i += 1) await tick(); };
            const newer = changes => { server.entry = { ...server.entry, ...changes, updated_at: `other ${++server.version}` }; };
            // The same text was sent from the writing opened before this one.
            const ids = ["a", "b"].map(char => `${day}-${char.repeat(16)}`);
            const other = tab(ids[0]);
            await other.save("Hallo!");
            server.entry = { date: day, id: ids[1], entry_text: "Second", updated_at: "v0" };
            await other.controller.openEntry(ids[1]);
            newer({ entry_text: "Hallo!", better_text: "Besser." });
            other.confirm.listeners.click();
            await settle();
            results.attempt = server.entry?.entry_text;
            // Another tab saved pasted feedback while this page's AI feedback is pending.
            server.entry = null;
            storage.clear();
            const asking = tab();
            await asking.save("Text");
            api.getTagebuchFeedback = () => new Promise(() => {});
            asking.feedbackButton.listeners.click();
            await settle();
            newer({ corrected_text: "Pasted" });
            await asking.save("Text, edited");
            results.feedback = [server.entry.corrected_text, server.entry.entry_text, kept()];
            // Another tab added a tag.
            server.entry = null;
            storage.clear();
            const topic = { title: "Letter", task: "", english: "", level: "", tags: ["home"] };
            const tagged = tab();
            tagged.state.tagebuch.topic = topic;
            await tagged.save("Text");
            newer({ topic: { ...topic, tags: ["home", "exam"] } });
            await tagged.save("Text, edited");
            results.tags = [server.entry.topic.tags, server.entry.entry_text, tagged.state.tagebuch.topic.tags, kept()];
            // Using the kept version brings back its own tags and keeps the others with the page's text.
            tagged.open();
            await tagged.use();
            results.swapped = [server.entry.entry_text, server.entry.topic.tags, tagged.state.tagebuch.topic.tags,
                               JSON.parse(localStorage.getItem(asideKey)).map(item => item.topic.tags)];
            console.log(JSON.stringify(results));
        """)
        self.assertEqual(result["attempt"], "Hallo!")
        self.assertEqual(result["feedback"], ["Pasted", "Text", ["Text, edited"]])
        self.assertEqual(result["tags"], [["home", "exam"], "Text", ["home", "exam"], ["Text, edited"]])
        self.assertEqual(result["swapped"], ["Text, edited", ["home"], ["home"], [["home", "exam"]]])

    def test_a_damaged_part_of_the_recovery_copy_does_not_lock_the_editor(self):
        result = self.run_set_aside_script("""
            const results = [];
            const good = { ...draft(day, "Unsaved"), base_updated_at: "older" };
            for (const damaged of [{ ...good, sent: { ...draft(day, ""), entry_text: 42 } }, { ...good, sent: 7 },
                                   { ...good, topic: { title: "Letter", tags: 42 } }]) {
              storage.clear();
              server.entry = { ...draft(day, "Saved"), updated_at: "v1" };
              localStorage.setItem(key, JSON.stringify(damaged));
              const app = tab("");
              await app.controller.refreshEntries();
              await app.controller.openEntry(day);
              results.push([app.shown(), app.state.tagebuch.pending, localStorage.getItem(asideKey) ? kept() : null]);
            }
            console.log(JSON.stringify(results));
        """)
        self.assertEqual(result, [["Saved", False, ["Unsaved"]], ["Saved", False, ["Unsaved"]], ["Saved", False, None]])

    def test_the_text_kept_by_a_swap_is_the_newest_and_the_list_stays_short(self):
        result = self.run_set_aside_script("""
            const others = ["1", "2", "3", "4"].map(text => draft("2026-09-09", text));
            keep(draft(day, "Oldest"), ...others);
            const app = tab();
            await app.save("On the page");
            const failed = [];
            for (const text of ["First try", "Second try", "Third try"]) {
              app.open();
              app.type(text);
              server.offline = true;
              await app.use();
              failed.push(kept());
            }
            server.offline = false;
            app.open();
            await app.use();
            console.log(JSON.stringify({ failed, used: app.shown(), kept: kept() }));
        """)
        self.assertEqual(result["failed"], [["1", "2", "3", "4", f"{n} try", "Oldest"] for n in ("First", "Second", "Third")])
        self.assertEqual(result["used"], "Oldest")
        self.assertEqual(result["kept"], ["1", "2", "3", "4", "Third try"])

    def test_a_damaged_set_aside_draft_is_skipped_but_kept(self):
        result = self.run_set_aside_script("""
            keep(draft(day, "Good"), { ...draft(day, "Damaged"), better_text: 42 }, null, { ...draft(day, "Bad ID"), id: 7 });
            const app = tab();
            await app.save("On the page");
            const offered = app.open();
            await app.use();
            console.log(JSON.stringify({ offered, shown: app.shown(), error: app.error(),
                                         kept: JSON.parse(localStorage.getItem(asideKey)).map(item => item?.entry_text) }));
        """)
        self.assertEqual((result["offered"], result["shown"], result["error"]), ("Good", "Good", ""))
        self.assertEqual(result["kept"], ["Damaged", None, "Bad ID", "On the page"])

    def test_a_draft_of_a_writing_deleted_since_opens_and_saves_the_same_attempt(self):
        result = self.run_persistence_script("""
            const id = "2026-09-10-0123456789abcdef";
            localStorage.setItem(key, JSON.stringify({ date: "2026-09-10", id, entry_text: "Unsaved", corrected_text: "",
              better_text: "", notes_markdown: "", raw_response: "", base_updated_at: "2026-09-10T10:00:00Z", sent: null }));
            const saved = [];
            const app = make({ async listTagebuchEntries() { return { entries: [] }; },
                               async getTagebuchEntry() { return { entry: null }; },
                               async saveTagebuchEntry(payload) { saved.push(payload); return { entry: payload }; } }, "");
            await app.controller.refreshEntries();
            const shown = app.state.tagebuch.draft.entryText;
            await app.controller.flushAutosave();
            console.log(JSON.stringify({ shown, saved: saved.map(entry => [entry.id, entry.entry_text]) }));
        """)
        self.assertEqual(result["shown"], "Unsaved")
        self.assertEqual(result["saved"], [["2026-09-10-0123456789abcdef", "Unsaved"]])

    def test_text_typed_right_after_a_recovery_survives_a_closed_tab(self):
        result = self.run_persistence_script("""
            const saved = { date: "2026-09-10", entry_text: "Saved", updated_at: "2026-09-10T10:00:00Z" };
            const first = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                 async listTagebuchEntries() { return { entries: [] }; } });
            first.state.tagebuch.draft.updatedAt = saved.updated_at;
            first.type("Recovered draft");
            first.state.tagebuch.selectedDate = "";
            const api = { async listTagebuchEntries() { return { entries: [] }; },
                          async getTagebuchEntry() { return { entry: saved }; },
                          saveTagebuchEntry() { return new Promise(() => {}); } };
            // Recovered, then typed in before its save goes out, and the tab closes.
            const second = make(api, "");
            await second.controller.refreshEntries();
            second.type("Recovered draft, and more");
            second.state.tagebuch.selectedDate = "";
            const third = make(api, "");
            await third.controller.refreshEntries();
            console.log(JSON.stringify({ shown: third.state.tagebuch.draft.entryText }));
        """)
        self.assertEqual(result["shown"], "Recovered draft, and more")

    def test_a_draft_that_cannot_be_set_aside_is_kept_and_not_reopened_each_visit(self):
        result = self.run_persistence_script("""
            const { TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY: asideKey } = await import("./static/js/preferences.js");
            const first = make({ saveTagebuchEntry() { return new Promise(() => {}); },
                                 async listTagebuchEntries() { return { entries: [] }; } });
            first.state.tagebuch.draft.updatedAt = "2026-09-10T10:00:00Z";
            first.type("Old draft");
            first.state.tagebuch.selectedDate = "";
            const setItem = localStorage.setItem;
            localStorage.setItem = (k, v) => { if (k === asideKey) throw new Error("QuotaExceededError"); setItem(k, v); };
            let opened = 0;
            const reopened = make({
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { opened += 1; return { entry: { date: "2026-09-10", entry_text: "Newer",
                                                                         updated_at: "2026-09-10T11:00:00Z" } }; },
            }, "");
            await reopened.controller.refreshEntries();
            reopened.state.tagebuch.selectedDate = "";
            await reopened.controller.refreshEntries();
            console.log(JSON.stringify({ opened, shown: reopened.state.tagebuch.draft.entryText,
                                         pending: JSON.parse(localStorage.getItem(key)).entry_text }));
        """)
        self.assertEqual(result["opened"], 1)
        self.assertEqual(result["shown"], "Newer")
        self.assertEqual(result["pending"], "Old draft")

    def test_text_restored_after_clearing_survives_a_closed_tab(self):
        result = self.run_persistence_script("""
            const deleted = [];
            const first = make({
              async saveTagebuchEntry(payload) { return { entry: { ...payload, updated_at: "2026-09-10T10:00:00Z" } }; },
              async deleteTagebuchEntry(date) { deleted.push(date); },
              async listTagebuchEntries() { return { entries: [] }; },
            });
            first.type("Wichtiger Text");
            await first.controller.flushAutosave();
            first.type("");
            await first.controller.flushAutosave();
            // Undo brings the text back; the tab closes before that is saved.
            first.type("Wichtiger Text");
            first.state.tagebuch.selectedDate = "";
            const saved = [];
            const reopened = make({
              async listTagebuchEntries() { return { entries: [] }; },
              async getTagebuchEntry() { return { entry: null }; },
              async saveTagebuchEntry(payload) { saved.push(payload.entry_text); return { entry: payload }; },
            }, "");
            await reopened.controller.refreshEntries();
            await reopened.controller.flushAutosave();
            console.log(JSON.stringify({ deleted, shown: reopened.state.tagebuch.draft.entryText, saved }));
        """)
        self.assertEqual(result["deleted"], ["2026-09-10"])
        self.assertEqual(result["shown"], "Wichtiger Text")
        self.assertEqual(result["saved"], ["Wichtiger Text"])

    def test_clearing_new_entry_deletes_it_after_list_refresh_failure(self):
        result = self.run_persistence_script("""
            const deletes = [];
            let persisted;
            const app = make({
              async saveTagebuchEntry(payload) { persisted = payload; },
              async listTagebuchEntries() { throw new Error("List offline"); },
              async deleteTagebuchEntry(date) { deletes.push(date); persisted = null; },
            });
            app.type("New entry");
            await app.controller.flushAutosave();
            const list = app.state.tagebuch.entries;
            app.type("");
            await app.controller.flushAutosave();
            console.log(JSON.stringify({ list, deletes, persisted }));
        """)
        self.assertEqual(result["list"], [])
        self.assertEqual(result["deletes"], ["2026-09-10"])
        self.assertIsNone(result["persisted"])

    def test_deleting_during_speech_never_opens_the_deleted_audio(self):
        result = self.run_persistence_script("""
            const results = [];
            for (const blockSave of [false, true]) {
              let release;
              const opened = [], deleted = [], speech = [];
              const app = make({
                saveTagebuchEntry() { return new Promise(resolve => { release = resolve; }); },
                createTagebuchSpeech(payload) {
                  speech.push(payload);
                  return new Promise(resolve => { release = () => resolve({ slug: "deleted-audio" }); });
                },
                async deleteTagebuchEntry(date) { deleted.push(date); },
                async listTagebuchEntries() { return { entries: [] }; },
                async getTagebuchEntry() { return { entry: null }; },
              }, "2026-09-10", item => { opened.push(item); });
              if (blockSave) app.type("Pending save");
              const speaking = app.controller.startSpeech("thorsten-medium");
              await tick();
              app.confirm.listeners.click();
              await tick();
              release();
              await speaking;
              await tick();
              results.push({ opened, deleted, speech, error: app.state.tagebuch.error });
            }
            console.log(JSON.stringify(results));
        """)
        for case in result:
            self.assertEqual(case["opened"], [])
            self.assertEqual(case["deleted"], ["2026-09-10"])
            self.assertEqual(case["error"], "")
        self.assertEqual(len(result[0]["speech"]), 1)
        self.assertEqual(result[1]["speech"], [])

    def test_prompt_pins_both_headings_and_carries_the_entry(self):
        result = self.run_node_script(
            """
                const { buildTagebuchPrompt } = await import("./static/js/tagebuch/journal.js");
                const prompt = buildTagebuchPrompt("  Heute war es draußen sehr schön.  ");
                console.log(JSON.stringify({
                  prompt,
                  empty: buildTagebuchPrompt("   "),
                }));
            """
        )

        self.assertIn("## Korrigierter Text", result["prompt"])
        self.assertIn("## Bessere Version", result["prompt"])
        self.assertIn("## Anmerkungen", result["prompt"])
        self.assertLess(result["prompt"].index("## Korrigierter Text"), result["prompt"].index("## Bessere Version"))
        self.assertLess(result["prompt"].index("## Bessere Version"), result["prompt"].index("## Anmerkungen"))
        # A flawless entry still gets all three sections.
        self.assertIn("Always include all three headings, even if the entry has no mistakes", result["prompt"])
        self.assertIn("If there are no mistakes, repeat my entry here unchanged.", result["prompt"])
        self.assertIn("- Keine Fehler.", result["prompt"])
        self.assertIn("Heute war es draußen sehr schön.", result["prompt"])
        self.assertNotIn("  Heute", result["prompt"])
        self.assertEqual(result["empty"], "")

    def test_correction_parser_splits_the_two_sections(self):
        result = self.run_node_script(
            """
                const { tagebuchCorrectionFromMarkdown } = await import("./static/js/tagebuch/journal.js");

                const wellFormed = tagebuchCorrectionFromMarkdown([
                  "## Korrigierter Text",
                  "",
                  "Heute war es draußen sehr schön.",
                  "",
                  "## Anmerkungen",
                  "",
                  "- \\"war es\\" -> \\"war es\\": word order after an adverb.",
                ].join("\\n"));

                const noHeadings = tagebuchCorrectionFromMarkdown("Alles gut, keine Fehler.");
                const onlyCorrected = tagebuchCorrectionFromMarkdown(
                  "### korrigierter text ###\\nHeute war es schön.",
                );
                const blank = tagebuchCorrectionFromMarkdown("   ");
                const subHeadings = tagebuchCorrectionFromMarkdown([
                  "## Korrigierter Text",
                  "Heute war es schön.",
                  "## Anmerkungen",
                  "### Grammatik",
                  "- Kasus.",
                  "### Wortschatz",
                  "- Wortwahl.",
                ].join("\\n"));

                console.log(JSON.stringify({ wellFormed, noHeadings, onlyCorrected, blank, subHeadings }));
            """
        )

        self.assertEqual(result["wellFormed"]["correctedText"], "Heute war es draußen sehr schön.")
        self.assertIn("word order", result["wellFormed"]["notesMarkdown"])
        self.assertTrue(result["wellFormed"]["matchedHeadings"])

        self.assertEqual(result["noHeadings"]["correctedText"], "")
        self.assertEqual(result["noHeadings"]["notesMarkdown"], "Alles gut, keine Fehler.")
        self.assertFalse(result["noHeadings"]["matchedHeadings"])

        self.assertEqual(result["onlyCorrected"]["correctedText"], "Heute war es schön.")
        self.assertEqual(result["onlyCorrected"]["notesMarkdown"], "")
        self.assertFalse(result["onlyCorrected"]["matchedHeadings"])

        self.assertEqual(
            result["blank"],
            {"correctedText": "", "betterText": "", "notesMarkdown": "", "matchedHeadings": False},
        )

        # Sub-headings inside a section belong to it.
        self.assertEqual(result["subHeadings"]["correctedText"], "Heute war es schön.")
        self.assertEqual(
            result["subHeadings"]["notesMarkdown"],
            "### Grammatik\n- Kasus.\n### Wortschatz\n- Wortwahl.",
        )
        self.assertTrue(result["subHeadings"]["matchedHeadings"])

    def test_server_and_editor_split_feedback_the_same_way(self):
        # The server saves feedback that arrives after you leave; the editor shows it.
        from sprechly.tagebuch import feedback_fields

        replies = [
            "## Korrigierter Text\nA.\n## Bessere Version\nB.\n## Anmerkungen\n- C.",
            "## Korrigierter Text\nA.\n### Grammatik\n- C.",
            "# KORRIGIERTER TEXT #\nA.\n## Anmerkungen\n- C.\n## Korrigierter Text\nX.\n## Bessere Version\nB.",
            "Alles gut, keine Fehler.",
            "Intro\n## Anmerkungen\n- C.",
        ]
        result = self.run_node_script(
            "const { tagebuchCorrectionFromMarkdown } = await import('./static/js/tagebuch/journal.js');"
            f"console.log(JSON.stringify({json.dumps(replies)}.map(tagebuchCorrectionFromMarkdown)));"
        )
        for reply, editor in zip(replies, result):
            with self.subTest(reply=reply):
                server = feedback_fields(reply)
                self.assertEqual(
                    [server["corrected_text"], server["better_text"], server["notes_markdown"]],
                    [editor["correctedText"], editor["betterText"], editor["notesMarkdown"]],
                )

    def test_correction_parser_splits_out_the_better_version(self):
        result = self.run_node_script(
            """
                const { tagebuchCorrectionFromMarkdown } = await import("./static/js/tagebuch/journal.js");

                const withBetter = tagebuchCorrectionFromMarkdown([
                  "## Korrigierter Text",
                  "Ich habe gekocht, dann habe ich gegessen.",
                  "## Bessere Version",
                  "Nachdem ich gekocht hatte, habe ich gegessen.",
                  "## Anmerkungen",
                  "- Gut.",
                ].join("\\n"));
                const withoutBetter = tagebuchCorrectionFromMarkdown(
                  "## Korrigierter Text\\nHeute war es schön.\\n## Anmerkungen\\n- Gut.",
                );
                const noHeadings = tagebuchCorrectionFromMarkdown("Alles gut.");
                const flawless = tagebuchCorrectionFromMarkdown([
                  "## Korrigierter Text",
                  "Heute war es schön.",
                  "## Bessere Version",
                  "Heute war ein wunderschöner Tag.",
                ].join("\\n"));

                console.log(JSON.stringify({ withBetter, withoutBetter, noHeadings, flawless }));
            """
        )

        self.assertEqual(result["withBetter"]["correctedText"], "Ich habe gekocht, dann habe ich gegessen.")
        self.assertEqual(result["withBetter"]["betterText"], "Nachdem ich gekocht hatte, habe ich gegessen.")
        self.assertEqual(result["withBetter"]["notesMarkdown"], "- Gut.")
        self.assertTrue(result["withBetter"]["matchedHeadings"])

        # A reply from before the better version was asked for is still whole.
        self.assertEqual(result["withoutBetter"]["betterText"], "")
        self.assertTrue(result["withoutBetter"]["matchedHeadings"])

        self.assertEqual(result["noHeadings"]["betterText"], "")

        # A flawless entry may come back without notes; that is not a
        # malformed reply.
        self.assertEqual(result["flawless"]["correctedText"], "Heute war es schön.")
        self.assertEqual(result["flawless"]["betterText"], "Heute war ein wunderschöner Tag.")
        self.assertEqual(result["flawless"]["notesMarkdown"], "")
        self.assertTrue(result["flawless"]["matchedHeadings"])

    def test_the_better_version_opens_in_speech_mode_with_a_local_voice(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.attributes = {};
                    this.children = [];
                    this.dataset = {};
                    this.textContent = "";
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                  removeAttribute(name) { delete this.attributes[name]; }
                  append(...nodes) { this.children.push(...nodes); }
                  replaceChildren(...nodes) { this.children = nodes; }
                  focus() { globalThis.focused = this; }
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() { super(); this.disabled = false; }
                  querySelector() { return null; }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController, tagebuchVoiceLabel } = await import("./static/js/tagebuch/journal.js");

                const tagebuchSpeakButton = new HTMLButtonElement();
                const tagebuchSpeakVoiceMenu = new HTMLElement();
                const tagebuchVoiceDialog = {
                  open: false,
                  showModal() { this.open = true; },
                  close() { this.open = false; },
                };
                const listedVoices = () => tagebuchSpeakVoiceMenu.children
                  .filter((node) => node.className === "tagebuch-voice-row")
                  .map((node) => node.children[1].dataset.voice);
                const listedGroups = () => tagebuchSpeakVoiceMenu.children
                  .filter((node) => node.className === "tagebuch-voice-group")
                  .map((node) => [node.children[0], node.children[1].textContent]);
                let savedItem = null;
                const root = {
                  createElement(tag) { return tag === "button" ? new HTMLButtonElement() : new HTMLElement(); },
                };

                let voices = [];
                let createFails = false;
                const createCalls = [];
                const opened = [];
                const state = {
                  activeTab: "tagebuch",
                  tagebuch: {
                    needsRefresh: false,
                    entries: [{ date: "2026-09-26", speech_voice: "" }],
                    selectedDate: "2026-09-26",
                    face: "write",
                    reviewVersion: "corrected",
                    draft: {
                      entryText: "Ich habe gekocht, dann habe ich gegessen.",
                      rawResponse: "",
                      correctedText: "Ich habe gekocht, dann habe ich gegessen.",
                      betterText: "Nachdem ich gekocht hatte, habe ich gegessen.",
                      notesMarkdown: "- Keine Fehler.",
                    },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {
                    async findTagebuchSpeech() { return { item: savedItem }; },
                    async listTagebuchSpeechVoices() { return { voices }; },
                    async createTagebuchSpeech(payload) {
                      createCalls.push(payload);
                      if (createFails) {
                        throw new Error("Piper failed.");
                      }
                      return { slug: "tagebuch-2026-09-26" };
                    },
                  },
                  refs: { tagebuchSpeakButton, tagebuchSpeakVoiceMenu, tagebuchVoiceDialog },
                  root,
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                  async openInSpeechMode(item) { opened.push(item.slug); },
                });

                controller.renderPanel();
                const onCorrected = tagebuchSpeakButton.hidden;
                controller.setReviewVersion("better");
                const onBetter = tagebuchSpeakButton.hidden;
                const titleWithoutAudio = tagebuchSpeakButton.title;

                voices = [];
                await controller.speakBetterVersion();
                const none = { error: state.tagebuch.error, calls: createCalls.length };

                state.tagebuch.error = "";
                voices = ["thorsten-medium"];
                await controller.speakBetterVersion();
                const one = {
                  call: createCalls.at(-1),
                  opened: [...opened],
                  speaking: state.tagebuch.speaking,
                  titles: [titleWithoutAudio, tagebuchSpeakButton.title],
                  menuHidden: !tagebuchVoiceDialog.open,
                };

                voices = ["thorsten-low", "thorsten-high"];
                await controller.speakBetterVersion();
                const menu = {
                  hidden: !tagebuchVoiceDialog.open,
                  items: listedVoices(),
                  callsBeforePick: createCalls.length,
                };
                await controller.startSpeech("thorsten-high");
                const picked = {
                  call: createCalls.at(-1),
                  menuHidden: !tagebuchVoiceDialog.open,
                };

                // Audio already made for this text opens without asking.
                savedItem = { slug: "saved-audio" };
                const callsBeforeSaved = createCalls.length;
                await controller.speakBetterVersion();
                const saved = {
                  opened: opened.at(-1), dialog: tagebuchVoiceDialog.open, calls: createCalls.length - callsBeforeSaved,
                };
                savedItem = null;

                createFails = true;
                voices = ["thorsten-medium"];
                await controller.speakBetterVersion();
                const failed = {
                  error: state.tagebuch.error,
                  speaking: state.tagebuch.speaking,
                  disabled: tagebuchSpeakButton.disabled,
                  opened: opened.length,
                };

                createFails = false;
                const callsBeforePaid = createCalls.length;
                const paidMenu = async (serverStatus) => {
                  state.serverStatus = serverStatus;
                  await controller.speakBetterVersion();
                  const hidden = !tagebuchVoiceDialog.open;
                  const items = hidden ? [] : listedVoices();
                  const groups = hidden ? [] : listedGroups();
                  tagebuchVoiceDialog.close();
                  return { items, groups, hidden };
                };
                const key = { api_key_present: true, voice_options: ["shimmer"] };
                const paid = await paidMenu(key);
                voices = [];
                const onlyPaid = await paidMenu(key);
                // Without a usable menu, paid audio must not start either.
                tagebuchVoiceDialog.showModal = undefined;
                await controller.speakBetterVersion();
                const noMenuError = state.tagebuch.error;
                state.tagebuch.error = "";
                const paidCalls = createCalls.length - callsBeforePaid;
                const rejected = await paidMenu({ ...key, api_key_rejected: true });

                console.log(JSON.stringify({
                  onCorrected, onBetter, none, one, menu, picked, saved, failed, paid, onlyPaid, paidCalls, rejected, noMenuError,
                  label: tagebuchVoiceLabel("thorsten-medium"),
                }));
            """
        )

        self.assertTrue(result["onCorrected"])
        self.assertFalse(result["onBetter"])

        self.assertIn("No local voice is installed", result["none"]["error"])
        self.assertEqual(result["none"]["calls"], 0)

        # One voice installed: no menu, straight into speech mode.
        self.assertEqual(
            result["one"]["call"],
            {
                "date": "2026-09-26",
                "text": "Nachdem ich gekocht hatte, habe ich gegessen.",
                "voice": "thorsten-medium",
            },
        )
        self.assertEqual(result["one"]["opened"], ["tagebuch-2026-09-26"])
        self.assertFalse(result["one"]["speaking"])
        self.assertEqual(
            result["one"]["titles"],
            ["Practice in Speech mode", "Practice in Speech mode (audio with Thorsten Medium)"],
        )
        self.assertTrue(result["one"]["menuHidden"])

        # Several installed: a menu asks first.
        self.assertFalse(result["menu"]["hidden"])
        self.assertEqual(result["menu"]["items"], ["thorsten-low", "thorsten-high"])
        self.assertEqual(result["menu"]["callsBeforePick"], 1)
        self.assertEqual(result["picked"]["call"]["voice"], "thorsten-high")
        self.assertTrue(result["picked"]["menuHidden"])
        self.assertEqual(result["saved"], {"opened": "saved-audio", "dialog": False, "calls": 0})

        # OpenAI voices join the menu, and paid audio never starts without a pick.
        self.assertEqual(result["paid"], {
            "items": ["thorsten-medium", "shimmer"],
            "groups": [["Local TTS", "Free"], ["OpenAI TTS", "Paid API key"]],
            "hidden": False,
        })
        self.assertEqual(
            result["onlyPaid"], {"items": ["shimmer"], "groups": [["OpenAI TTS", "Paid API key"]], "hidden": False},
        )
        self.assertEqual(result["paidCalls"], 0)
        self.assertIn("Could not open the voice window", result["noMenuError"])
        self.assertTrue(result["rejected"]["hidden"])

        self.assertEqual(result["failed"]["error"], "Piper failed.")
        self.assertFalse(result["failed"]["speaking"])
        self.assertFalse(result["failed"]["disabled"])
        self.assertEqual(result["failed"]["opened"], 3)

        self.assertEqual(result["label"], "Thorsten Medium")

    def test_deleting_a_day_reports_it_so_its_audio_can_be_closed(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const deletedCalls = [];
                const reported = [];
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [{ date: "2026-09-26", preview: "Gut", word_count: 1 }],
                    selectedDate: "2026-09-26",
                    draft: { entryText: "", rawResponse: "", correctedText: "", betterText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {
                    async listTagebuchEntries() { return { entries: [] }; },
                    async deleteTagebuchEntry(date) { deletedCalls.push(date); return { ok: true }; },
                    async saveTagebuchEntry() { throw new Error("should not save"); },
                  },
                  refs: {},
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                  onEntryDeleted(date) { reported.push(date); },
                });

                await controller.saveEntry();
                console.log(JSON.stringify({ deletedCalls, reported }));
            """
        )

        self.assertEqual(result["deletedCalls"], ["2026-09-26"])
        self.assertEqual(result["reported"], ["2026-09-26"])

    def test_topic_details_fold_for_feedback_and_stay_open_when_requested(self):
        result = self.run_persistence_script("""
            const brief = new HTMLElement();
            const toggle = new HTMLButtonElement();
            toggle.setAttribute = (name, value) => { toggle[name] = value; };
            const app = make({
              async getTagebuchEntry(date) {
                return {entry: {date, entry_text: "Gut.", corrected_text: date.endsWith("10") ? "Gut." : ""}};
              },
              async listTagebuchEntries() { return {entries: []}; },
              async saveTagebuchEntry() {},
            }, "", undefined, {writingBrief: brief, writingDetailsToggle: toggle});
            const {controller} = app;
            await controller.openEntry("2026-09-10");
            const reviewed = brief.hidden;
            toggle.listeners.click();
            controller.setReviewVersion("corrected");
            const reopened = [brief.hidden, toggle["aria-expanded"]];
            await controller.openEntry("2026-09-11");
            const draft = brief.hidden;
            app.state.tagebuch.draft.rawResponse = "## Korrigierter Text\\nGut.\\n## Anmerkungen\\n- Gut.";
            controller.applyPastedResponse();
            await controller.flushAutosave();
            console.log(JSON.stringify({ reviewed, reopened, draft, applied: [brief.hidden, toggle["aria-expanded"]] }));
        """)
        self.assertEqual(result, {"reviewed": True, "reopened": [False, "true"], "draft": False,
                                  "applied": [True, "false"]})

    def test_a_corrected_day_opens_on_its_correction(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const entries = {
                  "2026-09-26": {
                    date: "2026-09-26",
                    entry_text: "Gut.",
                    corrected_text: "Gut.",
                    better_text: "Sehr gut.",
                    notes_markdown: "- Keine Fehler.",
                  },
                  "2026-09-01": {
                    date: "2026-09-01",
                    entry_text: "Alt.",
                    better_text: "Sehr alt.",
                    notes_markdown: "- Keine Fehler.",
                  },
                };
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "",
                    reviewVersion: "corrected",
                    draft: { entryText: "", rawResponse: "", correctedText: "", betterText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {
                    async listTagebuchEntries() { return { entries: [] }; },
                    async getTagebuchEntry(date) { return { entry: entries[date] || null }; },
                  },
                  refs: {},
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });

                await controller.openEntry("2026-09-26");
                const withBetter = state.tagebuch.reviewVersion;
                controller.setReviewVersion("corrected");
                await controller.openEntry("2026-09-01");
                const withoutCorrected = state.tagebuch.reviewVersion;
                await controller.openEntry("2026-09-26");
                const backAgain = state.tagebuch.reviewVersion;

                state.tagebuch.draft.rawResponse = "## Korrigierter Text\\nA.\\n## Bessere Version\\nB.\\n## Anmerkungen\\n- C.";
                controller.setReviewVersion("better");
                controller.applyPastedResponse();
                const afterFeedback = state.tagebuch.reviewVersion;

                console.log(JSON.stringify({ withBetter, withoutCorrected, backAgain, afterFeedback }));
            """
        )

        self.assertEqual(result["withBetter"], "corrected")
        self.assertEqual(result["withoutCorrected"], "better")
        self.assertEqual(result["backAgain"], "corrected")
        self.assertEqual(result["afterFeedback"], "corrected")

    def test_corrections_are_marked_and_linked_to_their_remarks(self):
        result = self.run_node_script(
            """
            const { correctionMarks } = await import("./static/js/tagebuch/corrections.js");
            const marks = (entry, corrected, remarks) => correctionMarks(entry, corrected, remarks)
              .map((mark) => [corrected.slice(mark.start, mark.end), mark.remarks]);
            const dative = (entry) => marks(entry, "Ich helfe dem Mann. Ich sehe ihn mit dem Hund.",
              ["„den“ → „dem“: after mit", "„der“ → „dem“: after helfen"]);
            const dog = "„mit der Hund“ → „mit dem Hund“";
            const twice = (remarks) => marks("Ich gehe mit der Hund. Ich esse mit der Hund.",
              "Ich gehe mit dem Hund. Ich esse mit dem Hund.", remarks);
            const closing = (ending) => marks("Viele Grüße" + ending, "Viele Grüße", ["„Viele Grüße.“ → „Viele Grüße“"]);
            const long = (count) => marks("gut ".repeat(count - 1) + "alt", "gut ".repeat(count - 1) + "neu", []);
            console.log(JSON.stringify({
              reversed: dative("Ich helfe der Mann. Ich sehe ihn mit den Hund."),
              partlyFixed: dative("Ich helfe dem Mann. Ich sehe ihn mit den Hund."),
              fixed: dative("Ich helfe dem Mann. Ich sehe ihn mit dem Hund."),
              shortPair: marks("Mit der Mann. Mit der Hund.", "Mit dem Mann. Mit dem Hund.", ["„der“ → „dem“"]),
              shared: twice([dog]),
              separate: twice([dog + ": first", "Unrelated.", dog + ": second"]),
              mixed: marks("Mit der Mann. Mit den Hund. Mit der Bus.", "Mit dem Mann. Mit dem Hund. Mit dem Bus.",
                ["„der“ → „dem“", "„den“ → „dem“"]),
              punctuation: [".", "!", " Tom", ""].map(closing),
              signature: marks("Viele Grüße.\\nTom", "Viele Grüße\\nThomas", ["„Viele Grüße.“ → „Viele Grüße“"]),
              replaced: marks("Viele Grüße.", "Viele Grüße!", ["„Viele Grüße.“ → „Viele Grüße“"]),
              limit: [long(1022), long(1023), long(1024), long(65536)],
              linked: marks("Ich fahre mit das Fahrrad and singe.", "Ich fahre mit dem Fahrrad und singe.",
                ["„mit das Fahrrad“ → „mit dem Fahrrad“: Dative.", "Umfang: too short."]),
              // "dem Hund" occurs twice; only the second one was corrected.
              repeated: correctionMarks("Mit dem Hund. Von der Hund.", "Mit dem Hund. Von dem Hund.",
                ['"der Hund" -> "dem Hund"']).map((mark) => mark.start),
              removed: marks("Ich gebe an Ihnen das.", "Ich gebe Ihnen das.", ["„an Ihnen“ → „Ihnen“"]),
              split: marks("Ich lade Ihnen heute ein.", "Ich lade Sie heute ein.", ["„lade Ihnen ein“ → „lade Sie … ein“"]),
              nested: marks("Halo gute Tag", "Hallo guten Tag",
                ["„Halo gute Tag“ → „Hallo guten Tag“", "„Halo“ → „Hallo“"]),
              plain: marks("Halo du", "Hallo du", ["**Halo** → Hallo — spelling"]),
              loose: ["mit das Fahrrad → mit dem Fahrrad - Dative", "mit das Fahrrad → mit dem Fahrrad, dative case",
                "„mit das Fahrrad“ ⇒ „mit dem Fahrrad“", "'mit das Fahrrad' should be 'mit dem Fahrrad'",
                // The correction is not in the text, but the learner's phrase is.
                "„mit das Fahrrad“ → „mit dem Rad“", "Use the dative after mit."]
                .map((remark) => marks("Ich fahre mit das Fahrrad.", "Ich fahre mit dem Fahrrad.", [remark])),
              removedLoose: marks("Ich gebe an Ihnen das.", "Ich gebe Ihnen das.", ["„an Ihnen“ → „dir“"]),
              rewritten: marks("Ich fahre mit das Rad zur Arbeit.", "Zur Arbeit nehme ich immer gern den Bus.",
                ["„mit das Rad“ → „mit dem Rad“"]).flatMap(([, remarks]) => remarks),
              same: marks("Gut.", "Gut.", ["Keine Fehler."]),
              noEntry: marks("", "Gut.", []),
            }));
            """
        )
        self.assertEqual(result, {
            "reversed": [["dem", [1]], ["dem", [0]]],
            "partlyFixed": [["dem", [0]]],
            "fixed": [],
            "shortPair": [["dem", [0]], ["dem", [0]]],
            "shared": [["mit dem Hund", [0]], ["mit dem Hund", [0]]],
            "separate": [["mit dem Hund", [0]], ["mit dem Hund", [2]]],
            "mixed": [["dem", [0]], ["dem", [1]], ["dem", [0]]],
            "punctuation": [[["Viele Grüße", [0]]], [], [], []],
            "signature": [["Viele Grüße", [0]], ["Thomas", []]],
            "replaced": [["!", []]],
            "limit": [[["neu", []]], [["neu", []]], [], []],
            "linked": [["mit dem Fahrrad", [0]], ["und", []]],
            "repeated": [18],
            "removed": [["Ihnen", [0]]],
            "split": [["lade Sie", [0]], ["ein", [0]]],
            "nested": [["Hallo", [1, 0]], ["guten Tag", [0]]],
            "plain": [["Hallo", [0]]],
            "loose": [[["mit dem Fahrrad", [0]]]] * 4 + [[["dem", [0]]], [["dem", []]]],
            "removedLoose": [["Ihnen", [0]]],
            "rewritten": [],
            "same": [],
            "noEntry": [],
        })

    def test_remark_keyboard_navigation_and_markings_toggle(self):
        result = self.run_persistence_script("""
            globalThis.window = { localStorage };
            let focused;
            class Box extends HTMLElement {
              ownerDocument = doc;
              dataset = {};
              classList = { add() {}, remove() {} };
              setAttribute(name, value) { this[name] = value; }
              focus() { focused = this; }
              scrollIntoView() {}
              append() {}
              matches(selector) { return selector === (this.dataset.remark ? "[data-remark]" : "[data-remarks]"); }
              querySelector(selector) { return this.querySelectorAll(selector)[0]; }
              querySelectorAll(selector) {
                if (selector === "li:not(li li)") return [this.item];
                if (selector === '[data-remark="0"]' && this.item?.dataset.remark) return [this.item];
                if (selector === '[data-remarks~="0"]' && this.mark?.dataset.remarks) return [this.mark];
                return [];
              }
            }
            const doc = {
              createElement: () => new Box(),
              createTreeWalker(box) {
                const node = { data: box.text, splitText: () => node, replaceWith(mark) { box.mark = mark; } };
                return { nextNode() { if (this.currentNode) return false; return this.currentNode = node; } };
              },
            };
            const text = new Box(), notes = new Box(), pane = new Box(), button = new Box();
            const state = { tagebuch: { entries: [], selectedDate: "2026-09-10", draft: {
              entryText: "Halo", correctedText: "Hallo", betterText: "Guten Tag",
              notesMarkdown: "„Halo“ → „Hallo“", rawResponse: "",
            } } };
            const controller = createTagebuchController({
              state, root: { getElementById: id => id === "writingMarkingsButton" ? button : null },
              refs: { tagebuchCorrectedPreview: text, tagebuchNotesPreview: notes, tagebuchNotesPane: pane },
              renderMarkdownPreview(box, value) {
                box.mark = null;
                box.text = value;
                if (box === notes) box.item = Object.assign(new Box(), { textContent: value });
              },
            });
            controller.bindEvents();
            controller.setReviewVersion("better");
            const role = notes.item.role;
            notes.listeners.keydown({ key: "Enter", target: notes.item, preventDefault() {} });
            const jumped = [state.tagebuch.reviewVersion, focused === text.mark, button.hidden];
            text.listeners.keydown({ key: " ", target: text.mark, preventDefault() {} });
            const returned = [pane.open, focused === notes.item];
            button.listeners.click();
            const off = [button["aria-pressed"], text.mark, notes.item.role, storage.get("sprechly-writing-markings")];
            const original = state.tagebuch.draft;
            state.tagebuch.draft = { ...original, entryText: "sehr sehr müde", correctedText: "sehr müde", notesMarkdown: "" };
            controller.setReviewVersion("corrected");
            const deletion = [button.hidden];
            const shorter = state.tagebuch.draft;
            state.tagebuch.draft = original;
            controller.setReviewVersion("corrected");
            button.listeners.click();
            const on = text.mark.dataset.remarks;
            state.tagebuch.draft = shorter;
            controller.setReviewVersion("corrected");
            deletion.push(button.hidden);
            console.log(JSON.stringify({ role, jumped, returned, off, on, deletion }));
        """)
        self.assertEqual(result, {
            "role": "button", "jumped": ["corrected", True, False], "returned": [True, True],
            "off": ["false", None, None, "false"], "on": "0", "deletion": [True, True],
        })

    def test_reused_audio_opens_without_flashing_the_loading_label(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.classes = new Set();
                    this.classList = { toggle: (name, on) => { on ? this.classes.add(name) : this.classes.delete(name); } };
                  }
                  setAttribute() {}
                  removeAttribute() {}
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() { super(); this.disabled = false; }
                  querySelector() { return null; }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const tagebuchSpeakButton = new HTMLButtonElement();
                let createDelayMs = 0;
                const seen = [];
                const state = {
                  activeTab: "tagebuch",
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-26",
                    reviewVersion: "better",
                    draft: { entryText: "Gut.", rawResponse: "", correctedText: "Gut.", betterText: "Sehr gut.", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };
                const controller = createTagebuchController({
                  state,
                  api: {
                    async createTagebuchSpeech() {
                      await new Promise((resolve) => setTimeout(resolve, createDelayMs));
                      return { slug: "tagebuch-2026-09-26" };
                    },
                  },
                  refs: { tagebuchSpeakButton },
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                  async openInSpeechMode() {},
                });

                const watch = async (delayMs) => {
                  createDelayMs = delayMs;
                  const shown = [];
                  const pending = controller.startSpeech("thorsten-high");
                  const disabledAtOnce = tagebuchSpeakButton.disabled;
                  const poll = setInterval(() => shown.push(tagebuchSpeakButton.classes.has("button-loading")), 20);
                  await pending;
                  clearInterval(poll);
                  return {
                    disabledAtOnce,
                    everShown: shown.includes(true),
                    loadingAfter: tagebuchSpeakButton.classes.has("button-loading"),
                  };
                };

                const quick = await watch(20);
                const slow = await watch(600);
                console.log(JSON.stringify({ quick, slow }));
            """
        )

        self.assertTrue(result["quick"]["disabledAtOnce"])
        self.assertFalse(result["quick"]["everShown"])
        self.assertTrue(result["slow"]["disabledAtOnce"])
        self.assertTrue(result["slow"]["everShown"])
        self.assertFalse(result["slow"]["loadingAfter"])

    def test_week_runs_monday_to_sunday_and_marks_written_days(self):
        result = self.run_node_script(
            """
                const { buildTagebuchWeek } = await import("./static/js/tagebuch/journal.js");
                // 2026-09-26 is a Saturday; its week runs 2026-09-21 to 2026-09-27.
                const week = buildTagebuchWeek(["2026-09-23", "2026-09-20", "2026-09-26"], "2026-09-26");
                console.log(JSON.stringify({
                  keys: week.map((day) => day.key),
                  letters: week.map((day) => day.letter).join(""),
                  done: week.filter((day) => day.done).map((day) => day.key),
                  today: week.filter((day) => day.today).map((day) => day.key),
                  sunday: buildTagebuchWeek([], "2026-09-27")[0].key,
                }));
            """
        )

        self.assertEqual(result["keys"][0], "2026-09-21")
        self.assertEqual(result["keys"][-1], "2026-09-27")
        self.assertEqual(result["letters"], "MTWTFSS")
        self.assertEqual(result["done"], ["2026-09-23", "2026-09-26"])
        self.assertEqual(result["today"], ["2026-09-26"])
        self.assertEqual(result["sunday"], "2026-09-21")

    def test_date_key_uses_local_calendar_fields(self):
        result = self.run_node_script(
            """
                const { tagebuchDateKey } = await import("./static/js/tagebuch/journal.js");
                const local = new Date(2026, 0, 5, 23, 30, 0);
                console.log(JSON.stringify({
                  key: tagebuchDateKey(local),
                  utcSlice: local.toISOString().slice(0, 10),
                }));
            """
        )

        self.assertEqual(result["key"], "2026-01-05")

    def test_saving_posts_the_split_correction_and_refreshes_the_list(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; }
                };

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const saveCalls = [];
                const state = {
                  tagebuch: {
                    needsRefresh: true,
                    entries: [],
                    selectedDate: "2026-09-10",
                    draft: {
                      entryText: "Heute war es schön.",
                      rawResponse: "## Korrigierter Text\\nHeute war es schön.\\n\\n## Anmerkungen\\n- Gut.",
                      correctedText: "Heute war es schön.",
                      notesMarkdown: "- Gut.",
                    },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {
                    async listTagebuchEntries() {
                      return { entries: [{ date: "2026-09-10", preview: "Heute", word_count: 4, has_correction: true }] };
                    },
                    async getTagebuchEntry() { return { entry: null }; },
                    async saveTagebuchEntry(payload) {
                      saveCalls.push(payload);
                      return { entry: { ...payload, date: payload.date } };
                    },
                    async deleteTagebuchEntry() { return { ok: true }; },
                  },
                  refs: {},
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });

                await controller.saveEntry();

                console.log(JSON.stringify({
                  saveCalls,
                  status: state.tagebuch.status,
                  error: state.tagebuch.error,
                  selectedDate: state.tagebuch.selectedDate,
                  entryCount: state.tagebuch.entries.length,
                }));
            """
        )

        self.assertEqual(len(result["saveCalls"]), 1)
        self.assertEqual(
            result["saveCalls"][0],
            {
                "date": "2026-09-10",
                "entry_text": "Heute war es schön.",
                "corrected_text": "Heute war es schön.",
                "better_text": "",
                "notes_markdown": "- Gut.",
                "raw_response": "## Korrigierter Text\nHeute war es schön.\n\n## Anmerkungen\n- Gut.",
                "expected_updated_at": "",
            },
        )
        self.assertEqual(result["status"], "")
        self.assertEqual(result["error"], "")
        self.assertEqual(result["selectedDate"], "2026-09-10")
        self.assertEqual(result["entryCount"], 1)

    def test_rendering_lists_entries_and_reflects_the_selected_day(self):
        result = self.run_node_script(
            """
                const RealDate = Date;
                let now = "2026-10-25T23:59:00";
                globalThis.Date = class extends RealDate {
                  constructor(...args) { super(...(args.length ? args : [now])); }
                };
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; }
                };

                class FakeNode extends HTMLElement {
                  constructor(tag) {
                    super();
                    this.tag = tag;
                    this.children = [];
                    this.className = "";
                    this.textContent = "";
                    this.dataset = {};
                    this.hidden = false;
                    this.attributes = {};
                    this.classList = {
                      names: new Set(),
                      toggle: (name, on) => {
                        if (on) { this.classList.names.add(name); } else { this.classList.names.delete(name); }
                      },
                    };
                  }
                  append(...nodes) { this.children.push(...nodes); }
                  replaceChildren() { this.children = []; }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                }

                const { createTagebuchController, tagebuchDateKey } = await import("./static/js/tagebuch/journal.js");

                const tagebuchEntryList = new FakeNode("ul");
                const tagebuchEntryListEmpty = new FakeNode("p");
                const nodes = {
                  writingWarning: new FakeNode("span"), tagebuchTabButton: new FakeNode("button"),
                  tagebuchStatWords: { nextSibling: {} }, writingStreak: new FakeNode("strong"),
                  writingTag: { value: "" }, writingEmptyText: new FakeNode("p"),
                };
                const tagebuchEntryInput = new HTMLTextAreaElement();
                const tagebuchCopyPromptButton = new HTMLButtonElement();
                const tagebuchDeleteButton = new HTMLButtonElement();

                const previews = [];
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [
                      { date: "2026-09-10", preview: "Heute war es schoen", word_count: 4, has_correction: true },
                      { date: "2026-09-08", preview: "Gestern", word_count: 1, has_correction: false },
                      { date: tagebuchDateKey(), preview: "Neu", word_count: 2, has_correction: true, speech_voice: "shimmer" },
                    ],
                    selectedDate: "2026-09-10",
                    draft: {
                      entryText: "Heute war es schoen.",
                      rawResponse: "",
                      correctedText: "Heute war es schoen.",
                      notesMarkdown: "- Gut.",
                    },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {},
                  refs: {
                    tagebuchEntryList,
                    tagebuchEntryListEmpty,
                    tagebuchEntryInput,
                    tagebuchCopyPromptButton,
                    tagebuchDeleteButton,
                  },
                  root: { createElement: (tag) => new FakeNode(tag), getElementById: id => nodes[id] },
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview(container, markdown) { previews.push(markdown); },
                });

                controller.renderPanel();

                const buttons = tagebuchEntryList.children.map((item) => item.children[0]);
                const today = tagebuchDateKey();
                nodes.writingTag.value = ",audio";
                controller.renderPanel();
                const withAudio = tagebuchEntryList.children.map((item) => item.children[0].dataset.tagebuchDate);
                state.tagebuch.searchQuery = "Fahrrad";
                controller.renderPanel();
                const noMatch = [tagebuchEntryListEmpty.hidden, nodes.writingEmptyText.textContent];
                state.tagebuch.searchQuery = "";
                nodes.writingTag.value = "";
                previews.length = 0;
                controller.renderPanel();
                now = "2026-10-26T00:01:00";
                controller.syncDay();
                console.log(JSON.stringify({
                  dates: buttons.map((button) => button.dataset.tagebuchDate),
                  titles: buttons.map((button) => button.children[0].children[0].textContent),
                  previews: buttons.map((button) => button.children[0].children[1].textContent),
                  metas: buttons.map((button) => (
                    `${button.children[2].textContent}|${button.children[3].children[0].textContent}|${button.children[4].textContent}`
                  )),
                  audio: buttons.map((button) => button.children[0].children[0].children.map((icon) => icon.title)),
                  today,
                  withAudio,
                  noMatch,
                  afterMidnight: tagebuchEntryList.children.at(-1).children[0].children[3].children[0].textContent,
                  emptyHidden: tagebuchEntryListEmpty.hidden,
                  entryInputValue: tagebuchEntryInput.value,
                  markdownCalls: previews,
                  deleteDisabled: tagebuchDeleteButton.disabled,
                }));
            """
        )

        self.assertEqual(result["dates"], ["2026-09-10", "2026-09-08", result["today"]])
        self.assertEqual(result["titles"], ["Daily Diary"] * 3)
        self.assertEqual(result["previews"], ["Heute war es schoen", "Gestern", "Neu"])
        self.assertEqual(
            result["metas"], ["4 words|10.09.26|Feedback", "1 word|08.09.26|Draft", "2 words|Today|Feedback"],
        )
        self.assertEqual(result["audio"], [[], [], ["Audio with Shimmer"]])
        self.assertEqual(result["withAudio"], [result["today"]])
        self.assertEqual(result["noMatch"], [False, "No writing matches “Fahrrad” with these filters."])
        self.assertEqual(result["afterMidnight"], "25.10.26")
        self.assertTrue(result["emptyHidden"])
        self.assertEqual(result["entryInputValue"], "Heute war es schoen.")
        self.assertEqual(result["markdownCalls"], ["Heute war es schoen.", "- Gut."])
        self.assertFalse(result["deleteDisabled"])

    def test_audio_mark_clears_when_feedback_replaces_the_spoken_text(self):
        result = self.run_persistence_script("""
            const date = "2026-09-10";
            const app = make({
              async listTagebuchEntries() { return { entries: [{ date, speech_voice: "" }] }; },
              async getTagebuchFeedback() {
                return { entry: { updated_at: "two" }, raw_response: "## Bessere Version\\nNeuer Text." };
              },
            });
            const marks = [];
            const mark = () => marks.push(app.speakClasses.has("has-audio"));
            app.controller.renderPanel();
            mark();
            app.state.tagebuch.entries = [{ date, speech_voice: "shimmer" }];
            app.controller.renderPanel();
            mark();
            await app.controller.askChatgptFeedback();
            mark();
            console.log(JSON.stringify({ marks, better: app.state.tagebuch.draft.betterText }));
        """)
        self.assertEqual(result, {"marks": [False, True, False], "better": "Neuer Text."})

    def test_background_feedback_stays_with_the_saved_attempt(self):
        result = self.run_persistence_script("""
            const date = "2026-09-10";
            const other = "2026-09-11";
            const entries = { [other]: { date: other, entry_text: "Morgen", updated_at: "two" } };
            const requests = [];
            let saves = 0;
            let finish;
            const app = make({
              async saveTagebuchEntry(draft) {
                saves++;
                entries[date] = { ...draft, updated_at: "one" };
                return { entry: entries[date] };
              },
              async listTagebuchEntries() { return { entries: Object.values(entries) }; },
              async getTagebuchEntry(key) { return { entry: entries[key] }; },
              async deleteTagebuchEntry(key) { delete entries[key]; },
              getTagebuchFeedback(prompt, version) {
                requests.push(version);
                return new Promise(resolve => { finish = resolve; });
              },
            });
            app.type("Heute");
            const asking = app.controller.askChatgptFeedback();
            await app.controller.openEntry(other);
            const available = !app.feedbackButton.disabled;
            const raw_response = "## Korrigierter Text\\nHeute.";
            entries[date] = {...entries[date], raw_response, corrected_text: "Heute.", updated_at: "three"};
            finish({ entry: entries[date], raw_response });
            await asking;
            const journal = app.state.tagebuch;
            const untouched = journal.draft.entryText === "Morgen" && !journal.draft.correctedText && !journal.status;
            const refreshed = journal.entries.some(entry => entry.updated_at === "three");
            await app.controller.openEntry(date);
            const corrected = journal.draft.correctedText;
            app.confirm.listeners.click();
            await tick();
            console.log(JSON.stringify({ saves, requests, available, untouched, refreshed, corrected,
              deleted: !journal.selectedDate && !journal.status && !journal.error }));
        """)
        self.assertEqual(result, {
            "saves": 1, "requests": [{"date": "2026-09-10", "updated_at": "one"}],
            "available": True, "untouched": True, "refreshed": True, "corrected": "Heute.", "deleted": True,
        })

    def test_a_topic_can_be_attempted_twice_with_independent_drafts_and_feedback(self):
        result = self.run_persistence_script("""
            const { TOPICS } = await import("./static/js/tagebuch/topics.js");
            const saved = [];
            const app = make({
              async saveTagebuchEntry(payload) { saved.push(payload); },
              async listTagebuchEntries() { return { entries: saved }; },
              async getTagebuchFeedback(prompt) {
                if (!prompt.includes("A complaint to the city") || !prompt.includes("B1")) throw Error(prompt);
                return {raw_response: "## Korrigierter Text\\nHallo!\\n## Anmerkungen\\n- Gut."};
              },
            }, "");
            const topic = TOPICS.find(t => t.title === "A complaint to the city");
            await app.controller.startNewEntry(topic);
            app.type("Hallo");
            await app.controller.askChatgptFeedback();
            await app.controller.flushAutosave();
            await app.controller.startNewEntry(topic);
            app.type("Guten Tag!");
            const pending = JSON.parse(storage.get(key));
            await app.controller.flushAutosave();
            console.log(JSON.stringify({ saved, pending }));
        """)
        draft, first, second = result["saved"]
        self.assertEqual(draft["id"], first["id"])
        self.assertEqual(draft["corrected_text"], "")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["date"], second["date"])
        self.assertEqual(first["topic"]["tags"], ["Letter", "Formal"])
        self.assertEqual(first["corrected_text"], "Hallo!")
        self.assertEqual(second["corrected_text"], "")
        # The recovery copy also records the version it was typed over (none yet) and the
        # last draft sent (the first attempt's).
        pending = result["pending"]
        self.assertEqual(pending.pop("sent")["id"], first["id"])
        self.assertEqual(second.pop("expected_updated_at"), "")
        self.assertEqual(pending, {**second, "base_updated_at": ""})

    def test_legacy_hint_matching_follows_the_editors_diary_topic(self):
        from sprechly.tagebuch import same_hint_task

        diary = self.run_node_script("""
            const { TOPICS } = await import("./static/js/tagebuch/topics.js");
            console.log(JSON.stringify(TOPICS[0]));
        """)
        self.assertTrue(same_hint_task(None, diary))

    def test_recovered_draft_includes_hints_received_before_autosave(self):
        result = self.run_persistence_script("""
            const draft = { id: "2026-09-10-abcdef0123456789", date: "2026-09-10",
              topic: { title: "Letter", tags: [] }, entry_text: "Hallo", corrected_text: "",
              better_text: "", notes_markdown: "", raw_response: "" };
            const snapshot = JSON.stringify(draft);
            const hints = { words: [{ german: "Brief", note: "letter" }] };
            const writes = [];
            const app = make({
              async getTagebuchEntry() { return { entry: null }; },
              async listTagebuchEntries() { return { entries: [] }; },
              async generateWritingHints() { return { hints }; },
              async saveTagebuchEntry(payload) { writes.push(payload); },
            }, "");
            app.state.serverStatus = { ai_ready: true };
            localStorage.setItem(key, snapshot);
            await app.controller.refreshEntries();
            await app.controller.loadHints();
            const unchanged = localStorage.getItem(key) === snapshot;
            await app.controller.flushAutosave();
            console.log(JSON.stringify({ unchanged, remaining: localStorage.getItem(key), writes, draft, hints }));
        """)
        self.assertTrue(result["unchanged"])
        self.assertIsNone(result["remaining"])
        self.assertEqual(result["writes"], [{**result["draft"], "topic_hints": result["hints"],
                                              "expected_updated_at": ""}])

    def test_hints_do_not_resave_the_draft_or_interrupt_feedback(self):
        result = self.run_persistence_script("""
            const saved = [];
            let sendFeedback, sendHints;
            const app = make({
              async saveTagebuchEntry(payload) {
                saved.push(payload);
                return { entry: { ...payload, updated_at: `v${saved.length}` } };
              },
              async listTagebuchEntries() { return { entries: [] }; },
              getTagebuchFeedback() { return new Promise(resolve => { sendFeedback = resolve; }); },
              generateWritingHints() { return new Promise(resolve => { sendHints = resolve; }); },
            }, "");
            app.state.serverStatus = { ai_ready: true };
            await app.controller.startNewEntry({ title: "Letter", task: "Schreib.", level: "B1", tags: [] });
            app.type("Hallo");
            const asking = app.controller.askChatgptFeedback();
            while (!sendFeedback) await tick();
            const loading = Promise.all([app.controller.loadHints(), app.controller.loadHints()]);
            const hints = { words: [{ german: "der Brief, -e", note: "letter" }] };
            sendHints({ hints });
            await loading;
            await app.controller.flushAutosave();
            const during = saved.length;
            const raw_response = "## Korrigierter Text\\nHallo!";
            sendFeedback({ raw_response, entry: { updated_at: "v2" } });
            await asking;
            await app.controller.flushAutosave();
            const last = saved.at(-1);
            console.log(JSON.stringify({ during, after: saved.length, word: last.topic_hints?.words[0].german,
              hintsOnly: last.hints_only && !("entry_text" in last) && last.date === saved[0].id,
              corrected: app.state.tagebuch.draft.correctedText }));
        """)
        self.assertEqual(result, {"during": 3, "after": 3, "word": "der Brief, -e",
                                  "hintsOnly": True, "corrected": "Hallo!"})

    def test_late_hints_follow_the_attempt_that_requested_them(self):
        result = self.run_persistence_script("""
            const writes = [];
            let reply;
            const app = make({
              async saveTagebuchEntry(payload) { writes.push(payload); },
              async listTagebuchEntries() { return { entries: [] }; },
              generateWritingHints() { return new Promise(resolve => { reply = resolve; }); },
            }, "");
            app.state.serverStatus = { ai_ready: true };
            const topic = { title: "Letter", tags: ["Formal"] };
            await app.controller.startNewEntry(topic);
            app.type("Hallo");
            const loading = app.controller.loadHints();
            await app.controller.startNewEntry(topic);
            reply({ hints: { words: [{ german: "Brief", note: "letter" }] } });
            await loading;
            console.log(JSON.stringify({ writes, next: app.state.tagebuch.topicHints }));
        """)
        first, patch = result["writes"]
        self.assertEqual(patch["date"], first["id"])
        self.assertTrue(patch["hints_only"])
        self.assertNotIn("entry_text", patch)
        self.assertIsNone(result["next"])

    def test_undoing_a_tag_change_restores_the_hints(self):
        result = self.run_persistence_script("""
            HTMLElement.prototype.replaceChildren = HTMLElement.prototype.append = () => {};
            const nodes = Object.fromEntries(["writingEditor", "writingTags", "writingTitle", "writingDate",
              "writingRetry", "writingBriefPanes", "writingTranslation", "writingHintsButton", "writingTask",
              "writingTaskEnglish", "writingHints"].map(id => [id, new HTMLElement()]));
            nodes.writingTranslation.querySelectorAll = () => [];
            const hints = { words: [{ german: "Sie", note: "you" }] };
            const writes = [];
            const app = make({
              async getTagebuchEntry(date) {
                return { entry: { date, topic: { title: "Letter", tags: ["Formal", "Work"] },
                  entry_text: "Hallo", topic_hints: hints } };
              },
              async saveTagebuchEntry(payload) { writes.push(payload); },
              async listTagebuchEntries() { return { entries: [] }; },
            }, "", undefined, nodes);
            app.root.createElement = () => new HTMLElement();
            await app.controller.openEntry("2026-09-10");
            const journal = app.state.tagebuch;
            const add = async (tag) => {
              nodes.writingTags.value = tag;
              app.hide();
              await app.controller.flushAutosave();
            };
            journal.topic.tags = ["Work"];
            await add("Other");
            const other = journal.topicHints;
            journal.topic.tags = ["Work"];
            await add("Formal");
            console.log(JSON.stringify({ other, tags: writes.at(-1).topic.tags, saved: writes.at(-1).topic_hints, hints }));
        """)
        self.assertIsNone(result["other"])
        self.assertEqual(result["tags"], ["Work", "Formal"])
        self.assertEqual(result["saved"], result["hints"])

    def test_cached_hints_are_available_without_ai_and_separate_by_tags(self):
        result = self.run_persistence_script("""
            HTMLElement.prototype.replaceChildren = HTMLElement.prototype.append = () => {};
            const nodes = Object.fromEntries(["writingEditor", "writingTags", "writingTitle", "writingDate",
              "writingRetry", "writingBriefPanes", "writingTranslation", "writingHintsButton", "writingTask",
              "writingTaskEnglish", "writingHints"].map(id => [id, new HTMLElement()]));
            nodes.writingTranslation.querySelectorAll = () => [];
            const topic = { title: "Letter", task: "Schreib.", tags: ["Formal"] };
            const hints = { words: [{ german: "Sie", note: "you" }] };
            const calls = [], writes = [];
            const app = make({
              async getTagebuchEntry(date) { return { entry: {date, topic, entry_text: "Hallo", topic_hints: hints} }; },
              async generateWritingHints(task) {
                calls.push(task.tags);
                return { hints: { words: [{ german: "du", note: "you" }] } };
              },
              async saveTagebuchEntry(payload) { writes.push(payload); },
              async listTagebuchEntries() { return { entries: [] }; },
            }, "", undefined, nodes);
            app.root.createElement = () => new HTMLElement();
            app.state.serverStatus = { ai_ready: false };
            await app.controller.openEntry("2026-09-10");
            nodes.writingTags.value = "Work";
            app.hide();
            await app.controller.loadHints();
            const disabled = nodes.writingHintsButton.disabled;
            await app.controller.flushAutosave();
            writes.length = 0;
            await app.controller.startNewEntry(topic);
            const visible = !nodes.writingHintsButton.hidden && !nodes.writingHintsButton.disabled;
            await app.controller.loadHints();
            app.type("Hallo");
            await app.controller.startNewEntry({ ...topic, tags: ["Informal"] });
            const hidden = nodes.writingHintsButton.hidden;
            app.state.serverStatus.ai_ready = true;
            await app.controller.loadHints();
            console.log(JSON.stringify({ visible, disabled, hidden, calls, saves: writes.length,
              formal: writes[0].topic_hints.words[0].german,
              informal: app.state.tagebuch.topicHints.words[0].german }));
        """)
        self.assertEqual(result, {"visible": True, "disabled": True, "hidden": True, "calls": [["Informal"]],
                                  "saves": 1, "formal": "Sie", "informal": "du"})

    def test_writing_streak_stays_open_today_and_ends_after_a_gap(self):
        result = self.run_node_script("""
            const { writingStreak } = await import("./static/js/tagebuch/journal.js");
            const dates = ["2026-09-10", "2026-09-10", "2026-09-09"];
            console.log(JSON.stringify(["2026-09-10", "2026-09-11", "2026-09-12"].map(day => writingStreak(dates, day))));
        """)
        self.assertEqual(result, [2, 2, 0])

    def test_writing_topic_filters(self):
        result = self.run_node_script("""
            const { matchesTopic, TOPICS } = await import("./static/js/tagebuch/topics.js");
            console.log(JSON.stringify({
              topics: TOPICS.filter(t => matchesTopic(t, "STREETLIGHTS", "Letter", "B1")).map(t => t.title),
            }));
        """)
        self.assertEqual(result["topics"], ["A complaint to the city"])

    def test_live_word_count_and_autosave_during_ongoing_save(self):
        result = self.run_persistence_script("""
            const saves = [];
            const deletes = [];
            let release;
            const app = make({
              async saveTagebuchEntry(payload) {
                saves.push(payload.entry_text);
                if (saves.length === 1) await new Promise(resolve => { release = resolve; });
              },
              async deleteTagebuchEntry(id) { deletes.push(id); },
              async listTagebuchEntries() { return {entries: []}; },
            });
            const count = new HTMLElement();
            app.root.getElementById = id => id === "writingWordCount" ? count : null;
            app.type("Ein erster Versuch");
            const live = count.textContent;
            await new Promise(resolve => setTimeout(resolve, 900));
            app.type("Ein zweiter Versuch");
            release();
            await app.controller.flushAutosave();
            app.type("   ");
            await app.controller.flushAutosave();
            console.log(JSON.stringify({live, saves, deletes, cleared: count.textContent}));
        """)
        self.assertEqual(result["live"], "3 words")
        self.assertEqual(result["saves"], ["Ein erster Versuch", "Ein zweiter Versuch"])
        self.assertEqual(result["deletes"], ["2026-09-10"])
        self.assertEqual(result["cleared"], "0 words")

    def test_the_page_flips_to_the_reply_and_the_correction_waits_for_one(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() { super(); this.hidden = false; this.disabled = false; }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; this.focused = false; }
                  focus() { this.focused = true; }
                };

                class FakeNode extends HTMLElement {
                  constructor() {
                    super();
                    this.hidden = false;
                    this.inert = false;
                    this.children = [];
                    this.textContent = "";
                    this.classList = {
                      names: new Set(),
                      toggle: (n, on) => { on ? this.classList.names.add(n) : this.classList.names.delete(n); },
                    };
                  }
                  append(...nodes) { this.children.push(...nodes); }
                  replaceChildren() { this.children = []; }
                  setAttribute() {}
                }

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const tagebuchFlip = new FakeNode();
                const tagebuchWriteFace = new FakeNode();
                const tagebuchResponseFace = new FakeNode();
                const tagebuchReview = new FakeNode();
                const tagebuchShowResponseButton = new HTMLButtonElement();
                const tagebuchEntryInput = new HTMLTextAreaElement();
                const tagebuchResponseInput = new HTMLTextAreaElement();
                const editTextLabel = { textContent: "Edit text" };
                const tagebuchEditTextButton = new HTMLButtonElement();
                tagebuchEditTextButton.setAttribute = () => {};
                tagebuchEditTextButton.querySelector = () => editTextLabel;

                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-10",
                    face: "write",
                    draft: { entryText: "Heute war es schoen.", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {},
                  refs: {
                    tagebuchFlip, tagebuchWriteFace, tagebuchResponseFace, tagebuchReview,
                    tagebuchShowResponseButton, tagebuchEntryInput, tagebuchResponseInput,
                    tagebuchEditTextButton,
                  },
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });

                const snapshot = (label) => ({
                  label,
                  flipped: tagebuchFlip.classList.names.has("flipped"),
                  writeInert: tagebuchWriteFace.inert,
                  responseInert: tagebuchResponseFace.inert,
                  reviewHidden: tagebuchReview.hidden,
                  editResponseHidden: tagebuchShowResponseButton.hidden,
                  readOnly: Boolean(tagebuchEntryInput.readOnly),
                  editTextHidden: tagebuchEditTextButton.hidden,
                  editTextLabel: editTextLabel.textContent,
                });

                controller.renderPanel();
                const writing = snapshot("writing");

                await controller.copyPrompt();
                const afterCopy = snapshot("after-copy");
                const responseFocused = tagebuchResponseInput.focused;

                state.tagebuch.draft.rawResponse = "## Korrigierter Text\\nHeute war es schoen.\\n\\n## Anmerkungen\\n- Gut.";
                state.tagebuch.draft.correctedText = "Heute war es schoen.";
                state.tagebuch.draft.notesMarkdown = "- Gut.";
                controller.renderPanel();
                const withReply = snapshot("with-reply");

                controller.showFace("write");
                const backToWriting = snapshot("back-to-writing");

                tagebuchEntryInput.focused = false;
                controller.toggleEditingText();
                const editing = { ...snapshot("editing"), focused: tagebuchEntryInput.focused };
                controller.toggleEditingText();
                const doneEditing = snapshot("done-editing");

                console.log(JSON.stringify({
                  writing, afterCopy, withReply, backToWriting, editing, doneEditing, responseFocused,
                  face: state.tagebuch.face,
                }));
            """
        )

        # While writing, the reply side is turned away and the correction is not there yet.
        self.assertEqual(result["writing"]["flipped"], False)
        self.assertEqual(result["writing"]["responseInert"], True)
        self.assertEqual(result["writing"]["writeInert"], False)
        self.assertEqual(result["writing"]["reviewHidden"], True)
        self.assertEqual(result["writing"]["editResponseHidden"], True)
        # Uncorrected, the page is written on directly.
        self.assertFalse(result["writing"]["readOnly"])
        self.assertTrue(result["writing"]["editTextHidden"])

        # Copying the prompt turns the page over to the paste side.
        self.assertEqual(result["afterCopy"]["flipped"], True)
        self.assertEqual(result["afterCopy"]["writeInert"], True)
        self.assertEqual(result["afterCopy"]["responseInert"], False)
        self.assertTrue(result["responseFocused"])

        # A reply brings the correction out, and the way back to it.
        self.assertEqual(result["withReply"]["reviewHidden"], False)
        self.assertEqual(result["withReply"]["editResponseHidden"], False)

        self.assertEqual(result["backToWriting"]["flipped"], False)
        self.assertEqual(result["backToWriting"]["writeInert"], False)
        self.assertEqual(result["face"], "write")

        # Beside a correction your text holds still until asked to change.
        self.assertTrue(result["withReply"]["readOnly"])
        self.assertFalse(result["withReply"]["editTextHidden"])
        self.assertEqual(result["withReply"]["editTextLabel"], "Edit text")
        self.assertFalse(result["editing"]["readOnly"])
        self.assertTrue(result["editing"]["focused"])
        self.assertEqual(result["editing"]["editTextLabel"], "Done")
        self.assertTrue(result["doneEditing"]["readOnly"])
        self.assertEqual(result["doneEditing"]["editTextLabel"], "Edit text")

    def test_a_pasted_reply_shows_nothing_until_the_correction_is_asked_for(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() { super(); this.hidden = false; this.disabled = false; }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; this.focused = false; }
                  focus() { this.focused = true; }
                };

                class FakeNode extends HTMLElement {
                  constructor() {
                    super();
                    this.hidden = false;
                    this.inert = false;
                    this.children = [];
                    this.textContent = "";
                    this.classList = {
                      names: new Set(),
                      toggle: (n, on) => { on ? this.classList.names.add(n) : this.classList.names.delete(n); },
                    };
                  }
                  append(...nodes) { this.children.push(...nodes); }
                  replaceChildren() { this.children = []; }
                  setAttribute() {}
                }

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const tagebuchFlip = new FakeNode();
                const tagebuchWriteFace = new FakeNode();
                const tagebuchResponseFace = new FakeNode();
                const tagebuchReview = new FakeNode();
                const tagebuchApplyResponseButton = new HTMLButtonElement();
                const tagebuchBackToWritingButton = new HTMLButtonElement();
                const tagebuchEntryInput = new HTMLTextAreaElement();
                const tagebuchResponseInput = new HTMLTextAreaElement();
                const rendered = [];

                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-10",
                    face: "response",
                    draft: { entryText: "Heute war es schoen.", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {},
                  refs: {
                    tagebuchFlip, tagebuchWriteFace, tagebuchResponseFace, tagebuchReview,
                    tagebuchApplyResponseButton, tagebuchEntryInput, tagebuchResponseInput,
                    tagebuchBackToWritingButton,
                  },
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview(container, markdown) { rendered.push(markdown); },
                });

                controller.renderPanel();
                const empty = {
                  reviewHidden: tagebuchReview.hidden,
                  applyDisabled: tagebuchApplyResponseButton.disabled,
                  backHidden: tagebuchBackToWritingButton.hidden,
                };

                // Pasting alone changes nothing but the draft.
                state.tagebuch.draft.rawResponse =
                  "## Korrigierter Text\\nHeute war es schoen.\\n\\n## Anmerkungen\\n- Gut.";
                controller.renderPanel();
                const pasted = {
                  reviewHidden: tagebuchReview.hidden,
                  applyDisabled: tagebuchApplyResponseButton.disabled,
                  applyLabel: tagebuchApplyResponseButton.textContent,
                  backHidden: tagebuchBackToWritingButton.hidden,
                  corrected: state.tagebuch.draft.correctedText,
                  renderedCount: rendered.length,
                  flipped: tagebuchFlip.classList.names.has("flipped"),
                };

                controller.applyPastedResponse();
                const applied = {
                  reviewHidden: tagebuchReview.hidden,
                  corrected: state.tagebuch.draft.correctedText,
                  notes: state.tagebuch.draft.notesMarkdown,
                  flipped: tagebuchFlip.classList.names.has("flipped"),
                  face: state.tagebuch.face,
                  entryFocused: tagebuchEntryInput.focused,
                  status: state.tagebuch.status,
                  applyLabel: tagebuchApplyResponseButton.textContent,
                };

                console.log(JSON.stringify({ empty, pasted, applied, rendered }));
            """
        )

        # Nothing to show, and nothing to press, before a reply is pasted.
        self.assertEqual(result["empty"]["reviewHidden"], True)
        self.assertEqual(result["empty"]["applyDisabled"], True)
        # With nothing to update, Back to writing is the only way out.
        self.assertEqual(result["empty"]["backHidden"], False)

        # Pasted but not asked for: the correction is still not there.
        self.assertEqual(result["pasted"]["reviewHidden"], True)
        self.assertEqual(result["pasted"]["applyDisabled"], False)
        # With a reply in, Update feedback is the way back instead.
        self.assertEqual(result["pasted"]["backHidden"], True)
        self.assertEqual(result["pasted"]["applyLabel"], "Add feedback")
        self.assertEqual(result["pasted"]["corrected"], "")
        self.assertEqual(result["pasted"]["renderedCount"], 0)
        self.assertEqual(result["pasted"]["flipped"], True)

        # Asking for it splits the reply and turns the page back to the writing.
        self.assertEqual(result["applied"]["reviewHidden"], False)
        self.assertEqual(result["applied"]["corrected"], "Heute war es schoen.")
        self.assertEqual(result["applied"]["notes"], "- Gut.")
        self.assertEqual(result["applied"]["flipped"], False)
        self.assertEqual(result["applied"]["face"], "write")
        self.assertTrue(result["applied"]["entryFocused"])
        self.assertEqual(result["applied"]["status"], "")
        # Once there is a correction, the same button updates it.
        self.assertEqual(result["applied"]["applyLabel"], "Update feedback")
        self.assertEqual(result["rendered"], ["Heute war es schoen.", "- Gut."])

    def test_the_notes_pane_remembers_its_open_state(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};
                globalThis.HTMLDialogElement = class HTMLDialogElement extends HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() { super(); this.attributes = {}; this.title = ""; this.listeners = {}; }
                  setAttribute(n, v) { this.attributes[n] = String(v); }
                  addEventListener(n, fn) { this.listeners[n] = fn; }
                };
                const stored = {};
                globalThis.window = {
                  localStorage: {
                    getItem: (k) => (k in stored ? stored[k] : null),
                    setItem: (k, v) => { stored[k] = String(v); },
                  },
                };

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const tagebuchNotesPane = new (class extends HTMLElement {
                  constructor() { super(); this.open = false; this.listeners = {}; }
                  addEventListener(n, fn) { this.listeners[n] = fn; }
                })();

                const make = () => createTagebuchController({
                  state: { tagebuch: {
                    needsRefresh: false, entries: [], selectedDate: "", face: "write",
                    draft: { entryText: "", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false, status: "", error: "",
                  } },
                  api: {},
                  refs: { tagebuchNotesPane },
                  root: {},
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });

                const snap = (label) => ({
                  label,
                  notesOpen: tagebuchNotesPane.open,
                  notesStored: stored["sprechly-tagebuch-notes-open"] ?? null,
                });

                const first = make();
                first.bindEvents();
                const open = snap("open");

                tagebuchNotesPane.open = true;
                tagebuchNotesPane.listeners.toggle();
                const folded = snap("folded");

                // Reloading resets the element; the stored choice brings it back.
                tagebuchNotesPane.open = false;

                // A fresh controller, as after a reload, comes up the way it was left.
                const second = make();
                second.bindEvents();
                const remembered = snap("remembered");

                console.log(JSON.stringify({ open, folded, remembered }));
            """
        )

        # The remarks start folded, and come back the way they were left.
        self.assertFalse(result["open"]["notesOpen"])
        self.assertIsNone(result["open"]["notesStored"])
        self.assertEqual(result["folded"]["notesStored"], "true")
        self.assertTrue(result["remembered"]["notesOpen"])

    def test_saving_never_waits_on_itself_or_guesses_a_day(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; this.readOnly = false; this.listeners = {}; }
                  addEventListener(name, fn) { this.listeners[name] = fn; }
                };

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
                const within = (promise, ms = 1500) => Promise.race([
                  promise.then(() => "done"),
                  sleep(ms).then(() => "stuck"),
                ]);
                const saves = [];
                let releaseLoad;
                const docListeners = {};
                const root = {
                  visibilityState: "visible",
                  addEventListener(name, fn) { docListeners[name] = fn; },
                };
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-10",
                    face: "write",
                    draft: { entryText: "Heute war es schön.", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };
                const tagebuchEntryInput = new HTMLTextAreaElement();

                const controller = createTagebuchController({
                  state,
                  api: {
                    async saveTagebuchEntry(payload, options) {
                      saves.push({ date: payload.date, keepalive: Boolean(options?.keepalive) });
                      // As if the day were closed while this save was out.
                      state.tagebuch.selectedDate = "";
                      return { entry: payload };
                    },
                    async listTagebuchEntries() { return { entries: [] }; },
                    getTagebuchEntry() {
                      return new Promise((resolve) => { releaseLoad = () => resolve({ entry: null }); });
                    },
                  },
                  refs: { tagebuchEntryInput },
                  root,
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });
                controller.bindEvents();

                // A save that ends with no day open finishes, and so does the next flush.
                const firstSave = await within(controller.saveEntry());
                const nextFlush = await within(controller.flushAutosave());

                // With no day open, nothing is written anywhere.
                await controller.saveEntry();
                const savesWithNoDay = saves.length;
                const lockedWithNoDay = (controller.renderPanel(), tagebuchEntryInput.readOnly);

                // Loading a day holds the box still until it is in.
                state.tagebuch.selectedDate = "2026-09-08";
                const opening = controller.openEntry("2026-09-10");
                await sleep(20);
                const lockedWhileLoading = tagebuchEntryInput.readOnly;
                releaseLoad();
                await opening;
                const lockedAfterLoad = tagebuchEntryInput.readOnly;

                // Hiding the page writes what is waiting, with keepalive.
                saves.length = 0;
                tagebuchEntryInput.value = "Noch etwas.";
                tagebuchEntryInput.listeners.input();
                root.visibilityState = "hidden";
                docListeners.visibilitychange();
                await sleep(20);
                const onHide = saves.slice();

                console.log(JSON.stringify({
                  firstSave, nextFlush, savesWithNoDay, lockedWithNoDay,
                  lockedWhileLoading, lockedAfterLoad, onHide,
                }));
            """
        )

        self.assertEqual(result["firstSave"], "done")
        self.assertEqual(result["nextFlush"], "done")
        self.assertEqual(result["savesWithNoDay"], 1)
        self.assertTrue(result["lockedWithNoDay"])
        self.assertTrue(result["lockedWhileLoading"])
        self.assertFalse(result["lockedAfterLoad"])
        self.assertEqual(result["onHide"], [{"date": "2026-09-10", "keepalive": True}])

    def test_only_the_last_day_asked_for_is_shown(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() { super(); this.value = ""; this.readOnly = false; }
                  addEventListener() {}
                };
                class FakeList extends HTMLElement {
                  constructor() {
                    super();
                    this.listeners = {};
                    this.children = [];
                    this.dataset = {};
                    this.classList = { toggle() {} };
                  }
                  addEventListener(name, fn) { this.listeners[name] = fn; }
                  replaceChildren() { this.children = []; }
                  append(...children) { this.children.push(...children); }
                  setAttribute() {}
                }
                class FakeTarget extends HTMLElement {
                  constructor(date) { super(); this.dataset = { tagebuchDate: date }; }
                  closest() { return this; }
                }

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
                const pendingLoads = {};
                const entries = [
                  { date: "2026-09-10", word_count: 1 },
                  { date: "2026-09-09", word_count: 1 },
                  { date: "2026-09-08", word_count: 1 },
                ];
                let listFails = false;
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: entries.slice(),
                    selectedDate: "2026-09-10",
                    face: "write",
                    draft: { entryText: "Zehn", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };
                const tagebuchEntryList = new FakeList();
                const tagebuchEntryInput = new HTMLTextAreaElement();

                const controller = createTagebuchController({
                  state,
                  api: {
                    getTagebuchEntry(date) {
                      return new Promise((resolve) => {
                        pendingLoads[date] = () => resolve({ entry: { date, entry_text: `Text ${date}` } });
                      });
                    },
                    async saveTagebuchEntry(payload) { return { entry: payload }; },
                    async listTagebuchEntries() {
                      if (listFails) { throw new Error("offline"); }
                      return { entries };
                    },
                  },
                  refs: { tagebuchEntryList, tagebuchEntryInput },
                  root: { createElement: () => new FakeList() },
                  windowRef: {},
                  writeClipboardText() {},
                  renderMarkdownPreview() {},
                });
                controller.bindEvents();
                // A click on a speaker's SVG path targets an element outside the HTMLElement hierarchy.
                const click = (date) => tagebuchEntryList.listeners.click({ target: { closest: () => new FakeTarget(date) } });
                const shown = () => ({
                  date: state.tagebuch.selectedDate,
                  text: state.tagebuch.draft.entryText,
                  pending: state.tagebuch.pending,
                });

                // Ask for the 9th, then the 8th; the 8th lands first, the 9th late.
                click("2026-09-09");
                await sleep(10);
                click("2026-09-08");
                await sleep(10);
                pendingLoads["2026-09-08"]();
                await sleep(10);
                const afterLatest = shown();
                pendingLoads["2026-09-09"]();
                await sleep(10);
                const afterLate = shown();

                // Ask for the 10th, then click the day already showing: stay put.
                click("2026-09-10");
                await sleep(10);
                click("2026-09-08");
                await sleep(10);
                const afterCancel = shown();
                pendingLoads["2026-09-10"]();
                await sleep(10);
                const afterCancelledLands = shown();

                // A list reload that fails keeps the last list.
                listFails = true;
                await controller.saveEntry();
                const afterFailedReload = {
                  entryCount: state.tagebuch.entries.length,
                  error: state.tagebuch.error,
                };

                console.log(JSON.stringify({
                  afterLatest, afterLate, afterCancel, afterCancelledLands, afterFailedReload,
                }));
            """
        )

        on_the_8th = {"date": "2026-09-08", "text": "Text 2026-09-08", "pending": False}
        self.assertEqual(result["afterLatest"], on_the_8th)
        self.assertEqual(result["afterLate"], on_the_8th)
        self.assertEqual(result["afterCancel"], on_the_8th)
        self.assertEqual(result["afterCancelledLands"], on_the_8th)
        self.assertEqual(result["afterFailedReload"], {"entryCount": 3, "error": "offline"})

    def test_a_failed_copy_names_the_prompt(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-10",
                    face: "write",
                    draft: { entryText: "Heute war es schön.", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {},
                  refs: {},
                  root: {},
                  windowRef: {},
                  async writeClipboardText() { throw new Error("Could not copy sentence"); },
                  renderMarkdownPreview() {},
                });

                await controller.copyPrompt();
                console.log(JSON.stringify({ error: state.tagebuch.error, face: state.tagebuch.face }));
            """
        )

        self.assertEqual(result["error"], "Could not copy the prompt.")
        self.assertEqual(result["face"], "write")

    def test_copy_prompt_uses_the_clipboard_helper(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.label = { textContent: "Copy prompt" };
                    this.names = new Set();
                    this.classList = { toggle: (n, on) => { on ? this.names.add(n) : this.names.delete(n); } };
                  }
                  querySelector() { return this.label; }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {};

                const { createTagebuchController } = await import("./static/js/tagebuch/journal.js");

                const copied = [];
                const tagebuchCopyPromptButton = new HTMLButtonElement();
                const button = () => ({
                  label: tagebuchCopyPromptButton.label.textContent,
                  copied: tagebuchCopyPromptButton.names.has("copied"),
                });
                const state = {
                  tagebuch: {
                    needsRefresh: false,
                    entries: [],
                    selectedDate: "2026-09-10",
                    face: "write",
                    draft: { entryText: "Heute war es schön.", rawResponse: "", correctedText: "", notesMarkdown: "" },
                    pending: false,
                    status: "",
                    error: "",
                  },
                };

                const controller = createTagebuchController({
                  state,
                  api: {},
                  refs: { tagebuchCopyPromptButton },
                  root: {},
                  windowRef: {},
                  writeClipboardText(text) { copied.push(text); },
                  renderMarkdownPreview() {},
                });

                await controller.copyPrompt();
                const firstTime = { face: state.tagebuch.face, status: state.tagebuch.status, button: button() };

                // With a correction in, copying leaves the page where it is.
                state.tagebuch.face = "write";
                state.tagebuch.draft.correctedText = "Heute war es schön.";
                state.tagebuch.draft.rawResponse = "## Korrigierter Text\\nHeute war es schön.";
                await controller.copyPrompt();
                const corrected = { face: state.tagebuch.face, status: state.tagebuch.status, button: button() };

                // The button goes back to itself after a moment.
                await new Promise((resolve) => setTimeout(resolve, 2100));
                const buttonLater = button();

                state.tagebuch.draft.entryText = "";
                await controller.copyPrompt();

                console.log(JSON.stringify({
                  firstTime,
                  corrected,
                  buttonLater,
                  copiedCount: copied.length,
                  containsEntry: copied[0].includes("Heute war es schön."),
                  status: state.tagebuch.status,
                }));
            """
        )

        self.assertEqual(result["firstTime"]["face"], "response")
        self.assertEqual(result["firstTime"]["status"], "")
        self.assertEqual(result["firstTime"]["button"], {"label": "Prompt copied", "copied": True})
        self.assertEqual(result["corrected"]["face"], "write")
        self.assertEqual(result["corrected"]["status"], "")
        self.assertEqual(result["corrected"]["button"], {"label": "Prompt copied", "copied": True})
        self.assertEqual(result["buttonLater"], {"label": "Copy prompt", "copied": False})
        self.assertEqual(result["copiedCount"], 2)
        self.assertTrue(result["containsEntry"])
        self.assertEqual(result["status"], "Write something before copying the prompt.")


if __name__ == "__main__":
    unittest.main()
