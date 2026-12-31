import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendVocabDeckTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend vocab deck controller")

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

    def test_empty_deck_shows_empty_state_in_place_of_search_and_list(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                class Element extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.hidden = false; this.disabled = false; this.children = []; this.dataset = {}; this.style = {};
                    this.attributes = {}; this.textContent = ""; this.innerHTML = "";
                    const values = new Set();
                    this.classList = { add: (n) => values.add(n), remove: (n) => values.delete(n),
                      toggle: (n, on) => (on ? values.add(n) : values.delete(n)), contains: (n) => values.has(n) };
                    // Anything else render() calls is a no-op.
                    return new Proxy(this, { get: (t, k) => (k in t ? t[k] : () => null) });
                  }
                  append(...nodes) { this.children.push(...nodes); }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                }
                const { createVocabDeckHelpers, createVocabDeckRenderer } = await import("./static/js/vocab/deck.js");
                const root = { createElement: () => new Element(), createElementNS: () => new Element() };
                const refs = new Proxy({ vocabFilterButtons: [], vocabRatingButtonList: [] }, {
                  get: (t, k) => (k in t ? t[k] : (t[k] = new Element())),
                });
                const summary = (total) => ({ total, due: 0, new: total, learning: 0, review: 0, next_due_at: "" });
                const state = { vocabDeck: {
                  summary: summary(0), summaryDay: "2026-12-17", cards: [], loading: false, error: "", query: "", bucket: "all",
                  review: { active: false, loading: false, error: "", cards: [], ratings: [], currentIndex: 0 },
                  detailDialog: { open: false, key: "" },
                } };
                const renderer = createVocabDeckRenderer({ state, refs, helpers: createVocabDeckHelpers({ root }), root });
                const shown = () => ({ empty: !refs.vocabEmptyState.hidden, controls: !refs.vocabBrowserControls.hidden, list: !refs.vocabCardList.hidden });
                renderer.render(); const empty = shown();
                state.vocabDeck.loading = true; renderer.render(); const reloading = shown();
                state.vocabDeck.loading = false; state.vocabDeck.summary = summary(1);
                state.vocabDeck.cards = [{ key: "baum", word: "der Baum", contexts: [], srs: { due_at: "" } }];
                refs.vocabCardList.children = [];
                refs.vocabTabPanel.hidden = true;
                renderer.render();
                const hiddenRows = refs.vocabCardList.children.length;
                refs.vocabTabPanel.hidden = false;
                renderer.renderCardList();
                const rows = refs.vocabCardList.children.length;
                const oneCard = shown();
                const texts = () => ({ ...shown(), note: !refs.vocabReviewNextDue.hidden,
                  heading: refs.vocabEmptyHeading.textContent, text: refs.vocabEmptyText.textContent });
                Object.assign(state.vocabDeck, { cards: [], bucket: "due" });
                state.vocabDeck.summary.next_due_at = new Date(Date.now() + 4 * 3600000).toISOString();
                renderer.render(); const caughtUp = texts();
                state.vocabDeck.query = "haus"; renderer.render(); const searching = texts();
                Object.assign(state.vocabDeck, { query: "hau", loading: true }); renderer.render(); const searchPending = texts();
                Object.assign(state.vocabDeck, { bucket: "all", loading: false }); renderer.render(); const searchingAll = texts();
                state.vocabDeck.cards = [{ key: "baum", word: "der Baum", contexts: [], srs: { due_at: "" } }];
                Object.assign(state.vocabDeck, { query: "", bucket: "all" }); renderer.render(); const all = texts();
                Object.assign(state.vocabDeck, { bucket: "due", summary: { ...summary(1), due: 1 } }); renderer.render(); const due = shown();
                Object.assign(state.vocabDeck, { cards: [], bucket: "new" }); renderer.render(); const filtered = texts();
                Object.assign(state.vocabDeck, { summary: summary(0) }); renderer.render(); const emptied = texts();
                state.serverStatus = { phone_connection: true }; renderer.render(); const onPhone = texts();
                console.log(JSON.stringify({ empty, reloading, oneCard, hiddenRows, rows, caughtUp, searching, searchPending, searchingAll, all, due, filtered, emptied, onPhone }));
            """
        )

        hidden_list = {"empty": True, "controls": False, "list": False}
        self.assertEqual(result["empty"], hidden_list)
        # A background reload keeps the empty state instead of flashing the search and filters.
        self.assertEqual(result["reloading"], hidden_list)
        self.assertEqual(result["oneCard"], {"empty": False, "controls": True, "list": True})
        self.assertEqual((result["hiddenRows"], result["rows"]), (0, 1))
        # Nothing due: the unsearched Due filter shows the caught-up screen, and every filter keeps the note.
        shows_list = {"empty": False, "controls": True, "list": True}
        self.assertEqual(result["caughtUp"], {
            "empty": True, "controls": True, "list": False, "note": True,
            "heading": "You’re all caught up", "text": "Your next card is due in 4 hours.",
        })
        no_matches = {**result["caughtUp"], "heading": "No matching cards"}
        self.assertEqual(result["searching"], {**no_matches, "text": "No cards match “haus” with these filters."})
        # The last answer stays until the new search is answered.
        self.assertEqual(result["searchPending"], result["searching"])
        self.assertEqual(result["searchingAll"], {**no_matches, "text": "No cards match “hau”."})
        self.assertEqual((result["filtered"]["empty"], result["filtered"]["text"]), (True, "No cards match these filters."))
        self.assertEqual(result["due"], shows_list)
        self.assertTrue(result["all"]["list"] and result["all"]["note"])
        self.assertEqual(result["emptied"]["heading"], "No cards yet")
        # A phone can review cards but not save them.
        self.assertIn("or add one yourself", result["emptied"]["text"])
        self.assertIn("on your computer", result["onPhone"]["text"])

    def test_deleting_the_last_matching_card_shows_the_no_matches_state(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.localStorage = { getItem: () => null };
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            class Element extends HTMLButtonElement {
              constructor() {
                super();
                Object.assign(this, { hidden: false, textContent: "", dataset: {}, style: {}, listeners: {},
                  classList: { add() {}, remove() {}, toggle() {}, contains: () => false } });
                // Anything else the deck calls is a no-op.
                return new Proxy(this, { get: (t, k) => (k in t ? t[k] : () => null) });
              }
              addEventListener(name, callback) { this.listeners[name] = callback; }
            }
            const { createVocabDeckController, createVocabDeckHelpers, createVocabDeckRenderer } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const root = { createElement: () => new Element(), createElementNS: () => new Element(), contains: () => false };
            const refs = new Proxy({ vocabFilterButtons: [], vocabRatingButtonList: [] }, {
              get: (t, k) => (k in t ? t[k] : (t[k] = new Element())),
            });
            const state = createAppState(), deck = state.vocabDeck, helpers = createVocabDeckHelpers({ root });
            const card = (key) => ({ key, word: key, contexts: [], srs: { due_at: "" } });
            const saved = new Set(["Haus", "Haustür", "Tür"]);
            Object.assign(deck, { cards: [card("Haus"), card("Haustür")], query: "haus", needsRefresh: false, loading: false,
              summary: { total: 3, due: 1, new: 3, learning: 0, review: 0, next_due_at: "" }, summaryDay: "2026-12-29" });
            const controller = createVocabDeckController({
              state, refs, root, helpers, renderer: createVocabDeckRenderer({ state, refs, helpers, root }), windowRef: {},
              api: {
                async deleteVocabCard(key) {
                  saved.delete(key);
                  return { summary: { total: saved.size, due: 1, counted_on: "2026-12-29" } };
                },
                getVocabDeck: async ({query}) => ({
                  summary: deck.summary, cards: [...saved].filter(word => word.toLowerCase().includes(query)).map(card),
                }),
              },
            });
            controller.bindEvents();
            const remove = async (key) => {
              Object.assign(deck.deleteDialog, { key, word: key });
              await refs.confirmDeleteVocabButton.listeners.click();
            };
            await remove("Haus");
            assert.deepEqual([refs.vocabEmptyState.hidden, refs.vocabCardList.hidden], [true, false]);
            await remove("Haustür");
            assert.deepEqual([refs.vocabEmptyState.hidden, refs.vocabCardList.hidden], [false, true]);
            assert.equal(refs.vocabEmptyText.textContent, "No cards match “haus”.");
            assert.equal(refs.vocabClearFiltersButton.hidden, false);
            // The card going is the confirmation; a message above the list would move it.
            assert.equal(refs.vocabDeckStatus.textContent, "");

            deck.query = "";
            await controller.loadDeck();
            // Another tab added Baum before we deleted the only card we knew about.
            saved.add("Baum");
            await remove("Tür");
            assert.deepEqual(deck.cards.map(c => c.word), ["Baum"]);
            assert.deepEqual([refs.vocabEmptyState.hidden, refs.vocabCardList.hidden], [true, false]);
            assert.equal(deck.needsRefresh, false);

            saved.add("Ast");
            await controller.loadDeck();
            saved.delete("Ast");
            await remove("Baum");
            assert.deepEqual(deck.cards, []);
            assert.equal(refs.vocabEmptyHeading.textContent, "No cards yet");
            console.log(true);
        """)

    def test_manual_card_dialog_copies_prompt_previews_markdown_and_saves(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class ClassList {
                  constructor() {
                    this.values = new Set();
                  }
                  toggle(name, active) {
                    if (active) {
                      this.values.add(name);
                    } else {
                      this.values.delete(name);
                    }
                  }
                }

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                    this.title = "";
                    this.attributes = {};
                    this.classList = new ClassList();
                    this.focusCount = 0;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                class FakeButton extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                    this.title = "";
                    this.attributes = {};
                    this.classList = new ClassList();
                    this.focusCount = 0;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                class FakeDialog extends FakeElement {
                  constructor() {
                    super();
                    this.open = false;
                    this.showCount = 0;
                    this.closeCount = 0;
                  }
                  showModal() {
                    this.open = true;
                    this.showCount += 1;
                  }
                  close() {
                    this.open = false;
                    this.closeCount += 1;
                  }
                }

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const summary = { total: 2, due: 2, new: 2, learning: 0, review: 0 };
                const state = {
                  vocabDeck: {
                    summary: { total: 0, due: 0, new: 0, learning: 0, review: 0 },
                    cards: [],
                    loading: false,
                    error: "",
                    needsRefresh: false,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: [],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: false,
                      revealed: false,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 0,
                    },
                    addDialog: {},
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };
                const addButton = new FakeButton();
                const dialog = new FakeDialog();
                const wordInput = new FakeElement();
                const sentenceField = new FakeElement();
                const sentenceInput = new FakeElement();
                const meaningInput = new FakeElement();
                const meaningPreview = new FakeElement();
                const copyPromptButton = new FakeButton();
                const previewButton = new FakeButton();
                const status = new FakeElement();
                const cancelButton = new FakeButton();
                const confirmButton = new FakeButton();
                const saveCalls = [];
                const attemptedWords = [];
                const savedCards = [];
                const previewCalls = [];
                const copiedPrompts = [];
                const deckStatuses = [];
                let deckCalls = 0;
                let failLaufenOnce = true;

                const renderer = {
                  setStatus(text, tone = "") {
                    deckStatuses.push({ text, tone });
                  },
                  render() {},
                  renderDeleteVocabDialog() {},
                };
                const controller = createVocabDeckController({
                  state,
                  api: {
                    async saveVocabCard(payload) {
                      attemptedWords.push(payload.word);
                      if (payload.word === "laufen" && failLaufenOnce) {
                        failLaufenOnce = false;
                        throw new Error("Disk write failed.");
                      }
                      saveCalls.push(payload);
                      const canonicalKey = ["läuft", "laufen"].includes(payload.word)
                        ? "laufen"
                        : payload.word.toLocaleLowerCase();
                      const card = {
                        key: canonicalKey,
                        word: payload.word,
                        surface_word: payload.surface_word,
                        contexts: [{
                          context: payload.context,
                          context_hidden: payload.context_hidden,
                          meaning_markdown: payload.meaning_markdown,
                        }],
                        srs: { status: "new", due_at: "2026-01-01T00:00:00+00:00" },
                      };
                      return { card, summary };
                    },
                    async getVocabDeck() {
                      deckCalls += 1;
                      return { cards: savedCards, summary };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer,
                  refs: {
                    vocabAddButton: addButton,
                    addVocabDialog: dialog,
                    addVocabWordInput: wordInput,
                    addVocabSentenceField: sentenceField,
                    addVocabSentenceInput: sentenceInput,
                    addVocabMeaningInput: meaningInput,
                    addVocabMeaningPreview: meaningPreview,
                    addVocabCopyPromptButton: copyPromptButton,
                    addVocabPreviewButton: previewButton,
                    addVocabDialogStatus: status,
                    cancelAddVocabButton: cancelButton,
                    confirmAddVocabButton: confirmButton,
                  },
                  onCardSaved(card, nextSummary) {
                    savedCards.push(card);
                    state.vocabDeck.summary = nextSummary;
                  },
                  renderMarkdownPreview(container, markdown, options) {
                    previewCalls.push({ markdown, emptyMessage: options.emptyMessage });
                    container.textContent = `preview:${markdown}`;
                  },
                  async writeClipboardText(prompt) {
                    copiedPrompts.push(prompt);
                  },
                  root: { contains: () => true },
                  windowRef: {
                    HTMLDialogElement: FakeDialog,
                    requestAnimationFrame(callback) {
                      callback();
                    },
                  },
                });

                wordInput.value = "stale word";
                meaningInput.value = "stale meaning";
                controller.openAddVocabDialog();
                const openedSnapshot = {
                  dialogOpen: dialog.open,
                  word: wordInput.value,
                  meaning: meaningInput.value,
                  wordFocusCount: wordInput.focusCount,
                  copyPromptDisabled: copyPromptButton.disabled,
                };

                meaningInput.value = "**house**";
                controller.toggleAddVocabPreview();
                const previewSnapshot = {
                  inputHidden: meaningInput.hidden,
                  previewHidden: meaningPreview.hidden,
                  previewText: meaningPreview.textContent,
                  pressed: previewButton.attributes["aria-pressed"],
                };
                controller.toggleAddVocabPreview();

                wordInput.value = "  Haus  ";
                await controller.copyAddVocabPrompt();
                const promptSnapshot = {
                  status: status.textContent,
                  prompt: copiedPrompts[0] || "",
                };
                meaningInput.value = [
                  "## Example sentence",
                  "Das Haus ist alt.",
                  "",
                  "**Dictionary form:** das Haus",
                  "",
                  "## Meaning in this sentence",
                  "House.",
                ].join("\\n");
                await controller.submitAddVocabCard();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const hiddenContextSnapshot = {
                  dialogOpen: dialog.open,
                  addButtonFocusCount: addButton.focusCount,
                  wordAfterSave: wordInput.value,
                  status: deckStatuses.find((entry) => entry.text.includes("Haus")) || null,
                };

                const normalizedHiddenContext = state.vocabDeck.cards
                  .find((card) => card.word === "Haus")
                  ?.contexts?.[0] || null;

                controller.openAddVocabDialog();
                wordInput.value = "Baum, laufen, Baum";
                await controller.copyAddVocabPrompt();
                const multiPrompt = copiedPrompts[1] || "";
                meaningInput.value = [
                  "# Vocabulary card: Baum",
                  "",
                  "## Example sentence",
                  "Der Baum ist alt.",
                  "",
                  "**Dictionary form:** der Baum",
                  "",
                  "## Meaning in this sentence",
                  "Tree.",
                  "",
                  "# Vocabulary card: laufen",
                  "",
                  "## Example sentence",
                  "Wir laufen jeden Morgen.",
                  "",
                  "**Dictionary form:** laufen",
                  "",
                  "## Meaning in this sentence",
                  "To run.",
                ].join("\\n");
                await controller.submitAddVocabCard();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const partialFailureSnapshot = {
                  dialogOpen: dialog.open,
                  status: status.textContent,
                  remainingWords: wordInput.value,
                  remainingDraft: meaningInput.value,
                  reconciledWords: savedCards.map((card) => card.word),
                };
                await controller.submitAddVocabCard();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const multiStatus = [...deckStatuses]
                  .reverse()
                  .find((entry) => entry.text.includes("Added 2 cards")) || null;

                controller.openAddVocabDialog();
                wordInput.value = "läuft, laufen";
                meaningInput.value = [
                  "# Vocabulary card: läuft",
                  "## Example sentence",
                  "Er läuft jeden Morgen.",
                  "**Dictionary form:** laufen",
                  "## Meaning",
                  "Runs.",
                  "# Vocabulary card: laufen",
                  "## Example sentence",
                  "Wir laufen zum Bahnhof.",
                  "**Dictionary form:** laufen",
                  "## Meaning",
                  "To run.",
                ].join("\\n");
                await controller.submitAddVocabCard();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const mergedStatus = [...deckStatuses]
                  .reverse()
                  .find((entry) => entry.text.includes("matching dictionary forms were merged")) || null;

                const priorSaveCount = saveCalls.length;
                const priorCopiedCount = copiedPrompts.length;
                sentenceInput.value = "stale sentence";
                controller.openAddVocabDialog();
                const sentenceSnapshot = () => ({
                  grayed: sentenceField.classList.values.has("is-disabled"),
                  disabled: sentenceInput.disabled,
                  placeholder: sentenceInput.placeholder,
                  value: sentenceInput.value,
                });
                const sentenceOpenSnapshot = sentenceSnapshot();
                wordInput.value = "Weg";
                controller.renderAddVocabDialog();
                sentenceInput.value = "Der Weg ist weit.";
                wordInput.value = "Weg,";
                controller.renderAddVocabDialog();
                const sentenceCommaSnapshot = sentenceSnapshot();
                wordInput.value = "Weg";
                controller.renderAddVocabDialog();
                const sentenceSameWordSnapshot = sentenceSnapshot();
                wordInput.value = "Weg, Baum";
                controller.renderAddVocabDialog();
                wordInput.value = "Baum";
                controller.renderAddVocabDialog();
                const sentenceChangedWordSnapshot = sentenceSnapshot();
                wordInput.value = "Weg";
                controller.renderAddVocabDialog();
                sentenceInput.value = "  Wir sind auf dem\\n  Weg nach Hause.  ";
                await controller.copyAddVocabPrompt();
                const sentencePrompt = copiedPrompts[priorCopiedCount] || "";
                meaningInput.value = [
                  "## Example sentence",
                  "Der Weg ist lang.",
                  "",
                  "**Dictionary form:** der Weg",
                  "",
                  "## Meaning in this sentence",
                  "Way.",
                ].join("\\n");
                await controller.submitAddVocabCard();
                const sentenceConflictSnapshot = {
                  dialogOpen: dialog.open,
                  status: status.textContent,
                  saveCount: saveCalls.length - priorSaveCount,
                };
                await controller.submitAddVocabCard();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const sentenceSaveCalls = saveCalls.splice(priorSaveCount);

                console.log(JSON.stringify({
                  sentenceOpenSnapshot,
                  sentenceCommaSnapshot,
                  sentenceSameWordSnapshot,
                  sentenceChangedWordSnapshot,
                  sentenceConflictSnapshot,
                  sentencePrompt,
                  sentenceSaveCalls,
                  openedSnapshot,
                  previewSnapshot,
                  previewCalls,
                  promptSnapshot,
                  multiPrompt,
                  multiStatus,
                  mergedStatus,
                  partialFailureSnapshot,
                  attemptedWords,
                  saveCalls,
                  hiddenContextSnapshot,
                  normalizedHiddenContext,
                  savedCount: savedCards.length,
                  deckCalls,
                  finalSummary: state.vocabDeck.summary,
                  dialogShowCount: dialog.showCount,
                  dialogCloseCount: dialog.closeCount,
                }));
            """
        )

        self.assertEqual(
            result["openedSnapshot"],
            {
                "dialogOpen": True,
                "word": "",
                "meaning": "",
                "wordFocusCount": 1,
                "copyPromptDisabled": True,
            },
        )
        self.assertEqual(
            result["previewSnapshot"],
            {
                "inputHidden": True,
                "previewHidden": False,
                "previewText": "preview:**house**",
                "pressed": "true",
            },
        )
        self.assertEqual(result["promptSnapshot"]["status"], "")
        self.assertIn("## Example sentence", result["promptSnapshot"]["prompt"])
        self.assertIn("Write the German sentence as plain text", result["promptSnapshot"]["prompt"])
        self.assertIn('Target word as shown: "Haus"', result["promptSnapshot"]["prompt"])
        self.assertNotIn('Sentence: ""', result["promptSnapshot"]["prompt"])
        self.assertEqual(
            result["saveCalls"],
            [
                {
                    "word": "Haus",
                    "surface_word": "Haus",
                    "context": "Das Haus ist alt.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": (
                        "**Dictionary form:** das Haus\n\n"
                        "## Meaning in this sentence\nHouse."
                    ),
                },
                {
                    "word": "Baum",
                    "surface_word": "Baum",
                    "context": "Der Baum ist alt.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": (
                        "**Dictionary form:** der Baum\n\n"
                        "## Meaning in this sentence\nTree."
                    ),
                },
                {
                    "word": "laufen",
                    "surface_word": "laufen",
                    "context": "Wir laufen jeden Morgen.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": (
                        "**Dictionary form:** laufen\n\n"
                        "## Meaning in this sentence\nTo run."
                    ),
                },
                {
                    "word": "läuft",
                    "surface_word": "läuft",
                    "context": "Er läuft jeden Morgen.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": "**Dictionary form:** laufen\n## Meaning\nRuns.",
                },
                {
                    "word": "laufen",
                    "surface_word": "laufen",
                    "context": "Wir laufen zum Bahnhof.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": "**Dictionary form:** laufen\n## Meaning\nTo run.",
                },
            ],
        )
        self.assertFalse(result["hiddenContextSnapshot"]["dialogOpen"])
        self.assertEqual(result["hiddenContextSnapshot"]["addButtonFocusCount"], 1)
        self.assertEqual(result["hiddenContextSnapshot"]["wordAfterSave"], "")
        self.assertEqual(
            result["hiddenContextSnapshot"]["status"],
            {"text": 'Added "Haus" to Vocab.', "tone": ""},
        )
        self.assertIn("Create exactly 2 vocabulary card response sections", result["multiPrompt"])
        self.assertIn("# Vocabulary card: <target word exactly as entered>", result["multiPrompt"])
        self.assertIn('1. "Baum"', result["multiPrompt"])
        self.assertIn('2. "laufen"', result["multiPrompt"])
        self.assertEqual(
            result["partialFailureSnapshot"],
            {
                "dialogOpen": True,
                "status": (
                    "Saved 1 of 2 entries. Disk write failed. "
                    "Retry to create the remaining 1."
                ),
                "remainingWords": "laufen",
                "remainingDraft": (
                    "## Example sentence\n"
                    "Wir laufen jeden Morgen.\n\n"
                    "**Dictionary form:** laufen\n\n"
                    "## Meaning in this sentence\n"
                    "To run."
                ),
                "reconciledWords": ["Haus", "Baum"],
            },
        )
        self.assertEqual(
            result["attemptedWords"],
            ["Haus", "Baum", "laufen", "laufen", "läuft", "laufen", "Weg"],
        )
        self.assertEqual(result["multiStatus"], {"text": "Added 2 cards to Vocab.", "tone": ""})
        self.assertEqual(
            result["mergedStatus"],
            {
                "text": (
                    "Saved 2 entries as 1 vocabulary card; "
                    "matching dictionary forms were merged."
                ),
                "tone": "",
            },
        )
        self.assertEqual(result["savedCount"], 6)
        self.assertEqual(result["deckCalls"], 5)
        self.assertEqual(result["finalSummary"]["total"], 2)
        self.assertEqual(
            result["normalizedHiddenContext"],
            {
                "context": "Das Haus ist alt.",
                "source_title": "",
                "meaning_markdown": (
                    "**Dictionary form:** das Haus\n\n"
                    "## Meaning in this sentence\nHouse."
                ),
                "surface_word": "",
                "context_hidden": False,
                "saved_at": "",
            },
        )
        self.assertEqual(result["dialogShowCount"], 4)
        self.assertEqual(result["dialogCloseCount"], 4)
        enabled_placeholder = "Sentence where you saw the word"
        unavailable_placeholder = "Only available for a single word"
        self.assertEqual(
            result["sentenceOpenSnapshot"],
            {"grayed": False, "disabled": False, "placeholder": enabled_placeholder, "value": ""},
        )
        self.assertEqual(
            result["sentenceCommaSnapshot"],
            {
                "grayed": True,
                "disabled": True,
                "placeholder": unavailable_placeholder,
                "value": "Der Weg ist weit.",
            },
        )
        self.assertEqual(
            result["sentenceSameWordSnapshot"],
            {
                "grayed": False,
                "disabled": False,
                "placeholder": enabled_placeholder,
                "value": "Der Weg ist weit.",
            },
        )
        self.assertEqual(
            result["sentenceChangedWordSnapshot"],
            {"grayed": False, "disabled": False, "placeholder": enabled_placeholder, "value": ""},
        )
        self.assertEqual(
            result["sentenceConflictSnapshot"],
            {
                "dialogOpen": True,
                "status": (
                    "The meaning explains a different example sentence. "
                    "Copy the prompt again to explain your sentence, "
                    "or press Save card again to save it anyway."
                ),
                "saveCount": 0,
            },
        )
        self.assertIn('Sentence: "Wir sind auf dem Weg nach Hause."', result["sentencePrompt"])
        self.assertNotIn("## Example sentence", result["sentencePrompt"])
        self.assertEqual(
            result["sentenceSaveCalls"],
            [
                {
                    "word": "Weg",
                    "surface_word": "Weg",
                    "context": "Wir sind auf dem Weg nach Hause.",
                    "context_hidden": False,
                    "source_title": "",
                    "meaning_markdown": (
                        "**Dictionary form:** der Weg\n\n"
                        "## Meaning in this sentence\nWay."
                    ),
                },
            ],
        )

    def test_manual_card_dialog_validates_and_retains_failed_draft(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                    this.title = "";
                    this.attributes = {};
                    this.classList = { toggle() {} };
                    this.focusCount = 0;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }
                class FakeButton extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                    this.title = "";
                    this.attributes = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const wordInput = new FakeElement();
                const meaningInput = new FakeElement();
                const meaningPreview = new FakeElement();
                const previewButton = new FakeButton();
                const status = new FakeElement();
                const cancelButton = new FakeButton();
                const confirmButton = new FakeButton();
                let saveCalls = 0;
                const state = {
                  vocabDeck: {
                    summary: {},
                    cards: [],
                    review: { cards: [], active: false },
                    addDialog: { open: true },
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };
                const controller = createVocabDeckController({
                  state,
                  api: {
                    async saveVocabCard() {
                      saveCalls += 1;
                      throw new Error("Disk is read-only.");
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer: {
                    setStatus() {},
                    render() {},
                  },
                  refs: {
                    addVocabWordInput: wordInput,
                    addVocabMeaningInput: meaningInput,
                    addVocabMeaningPreview: meaningPreview,
                    addVocabPreviewButton: previewButton,
                    addVocabDialogStatus: status,
                    cancelAddVocabButton: cancelButton,
                    confirmAddVocabButton: confirmButton,
                  },
                  root: {},
                  windowRef: {},
                });

                meaningInput.value = "house";
                await controller.submitAddVocabCard();
                const validationSnapshot = {
                  status: status.textContent,
                  wordFocusCount: wordInput.focusCount,
                  saveCalls,
                };

                wordInput.value = "Haus, Baum";
                meaningInput.value = [
                  "# Vocabulary card: Baum",
                  "## Example sentence",
                  "Der Baum ist alt.",
                  "## Meaning",
                  "Tree.",
                  "# Vocabulary card: Huas",
                  "## Example sentence",
                  "Das Haus ist alt.",
                  "## Meaning",
                  "House.",
                ].join("\\n");
                await controller.submitAddVocabCard();
                const multiValidationSnapshot = {
                  status: status.textContent,
                  meaningFocusCount: meaningInput.focusCount,
                  saveCalls,
                };

                wordInput.value = "Haus";
                meaningInput.value = "**house**";
                await controller.submitAddVocabCard();

                console.log(JSON.stringify({
                  validationSnapshot,
                  multiValidationSnapshot,
                  failureSnapshot: {
                    status: status.textContent,
                    word: wordInput.value,
                    meaning: meaningInput.value,
                    pending: state.vocabDeck.addDialog.pending,
                    open: state.vocabDeck.addDialog.open,
                    confirmDisabled: confirmButton.disabled,
                    saveCalls,
                  },
                }));
            """
        )

        self.assertEqual(
            result["validationSnapshot"],
            {
                "status": "Enter at least one German word.",
                "wordFocusCount": 1,
                "saveCalls": 0,
            },
        )
        self.assertEqual(
            result["multiValidationSnapshot"],
            {
                "status": "Paste one complete AI card section for each German word.",
                "meaningFocusCount": 1,
                "saveCalls": 0,
            },
        )
        self.assertEqual(
            result["failureSnapshot"],
            {
                "status": "Disk is read-only.",
                "word": "Haus",
                "meaning": "**house**",
                "pending": False,
                "open": True,
                "confirmDisabled": False,
                "saveCalls": 1,
            },
        )

    def test_undo_reveal_and_last_rating_including_after_completion(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), review = state.vocabDeck.review;
            const button = () => ({addEventListener(event, fn) { this[event] = fn; }, focus() {}});
            const reveal = button(), undo = button(), calls = [];
            let fail = false;
            const controller = createVocabDeckController({
              state, root:{}, windowRef:{},
              refs:{vocabStartReviewButton:button(), vocabEndReviewButton:button(), vocabRevealButton:reveal,
                vocabUndoButton:undo, vocabSearchInput:button(), vocabRatingButtonList:[], vocabFilterButtons:[]},
              renderer:{setStatus() {}, render() {}, currentReviewCard: () => review.cards[0]},
              api:{async submitVocabReview(payload) {
                calls.push(payload);
                if (fail) throw new Error("offline");
                return {summary:{due:payload.undo_token ? 2 : 1}, card:{key:payload.card_key}, undo_token:"token"};
              }},
            });
            controller.bindEvents();
            Object.assign(review, {active:true, cards:[{key:"haus"}, {key:"baum"}], sessionTotal:2});
            reveal.click();
            await undo.click();
            assert.equal(review.revealed, false);
            assert.deepEqual(calls, []);
            reveal.click();
            await controller.submitReview("easy");
            reveal.click();
            await undo.click();
            assert.equal(review.cards[0].key, "baum");
            fail = true;
            await undo.click();
            assert.deepEqual([review.ratings.length, review.revealed, review.cards.length], [1,false,1]);
            fail = false;
            await Promise.all([undo.click(), undo.click()]);
            assert.equal(calls.length, 3);
            assert.deepEqual(calls.at(-1), {card_key:"haus", undo_token:"token"});
            assert.deepEqual(review.cards.map(c => c.key), ["haus","baum"]);
            assert.deepEqual([review.ratings, review.revealed, state.vocabDeck.summary.due], [[],true,2]);
            await controller.submitReview("hard");
            reveal.click();
            await controller.submitReview("again");
            assert.equal(review.cards.length, 0);
            await undo.click();
            assert.deepEqual([review.cards[0].key, review.ratings, review.revealed], ["baum",["hard"],true]);
            console.log(true);
        """)

    def test_rating_replies_cannot_change_a_new_review_session(self):
        result = self.run_node_script("""
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState();
            const review = state.vocabDeck.review;
            state.vocabDeck.needsRefresh = false;
            state.vocabDeck.summary.due = 1;
            let finish, submitted = 0, reloads = 0;
            const controller = createVocabDeckController({
              state, root: {}, windowRef: {}, refs: {},
              renderer: {
                currentReviewCard: () => review.cards[0], setStatus() {}, render() {},
                endReviewSession() { review.active = false; review.loading = false; review.requestId++; },
              },
              api: {
                submitVocabReview() {
                  submitted++;
                  if (review.doubleClick) throw new Error("duplicate");
                  return new Promise((resolve, reject) => {
                    finish = failed => failed ? reject(new Error("late")) : resolve({summary: {due: 9}});
                  });
                },
                async getVocabDeck() { reloads++; return {cards: [], summary: {due:0, next_due_at:"2026-03-01T10:01:00Z"}}; },
                async getVocabReview() { return {cards: [{key:"neu", word:"Neu"}], summary: {due:1}}; },
              },
            });
            const untouched = [];
            for (const failed of [false, true]) {
              Object.assign(review, {active:true, revealed:true, cards:[{key:"alt"}], sessionTotal:1});
              const old = controller.submitReview("good");
              review.doubleClick = true;
              await controller.submitReview("again");
              review.doubleClick = false;
              controller.endReviewSession({cancelPending:true});
              review.active = true;
              await controller.loadReviewQueue();
              review.loading = true;
              const snapshot = JSON.stringify(state.vocabDeck);
              finish(failed);
              await old;
              untouched.push(snapshot === JSON.stringify(state.vocabDeck));
              review.loading = false;
            }
            const beforeExit = reloads;
            review.revealed = true;
            const pending = controller.submitReview("good");
            controller.endReviewSession({cancelPending:true});
            finish(false);
            await pending;
            const {due, next_due_at} = state.vocabDeck.summary;
            console.log(JSON.stringify({submitted, beforeExit, reloads, untouched, due, next_due_at}));
        """)
        self.assertEqual(result, {
            "submitted": 3, "beforeExit": 0, "reloads": 1, "untouched": [True, True],
            "due": 0, "next_due_at": "2026-03-01T10:01:00Z",
        })

    def test_exit_rating_retries_a_failed_refresh_without_replacing_a_newer_summary(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            for (const newerSave of [false, true]) {
              const state = createAppState(), deck = state.vocabDeck, review = deck.review;
              const summary = {due:0, next_due_at:"2026-03-01T10:01:00Z"};
              const latest = newerSave ? {due:2, next_due_at:"2026-03-01T10:02:00Z"} : summary;
              let finish, reads = 0, ratings = 0;
              const controller = createVocabDeckController({
                state, root:{}, windowRef:{}, refs:{},
                renderer:{
                  currentReviewCard: () => review.cards[0], setStatus() {}, render() {},
                  endReviewSession() { review.active = false; review.loading = false; review.requestId++; },
                },
                api:{
                  submitVocabReview() { ratings++; return new Promise(resolve => { finish = resolve; }); },
                  async getVocabDeck() {
                    if (++reads === 1) throw new Error("offline");
                    return {summary:latest, cards:[{word:"Haus", is_due:false}]};
                  },
                },
              });
              controller.setDeckSummary({due:1});
              deck.needsRefresh = false;
              Object.assign(review, {active:true, revealed:true, cards:[{key:"haus"}]});
              const rating = controller.submitReview("good");
              controller.endReviewSession({cancelPending:true});
              if (newerSave) controller.setDeckSummary(latest);
              finish({summary});
              await rating;
              assert.equal(deck.error, "offline");
              assert.equal(deck.needsRefresh, true);
              assert.equal(deck.summary.due, latest.due);
              assert.equal(deck.summary.next_due_at, latest.next_due_at);
              await controller.refreshData();
              assert.deepEqual([ratings, reads, review.active], [1, 2, false]);
              assert.deepEqual([deck.error, deck.needsRefresh, deck.cards[0].is_due], ["", false, false]);
            }
            console.log(true);
        """)

    def test_refresh_only_fetches_browse_cards_and_preserves_a_running_review(self):
        result = self.run_node_script("""
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const api = await import("./static/js/api.js");
            const state = createAppState();
            const requests = [];
            globalThis.fetch = async path => {
              requests.push(path);
              return {ok:true, text:async () => JSON.stringify({summary:{due:2}, cards:[]})};
            };
            const controller = createVocabDeckController({
              state, api, root:{}, windowRef:{}, refs:{}, renderer:{setStatus() {}, render() {}},
            });
            state.vocabDeck.query = "Haus";
            await controller.refreshData();
            const review = state.vocabDeck.review;
            Object.assign(review, {active:true, revealed:true, cards:[{key:"alt"}], ratings:["good","hard"]});
            const before = JSON.stringify(review);
            await controller.refreshData({silent:true});
            console.log(JSON.stringify({requests, due:state.vocabDeck.summary.due, unchanged:before === JSON.stringify(review)}));
        """)
        self.assertEqual(result["requests"], ["/api/vocab/deck?q=Haus&bucket=all&review_delays=0"] * 2)
        self.assertEqual(result["due"], 2)
        self.assertTrue(result["unchanged"])

    def test_hidden_counts_defer_rows_and_cannot_replace_a_newer_browse(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const api = await import("./static/js/api.js");
            const state = createAppState(), deck = state.vocabDeck;
            const panel = {hidden:true}, calls = [];
            globalThis.fetch = path => new Promise(resolve => calls.push({
              path, finish: payload => resolve({ok:true, text:async () => JSON.stringify(payload)}),
            }));
            const controller = createVocabDeckController({
              state, api, root:{}, windowRef:{}, refs:{vocabTabPanel:panel}, renderer:{setStatus() {}, render() {}},
            });
            const startup = controller.loadDeck({silent:true, summaryOnly:true});
            assert.match(calls[0].path, /summary_only=1/);
            calls[0].finish({summary:{due:3, counted_on:"2026-03-01"}, cards:[]});
            await startup;
            assert.deepEqual([deck.summary.due, deck.needsRefresh, deck.loading], [3, true, false]);
            const background = controller.refreshIfDue(new Date(2026, 2, 2));
            assert.match(calls[1].path, /summary_only=1/);
            panel.hidden = false;
            const browse = controller.refreshData();
            assert.doesNotMatch(calls[2].path, /summary_only/);
            calls[2].finish({summary:{due:1}, cards:[{word:"Haus"}]});
            await browse;
            calls[1].finish({summary:{due:4}, cards:[]});
            await background;
            assert.deepEqual([deck.summary.due, deck.needsRefresh, deck.cards[0].word], [1, false, "Haus"]);
            console.log(true);
        """)

    def test_matching_reads_share_work_until_filters_change_or_a_write_completes(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), deck = state.vocabDeck;
            const calls = [];
            const controller = createVocabDeckController({
              state, root:{}, windowRef:{}, refs:{}, renderer:{setStatus() {}, render() {}},
              api:{ getVocabDeck(options) {
                return new Promise((resolve, reject) => calls.push({...options, resolve, reject}));
              }},
            });
            const startup = controller.refreshData({silent:true});
            const tab = controller.refreshData();
            assert.equal(calls.length, 1);
            calls[0].resolve({summary:{due:1}, cards:[]});
            await Promise.all([startup, tab]);
            assert.equal(deck.loading, false);

            const old = controller.loadDeck();
            deck.query = "Haus";
            const search = controller.loadDeck();
            deck.bucket = "due";
            const filter = controller.loadDeck();
            assert.equal(calls.length, 4);
            calls[2].resolve({summary:{due:7}});
            await search;
            const sameFilter = controller.refreshData();
            assert.equal(calls.length, 4);
            assert.deepEqual([calls[3].query, calls[3].bucket], ["Haus", "due"]);
            controller.setDeckSummary({due:2});
            const saved = controller.refreshData();
            assert.equal(calls.length, 5);
            calls[4].resolve({summary:{due:2}, cards:[{word:"Haus"}]});
            await saved;
            calls[1].reject(new Error("superseded"));
            calls[3].resolve({summary:{due:7}, cards:[]});
            await Promise.all([old, filter, sameFilter]);
            assert.deepEqual([deck.summary.due, deck.cards[0].word, deck.error], [2, "Haus", ""]);
            const failure = controller.refreshData();
            calls[5].reject(new Error("offline"));
            await failure;
            assert.equal(deck.error, "offline");
            const retry = controller.refreshData();
            calls[6].resolve({summary:{due:1}});
            await retry;
            assert.equal(deck.error, "");
            console.log(true);
        """)

    def test_delayed_search_and_review_cannot_replace_newer_counts_or_rows(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const before = {summary:{due:1}, cards:[{word:"Haus", is_due:true}]};
            const summary = {due:0, counted_on:"2026-03-01", next_due_at:"2026-03-01T10:01:00Z"};
            for (const delayed of ["browse", "review"]) {
              const state = createAppState(), deck = state.vocabDeck;
              let finish;
              function read(kind) {
                if (kind === delayed && !finish) return new Promise(resolve => { finish = resolve; });
                return {summary, cards:kind === "browse" ? [{word:"Haus", is_due:false}] : []};
              }
              const controller = createVocabDeckController({
                state, root:{}, windowRef:{}, refs:{},
                renderer:{setStatus() {}, render() {}, endReviewSession() { deck.review.active = false; }},
                api:{ getVocabDeck:() => read("browse"), getVocabReview:() => read("review") },
              });
              deck.query = "Haus";
              deck.review.active = true;
              const pending = delayed === "browse" ? controller.loadDeck() : controller.loadReviewQueue();
              if (delayed === "browse") await controller.loadReviewQueue();
              else await controller.loadDeck();
              assert.equal(deck.summary.due, 0);
              finish(before);
              await pending;
              assert.equal(deck.summary.due, 0);
              assert.equal(deck.summary.next_due_at, summary.next_due_at);
              assert.equal(deck.summaryDay, summary.counted_on);
              assert.equal(deck.cards[0].is_due, false);
              assert.equal(deck.review.cards.length, 0);
              assert.equal(deck.review.active || deck.review.loading || deck.loading, false);
            }
            console.log(true);
        """)

    def test_review_refreshes_the_filter_on_exit_when_the_search_finished_first(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            for (const remaining of [0, 1]) {
              const state = createAppState(), deck = state.vocabDeck;
              const calls = [];
              const old = {key:"haus", word:"Haus", is_due:true};
              const summary = {total:2, due:remaining};
              let finish;
              const controller = createVocabDeckController({
                state, root:{}, windowRef:{}, refs:{},
                renderer:{setStatus() {}, render() {}, currentReviewCard: () => deck.review.cards[0],
                  endReviewSession() { deck.review.active = false; }},
                api:{
                  async getVocabDeck({query, bucket}) {
                    calls.push([query, bucket]);
                    return calls.length === 1
                      ? {summary:{total:2, due:1}, cards:[old], updated_at:"before"}
                      : {summary, cards:[], updated_at:"after"};
                  },
                  getVocabReview() { return new Promise(resolve => { finish = resolve; }); },
                },
              });
              deck.query = "Haus";
              deck.bucket = "due";
              const search = controller.loadDeck();
              deck.review.active = true;
              const review = controller.loadReviewQueue();
              await search;
              assert.equal(deck.cards[0].is_due, true);
              finish({summary, cards:remaining ? [{key:"baum", word:"Baum"}] : [], updated_at:"after"});
              await review;
              if (remaining) {
                assert.equal(deck.review.active, true);
                assert.equal(deck.review.cards[0].key, "baum");
                await controller.endReviewSession({cancelPending:true});
              }
              assert.equal(deck.review.active, false);
              assert.deepEqual(calls, [["Haus","due"], ["Haus","due"]]);
              assert.equal(deck.summary.due, remaining);
              assert.deepEqual(deck.cards, []);
            }
            console.log(true);
        """)

    def test_start_review_defers_a_pending_search_until_exit(self):
        self.run_node_script("""
            import assert from "node:assert/strict";
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState(), deck = state.vocabDeck;
            const button = () => ({addEventListener(event, fn) { this[event] = fn; }});
            const search = button(), start = button(), exit = button();
            const calls = [];
            let timer, finish;
            const controller = createVocabDeckController({
              state, root:{},
              refs:{vocabStartReviewButton:start, vocabEndReviewButton:exit, vocabRevealButton:button(),
                vocabSearchInput:search, vocabRatingButtonList:[], vocabFilterButtons:[]},
              windowRef:{setTimeout(fn) { timer = fn; return 1; }, clearTimeout() { timer = null; }},
              renderer:{setStatus() {}, render() {}, currentReviewCard: () => deck.review.cards[0],
                endReviewSession() { deck.review.active = false; }},
              api:{
                async getVocabDeck({query}) {
                  calls.push(query);
                  return {summary:{due:1}, cards:[{word:query || "Baum"}]};
                },
                getVocabReview() {
                  calls.push("review");
                  return new Promise(resolve => { finish = resolve; });
                },
              },
            });
            controller.bindEvents();
            const olderSearch = controller.loadDeck();
            search.value = "Haus";
            search.input();
            deck.review.ratings = ["easy"];
            const pending = start.click();
            await olderSearch;
            timer?.();
            // Returning to Vocab while the queue is loading asks for a refresh.
            await controller.refreshData({silent:false});
            assert.equal(deck.needsRefresh, true);
            assert.deepEqual(calls, ["", "review"]);
            finish({summary:{due:1}, cards:[{word:"Baum"}]});
            await pending;
            assert.deepEqual(deck.review.ratings, []);
            assert.deepEqual(calls, ["", "review"]);
            exit.click();
            await new Promise(resolve => setImmediate(resolve));
            assert.deepEqual(calls, ["", "review", "Haus"]);
            assert.equal(deck.cards[0].word, "Haus");
            assert.equal(deck.needsRefresh, false);
            console.log(true);
        """)

    def test_due_time_refresh_updates_the_deck_without_resetting_review(self):
        result = self.run_node_script("""
            globalThis.Audio = class Audio {};
            globalThis.HTMLElement = class HTMLElement {};
            globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
            const { createVocabDeckController, vocabLocalDayKey } = await import("./static/js/vocab/deck.js");
            const { createAppState } = await import("./static/js/state.js");
            const state = createAppState();
            const deck = state.vocabDeck;
            const now = new Date(2026, 11, 11, 12, 0);
            const due = new Date(now.getTime() + 60000);
            let reads = 0, labelUpdates = 0;
            const vocabTabPanel = {hidden:false};
            const controller = createVocabDeckController({
              state, root: {}, windowRef: {}, refs: {vocabTabPanel},
              renderer: { setStatus() {}, render() {}, renderDueLabels() { labelUpdates++; } },
              api: { async getVocabDeck() {
                reads++;
                const summary = {counted_on:vocabLocalDayKey(now), due:reads-1, next_due_at:reads===1 ? due.toISOString() : ""};
                return {summary, cards:reads===1 ? [] : [{word:"Neu", key:"neu", is_due:true}]};
              }},
            });
            await controller.loadDeck();
            await controller.refreshIfDue(now);
            vocabTabPanel.hidden = true;
            await controller.refreshIfDue(now);
            vocabTabPanel.hidden = false;
            const labelsOnTick = labelUpdates;
            Object.assign(deck.review, {active:true, revealed:true, cards:[{key:"alt"}], ratings:["good","hard"]});
            const before = JSON.stringify(deck.review);
            await controller.refreshIfDue(due);
            await controller.refreshIfDue(now);
            console.log(JSON.stringify({
              reads, labelsOnTick, due:deck.summary.due, card:deck.cards[0]?.key, unchanged:before === JSON.stringify(deck.review),
            }));
        """)
        self.assertEqual(result, {"reads": 2, "labelsOnTick": 1, "due": 1, "card": "neu", "unchanged": True})

    def test_last_reviewed_card_completes_session_without_reloading_queue(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const summary = { total: 1, due: 0, new: 0, learning: 1, review: 0 };
                const card = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [],
                  srs: { status: "new", due_at: "2026-01-01T00:00:00+00:00" },
                };
                const state = {
                  vocabDeck: {
                    summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                    cards: [card],
                    loading: false,
                    error: "",
                    needsRefresh: false,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: [card],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: true,
                      revealed: true,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 1,
                    },
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };

                let deckCalls = 0;
                let reviewQueueCalls = 0;
                const submittedRatings = [];
                const statuses = [];
                const endedSessions = [];

                const renderer = {
                  setStatus(text, tone = "") {
                    statuses.push({ text, tone });
                  },
                  currentReviewCard() {
                    return state.vocabDeck.review.active
                      ? state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null
                      : null;
                  },
                  endReviewSession({ cancelPending = false } = {}) {
                    endedSessions.push({ cancelPending });
                    if (cancelPending) {
                      state.vocabDeck.review.requestId += 1;
                    }
                    state.vocabDeck.review.active = false;
                    state.vocabDeck.review.loading = false;
                    state.vocabDeck.review.error = "";
                    state.vocabDeck.review.cards = [];
                    state.vocabDeck.review.currentIndex = 0;
                    state.vocabDeck.review.revealed = false;
                    state.vocabDeck.review.ratings = [];
                    state.vocabDeck.review.sessionTotal = 0;
                  },
                  syncFilterUi() {},
                  render() {},
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async submitVocabReview(payload) {
                      submittedRatings.push(payload);
                      return { summary, card: { ...card, is_due: false } };
                    },
                    async getVocabDeck() {
                      deckCalls += 1;
                      return { summary, cards: [{ ...card, is_due: false }] };
                    },
                    async getVocabReview() {
                      reviewQueueCalls += 1;
                      return { summary, cards: [] };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer,
                  refs: {},
                  root: {},
                  windowRef: {},
                });

                await controller.submitReview("good");
                const callsDuringReview = deckCalls;
                const active = state.vocabDeck.review.active;
                await controller.endReviewSession();

                console.log(JSON.stringify({
                  active, callsDuringReview,
                  deckCalls,
                  reviewQueueCalls,
                  submittedRatings,
                  endedSessions,
                  latestStatus: statuses[statuses.length - 1] || null,
                }));
            """
        )

        self.assertTrue(result["active"])
        self.assertEqual(result["callsDuringReview"], 0)
        self.assertEqual(result["deckCalls"], 1)
        self.assertEqual(result["reviewQueueCalls"], 0)
        self.assertEqual(result["submittedRatings"], [{"card_key": "haus", "rating": "good"}])
        self.assertEqual(result["endedSessions"], [{"cancelPending": False}])
        self.assertEqual(result["latestStatus"], {"text": "", "tone": ""})

    def test_completed_review_renderer_updates_heading_and_main_count(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class ClassList {
                  constructor() {
                    this.values = new Set();
                  }
                  add(name) {
                    this.values.add(name);
                  }
                  remove(name) {
                    this.values.delete(name);
                  }
                  toggle(name, active) {
                    if (active) {
                      this.values.add(name);
                    } else {
                      this.values.delete(name);
                    }
                  }
                  has(name) {
                    return this.values.has(name);
                  }
                }

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.children = [];
                    this.classList = new ClassList();
                    this.dataset = {};
                    this.style = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.className = "";
                    this._textContent = "";
                    this._innerHTML = "";
                  }
                  set innerHTML(value) {
                    this._innerHTML = String(value || "");
                    this.children = [];
                    this._textContent = "";
                  }
                  get innerHTML() {
                    return this._innerHTML;
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                }

                const {
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");

                const element = () => new FakeElement();
                const root = { createElement: element };
                const heading = element();
                const meta = element();
                const progress = element();
                const progressCount = element();
                const progressFill = element();
                const card = element();
                const cardContent = element();
                const revealButton = element();
                const ratingButtons = element();
                const ratingButton = element();
                const endButton = element();
                const startButton = element();

                const state = {
                  vocabDeck: {
                    summary: { total: 4, due: 0, new: 0, learning: 4, review: 0 },
                    review: {
                      active: true,
                      loading: false,
                      error: "",
                      cards: [],
                      currentIndex: 0,
                      revealed: false,
                      ratings: ["good", "again", "good", "easy"],
                      sessionTotal: 4,
                    },
                  },
                };

                const renderer = createVocabDeckRenderer({
                  state,
                  helpers: createVocabDeckHelpers({ root }),
                  root,
                  refs: {
                    vocabReviewHeading: heading,
                    vocabReviewMeta: meta,
                    vocabReviewProgress: progress,
                    vocabReviewProgressCount: progressCount,
                    vocabReviewProgressFill: progressFill,
                    vocabReviewCard: card,
                    vocabReviewCardContent: cardContent,
                    vocabRevealButton: revealButton,
                    vocabRatingButtons: ratingButtons,
                    vocabRatingButtonList: [ratingButton],
                    vocabEndReviewButton: endButton,
                    vocabStartReviewButton: startButton,
                  },
                });

                renderer.renderReviewCard();
                const complete = cardContent.children[0];
                const cardText = cardContent.textContent;
                const now = Date.parse("2026-12-12T10:00:00Z");
                const copies = [["2026-12-12T10:05:00Z", 0], ["2026-12-12T10:02:00Z", 0], ["2026-12-12T09:59:00Z", 1]].map(([next, due]) => {
                  Object.assign(state.vocabDeck.summary, { next_due_at: next, due });
                  renderer.renderNextDue(now);
                  return complete.children[1].textContent;
                });

                console.log(JSON.stringify({
                  heading: heading.textContent,
                  meta: meta.textContent,
                  metaHidden: meta.hidden,
                  cardText,
                  tiles: complete.children[2].children.map((tile) => tile.children.map((part) => part.textContent).join(" ")),
                  copies,
                  endButtonText: endButton.textContent,
                  progressCount: progressCount.textContent,
                  completeClass: card.classList.has("is-review-complete"),
                }));
            """
        )

        self.assertEqual(result["heading"], "Review complete")
        self.assertEqual(result["meta"], "")
        self.assertTrue(result["metaHidden"])
        self.assertIn("4 cards reviewed", result["cardText"])
        self.assertIn("You are caught up for this session.", result["cardText"])
        self.assertEqual(result["tiles"], ["1 I don't know", "0 Hard", "2 Good", "1 Easy"])
        # The open screen keeps counting down, then says that a card is due again.
        self.assertEqual(result["copies"], ["Next review in 5 min", "Next review in 2 min", "1 card due now"])
        self.assertNotIn("Exit review when you are ready to browse your deck.", result["cardText"])
        self.assertEqual(result["endButtonText"], "End review")
        self.assertEqual(result["progressCount"], "4 / 4")
        self.assertTrue(result["completeClass"])

    def test_review_prompt_sentence_renders_reveal_row_audio_button_when_sentence_exists(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class ClassList {
                  constructor(owner) {
                    this.owner = owner;
                    this.values = new Set();
                  }
                  add(name) {
                    this.values.add(name);
                  }
                  remove(name) {
                    this.values.delete(name);
                  }
                  toggle(name, active) {
                    if (active) {
                      this.values.add(name);
                    } else {
                      this.values.delete(name);
                    }
                  }
                  has(name) {
                    return this.values.has(name);
                  }
                }

                class FakeElement extends HTMLElement {
                  constructor(tagName = "div") {
                    super();
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.classList = new ClassList(this);
                    this.dataset = {};
                    this.style = {};
                    this.attributes = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.className = "";
                    this.type = "";
                    this.title = "";
                    this._textContent = "";
                    this._innerHTML = "";
                  }
                  set innerHTML(value) {
                    this._innerHTML = String(value || "");
                    this.children = [];
                    this._textContent = "";
                  }
                  get innerHTML() {
                    return this._innerHTML;
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                class FakeButton extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.tagName = "BUTTON";
                    this.children = [];
                    this.classList = new ClassList(this);
                    this.dataset = {};
                    this.style = {};
                    this.attributes = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.className = "";
                    this.type = "";
                    this.title = "";
                    this._textContent = "";
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                const {
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");

                const element = (tagName = "div") => (
                  tagName === "button" ? new FakeButton() : new FakeElement(tagName)
                );
                const root = {
                  createElement: element,
                  createElementNS: (_namespace, tagName) => new FakeElement(tagName),
                };

                function collectAudioButtons(node, buttons = []) {
                  if (node?.dataset?.vocabReviewAudio === "sentence") {
                    buttons.push(node);
                  }
                  for (const child of node?.children || []) {
                    collectAudioButtons(child, buttons);
                  }
                  return buttons;
                }

                function renderForContexts(
                  contexts,
                  audio = { loading: false, playing: false, text: "", objectUrl: "" },
                  revealed = false,
                ) {
                  const heading = element();
                  const meta = element();
                  const card = element();
                  const cardContent = element();
                  const revealButton = element("button");
                  const audioButton = element("button");
                  const ratingButtons = element();
                  const endButton = element("button");
                  const startButton = element("button");
                  const state = {
                    vocabDeck: {
                      summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                      review: {
                        active: true,
                        loading: false,
                        error: "",
                        cards: [{
                          key: "haus",
                          word: "Haus",
                          surface_word: "Haus",
                          contexts,
                        }],
                        currentIndex: 0,
                        revealed,
                        ratings: [],
                        sessionTotal: 1,
                        audio,
                      },
                    },
                  };
                  const renderer = createVocabDeckRenderer({
                    state,
                    helpers: createVocabDeckHelpers({ root }),
                    root,
                    refs: {
                      vocabReviewHeading: heading,
                      vocabReviewMeta: meta,
                      vocabReviewProgress: element(),
                      vocabReviewProgressCount: element(),
                      vocabReviewProgressFill: element(),
                      vocabReviewProgressPercent: element(),
                      vocabReviewCard: card,
                      vocabReviewCardContent: cardContent,
                      vocabRevealButton: revealButton,
                      vocabReviewAudioButton: audioButton,
                      vocabRatingButtons: ratingButtons,
                      vocabRatingButtonList: [],
                      vocabEndReviewButton: endButton,
                      vocabStartReviewButton: startButton,
                    },
                  });
                  renderer.renderReviewCard();
                  return {
                    cardContent,
                    buttons: audioButton.hidden ? [] : collectAudioButtons(audioButton),
                  };
                }

                const withSentence = renderForContexts([
                  { context: "Das Haus ist alt.", source_title: "Demo" },
                ]);
                const playing = renderForContexts(
                  [{ context: "Das Haus ist alt.", source_title: "Demo" }],
                  { loading: false, playing: true, text: "Das Haus ist alt.", objectUrl: "blob:sentence" },
                );
                const withoutSentence = renderForContexts([]);
                const generatedSentence = renderForContexts([{
                  context: "",
                  context_hidden: true,
                  meaning_markdown: "## Example sentence\\nDas Haus ist alt.\\n\\n## Meaning\\nHouse.",
                }]);
                const promotedGeneratedSentence = renderForContexts(
                  [{
                    context: "",
                    context_hidden: true,
                    meaning_markdown: "## Example sentence\\nDas Haus ist alt.\\n\\n## Meaning\\nHouse.",
                  }],
                  undefined,
                  true,
                );
                const legacyFreeformExample = renderForContexts(
                  [{
                    context: "Das gespeicherte Haus ist alt.",
                    context_hidden: false,
                    meaning_markdown: (
                      "## Example sentence\\nEin anderes Haus ist neu.\\n\\n## Meaning\\nHouse."
                    ),
                  }],
                  undefined,
                  true,
                );
                const firstButton = withSentence.buttons[0] || {};
                const playingButton = playing.buttons[0] || {};
                const generatedButton = generatedSentence.buttons[0] || {};

                console.log(JSON.stringify({
                  text: withSentence.cardContent.textContent,
                  audioButtonCount: withSentence.buttons.length,
                  audioText: firstButton.dataset?.vocabReviewAudioText || "",
                  ariaLabel: firstButton.attributes?.["aria-label"] || "",
                  playingAriaLabel: playingButton.attributes?.["aria-label"] || "",
                  playingClass: playingButton.classList?.has?.("is-playing") || false,
                  emptyAudioButtonCount: withoutSentence.buttons.length,
                  generatedAudioButtonCount: generatedSentence.buttons.length,
                  generatedAudioText: generatedButton.dataset?.vocabReviewAudioText || "",
                  promotedGeneratedText: promotedGeneratedSentence.cardContent.textContent,
                  legacyFreeformText: legacyFreeformExample.cardContent.textContent,
                }));
            """
        )

        self.assertIn("Das Haus ist alt.", result["text"])
        self.assertEqual(result["audioButtonCount"], 1)
        self.assertEqual(result["audioText"], "Das Haus ist alt.")
        self.assertEqual(result["ariaLabel"], "Play sentence audio")
        self.assertEqual(result["playingAriaLabel"], "Stop sentence audio")
        self.assertTrue(result["playingClass"])
        self.assertEqual(result["emptyAudioButtonCount"], 0)
        self.assertEqual(result["generatedAudioButtonCount"], 1)
        self.assertEqual(result["generatedAudioText"], "Das Haus ist alt.")
        self.assertEqual(result["promotedGeneratedText"].count("Das Haus ist alt."), 1)
        self.assertNotIn("## Example sentence", result["promotedGeneratedText"])
        self.assertIn("Das gespeicherte Haus ist alt.", result["legacyFreeformText"])
        self.assertIn("## Example sentence", result["legacyFreeformText"])
        self.assertIn("Ein anderes Haus ist neu.", result["legacyFreeformText"])

    def test_review_audio_button_click_fetches_and_plays_sentence_audio(self):
        self.check_sentence_audio_button_playback(detail_preview=False)

    def test_revealed_review_replay_button_fetches_and_plays_sentence_audio(self):
        self.check_sentence_audio_button_playback(detail_preview=False, revealed_replay=True)

    def test_card_dialog_audio_button_fetches_plays_and_stops_sentence_audio(self):
        self.check_sentence_audio_button_playback(detail_preview=True)

    def test_card_dialog_audio_stops_on_close(self):
        self.check_sentence_audio_button_playback(detail_preview=True, finish="close")

    def test_card_dialog_audio_resets_when_playback_ends(self):
        self.check_sentence_audio_button_playback(detail_preview=True, finish="ended")

    def test_card_dialog_audio_can_retry_after_error(self):
        self.check_sentence_audio_button_playback(detail_preview=True, fail_first=True)

    def test_card_dialog_audio_stops_on_backdrop_click_and_escape(self):
        for finish in ("backdrop", "escape"):
            with self.subTest(finish=finish):
                self.check_sentence_audio_button_playback(detail_preview=True, finish=finish)

    def run_card_preview_autoplay_script(self, script):
        return self.run_node_script(
            """
                class Element {
                  constructor() {
                    this.dataset = {};
                    this.attributes = {};
                    this.listeners = {};
                    this.children = [];
                    this.classList = { toggle() {} };
                    this.hidden = false;
                    this.disabled = false;
                  }
                  set innerHTML(value) { this.children = []; }
                  append(...nodes) { this.children.push(...nodes); }
                  setAttribute(name, value) { this.attributes[name] = String(value); }
                  addEventListener(name, callback) { this.listeners[name] = callback; }
                  querySelectorAll() { return []; }
                  closest(selector) {
                    return selector === "[data-vocab-card-key]" && this.dataset.vocabCardKey ? this : null;
                  }
                  focus() {}
                }
                globalThis.HTMLElement = Element;
                globalThis.HTMLButtonElement = class Button extends Element {};
                class Dialog extends Element {
                  showModal() { this.open = true; }
                  close() { this.open = false; }
                }
                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");
                const {
                  VOCAB_CARD_AUDIO_AUTOPLAY_STORAGE_KEY: storageKey,
                  VOCAB_REVIEW_AUDIO_AUTOPLAY_STORAGE_KEY: reviewStorageKey,
                } = await import("./static/js/preferences.js");
                const storage = new Map([[reviewStorageKey, "false"]]);
                const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
                function click(element) {
                  element.listeners.click({ target: element, preventDefault() {}, stopPropagation() {} });
                }
                function setup({ delayed = false, contexts, storageBlocked = false } = {}) {
                  const button = () => new HTMLButtonElement();
                  const root = {
                    createElement: (tag) => tag === "button" ? button() : new Element(),
                    contains: () => false,
                  };
                  const refs = {
                    vocabStartReviewButton: button(),
                    vocabRevealButton: button(),
                    vocabEndReviewButton: button(),
                    vocabRatingButtonList: [],
                    vocabFilterButtons: [],
                    vocabSearchInput: new Element(),
                    vocabCardList: new Element(),
                    vocabCardDialog: new Dialog(),
                    vocabCardDialogContent: new Element(),
                    vocabCardAudioButton: button(),
                    vocabCardAutoplayButton: button(),
                  };
                  const card = {
                    key: "haus", word: "Haus",
                    contexts: contexts || [{ context: "Das Haus ist alt." }],
                  };
                  const state = {
                    vocabDeck: {
                      cards: [card],
                      review: { cards: [], active: false },
                      detailDialog: { open: false, key: "" },
                    },
                  };
                  const calls = [];
                  const played = [];
                  const pending = [];
                  const timers = new Map();
                  let currentTime = 0;
                  let nextTimerId = 0;
                  const windowRef = {
                    HTMLDialogElement: Dialog,
                    localStorage: {
                      getItem(key) {
                        if (storageBlocked) { throw new Error("Storage blocked"); }
                        return storage.get(key) ?? null;
                      },
                      setItem(key, value) {
                        if (storageBlocked) { throw new Error("Storage blocked"); }
                        storage.set(key, value);
                      },
                    },
                    requestAnimationFrame: (callback) => callback(),
                    setTimeout(callback, delay) {
                      const id = ++nextTimerId;
                      timers.set(id, { callback, at: currentTime + delay });
                      return id;
                    },
                    clearTimeout: (id) => timers.delete(id),
                    Audio: class {
                      addEventListener() {}
                      pause() {}
                      async play() { played.push(state.vocabDeck.review.audio.text); }
                    },
                    URL: { createObjectURL: () => "blob:preview", revokeObjectURL() {} },
                  };
                  globalThis.window = windowRef;
                  const helpers = createVocabDeckHelpers({ root });
                  const previewRenderer = createVocabDeckRenderer({ state, refs, helpers, root });
                  const controller = createVocabDeckController({
                    state, refs, helpers, root, windowRef,
                    api: {
                      getVocabReviewAudio(payload) {
                        calls.push(payload);
                        return delayed ? new Promise((resolve) => pending.push(resolve)) : Promise.resolve({});
                      },
                    },
                    renderer: {
                      currentReviewCard: () => null,
                      setStatus() {},
                      renderVocabCardDialog: () => previewRenderer.renderVocabCardDialog(),
                      render() {
                        state.renders = (state.renders || 0) + 1;
                        previewRenderer.renderVocabCardDialog();
                      },
                    },
                  });
                  controller.bindEvents();
                  function open(key = "haus") {
                    const element = new Element();
                    element.dataset.vocabCardKey = key;
                    refs.vocabCardList.listeners.click({ target: element, preventDefault() {} });
                  }
                  function advance(ms) {
                    currentTime += ms;
                    for (const [id, timer] of Array.from(timers)) {
                      if (timers.has(id) && timer.at <= currentTime) {
                        timers.delete(id);
                        timer.callback();
                      }
                    }
                  }
                  return { state, refs, controller, open, advance, calls, played, pending };
                }
            """ + script
        )

    def test_card_preview_autoplay_remembers_setting_and_plays_on_each_open(self):
        result = self.run_card_preview_autoplay_script(
            """
                const preview = setup();
                preview.open();
                preview.controller.closeVocabCardDialog();
                preview.open();
                // A long list must not be rebuilt behind the dialog.
                if (preview.state.renders) throw new Error("Opening or closing a card redrew the whole deck");
                const initiallyOff = preview.calls.length === 0
                  && preview.refs.vocabCardAutoplayButton.attributes["aria-pressed"] === "false";
                click(preview.refs.vocabCardAutoplayButton);
                preview.advance(500);
                await tick();
                const enabled = preview.refs.vocabCardAutoplayButton.attributes["aria-pressed"] === "true"
                  && preview.refs.vocabCardAutoplayButton.title === "Audio autoplay on"
                  && storage.get(storageKey) === "true";
                preview.controller.render();
                preview.controller.render();
                const noReplayOnRender = preview.calls.length === 1;
                preview.controller.closeVocabCardDialog();
                preview.open();
                preview.advance(500);
                await tick();
                const reopensWithAudio = preview.calls.length === 2;
                const restored = setup();
                restored.open();
                restored.advance(500);
                await tick();
                const remembered = restored.calls.length === 1;
                restored.controller.closeVocabCardDialog();
                if (restored.state.renders) throw new Error("Autoplay redrew the whole deck");
                click(preview.refs.vocabCardAutoplayButton);
                const stopped = !preview.state.vocabDeck.review.audio.playing
                  && storage.get(storageKey) === "false"
                  && preview.refs.vocabCardAutoplayButton.attributes["aria-pressed"] === "false";
                preview.controller.closeVocabCardDialog();
                preview.open();
                preview.advance(500);
                await tick();
                const offOnReopen = preview.calls.length === 2;
                click(preview.refs.vocabCardAudioButton);
                await tick();
                const manualStillWorks = preview.calls.length === 3 && preview.state.vocabDeck.review.audio.playing;
                const reviewUnchanged = storage.get(reviewStorageKey) === "false";
                const offRestored = setup();
                offRestored.open();
                offRestored.advance(500);
                const rememberedOff = offRestored.calls.length === 0;
                storage.set(storageKey, "true");
                const noSentence = setup({ contexts: [] });
                noSentence.open();
                noSentence.advance(500);
                const skipsMissingSentence = noSentence.calls.length === 0 && noSentence.refs.vocabCardAudioButton.hidden;
                const blockedStorage = setup({ storageBlocked: true });
                blockedStorage.open();
                click(blockedStorage.refs.vocabCardAutoplayButton);
                blockedStorage.advance(500);
                await tick();
                blockedStorage.controller.closeVocabCardDialog();
                blockedStorage.open();
                blockedStorage.advance(500);
                await tick();
                const worksWithoutStorage = blockedStorage.calls.length === 2;
                console.log(JSON.stringify({
                  initiallyOff, enabled, noReplayOnRender, reopensWithAudio, remembered,
                  stopped, offOnReopen, manualStillWorks, reviewUnchanged, rememberedOff,
                  skipsMissingSentence, worksWithoutStorage,
                }));
            """
        )
        for behavior, passed in result.items():
            with self.subTest(behavior=behavior):
                self.assertTrue(passed)

    def test_card_preview_autoplay_cancels_pending_audio_when_disabled_closed_or_switched(self):
        result = self.run_card_preview_autoplay_script(
            """
                storage.set(storageKey, "true");
                const preview = setup({ delayed: true });
                preview.open();
                const waitsOnOpen = preview.calls.length === 0;
                preview.advance(499);
                const waitsFullDelay = preview.calls.length === 0;
                preview.advance(1);
                const startsAfterDelay = preview.calls.length === 1 && preview.state.vocabDeck.review.audio.loading;
                click(preview.refs.vocabCardAutoplayButton);
                preview.pending.shift()({});
                await tick();
                const canceledOnDisable = preview.played.length === 0 && !preview.state.vocabDeck.review.audio.loading;
                click(preview.refs.vocabCardAutoplayButton);
                preview.advance(500);
                preview.controller.closeVocabCardDialog();
                preview.pending.shift()({});
                await tick();
                const canceledOnClose = preview.played.length === 0 && !preview.state.vocabDeck.review.audio.loading;
                preview.open();
                preview.advance(500);
                preview.state.vocabDeck.cards.push({
                  key: "weg", word: "Weg", contexts: [{ context: "Der Weg ist lang." }],
                });
                preview.open("weg");
                preview.advance(500);
                preview.pending.shift()({});
                await tick();
                const ignoredOldCard = preview.played.length === 0;
                preview.pending.shift()({});
                await tick();
                console.log(JSON.stringify({
                  waitsOnOpen, waitsFullDelay, startsAfterDelay, canceledOnDisable, canceledOnClose, ignoredOldCard,
                  played: preview.played,
                  key: preview.state.vocabDeck.review.audio.detailCardKey,
                }));
            """
        )
        for behavior in ("waitsOnOpen", "waitsFullDelay", "startsAfterDelay", "canceledOnDisable", "canceledOnClose", "ignoredOldCard"):
            with self.subTest(behavior=behavior):
                self.assertTrue(result[behavior])
        self.assertEqual(result["played"], ["Der Weg ist lang."])
        self.assertEqual(result["key"], "weg")

    def test_card_preview_autoplay_delay_is_canceled_by_close_disable_switch_and_manual_play(self):
        result = self.run_card_preview_autoplay_script(
            """
                storage.set(storageKey, "true");
                const preview = setup();
                preview.open();
                preview.advance(250);
                click(preview.refs.vocabCardAutoplayButton);
                preview.advance(500);
                const canceledOnDisable = preview.calls.length === 0;
                click(preview.refs.vocabCardAutoplayButton);
                preview.advance(250);
                preview.controller.closeVocabCardDialog();
                preview.advance(500);
                const canceledOnClose = preview.calls.length === 0;
                preview.state.vocabDeck.cards.push({
                  key: "weg", word: "Weg", contexts: [{ context: "Der Weg ist lang." }],
                });
                preview.open();
                preview.advance(250);
                preview.open("weg");
                preview.advance(499);
                const restartsDelayOnSwitch = preview.calls.length === 0;
                preview.advance(1);
                await tick();
                const playsCurrentCard = preview.calls.length === 1
                  && preview.played[0] === "Der Weg ist lang.";
                preview.controller.closeVocabCardDialog();
                preview.open();
                click(preview.refs.vocabCardAudioButton);
                const manualStartsImmediately = preview.calls.length === 2;
                await tick();
                preview.advance(500);
                await tick();
                const noAutoplayAfterManualPlay = preview.calls.length === 2
                  && preview.state.vocabDeck.review.audio.playing;
                console.log(JSON.stringify({
                  canceledOnDisable, canceledOnClose, restartsDelayOnSwitch,
                  playsCurrentCard, manualStartsImmediately, noAutoplayAfterManualPlay,
                }));
            """
        )
        for behavior, passed in result.items():
            with self.subTest(behavior=behavior):
                self.assertTrue(passed)

    def check_sentence_audio_button_playback(self, detail_preview, finish="stop", fail_first=False,
                                             revealed_replay=False):
        result = self.run_node_script(
            """
                const detailPreview = DETAIL_PREVIEW;
                // The speaker beside the revealed card's Sentence label, clicked through the card.
                const revealedReplay = REVEALED_REPLAY;
                const finish = FINISH;
                const failFirst = FAIL_FIRST;
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.listeners = {};
                    this.dataset = {};
                    this.children = [];
                    this.classList = { toggle() {} };
                    this.hidden = false;
                    this.disabled = false;
                    this.value = "";
                  }
                  addEventListener(name, callback) {
                    this.listeners[name] = callback;
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  closest() {
                    return null;
                  }
                  querySelectorAll() {
                    return [];
                  }
                }

                class FakeButton extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.listeners = {};
                    this.dataset = {};
                    this.children = [];
                    this.classList = { toggle() {} };
                    this.hidden = false;
                    this.disabled = false;
                    this.value = "";
                  }
                  addEventListener(name, callback) {
                    this.listeners[name] = callback;
                  }
                  closest(selector) {
                    return [
                      "[data-vocab-review-audio='sentence']",
                      "[data-vocab-card-audio-key]",
                      ".vocab-review-replay-button",
                    ].includes(selector) ? this : null;
                  }
                }

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                class FakeDialog extends FakeElement {
                  constructor() {
                    super();
                    this.open = true;
                  }
                  close() {
                    this.open = false;
                  }
                }
                const dialog = new FakeDialog();
                const button = () => new FakeButton();
                const reviewCard = new FakeElement();
                const reviewCardContent = new FakeElement();
                const audioButton = new FakeButton();
                audioButton.dataset.vocabReviewAudioText = "Das Haus ist alt.";
                audioButton.dataset.vocabCardAudioKey = detailPreview ? "haus" : "";
                const renderSnapshots = [];
                const statuses = [];
                const audioCalls = [];
                const playedUrls = [];
                const playbackRates = [];
                const revokedUrls = [];

                class FakeAudio {
                  constructor(url) {
                    this.url = url;
                  }
                  addEventListener(name, callback) {
                    this[name] = callback;
                  }
                  pause() {}
                  async play() {
                    playedUrls.push(this.url);
                    playbackRates.push(this.playbackRate);
                  }
                }

                const card = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [{ context: "Das Haus ist alt." }],
                };
                const state = {
                  vocabDeck: {
                    summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                    cards: detailPreview ? [card] : [],
                    loading: false,
                    error: "",
                    needsRefresh: false,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: detailPreview ? [] : [card],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: !detailPreview,
                      revealed: detailPreview || revealedReplay,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 1,
                      audio: { loading: false, playing: false, text: "", objectUrl: "" },
                    },
                    deleteDialog: {},
                    detailDialog: { open: detailPreview, key: detailPreview ? "haus" : "" },
                  },
                };

                const renderer = {
                  setStatus(text, tone = "") {
                    statuses.push({ text, tone });
                  },
                  currentReviewCard() {
                    return card;
                  },
                  endReviewSession() {},
                  syncFilterUi() {},
                  [detailPreview ? "renderVocabCardDialog" : "render"]() {
                    renderSnapshots.push({
                      loading: state.vocabDeck.review.audio.loading,
                      text: state.vocabDeck.review.audio.text,
                    });
                  },
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async getVocabReviewAudio(payload) {
                      audioCalls.push(payload);
                      if (failFirst && audioCalls.length === 1) {
                        throw new Error("Sentence audio failed. Please retry.");
                      }
                      return { type: "audio/wav" };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: { createElement: () => new FakeElement() } }),
                  renderer,
                  refs: {
                    vocabStartReviewButton: button(),
                    vocabReviewCard: reviewCard,
                    vocabReviewCardContent: reviewCardContent,
                    vocabRevealButton: button(),
                    vocabReviewAudioButton: detailPreview || revealedReplay ? button() : audioButton,
                    vocabEndReviewButton: button(),
                    vocabRatingButtonList: [],
                    vocabSearchInput: new FakeElement(),
                    vocabCardList: new FakeElement(),
                    vocabFilterButtons: [],
                    deleteVocabDialog: new FakeElement(),
                    deleteVocabDialogTitle: new FakeElement(),
                    deleteVocabDialogText: new FakeElement(),
                    deleteVocabDialogStatus: new FakeElement(),
                    cancelDeleteVocabButton: button(),
                    confirmDeleteVocabButton: button(),
                    vocabCardDialog: dialog,
                    vocabCardAudioButton: detailPreview ? audioButton : button(),
                  },
                  root: { createElement: () => new FakeElement(), contains: () => false },
                  windowRef: {
                    Audio: FakeAudio,
                    HTMLDialogElement: FakeDialog,
                    URL: {
                      createObjectURL() {
                        return "blob:sentence";
                      },
                      revokeObjectURL(url) {
                        revokedUrls.push(url);
                      },
                    },
                    clearTimeout() {},
                    setTimeout() {},
                    location: {},
                    requestAnimationFrame(callback) {
                      callback();
                    },
                  },
                });

                controller.bindEvents();
                const clickAudio = revealedReplay ? reviewCardContent.listeners.click : audioButton.listeners.click;
                clickAudio({
                  target: audioButton,
                  preventDefault() {},
                  stopPropagation() {},
                });
                await new Promise((resolve) => setTimeout(resolve, 0));
                const failureMessage = state.vocabDeck.detailDialog.audioError || "";
                if (failFirst) {
                  clickAudio({ target: audioButton, preventDefault() {}, stopPropagation() {} });
                  await new Promise((resolve) => setTimeout(resolve, 0));
                }
                const afterPlayState = {
                  loading: state.vocabDeck.review.audio.loading,
                  playing: state.vocabDeck.review.audio.playing,
                  text: state.vocabDeck.review.audio.text,
                  objectUrl: state.vocabDeck.review.audio.objectUrl,
                };

                if (finish === "close") {
                  controller.closeVocabCardDialog({ restoreFocus: false });
                } else if (finish === "backdrop") {
                  dialog.listeners.click({ target: dialog });
                } else if (finish === "escape") {
                  dialog.listeners.cancel({ preventDefault() {} });
                } else if (finish === "ended") {
                  state.vocabDeck.review.audio.element.ended();
                } else {
                  clickAudio({
                    target: audioButton,
                    preventDefault() {},
                    stopPropagation() {},
                  });
                }
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  dialogOpen: dialog.open,
                  failureMessage,
                  remainingError: state.vocabDeck.detailDialog.audioError || "",
                  audioCalls,
                  playedUrls,
                  playbackRates,
                  revokedUrls,
                  loadingSeen: renderSnapshots.some((snapshot) => snapshot.loading && snapshot.text === "Das Haus ist alt."),
                  afterPlayState,
                  finalAudioState: state.vocabDeck.review.audio,
                  statuses,
                }));
            """.replace("DETAIL_PREVIEW", json.dumps(detail_preview))
            .replace("FINISH", json.dumps(finish))
            .replace("FAIL_FIRST", json.dumps(fail_first))
            .replace("REVEALED_REPLAY", json.dumps(revealed_replay))
        )

        self.assertEqual(result["audioCalls"], [{"text": "Das Haus ist alt."}] * (2 if fail_first else 1))
        self.assertEqual(result["playedUrls"], ["blob:sentence"])
        self.assertEqual(result["playbackRates"], [0.8])
        self.assertTrue(result["loadingSeen"])
        self.assertFalse(result["afterPlayState"]["loading"])
        self.assertTrue(result["afterPlayState"]["playing"])
        self.assertEqual(result["afterPlayState"]["text"], "Das Haus ist alt.")
        self.assertEqual(result["afterPlayState"]["objectUrl"], "blob:sentence")
        self.assertFalse(result["finalAudioState"]["loading"])
        self.assertFalse(result["finalAudioState"]["playing"])
        self.assertEqual(result["finalAudioState"]["text"], "")
        self.assertEqual(result["revokedUrls"], ["blob:sentence"])
        self.assertEqual(result["statuses"][-1], {"text": "", "tone": ""})

        if finish in ("close", "backdrop", "escape"):
            self.assertFalse(result["dialogOpen"])
        if fail_first:
            self.assertEqual(result["failureMessage"], "Sentence audio failed. Please retry.")
            self.assertEqual(result["remainingError"], "")

    def test_review_queue_load_autoplays_sentence_audio(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const card = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [{ context: "Das Haus ist alt.", meaning_markdown: "**Meaning:** house" }],
                };
                const state = {
                  vocabDeck: {
                    summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                    cards: [],
                    loading: false,
                    error: "",
                    needsRefresh: true,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: [],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: true,
                      revealed: false,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 0,
                      audio: { loading: false, playing: false, text: "", objectUrl: "", requestId: 0 },
                    },
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };
                const audioCalls = [];
                const reviewQueueOptions = [];
                const playedUrls = [];
                const renderSnapshots = [];
                const autoplayTimers = [];

                function runAutoplayTimer() {
                  const timer = autoplayTimers[0];
                  if (timer && !timer.cleared) {
                    timer.callback();
                  }
                }

                class FakeAudio {
                  constructor(url) {
                    this.url = url;
                  }
                  addEventListener() {}
                  pause() {}
                  async play() {
                    playedUrls.push(this.url);
                  }
                }

                const renderer = {
                  setStatus() {},
                  currentReviewCard() {
                    return state.vocabDeck.review.active
                      ? state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null
                      : null;
                  },
                  endReviewSession() {},
                  syncFilterUi() {},
                  render() {
                    renderSnapshots.push({
                      loading: state.vocabDeck.review.audio.loading,
                      playing: state.vocabDeck.review.audio.playing,
                      text: state.vocabDeck.review.audio.text,
                    });
                  },
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async getVocabReview(options) {
                      reviewQueueOptions.push(options);
                      return {
                        summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                        cards: [card],
                      };
                    },
                    async getVocabReviewAudio(payload) {
                      audioCalls.push(payload);
                      return { type: "audio/wav" };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer,
                  refs: {},
                  root: {},
                  windowRef: {
                    Audio: FakeAudio,
                    HTMLDialogElement: class HTMLDialogElement {},
                    URL: {
                      createObjectURL() {
                        return "blob:first-card";
                      },
                      revokeObjectURL() {},
                    },
                    setTimeout(callback, delay) {
                      const timer = { callback, delay, cleared: false };
                      autoplayTimers.push(timer);
                      return timer;
                    },
                    clearTimeout(timer) {
                      timer.cleared = true;
                    },
                  },
                });

                await controller.loadReviewQueue({ silent: false });
                const beforeTimerAudioCalls = audioCalls.slice();
                const autoplayDelay = autoplayTimers[0]?.delay || 0;
                runAutoplayTimer();
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  audioCalls,
                  reviewQueueOptions,
                  beforeTimerAudioCalls,
                  playedUrls,
                  autoplayDelay,
                  loadingSeen: renderSnapshots.some((snapshot) => (
                    snapshot.loading && snapshot.text === "Das Haus ist alt."
                  )),
                  finalAudioState: state.vocabDeck.review.audio,
                }));
            """
        )

        self.assertEqual(result["beforeTimerAudioCalls"], [])
        self.assertEqual(result["reviewQueueOptions"], [{"limit": "all"}])
        self.assertEqual(result["autoplayDelay"], 1000)
        self.assertEqual(result["audioCalls"], [{"text": "Das Haus ist alt."}])
        self.assertEqual(result["playedUrls"], ["blob:first-card"])
        self.assertTrue(result["loadingSeen"])
        self.assertFalse(result["finalAudioState"]["loading"])
        self.assertTrue(result["finalAudioState"]["playing"])
        self.assertEqual(result["finalAudioState"]["text"], "Das Haus ist alt.")

    def test_submit_review_autoplays_next_sentence_audio(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const firstCard = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [{ context: "Das Haus ist alt." }],
                };
                const nextCard = {
                  key: "garten",
                  word: "Garten",
                  surface_word: "Garten",
                  contexts: [{ context: "Der Garten ist gruen." }],
                };
                const summary = { total: 2, due: 1, new: 1, learning: 1, review: 0 };
                const state = {
                  vocabDeck: {
                    summary,
                    cards: [firstCard, nextCard],
                    loading: false,
                    error: "",
                    needsRefresh: false,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: [firstCard, nextCard],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: true,
                      revealed: true,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 2,
                      audio: {
                        loading: false,
                        playing: true,
                        text: "Das Haus ist alt.",
                        objectUrl: "blob:first-card",
                        requestId: 0,
                      },
                    },
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };
                const submittedRatings = [];
                const audioCalls = [];
                const playedUrls = [];
                const revokedUrls = [];
                const autoplayTimers = [];

                function runLatestAutoplayTimer() {
                  const timer = autoplayTimers[autoplayTimers.length - 1];
                  if (timer && !timer.cleared) {
                    timer.callback();
                  }
                }

                class FakeAudio {
                  constructor(url) {
                    this.url = url;
                  }
                  addEventListener() {}
                  pause() {}
                  async play() {
                    playedUrls.push(this.url);
                  }
                }

                const renderer = {
                  setStatus() {},
                  currentReviewCard() {
                    return state.vocabDeck.review.active
                      ? state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null
                      : null;
                  },
                  endReviewSession() {},
                  syncFilterUi() {},
                  render() {},
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async submitVocabReview(payload) {
                      submittedRatings.push(payload);
                      return { summary, card: { ...firstCard, is_due: false } };
                    },
                    async getVocabDeck() {
                      return { summary, cards: [nextCard] };
                    },
                    async getVocabReviewAudio(payload) {
                      audioCalls.push(payload);
                      return { type: "audio/wav" };
                    },
                  },
                  vocabCardLocalVoice: () => "supertonic-man",
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer,
                  refs: {},
                  root: {},
                  windowRef: {
                    Audio: FakeAudio,
                    HTMLDialogElement: class HTMLDialogElement {},
                    URL: {
                      createObjectURL() {
                        return "blob:next-card";
                      },
                      revokeObjectURL(url) {
                        revokedUrls.push(url);
                      },
                    },
                    setTimeout(callback, delay) {
                      const timer = { callback, delay, cleared: false };
                      autoplayTimers.push(timer);
                      return timer;
                    },
                    clearTimeout(timer) {
                      timer.cleared = true;
                    },
                  },
                });

                await controller.submitReview("good");
                const beforeTimerAudioCalls = audioCalls.slice();
                const autoplayDelay = autoplayTimers[autoplayTimers.length - 1]?.delay || 0;
                runLatestAutoplayTimer();
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  submittedRatings,
                  audioCalls,
                  beforeTimerAudioCalls,
                  playedUrls,
                  autoplayDelay,
                  revokedUrls,
                  finalAudioState: state.vocabDeck.review.audio,
                  revealed: state.vocabDeck.review.revealed,
                  currentKey: state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex]?.key || "",
                }));
            """
        )

        self.assertEqual(result["submittedRatings"], [{"card_key": "haus", "rating": "good"}])
        self.assertEqual(result["beforeTimerAudioCalls"], [])
        self.assertEqual(result["autoplayDelay"], 1000)
        self.assertEqual(result["audioCalls"], [{"text": "Der Garten ist gruen.", "voice": "supertonic-man"}])
        self.assertEqual(result["playedUrls"], ["blob:next-card"])
        self.assertEqual(result["revokedUrls"], ["blob:first-card"])
        self.assertFalse(result["finalAudioState"]["loading"])
        self.assertTrue(result["finalAudioState"]["playing"])
        self.assertEqual(result["finalAudioState"]["text"], "Der Garten ist gruen.")
        self.assertFalse(result["revealed"])
        self.assertEqual(result["currentKey"], "garten")

    def test_review_audio_autoplay_can_be_disabled(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const card = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [{ context: "Das Haus ist alt." }],
                };
                const state = {
                  vocabDeck: {
                    summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                    cards: [],
                    loading: false,
                    error: "",
                    needsRefresh: true,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: [],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: true,
                      revealed: false,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 0,
                      audio: { loading: false, playing: false, text: "", objectUrl: "", requestId: 0 },
                    },
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };
                const audioCalls = [];

                const renderer = {
                  setStatus() {},
                  currentReviewCard() {
                    return state.vocabDeck.review.active
                      ? state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null
                      : null;
                  },
                  endReviewSession() {},
                  syncFilterUi() {},
                  render() {},
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async getVocabReview() {
                      return {
                        summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                        cards: [card],
                      };
                    },
                    async getVocabReviewAudio(payload) {
                      audioCalls.push(payload);
                      return { type: "audio/wav" };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer,
                  refs: {},
                  root: {},
                  windowRef: {
                    Audio: class FakeAudio {},
                    HTMLDialogElement: class HTMLDialogElement {},
                    URL: {
                      createObjectURL() {
                        return "blob:disabled";
                      },
                      revokeObjectURL() {},
                    },
                  },
                  vocabReviewAudioAutoplayEnabled: () => false,
                });

                await controller.loadReviewQueue({ silent: false });
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  audioCalls,
                  finalAudioState: state.vocabDeck.review.audio,
                }));
            """
        )

        self.assertEqual(result["audioCalls"], [])
        self.assertFalse(result["finalAudioState"]["loading"])
        self.assertFalse(result["finalAudioState"]["playing"])
        self.assertEqual(result["finalAudioState"]["text"], "")

    def test_review_audio_ignores_stale_response_after_reveal(self):
        self.check_stale_sentence_audio_response(detail_preview=False)

    def test_card_dialog_audio_ignores_stale_response_after_close(self):
        self.check_stale_sentence_audio_response(detail_preview=True)

    def check_stale_sentence_audio_response(self, detail_preview):
        result = self.run_node_script(
            """
                const detailPreview = DETAIL_PREVIEW;
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.listeners = {};
                    this.dataset = {};
                    this.children = [];
                    this.classList = { toggle() {} };
                    this.hidden = false;
                    this.disabled = false;
                    this.value = "";
                  }
                  addEventListener(name, callback) {
                    this.listeners[name] = callback;
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  closest() {
                    return null;
                  }
                }

                class FakeButton extends HTMLButtonElement {
                  constructor() {
                    super();
                    this.listeners = {};
                    this.dataset = {};
                    this.children = [];
                    this.classList = { toggle() {} };
                    this.hidden = false;
                    this.disabled = false;
                    this.value = "";
                  }
                  addEventListener(name, callback) {
                    this.listeners[name] = callback;
                  }
                  closest(selector) {
                    return ["[data-vocab-review-audio='sentence']", "[data-vocab-card-audio-key]"].includes(selector) ? this : null;
                  }
                }

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const button = () => new FakeButton();
                const reviewCard = new FakeElement();
                const revealButton = button();
                const audioButton = new FakeButton();
                audioButton.dataset.vocabReviewAudioText = "Das Haus ist alt.";
                audioButton.dataset.vocabCardAudioKey = detailPreview ? "haus" : "";
                const renderSnapshots = [];
                const statuses = [];
                const audioCalls = [];
                const createdUrls = [];
                const constructedAudioUrls = [];
                const playedUrls = [];
                let resolveAudio;
                const pendingAudio = new Promise((resolve) => {
                  resolveAudio = resolve;
                });

                class FakeAudio {
                  constructor(url) {
                    this.url = url;
                    constructedAudioUrls.push(url);
                  }
                  addEventListener() {}
                  pause() {}
                  async play() {
                    playedUrls.push(this.url);
                  }
                }

                const card = {
                  key: "haus",
                  word: "Haus",
                  surface_word: "Haus",
                  contexts: [{ context: "Das Haus ist alt." }],
                };
                const state = {
                  vocabDeck: {
                    summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                    cards: detailPreview ? [card] : [],
                    loading: false,
                    error: "",
                    needsRefresh: false,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: {
                      cards: detailPreview ? [] : [card],
                      loading: false,
                      error: "",
                      requestId: 0,
                      active: !detailPreview,
                      revealed: detailPreview,
                      currentIndex: 0,
                      ratings: [],
                      sessionTotal: 1,
                      audio: { loading: false, playing: false, text: "", objectUrl: "" },
                    },
                    deleteDialog: {},
                    detailDialog: { open: detailPreview, key: detailPreview ? "haus" : "" },
                  },
                };

                const renderer = {
                  setStatus(text, tone = "") {
                    statuses.push({ text, tone });
                  },
                  currentReviewCard() {
                    return state.vocabDeck.review.active
                      ? state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null
                      : null;
                  },
                  endReviewSession() {},
                  syncFilterUi() {},
                  [detailPreview ? "renderVocabCardDialog" : "render"]() {
                    renderSnapshots.push({
                      loading: state.vocabDeck.review.audio.loading,
                      playing: state.vocabDeck.review.audio.playing,
                      text: state.vocabDeck.review.audio.text,
                      revealed: state.vocabDeck.review.revealed,
                    });
                  },
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async getVocabReviewAudio(payload) {
                      audioCalls.push(payload);
                      return pendingAudio;
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: { createElement: () => new FakeElement() } }),
                  renderer,
                  refs: {
                    vocabStartReviewButton: button(),
                    vocabReviewCard: reviewCard,
                    vocabRevealButton: revealButton,
                    vocabReviewAudioButton: detailPreview ? button() : audioButton,
                    vocabEndReviewButton: button(),
                    vocabRatingButtonList: [],
                    vocabSearchInput: new FakeElement(),
                    vocabCardList: new FakeElement(),
                    vocabFilterButtons: [],
                    deleteVocabDialog: new FakeElement(),
                    deleteVocabDialogTitle: new FakeElement(),
                    deleteVocabDialogText: new FakeElement(),
                    deleteVocabDialogStatus: new FakeElement(),
                    cancelDeleteVocabButton: button(),
                    confirmDeleteVocabButton: button(),
                    vocabCardDialog: new FakeElement(),
                    vocabCardAudioButton: detailPreview ? audioButton : button(),
                  },
                  root: { createElement: () => new FakeElement(), contains: () => false },
                  windowRef: {
                    Audio: FakeAudio,
                    HTMLDialogElement: class HTMLDialogElement {},
                    URL: {
                      createObjectURL() {
                        createdUrls.push("blob:stale");
                        return "blob:stale";
                      },
                      revokeObjectURL() {},
                    },
                    clearTimeout() {},
                    setTimeout() {},
                    location: {},
                    requestAnimationFrame(callback) {
                      callback();
                    },
                  },
                });

                controller.bindEvents();
                const clickAudio = audioButton.listeners.click;
                clickAudio({
                  target: audioButton,
                  preventDefault() {},
                  stopPropagation() {},
                });
                if (detailPreview) {
                  controller.closeVocabCardDialog({ restoreFocus: false });
                } else {
                  revealButton.listeners.click();
                }
                resolveAudio({ type: "audio/wav" });
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  audioCalls,
                  createdUrls,
                  constructedAudioUrls,
                  playedUrls,
                  loadingSeen: renderSnapshots.some((snapshot) => snapshot.loading && snapshot.text === "Das Haus ist alt."),
                  finalAudioState: state.vocabDeck.review.audio,
                  revealed: state.vocabDeck.review.revealed,
                  statuses,
                }));
            """.replace("DETAIL_PREVIEW", json.dumps(detail_preview))
        )

        self.assertEqual(result["audioCalls"], [{"text": "Das Haus ist alt."}])
        self.assertTrue(result["loadingSeen"])
        self.assertTrue(result["revealed"])
        self.assertEqual(result["createdUrls"], [])
        self.assertEqual(result["constructedAudioUrls"], [])
        self.assertEqual(result["playedUrls"], [])
        self.assertFalse(result["finalAudioState"]["loading"])
        self.assertFalse(result["finalAudioState"]["playing"])
        self.assertEqual(result["finalAudioState"]["text"], "")
        self.assertEqual(result["finalAudioState"]["objectUrl"], "")

    def test_vocab_review_notification_state_uses_due_count_and_preference(self):
        result = self.run_node_script(
            """
                const {
                  vocabReviewNotificationState,
                } = await import("./static/js/vocab/deck.js");

                console.log(JSON.stringify({
                  noneDue: vocabReviewNotificationState({ due: 0 }, true),
                  oneDue: vocabReviewNotificationState({ due: 1 }, true),
                  multipleDue: vocabReviewNotificationState({ due: 2 }, true),
                  disabled: vocabReviewNotificationState({ due: 12 }, false),
                }));
            """
        )

        self.assertFalse(result["noneDue"]["show"])
        self.assertEqual(result["noneDue"]["badgeText"], "")
        self.assertTrue(result["oneDue"]["show"])
        self.assertEqual(result["oneDue"]["badgeText"], "1")
        self.assertEqual(result["oneDue"]["ariaLabel"], "Vocab, 1 word due for review")
        self.assertTrue(result["multipleDue"]["show"])
        self.assertEqual(result["multipleDue"]["badgeText"], "2")
        self.assertEqual(result["multipleDue"]["ariaLabel"], "Vocab, 2 words due for review")
        self.assertFalse(result["disabled"]["show"])
        self.assertEqual(result["disabled"]["badgeText"], "")

    def test_vocab_daily_word_state_tracks_words_added_today(self):
        result = self.run_node_script(
            """
                const {
                  vocabDailyWordNotificationState,
                } = await import("./static/js/vocab/deck.js");

                console.log(JSON.stringify({
                  noneAdded: vocabDailyWordNotificationState({ total: 3, added_today: 0 }, {}),
                  oneAdded: vocabDailyWordNotificationState({ total: 3, added_today: 1 }, {}),
                  deckNotRead: vocabDailyWordNotificationState({ total: 3, added_today: 0 }, { deckReady: false }),
                  missingField: vocabDailyWordNotificationState({ total: 3 }, {}),
                  emptyDeck: vocabDailyWordNotificationState({ total: 0, added_today: 0 }, {}),
                }));
            """
        )

        self.assertTrue(result["noneAdded"]["show"])
        self.assertEqual(result["noneAdded"]["ariaLabel"], "No word added today")
        self.assertEqual(result["noneAdded"]["title"], "No word added today")
        self.assertFalse(result["oneAdded"]["show"])
        self.assertEqual(result["oneAdded"]["ariaLabel"], "")
        self.assertEqual(result["oneAdded"]["addedToday"], 1)
        # Nothing counted yet is not the same as nothing added.
        self.assertFalse(result["deckNotRead"]["show"])
        self.assertTrue(result["missingField"]["show"])
        # No reminder before the first card.
        self.assertFalse(result["emptyDeck"]["show"])
        self.assertEqual(result["emptyDeck"]["title"], "")

    def test_deck_read_uses_the_servers_counted_day_for_its_freshness_stamp(self):
        # The daily-word warning reads this stamp to tell a fresh zero
        # from counts nobody has fetched, and to notice that the counts
        # it is holding were counted for a day that has since ended.
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                const {
                  createVocabDeckController,
                  createVocabDeckHelpers,
                } = await import("./static/js/vocab/deck.js");

                const state = {
                  vocabDeck: {
                    summary: { total: 0, due: 0, new: 0, learning: 0, review: 0, added_today: 0 },
                    summaryDay: "",
                    cards: [],
                    loading: false,
                    error: "",
                    needsRefresh: true,
                    requestId: 0,
                    query: "",
                    bucket: "all",
                    review: { cards: [], loading: false, error: "", requestId: 0 },
                    addDialog: {},
                    deleteDialog: {},
                    detailDialog: {},
                  },
                };

                const controller = createVocabDeckController({
                  state,
                  api: {
                    async getVocabDeck() {
                      return {
                        cards: [],
                        summary: {
                          counted_on: "2026-08-31",
                          total: 4,
                          due: 1,
                          new: 1,
                          learning: 0,
                          review: 3,
                          added_today: 2,
                        },
                      };
                    },
                  },
                  helpers: createVocabDeckHelpers({ root: {} }),
                  renderer: { setStatus() {}, render() {}, renderDeleteVocabDialog() {} },
                  root: {},
                  windowRef: { setTimeout() {}, clearTimeout() {} },
                });

                const dayBefore = state.vocabDeck.summaryDay;
                await controller.loadDeck({ silent: true });

                console.log(JSON.stringify({
                  dayBefore,
                  summaryDay: state.vocabDeck.summaryDay,
                  countedOn: state.vocabDeck.summary.counted_on,
                  addedToday: state.vocabDeck.summary.added_today,
                }));
            """
        )

        # Empty until a read lands, which is what keeps the warning down
        # during startup.
        self.assertEqual(result["dayBefore"], "")
        # This intentionally differs from the day the Node callback runs:
        # a response counted before midnight must stay stamped as stale if
        # the callback is processed after midnight.
        self.assertEqual(result["summaryDay"], "2026-08-31")
        self.assertEqual(result["countedOn"], "2026-08-31")
        self.assertEqual(result["addedToday"], 2)

    def test_local_day_key_reads_the_viewer_clock_not_utc(self):
        result = self.run_node_script(
            """
                const { vocabLocalDayKey } = await import("./static/js/vocab/deck.js");

                // 00:30 UTC on the 2nd is still the 1st anywhere behind
                // UTC, so a UTC reading would name the wrong day there.
                const instant = new Date(Date.UTC(2026, 0, 2, 0, 30));
                const expected = [
                  String(instant.getFullYear()).padStart(4, "0"),
                  String(instant.getMonth() + 1).padStart(2, "0"),
                  String(instant.getDate()).padStart(2, "0"),
                ].join("-");

                console.log(JSON.stringify({
                  key: vocabLocalDayKey(instant),
                  expected,
                  padded: vocabLocalDayKey(new Date(2026, 8, 2)),
                }));
            """
        )

        self.assertEqual(result["key"], result["expected"])
        self.assertEqual(result["padded"], "2026-09-02")

    def test_card_list_fits_long_words_without_scaling_short_words(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                class ClassList {
                  constructor(owner) {
                    this.owner = owner;
                    this.values = new Set();
                  }
                  add(name) {
                    this.values.add(name);
                    this.owner.className = Array.from(this.values).join(" ");
                  }
                }

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.attributes = {};
                    this.children = [];
                    this.className = "";
                    this.classList = new ClassList(this);
                    this.dataset = {};
                    this.disabled = false;
                    this.hidden = false;
                    this.style = {};
                    this.title = "";
                    this.type = "";
                    this._innerHTML = "";
                    this._textContent = "";
                  }
                  set innerHTML(value) {
                    this._innerHTML = String(value || "");
                    this.children = [];
                    this._textContent = "";
                  }
                  get innerHTML() {
                    return this._innerHTML;
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                const {
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");

                const element = () => new FakeElement();
                const root = {
                  createElement: element,
                  createElementNS: element,
                };
                const cardList = element();
                const browseMeta = element();
                const dueAt = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString();

                const renderer = createVocabDeckRenderer({
                  state: {
                    vocabDeck: {
                      summary: { total: 2, due: 1, new: 0, learning: 1, review: 1 },
                      cards: [
                        {
                          key: "migrationsgeschichte",
                          word: "die Migrationsgeschichte",
                          surface_word: "die Migrationsgeschichte",
                          is_due: true,
                          srs: { due_at: dueAt },
                        },
                        {
                          key: "haus",
                          word: "Haus",
                          surface_word: "Haus",
                          is_due: false,
                          srs: { due_at: "" },
                        },
                      ],
                      bucket: "all",
                      loading: false,
                      error: "",
                      review: { active: false, cards: [] },
                      deleteDialog: {},
                    },
                  },
                  helpers: createVocabDeckHelpers({ root }),
                  root,
                  refs: {
                    vocabBrowseMeta: browseMeta,
                    vocabCardList: cardList,
                  },
                });

                renderer.renderCardList();

                const longTitle = cardList.children[0].children[0].children[0];
                const shortTitle = cardList.children[1].children[0].children[0];

                console.log(JSON.stringify({
                  longFontSize: longTitle.style.fontSize || "",
                  longText: longTitle.textContent,
                  longTitle: longTitle.title,
                  shortFontSize: shortTitle.style.fontSize || "",
                  cardCount: cardList.children.length,
                  meta: browseMeta.textContent,
                }));
            """
        )

        self.assertEqual(result["cardCount"], 2)
        self.assertEqual(result["longText"], "die Migrationsgeschichte")
        self.assertEqual(result["longTitle"], "die Migrationsgeschichte")
        self.assertTrue(result["longFontSize"].endswith("rem"))
        long_font_size = float(result["longFontSize"].removesuffix("rem"))
        self.assertGreaterEqual(long_font_size, 0.82)
        self.assertLess(long_font_size, 1.18)
        self.assertEqual(result["shortFontSize"], "")
        self.assertIn("2 all cards shown", result["meta"])

    def test_vocab_review_rating_buttons_say_when_the_card_returns(self):
        result = self.run_node_script(
            """
                const {
                  vocabReviewRatingDelayCopy,
                } = await import("./static/js/vocab/deck.js");

                const newCard = {
                  review_delays_seconds: { again: 60, hard: 330, good: 600, easy: 691200 },
                  srs: {
                    status: "new",
                    interval_days: 0,
                    ease: 2.5,
                    step_index: 0,
                  },
                };
                const graduatingLearningCard = {
                  review_delays_seconds: { good: 345600 },
                  srs: {
                    status: "learning",
                    interval_days: 0,
                    ease: 2.5,
                    step_index: 1,
                  },
                };
                const reviewCard = {
                  review_delays_seconds: { again: 86400, hard: 172800, good: 432000, easy: 691200 },
                  srs: {
                    status: "review",
                    interval_days: 2,
                    ease: 2,
                    step_index: 0,
                  },
                };

                console.log(JSON.stringify({
                  newAgain: vocabReviewRatingDelayCopy(newCard, "again"),
                  newHard: vocabReviewRatingDelayCopy(newCard, "hard"),
                  newGood: vocabReviewRatingDelayCopy(newCard, "good"),
                  newEasy: vocabReviewRatingDelayCopy(newCard, "easy"),
                  learningGood: vocabReviewRatingDelayCopy(graduatingLearningCard, "good"),
                  reviewAgain: vocabReviewRatingDelayCopy(reviewCard, "again"),
                  reviewHard: vocabReviewRatingDelayCopy(reviewCard, "hard"),
                  reviewGood: vocabReviewRatingDelayCopy(reviewCard, "good"),
                  reviewEasy: vocabReviewRatingDelayCopy(reviewCard, "easy"),
                  empty: vocabReviewRatingDelayCopy(null, "good"),
                }));
            """
        )

        self.assertEqual(result["newAgain"], "in 1 min")
        self.assertEqual(result["newHard"], "in 6 min")
        self.assertEqual(result["newGood"], "in 10 min")
        self.assertEqual(result["newEasy"], "in 8 days")
        self.assertEqual(result["learningGood"], "in 4 days")
        self.assertEqual(result["reviewAgain"], "in 1 day")
        self.assertEqual(result["reviewHard"], "in 2 days")
        self.assertEqual(result["reviewGood"], "in 5 days")
        self.assertEqual(result["reviewEasy"], "in 8 days")
        self.assertEqual(result["empty"], "")

    def test_review_titles_preserve_server_previews_through_card_normalization(self):
        result = self.run_node_script(
            """
                const { vocabReviewRatingDelayCopy, createVocabDeckHelpers } = await import("./static/js/vocab/deck.js");
                const helpers = createVocabDeckHelpers({ root: {} });
                const card = helpers.normalizeSavedVocabCard({
                  word: "schreien",
                  srs: { status: "review", interval_days: 22, ease: 2.5, fsrs: { version: 1, stability: 22, difficulty: 5 } },
                  review_delays_seconds: { again: 172800, hard: 4147200, good: 5529600, easy: 8812800 },
                });
                console.log(JSON.stringify({
                  titles: ["again", "hard", "good", "easy"].map(
                    rating => vocabReviewRatingDelayCopy(card, rating),
                  ),
                  memory: card.srs.fsrs,
                  missing: vocabReviewRatingDelayCopy({ srs: { status: "review", interval_days: 22 } }, "hard"),
                  invalid: [null, -1, "3", Infinity].map(hard => vocabReviewRatingDelayCopy({ review_delays_seconds: { hard } }, "hard")),
                  hours: vocabReviewRatingDelayCopy({ review_delays_seconds: { hard: 5400 } }, "hard"),
                }));
            """
        )
        self.assertEqual(result["titles"], ["in 2 days", "in 1.5 months", "in 2 months", "in 3.5 months"])
        self.assertEqual(result["memory"], {"version": 1, "stability": 22, "difficulty": 5})
        self.assertEqual(result["missing"], "")
        self.assertEqual(result["invalid"], [""] * 4)
        self.assertEqual(result["hours"], "in 2 hours")

    def test_nothing_due_says_when_the_next_card_is_due(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                const { createVocabDeckHelpers, createVocabDeckRenderer } = await import("./static/js/vocab/deck.js");
                const line = new HTMLElement();
                const startButton = new HTMLElement();
                const now = Date.parse("2026-12-12T10:00:00Z");
                const state = {
                  vocabDeck: {
                    summaryDay: "2026-12-12",
                    summary: { total: 3, due: 0, next_due_at: "2026-12-12T14:10:00Z" },
                    review: { active: false },
                  },
                };
                const renderer = createVocabDeckRenderer({
                  state, helpers: createVocabDeckHelpers({ root: {} }), root: {},
                  refs: { vocabReviewNextDue: line, vocabStartReviewButton: startButton },
                });
                const read = () => ({ text: line.textContent, hidden: line.hidden, start: !startButton.hidden });
                renderer.renderNextDue(now);
                const nothingDue = read();
                state.vocabDeck.summary.next_due_at = "2026-12-12T09:59:58Z";
                renderer.renderNextDue(now);
                const justPassed = read();
                state.vocabDeck.summary.next_due_at = "";
                renderer.renderNextDue(now);
                const noTime = read();
                state.vocabDeck.summary.due = 2;
                renderer.renderNextDue(now);
                const due = read();
                state.vocabDeck.summary = { total: 0, due: 0 };
                renderer.renderNextDue(now);
                const empty = read();
                const label = (seconds) => ({ dataset: { dueAt: new Date(Date.now() + seconds * 1000).toISOString() }, textContent: "Due in 5m" });
                const labels = [label(40), label(-2), label(180)];
                createVocabDeckRenderer({
                  state, helpers: createVocabDeckHelpers({ root: {} }), root: {},
                  refs: { vocabCardList: { querySelectorAll: () => labels } },
                }).renderDueLabels();
                console.log(JSON.stringify({ nothingDue, justPassed, noTime, due, empty, labels: labels.map((l) => l.textContent) }));
            """
        )
        self.assertEqual(result["nothingDue"], {"text": "Next review in 4 hours", "hidden": False, "start": False})
        # Until the counts are read again, the box must not claim that nothing is coming.
        self.assertEqual(result["justPassed"], {"text": "Next review in 1 min", "hidden": False, "start": False})
        # The cards agree with the box: "Due now" only once the time is up.
        self.assertEqual(result["labels"], ["Due in 1m", "Due now", "Due in 3m"])
        self.assertEqual(result["noTime"], {"text": "All caught up", "hidden": False, "start": False})
        self.assertEqual(result["due"], {"text": "", "hidden": True, "start": True})
        self.assertEqual(result["empty"], {"text": "", "hidden": True, "start": True})

    def test_review_delays_are_rounded_and_spelled_out(self):
        result = self.run_node_script(
            """
                const { formatVocabReviewDelay } = await import("./static/js/vocab/deck.js");
                const day = 86400;
                console.log(JSON.stringify([
                  0, 30, 90, 2700, 5400, 30000, day, 3.4 * day, 44 * day, 45 * day, 49 * day, 68 * day, 114 * day, 130 * day, 200 * day,
                  355 * day, 364 * day, 365 * day, 455 * day, 652 * day, 1000 * day, Infinity, NaN,
                ].map(formatVocabReviewDelay)));
            """
        )
        self.assertEqual(result, [
            "", "1 min", "2 min", "45 min", "2 hours", "8 hours", "1 day", "3 days", "44 days",
            "1.5 months", "1.5 months", "2 months", "3.5 months", "4.5 months", "6.5 months", "11 months", "11 months", "1 year", "1.2 years", "1.8 years", "2.7 years", "", "",
        ])

    def test_revealed_review_preserves_hidden_context_meaning_without_sentence(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};

                class ClassList {
                  constructor() {
                    this.values = new Set();
                  }
                  add(name) {
                    this.values.add(name);
                  }
                  remove(name) {
                    this.values.delete(name);
                  }
                  toggle(name, active) {
                    if (active) {
                      this.values.add(name);
                    } else {
                      this.values.delete(name);
                    }
                  }
                }

                class FakeText {
                  constructor(text) {
                    this.textContent = String(text || "");
                  }
                }

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.children = [];
                    this.classList = new ClassList();
                    this.dataset = {};
                    this.style = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.className = "";
                    this._textContent = "";
                    this._innerHTML = "";
                  }
                  set innerHTML(value) {
                    this._innerHTML = String(value || "");
                    this.children = [];
                    this._textContent = "";
                  }
                  get innerHTML() {
                    return this._innerHTML;
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  replaceChildren(...nodes) {
                    this.children = [...nodes];
                    this._textContent = "";
                  }
                  querySelector(selector) {
                    if (selector !== ".vocab-rating-copy") {
                      return null;
                    }
                    return this.children.find((child) => (
                      child instanceof FakeElement
                      && String(child.className || "").split(/\\s+/).includes("vocab-rating-copy")
                    )) || null;
                  }
                }

                const {
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");

                const element = () => new FakeElement();
                globalThis.document = {
                  createElement: element,
                  createTextNode: (text) => new FakeText(text),
                  createDocumentFragment: element,
                };
                const root = globalThis.document;
                const heading = element();
                const card = {
                  key: "gehen",
                  word: "gehen",
                  surface_word: "ginge",
                  review_delays_seconds: { good: 600 },
                  contexts: [{
                    context: "This transcript sentence should stay hidden.",
                    source_title: "Imported YouTube clip",
                    meaning_markdown: "## Meaning\\nA saved hidden answer.",
                    context_hidden: true,
                  }],
                  srs: { status: "new", due_at: "2026-01-01T00:00:00+00:00" },
                };
                const cardContent = element();
                const ratingButton = element();
                ratingButton.dataset.vocabRating = "good";
                const ratingCopy = element();
                ratingCopy.className = "vocab-rating-copy";
                ratingButton.append(ratingCopy);
                const review = {
                  active: true,
                  loading: false,
                  error: "",
                  cards: [card],
                  currentIndex: 0,
                  revealed: true,
                  ratings: [],
                  sessionTotal: 1,
                };
                const renderer = createVocabDeckRenderer({
                  state: {
                    vocabDeck: {
                      summary: { total: 1, due: 1, new: 1, learning: 0, review: 0 },
                      review,
                    },
                  },
                  helpers: createVocabDeckHelpers({ root }),
                  root,
                  refs: {
                    vocabReviewHeading: heading,
                    vocabReviewMeta: element(),
                    vocabReviewProgress: element(),
                    vocabReviewProgressCount: element(),
                    vocabReviewProgressFill: element(),
                    vocabReviewProgressPercent: element(),
                    vocabReviewCard: element(),
                    vocabReviewCardContent: cardContent,
                    vocabRevealButton: element(),
                    vocabRatingButtons: element(),
                    vocabRatingButtonList: [ratingButton],
                    vocabEndReviewButton: element(),
                    vocabStartReviewButton: element(),
                  },
                });

                renderer.renderReviewCard();
                const answer = cardContent.children[0];
                const enabledBeforeSave = !ratingButton.disabled;
                review.loading = true;
                renderer.renderReviewCard();

                console.log(JSON.stringify({
                  heading: heading.textContent,
                  ratingCopy: ratingCopy.textContent,
                  lockedWhileSaving: enabledBeforeSave && ratingButton.disabled,
                  sameAnswer: answer === cardContent.children[0],
                  text: cardContent.textContent,
                }));
            """
        )

        self.assertEqual(result["heading"], "gehen")
        self.assertEqual(result["ratingCopy"], "in 10 min")
        self.assertTrue(result["lockedWhileSaving"])
        self.assertTrue(result["sameAnswer"])
        self.assertIn("Seen as ginge", result["text"])
        self.assertNotIn("gehen", result["text"])
        self.assertIn("A saved hidden answer.", result["text"])
        self.assertIn("Imported YouTube clip", result["text"])
        self.assertNotIn("This transcript sentence should stay hidden.", result["text"])
        self.assertNotIn("Sentence", result["text"])

    def test_card_dialog_renders_sources_as_inline_context_metadata(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.children = [];
                    this.dataset = {};
                    this.attributes = {};
                    this.classList = { toggle() {} };
                    this.className = "";
                    this._textContent = "";
                    this._innerHTML = "";
                  }
                  set innerHTML(value) {
                    this._innerHTML = String(value || "");
                    this.children = [];
                    this._textContent = "";
                  }
                  get innerHTML() {
                    return this._innerHTML;
                  }
                  set textContent(value) {
                    this._textContent = String(value || "");
                    this.children = [];
                  }
                  get textContent() {
                    return [
                      this._textContent,
                      ...this.children.map((child) => child.textContent || ""),
                    ].join("");
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  append(...nodes) {
                    this.children.push(...nodes);
                  }
                  focus() {
                    root.activeElement = this;
                  }
                }

                const {
                  createVocabDeckHelpers,
                  createVocabDeckRenderer,
                } = await import("./static/js/vocab/deck.js");

                class FakeButton extends FakeElement {}
                globalThis.HTMLButtonElement = FakeButton;
                const element = () => new FakeElement();
                const root = { createElement: (tag) => tag === "button" ? new FakeButton() : element() };
                const card = {
                  key: "aufladen",
                  word: "aufladen",
                  surface_word: "aufladen",
                  contexts: [
                    {
                      context: "You should top up your ticket online before the trip.",
                      source_title: "tagesschau in Einfacher Sprache 19:00 Uhr, 15.04.2026",
                      meaning_markdown: "## Meaning\\nTo top up or recharge something.",
                      context_hidden: false,
                    },
                    {
                      context: "Remember to top up the card at the machine.",
                      source_title: "tagesschau in Einfacher Sprache 19:00 Uhr, 15.04.2026",
                      meaning_markdown: "## Meaning\\nTo add credit to a card or ticket.",
                      context_hidden: false,
                    },
                  ],
                  srs: { status: "new", due_at: "2026-01-01T00:00:00+00:00" },
                };
                const content = element();
                const audioButton = new FakeButton();
                let libraryTitle = "";
                const opened = [];
                const state = {
                  vocabDeck: {
                    cards: [card],
                    review: { cards: [] },
                    detailDialog: { key: "aufladen" },
                  },
                };
                const renderer = createVocabDeckRenderer({
                  state,
                  helpers: createVocabDeckHelpers({ root }),
                  root,
                  refs: {
                    vocabCardDialogContent: content,
                    vocabCardAudioButton: audioButton,
                  },
                  sourceInLibrary: (context) => context.source_title === libraryTitle,
                  openSource: (context) => opened.push(context.context),
                });

                renderer.renderVocabCardDialog();

                function walk(node) {
                  return [
                    node,
                    ...node.children.filter((child) => child instanceof FakeElement).flatMap((child) => walk(child)),
                  ];
                }

                const nodes = walk(content);
                const originalText = content.textContent;
                const sourceMeta = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("vocab-review-context-source"))
                  .map((node) => node.textContent);
                const sourceLabels = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("field-label"))
                  .filter((node) => node.textContent === "Source")
                  .length;
                const meaningLabels = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("field-label"))
                  .filter((node) => node.textContent === "Meaning")
                  .length;
                const contextLabels = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("field-label"))
                  .filter((node) => node.textContent === "Contexts")
                  .length;
                const sentenceLabels = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("field-label"))
                  .filter((node) => node.textContent === "Sentence")
                  .length;
                const attachedSections = nodes
                  .filter((node) => String(node.className || "").split(/\\s+/).includes("vocab-review-section-attached"))
                  .length;

                const inlineButtonCount = nodes.filter((node) => node instanceof FakeButton).length;
                const audioButtonDetails = {
                  key: audioButton.dataset.vocabCardAudioKey,
                  text: audioButton.dataset.vocabReviewAudioText,
                  label: audioButton.attributes["aria-label"],
                  hidden: audioButton.hidden,
                };
                libraryTitle = card.contexts[0].source_title;
                FakeButton.prototype.addEventListener = function (_type, listener) { this.click = listener; };
                renderer.renderVocabCardDialog();
                walk(content).filter((node) => node.className === "vocab-source-link").forEach((link) => link.click());
                audioButton.focus();
                state.vocabDeck.review.audio = {
                  loading: true,
                  text: card.contexts[0].context,
                  detailCardKey: card.key,
                };
                renderer.renderVocabCardDialog();
                const loadingState = {
                  disabled: audioButton.disabled,
                  busy: audioButton.attributes["aria-busy"],
                  label: audioButton.attributes["aria-label"],
                };
                const loadingFocusPreserved = root.activeElement === audioButton;
                state.vocabDeck.review.audio.loading = false;
                state.vocabDeck.review.audio.playing = true;
                renderer.renderVocabCardDialog();
                const playingLabel = audioButton.attributes["aria-label"];
                const playingFocusPreserved = root.activeElement === audioButton;
                root.activeElement = null;
                state.vocabDeck.detailDialog.audioError = "Could not play sentence audio.";
                renderer.renderVocabCardDialog();
                const errorVisible = walk(content).some((node) => node.attributes?.role === "status"
                  && node.textContent === "Could not play sentence audio.");
                card.contexts = [{
                  context_hidden: true,
                  context: "Do not expose this hidden sentence.",
                  meaning_markdown: "## Meaning\\nA saved meaning without a sentence.",
                }];
                renderer.renderVocabCardDialog();
                const noSentenceHidden = audioButton.hidden && audioButton.disabled;
                card.contexts = [{
                  context_hidden: true,
                  meaning_markdown: "## Example sentence\\nDas Haus ist alt.\\n\\n## Meaning\\nThe house is old.",
                }];
                renderer.renderVocabCardDialog();
                const generatedSentence = audioButton.dataset.vocabReviewAudioText;
                const generatedSentenceVisible = !audioButton.hidden;
                state.vocabDeck.detailDialog.key = "missing-card";
                renderer.renderVocabCardDialog();
                const missingCardHidden = audioButton.hidden && audioButton.disabled;

                console.log(JSON.stringify({
                  opened,
                  audioButtonDetails,
                  inlineButtonCount,
                  loadingState,
                  loadingFocusPreserved,
                  playingFocusPreserved,
                  playingLabel,
                  errorVisible,
                  noSentenceHidden,
                  generatedSentenceVisible,
                  missingCardHidden,
                  generatedSentence,
                  text: originalText,
                  sourceMeta,
                  sourceLabels,
                  meaningLabels,
                  contextLabels,
                  sentenceLabels,
                  attachedSections,
                }));
            """
        )

        self.assertEqual(result["inlineButtonCount"], 0)
        self.assertEqual(result["opened"], [
            "You should top up your ticket online before the trip.",
            "Remember to top up the card at the machine.",
        ])
        self.assertEqual(result["audioButtonDetails"], {
            "key": "aufladen",
            "text": "You should top up your ticket online before the trip.",
            "label": "Play sentence audio",
            "hidden": False,
        })
        self.assertEqual(result["loadingState"], {
            "disabled": False, "busy": "true", "label": "Loading sentence audio",
        })
        self.assertTrue(result["loadingFocusPreserved"])
        self.assertTrue(result["playingFocusPreserved"])
        self.assertEqual(result["playingLabel"], "Stop sentence audio")
        self.assertTrue(result["errorVisible"])
        self.assertTrue(result["noSentenceHidden"])
        self.assertTrue(result["generatedSentenceVisible"])
        self.assertTrue(result["missingCardHidden"])
        self.assertEqual(result["generatedSentence"], "Das Haus ist alt.")
        self.assertEqual(result["sourceLabels"], 0)
        self.assertEqual(result["meaningLabels"], 0)
        self.assertEqual(result["contextLabels"], 0)
        self.assertEqual(result["sentenceLabels"], 2)
        self.assertEqual(result["attachedSections"], 1)
        self.assertEqual(
            result["sourceMeta"],
            [
                "Source: tagesschau in Einfacher Sprache 19:00 Uhr, 15.04.2026",
                "Source: tagesschau in Einfacher Sprache 19:00 Uhr, 15.04.2026",
            ],
        )
        self.assertIn("To top up or recharge something.", result["text"])
        self.assertIn("To add credit to a card or ticket.", result["text"])

    def test_source_prefers_the_saved_meaning_for_repeated_and_corrected_words(self):
        result = self.run_node_script("""
            const { sourceWordIndex } = await import("./static/js/vocab/source.js");
            const { createVocabDeckHelpers } = await import("./static/js/vocab/deck.js");
            const { normalizeSavedVocabCard } = createVocabDeckHelpers({ root: {} });
            const item = { content: "Das ist das Haus. Ich kann mich gut ausdrucken.",
              speech_word_state: { meaning_keys: { 2: "second", 8: "original" } } };
            const card = normalizeSavedVocabCard({ contexts: [
              { context: "Das ist das Haus.", surface_word: "das", source_meaning_key: "second" },
              { context: "Ich kann mich gut ausdrücken.", surface_word: "ausdrücken", source_meaning_key: "original" },
              { context: "Das ist das Haus.", surface_word: "Haus", source_meaning_key: "gone", source_title: "Other" },
            ] });
            console.log(JSON.stringify(card.contexts.map(context => sourceWordIndex(item, context))));
        """)
        self.assertEqual(result, [2, 8, 3])

    def test_only_the_current_source_request_can_confirm_open_or_report_errors(self):
        result = self.run_node_script("""
            const { createVocabSourceController } = await import("./static/js/vocab/source.js");
            const state = { activeTab: "vocab", vocabDeck: { detailDialog: { key: "card" }, review: {} },
              savedLibrary: { items: [{ slug: "demo" }] } };
            const requests = [], events = [];
            const source = createVocabSourceController({
              state,
              api: { loadLibraryItem: () => new Promise((resolve, reject) => requests.push({ resolve, reject })) },
              confirmLeavingPractice: async () => { events.push("confirm"); return true; },
              openText: async item => events.push(item.title),
              onError: error => events.push(error.message),
            });
            const open = () => source.open({ source_slug: "demo", context: "Hallo" });
            const first = open(), second = open(), latest = open();
            requests[0].resolve({ title: "old" });
            requests[1].reject(new Error("stale error"));
            requests[2].resolve({ title: "latest" });
            await Promise.all([first, second, latest]);
            const left = open();
            source.cancel();
            requests[3].resolve({ title: "after tab switch" });
            await left;
            const closed = open();
            state.vocabDeck.detailDialog.key = "";
            requests[4].resolve({ title: "after closing" });
            await closed;
            console.log(JSON.stringify(events));
        """)
        self.assertEqual(result, ["confirm", "latest"])

    def test_card_source_opens_the_text_with_its_sentence_at_the_word(self):
        result = self.run_node_script("""
            const { createVocabSourceController, sourceWordIndex } = await import("./static/js/vocab/source.js");
            const lines = [{ german: "Guten Tag!" }, { german: "Ein Stück Kuchen mit Sahne, bitte." }];
            const context = { context: "Kuchen mit Sahne", surface_word: "Sahne", source_title: "Im Café" };
            const items = {
              other: { slug: "other", lines: [{ german: "Hallo." }] },
              cafe: { slug: "cafe", lines },
            };
            const state = { activeTab: "vocab", vocabDeck: { detailDialog: {}, review: {} }, savedLibrary: { items: [
              { slug: "other", title: "Im Café" }, { slug: "cafe", title: "Im Café" },
            ] } };
            let allowed = true, loads = 0;
            const opened = [], errors = [];
            const source = createVocabSourceController({
              state,
              api: { async loadLibraryItem(slug) { loads += 1; if (!items[slug]) throw new Error("gone"); return items[slug]; } },
              confirmLeavingPractice: async () => allowed,
              openText: async (item, wordIndex) => { opened.push([item.slug, wordIndex]); },
              onError: (error) => errors.push(error.message),
            });
            await source.open(context);
            await source.open({ ...context, context: "Diesen Satz gibt es nicht." });
            await source.open({ ...context, source_title: "Alter Titel", source_slug: "cafe" });
            allowed = false;
            await source.open(context);
            const loadsWhenRefused = loads;
            allowed = true;
            delete items.other;
            await source.open(context);
            console.log(JSON.stringify({
              opened, errors, loadsWhenRefused,
              inLibrary: [
                { source_title: "Im Café" }, { source_title: "Weg" }, {},
                { source_title: "Alter Titel", source_slug: "cafe" }, { source_title: "Im Café", source_slug: "weg" },
              ].map(source.inLibrary),
              empty: sourceWordIndex(items.cafe, { context: "" }),
            }));
        """)
        self.assertEqual(result, {
            "opened": [["cafe", 6], ["other", -1], ["cafe", 6]],
            "errors": ["gone"],
            "loadsWhenRefused": 7,
            "inLibrary": [True, False, False, True, True],
            "empty": -1,
        })


if __name__ == "__main__":
    unittest.main()
