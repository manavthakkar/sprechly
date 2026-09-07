import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendSpeechMeaningsTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend speech meaning helpers")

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

    def test_speech_meaning_prompt_places_synonyms_after_word_details(self):
        result = self.run_node_script(
            """
                const { buildSpeechMeaningPrompt } = await import("./static/js/speech/meanings.js");
                const prompt = buildSpeechMeaningPrompt({
                  word: "laufen",
                  surfaceWord: "läuft",
                  context: "Er läuft schnell.",
                });

                console.log(JSON.stringify({ prompt }));
            """
        )
        prompt = result["prompt"]

        self.assertIn("## Synonyms", prompt)
        self.assertIn("only proper German synonyms", prompt)
        self.assertIn("omit this Synonyms section entirely", prompt)
        self.assertNotIn("Do not include near-synonyms", prompt)
        self.assertNotIn("loosely related words", prompt)
        self.assertNotIn("situational alternatives", prompt)
        self.assertNotIn("If none are natural or available, write", prompt)
        self.assertLess(prompt.index("## Meaning in this sentence"), prompt.index("## Other common meanings"))
        self.assertLess(prompt.index("## Other common meanings"), prompt.index("## Word details"))
        self.assertLess(prompt.index("## Word details"), prompt.index("## Synonyms"))
        self.assertLess(prompt.index("## Synonyms"), prompt.index("## Useful notes"))

    def test_long_transcript_render_lookup_reuses_prepared_tokens_without_meanings(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const segments = Array.from({ length: 7000 }, (_value, wordIndex) => ({
                  kind: "word",
                  wordIndex,
                  text: "Wort",
                  start: wordIndex * 5,
                  end: (wordIndex * 5) + 4,
                }));
                const tokenized = { segments };
                let contextCalls = 0;
                let reusedPreparedTokens = true;
                const helpers = createSpeechMeaningHelpers({
                  sentenceContextRangeForSegment: (_text, segment, prepared) => {
                    contextCalls += 1;
                    reusedPreparedTokens &&= prepared === tokenized;
                    const batch = Math.floor(segment.wordIndex / 100);
                    return {
                      start: batch * 500,
                      end: (batch + 1) * 500,
                      context: `Context ${batch}`,
                      hidden_context: false,
                    };
                  },
                });
                const lookup = helpers.createSpeechMeaningRenderLookup(
                  { id: 1, speech_meanings: [] },
                  "Wort ".repeat(7000),
                  tokenized,
                );
                let meaningMatches = 0;
                for (const segment of segments) {
                  lookup.contextRangeForSegment(segment);
                  if (lookup.hasMeaningForSegment(segment)) meaningMatches += 1;
                }
                console.log(JSON.stringify({ contextCalls, reusedPreparedTokens, meaningMatches }));
            """
        )

        self.assertEqual(result["contextCalls"], 70)
        self.assertTrue(result["reusedPreparedTokens"])
        self.assertEqual(result["meaningMatches"], 0)

    def test_random_long_transcript_word_skips_occurrence_scan_without_matching_meaning(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                let occurrenceScans = 0;
                helpers.speechMeaningOccurrenceStatsForLine = () => {
                  occurrenceScans += 1;
                  return { occurrenceIndex: "", occurrenceCount: 0 };
                };
                const line = {
                  id: 1,
                  german: "Wort ".repeat(7000),
                  speech_meanings: [{
                    key: "other",
                    token_index: "1",
                    surface_word: "Haus",
                    context: "Ein anderes Haus.",
                    meaning_markdown: "House",
                  }],
                };
                const state = {
                  currentItem: { slug: "long", lines: [line] },
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  vocab: {
                    mode: "vocab",
                    word: "Wort",
                    surfaceWord: "Wort",
                    tokenIndex: "6500",
                    context: "Wort Wort Wort.",
                  },
                };
                class HTMLElement {}
                const controller = createSpeechMeaningsController({
                  state,
                  helpers,
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                  },
                  windowRef: {
                    document: {},
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement: class extends HTMLElement {},
                  },
                });
                const match = controller.persistedSpeechMeaningForActiveWord();
                console.log(JSON.stringify({ occurrenceScans, match }));
            """
        )

        self.assertEqual(result["occurrenceScans"], 0)
        self.assertIsNone(result["match"])

    def test_speech_meaning_prompt_asks_for_noun_article_in_dictionary_form(self):
        result = self.run_node_script(
            """
                const { buildSpeechMeaningPrompt } = await import("./static/js/speech/meanings.js");
                const prompt = buildSpeechMeaningPrompt({
                  word: "zimmer",
                  surfaceWord: "Zimmer",
                  context: "Das Zimmer ist hell.",
                });

                console.log(JSON.stringify({ prompt }));
            """
        )
        prompt = result["prompt"]

        self.assertIn('write "das Zimmer"', prompt)
        self.assertIn("Include an article in the Dictionary form line only for nouns", prompt)
        self.assertNotIn("Do not include the article in the Dictionary form line", prompt)

    def test_speech_word_activation_copies_prompt_and_focuses_playback_without_scrolling(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.disabled = false;
                    this.focusCount = 0;
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const playbackFocusOptions = [];
                const speechPlayPauseButton = {
                  focus(options) { playbackFocusOptions.push(options); },
                };
                const meaningInput = new HTMLTextAreaElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "textarea[data-action='speech-meaning-input']"
                      ? meaningInput
                      : null;
                  },
                };
                const copied = [];
                const timeouts = [];
                let renderCount = 0;
                const state = {
                  currentItem: null,
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "transcript",
                    word: "",
                    surfaceWord: "",
                    tokenIndex: "",
                    context: "",
                    contextHidden: false,
                    requestId: 0,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {},
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel, speechPlayPauseButton },
                  callbacks: {
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: () => ({
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    }),
                    renderContextPanel() {
                      renderCount += 1;
                    },
                    writeClipboardText: async (prompt) => {
                      copied.push(prompt);
                    },
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement,
                    clearTimeout() {},
                    setTimeout(callback) {
                      timeouts.push(callback);
                      return timeouts.length;
                    },
                  },
                });

                await controller.activateSpeechMeaningWord(
                  "Häusern",
                  "2",
                  "häusern",
                  "Wir wohnen in alten Häusern.",
                  { autoCopyPrompt: true },
                );

                // Clicking the selected word again should keep the same focus behavior.
                await controller.activateSpeechMeaningWord(
                  "Häusern", "2", "häusern", "Wir wohnen in alten Häusern.",
                  { autoCopyPrompt: true },
                );
                console.log(JSON.stringify({
                  playbackFocusOptions,
                  copiedCount: copied.length,
                  prompt: copied[0],
                  focusCount: meaningInput.focusCount,
                  status: state.vocab.meaning.status,
                  renderCount,
                  timeoutCount: timeouts.length,
                }));
            """
        )

        self.assertEqual(result["copiedCount"], 2)
        self.assertIn('Target word as shown: "Häusern"', result["prompt"])
        self.assertIn('Sentence: "Wir wohnen in alten Häusern."', result["prompt"])
        self.assertEqual(result["focusCount"], 0)
        self.assertEqual(result["playbackFocusOptions"], [{"preventScroll": True}] * 2)
        self.assertEqual(result["status"], "Prompt copied")
        self.assertGreaterEqual(result["renderCount"], 2)
        self.assertEqual(result["timeoutCount"], 0)

    def test_saving_meaning_focuses_flashcard_immediately_and_after_save(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.focusCount = 0;
                    this.classes = new Set();
                    this.listeners = {};
                    this.classList = {
                      add: (name) => this.classes.add(name),
                      remove: (name) => this.classes.delete(name),
                    };
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const flashcardButton = new HTMLButtonElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "button[data-action='save-vocab']"
                      ? flashcardButton
                      : null;
                  },
                };
                const line = {
                  id: 4,
                  german: "Das Haus ist alt.",
                  speech_meanings: [],
                };
                let persistedPayload = null;
                let renderCount = 0;
                const clearedTimeouts = [];
                const state = {
                  currentItem: { slug: "demo", lines: [line] },
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context: "Das Haus ist alt.",
                    contextHidden: false,
                    requestId: 1,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {
                      draftMarkdown: "**Dictionary form:** das Haus\\n\\n## Meaning in this sentence\\nHouse.",
                      lemma: "das Haus",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    },
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      line.speech_meanings = [{ ...persistedPayload }];
                    },
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    getApi: () => ({
                      async saveLibrarySpeechMeaning(payload) {
                        persistedPayload = payload;
                        return { slug: "demo" };
                      },
                    }),
                    renderContextPanel() {
                      renderCount += 1;
                    },
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement,
                    HTMLTextAreaElement: class extends HTMLElement {},
                    clearTimeout(id) {
                      clearedTimeouts.push(id);
                    },
                    setTimeout() {
                      return 37;
                    },
                  },
                });

                await controller.saveSpeechMeaningForActiveWord();

                console.log(JSON.stringify({
                  focusCount: flashcardButton.focusCount,
                  saving: state.vocab.meaning.saving,
                  viewMode: state.vocab.meaning.viewMode,
                  status: state.vocab.meaning.status,
                  renderCount,
                  clearedTimeouts,
                  hasFocusClass: flashcardButton.classes.has("is-save-focus-target"),
                }));
            """
        )

        # First focus is immediate while the API request is pending; the
        # second lands on the enabled button created by the success render.
        self.assertEqual(result["focusCount"], 2)
        self.assertFalse(result["saving"])
        self.assertEqual(result["viewMode"], "preview")
        self.assertEqual(result["status"], "Meaning saved")
        self.assertGreaterEqual(result["renderCount"], 3)
        self.assertEqual(result["clearedTimeouts"], [37])
        self.assertTrue(result["hasFocusClass"])

    def test_clearing_meaning_does_not_focus_flashcard_control(self):
        result = self.run_node_script(
            """
                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");

                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    // Keep this enabled in the harness so the test catches
                    // any attempted focus, independent of render details.
                    this.disabled = false;
                    this.focusCount = 0;
                    this.classList = { add() {}, remove() {} };
                  }
                  addEventListener() {}
                  focus() {
                    this.focusCount += 1;
                  }
                }

                const flashcardButton = new HTMLButtonElement();
                const speechControlPanel = {
                  querySelector(selector) {
                    return selector === "button[data-action='save-vocab']"
                      ? flashcardButton
                      : null;
                  },
                };
                const savedMarkdown = "**Dictionary form:** das Haus\\n\\n## Meaning in this sentence\\nHouse.";
                const context = "Das Haus ist alt.";
                const line = {
                  id: 4,
                  german: context,
                  speech_meanings: [{
                    key: JSON.stringify([4, "1", "Haus", context]),
                    token_index: "1",
                    word: "haus",
                    surface_word: "Haus",
                    context,
                    meaning_markdown: savedMarkdown,
                  }],
                };
                let persistedPayload = null;
                const clearedTimeouts = [];
                const state = {
                  currentItem: { slug: "demo", lines: [line] },
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context,
                    contextHidden: false,
                    requestId: 1,
                    meaningRequests: new Map(),
                    meaningDrafts: new Map(),
                    savingCard: false,
                    transcriptCorrection: {},
                    saveState: "",
                    saveMessage: "",
                    meaning: {
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      asking: false,
                      saving: false,
                      requestId: 0,
                      status: "",
                      error: false,
                    },
                  },
                };
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { speechControlPanel },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      line.speech_meanings = [];
                    },
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    getApi: () => ({
                      async saveLibrarySpeechMeaning(payload) {
                        persistedPayload = payload;
                        return { slug: "demo" };
                      },
                    }),
                    renderContextPanel() {},
                  },
                  windowRef: {
                    document: { querySelector: () => null },
                    HTMLElement,
                    HTMLButtonElement,
                    HTMLTextAreaElement: class extends HTMLElement {},
                    clearTimeout(id) {
                      clearedTimeouts.push(id);
                    },
                    setTimeout() {
                      return 91;
                    },
                  },
                });

                await controller.saveSpeechMeaningForActiveWord();

                console.log(JSON.stringify({
                  focusCount: flashcardButton.focusCount,
                  savedPayloadMeaning: persistedPayload?.meaning_markdown,
                  status: state.vocab.meaning.status,
                  clearedTimeouts,
                }));
            """
        )

        self.assertEqual(result["focusCount"], 0)
        self.assertEqual(result["savedPayloadMeaning"], "")
        self.assertEqual(result["status"], "Meaning cleared")
        self.assertEqual(result["clearedTimeouts"], [])

    def test_flashcard_requires_saved_matching_meaning(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const meaningMarkdown = "**Dictionary form:** das Haus\\n\\n## Meaning\\nHouse.";
                const line = {
                  id: 3,
                  german: "Das Haus ist alt.",
                  speech_meanings: [],
                };
                const state = {
                  currentItem: {},
                  savedLibrary: { items: [] },
                  savedPreview: { item: null },
                  vocab: {
                    mode: "vocab",
                    word: "haus",
                    surfaceWord: "Haus",
                    tokenIndex: "1",
                    context: "Das Haus ist alt.",
                    savingCard: false,
                    saveState: "",
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: meaningMarkdown,
                      status: "",
                      error: false,
                    },
                  },
                };
                const helpers = createSpeechMeaningHelpers();
                const controller = createSpeechMeaningsController({
                  state,
                  helpers,
                  callbacks: {
                    currentLine() {
                      return line;
                    },
                  },
                  windowRef: {},
                });

                const unsaved = controller.speechMeaningReadyForFlashcard();
                line.speech_meanings = [
                  {
                    key: JSON.stringify([3, "1", "Haus", "Das Haus ist alt."]),
                    token_index: "1",
                    word: "haus",
                    surface_word: "Haus",
                    context: "Das Haus ist alt.",
                    meaning_markdown: meaningMarkdown,
                  },
                ];
                const saved = controller.speechMeaningReadyForFlashcard();
                state.vocab.meaning.draftMarkdown = `${meaningMarkdown}\\n\\nExtra note.`;
                const dirty = controller.speechMeaningReadyForFlashcard();

                console.log(JSON.stringify({ unsaved, saved, dirty }));
            """
        )

        self.assertFalse(result["unsaved"])
        self.assertTrue(result["saved"])
        self.assertFalse(result["dirty"])

    def test_distributes_legacy_saved_meanings_to_matching_audio_lines(self):
        result = self.run_node_script(
            """
                const { createSpeechMeaningHelpers } = await import("./static/js/speech/meanings.js");
                const helpers = createSpeechMeaningHelpers();
                const lines = helpers.distributeSpeechMeaningsToMatchingLines([
                  {
                    id: 1,
                    german: "Hallo Welt.",
                    speech_meanings: [
                      {
                        key: "zweite",
                        token_index: "2",
                        occurrence_index: "0",
                        word: "Zweite",
                        surface_word: "Zweite",
                        context: "Zweite Zeile.",
                        meaning_markdown: "second",
                      },
                    ],
                  },
                  {
                    id: 2,
                    german: "Zweite Zeile.",
                  },
                ]);
                const tokenized = {
                  segments: [
                    { kind: "word", text: "Zweite", start: 0, end: 6, wordIndex: 0 },
                  ],
                };
                const lookup = helpers.createSpeechMeaningRenderLookup(lines[1], lines[1].german, tokenized);

                console.log(JSON.stringify({
                  firstLineKeys: (lines[0].speech_meanings || []).map((item) => item.key),
                  secondLineKeys: (lines[1].speech_meanings || []).map((item) => item.key),
                  secondLineHasMeaning: lookup.hasMeaningForSegment(tokenized.segments[0]),
                }));
            """
        )

        self.assertEqual(result["firstLineKeys"], ["zweite"])
        self.assertEqual(result["secondLineKeys"], ["zweite"])
        self.assertTrue(result["secondLineHasMeaning"])

    def test_speech_meaning_transport_shows_disabled_nav_without_saved_meanings(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.listeners = {};
                  }
                  get classList() {
                    const element = this;
                    return {
                      contains(className) {
                        return String(element.className || "").split(/\\s+/u).includes(className);
                      },
                    };
                  }
                  append(...nodes) {
                    for (const node of nodes) {
                      node.parentNode = this;
                      this.children.push(node);
                    }
                  }
                  after(...nodes) {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    siblings.splice(index + 1, 0, ...nodes);
                    for (const node of nodes) {
                      node.parentNode = this.parentNode;
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => child.contains(node));
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      const className = selector.startsWith(".") ? selector.slice(1) : "";
                      const dataControl = selector === "[data-speech-meaning-control='true']";
                      if (
                        (className && node.classList.contains(className))
                        || (dataControl && node.dataset.speechMeaningControl === "true")
                      ) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {}

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const speechControlActions = new HTMLElement("div");
                const speechPlayPauseButton = new HTMLButtonElement();
                const endSpeechButton = new HTMLButtonElement();
                speechControlActions.append(speechPlayPauseButton, endSpeechButton);

                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "0";
                word.dataset.surfaceWord = "Haus";
                word.dataset.contextSentence = "Das Haus ist groß.";
                word.textContent = "Haus";
                sentenceCard.append(word);

                const controller = createSpeechMeaningsController({
                  state: {
                    vocab: {
                      mode: "vocab",
                      word: "haus",
                      surfaceWord: "Haus",
                      tokenIndex: "0",
                      context: "Das Haus ist groß.",
                      savingCard: false,
                      meaning: {
                        asking: false,
                        saving: false,
                      },
                    },
                  },
                  helpers: createSpeechMeaningHelpers(),
                  refs: {
                    endSpeechButton,
                    sentenceCard,
                    speechControlActions,
                    speechPlayPauseButton,
                  },
                  callbacks: {
                    currentSessionIsSpeech: () => true,
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningTransportControls();
                const navButtons = speechControlActions
                  .querySelectorAll("[data-speech-meaning-control='true']")
                  .filter((node) => String(node.dataset.action || "").startsWith("navigate-speech-meaning-"));

                console.log(JSON.stringify({
                  navActions: navButtons.map((node) => node.dataset.action),
                  navDisabled: navButtons.map((node) => node.disabled),
                }));
            """
        )

        self.assertEqual(
            result["navActions"],
            ["navigate-speech-meaning-previous", "navigate-speech-meaning-next"],
        )
        self.assertEqual(result["navDisabled"], [True, True])

    def test_saved_meaning_navigation_moves_pending_playback_cursor(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.className = "";
                    this.dataset = {};
                    this.textContent = "";
                  }
                  get classList() {
                    const element = this;
                    return {
                      contains(className) {
                        return String(element.className || "").split(/\\s+/u).includes(className);
                      },
                    };
                  }
                }

                const sentenceCard = new HTMLElement();
                const createWord = (tokenIndex, surfaceWord, hasMeaning) => {
                  const word = new HTMLElement();
                  word.className = `sentence-word${hasMeaning ? " has-meaning" : ""}`;
                  word.dataset.tokenIndex = String(tokenIndex);
                  word.dataset.surfaceWord = surfaceWord;
                  word.dataset.contextSentence = "Eins zwei drei.";
                  word.textContent = surfaceWord;
                  return word;
                };
                const words = [
                  createWord(0, "Eins", true),
                  createWord(1, "zwei", false),
                  createWord(2, "drei", true),
                ];
                const line = { speech_meanings: [{ key: "saved-meanings-present" }] };
                const state = {
                  currentItem: {},
                  savedPreview: { item: null },
                  savedLibrary: { items: [] },
                  speech: {
                    wordIndex: 0,
                    pendingResumeWordIndex: 0,
                  },
                  speechTickStartedAt: 10,
                  vocab: {
                    requestId: 0,
                    mode: "vocab",
                    word: "eins",
                    surfaceWord: "Eins",
                    tokenIndex: "0",
                    context: "Eins zwei drei.",
                    contextHidden: false,
                    savingCard: false,
                    meaningDrafts: new Map(),
                    meaningRequests: new Map(),
                    meaning: {
                      asking: false,
                      saving: false,
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      status: "",
                      error: false,
                    },
                  },
                };
                const soughtWordIndexes = [];

                const {
                  createSpeechMeaningHelpers,
                  createSpeechMeaningsController,
                } = await import("./static/js/speech/meanings.js");
                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers(),
                  refs: { sentenceCard },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState: () => ({
                      asking: false,
                      saving: false,
                      draftMarkdown: "",
                      lemma: "",
                      viewMode: "edit",
                      status: "",
                      error: false,
                    }),
                    normalizeVocabWord: (word) => String(word || "").trim().toLocaleLowerCase(),
                    seekSpeechSourceAudioToWord(wordIndex) {
                      soughtWordIndexes.push(wordIndex);
                    },
                    speechWordElements: () => words,
                  },
                  windowRef: {
                    document: {},
                    HTMLElement,
                    HTMLButtonElement: class extends HTMLElement {},
                    HTMLTextAreaElement: class extends HTMLElement {},
                  },
                });

                await controller.navigateSpeechMeaning("next");
                const afterNext = {
                  wordIndex: state.speech.wordIndex,
                  pendingResumeWordIndex: state.speech.pendingResumeWordIndex,
                  selectedTokenIndex: state.vocab.tokenIndex,
                };
                await controller.navigateSpeechMeaning("previous");

                console.log(JSON.stringify({
                  afterNext,
                  afterPrevious: {
                    wordIndex: state.speech.wordIndex,
                    pendingResumeWordIndex: state.speech.pendingResumeWordIndex,
                    selectedTokenIndex: state.vocab.tokenIndex,
                  },
                  soughtWordIndexes,
                }));
            """
        )

        self.assertEqual(
            result["afterNext"],
            {"wordIndex": 2, "pendingResumeWordIndex": 2, "selectedTokenIndex": "2"},
        )
        self.assertEqual(
            result["afterPrevious"],
            {"wordIndex": 0, "pendingResumeWordIndex": 0, "selectedTokenIndex": "0"},
        )
        self.assertEqual(result["soughtWordIndexes"], [2, 0])

    def test_youtube_speech_meaning_panel_saves_word_correction(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      node.parentNode = this;
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const timeouts = [];
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout(callback, _delay) {
                    timeouts.push(callback);
                    return timeouts.length;
                  },
                  clearTimeout(_timerId) {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "4";
                word.dataset.surfaceWord = "berlin";
                word.dataset.contextSentence = "Ich liebe berlin.";
                word.textContent = "berlin";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const applied = [];
                const state = {
                  vocab: {
                    mode: "vocab",
                    word: "berlin",
                    surfaceWord: "berlin",
                    tokenIndex: "4",
                    context: "Ich liebe berlin.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/\\s+|[\\p{L}\\p{N}]+|[^\\s\\p{L}\\p{N}]+/gu)) {
                        const textValue = match[0];
                        const isWhitespace = /^\\s+$/u.test(textValue);
                        const isWord = /[\\p{L}\\p{N}]/u.test(textValue);
                        segments.push({
                          kind: isWhitespace ? "whitespace" : (isWord ? "word" : "punctuation"),
                          text: textValue,
                          start: match.index,
                          end: match.index + textValue.length,
                          wordIndex: isWord ? wordIndex : null,
                        });
                        if (isWord) {
                          wordIndex += 1;
                        }
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem(item, options) {
                      applied.push({ item, options });
                    },
                    clearVocabSaveState() {},
                    currentLine() {
                      return {
                        id: 1,
                        german: "Erste Zeile. Ich liebe berlin, heute.",
                        speech_source_lines: [
                          { id: 1, german: "Erste Zeile." },
                          { id: 2, german: "Ich liebe berlin, heute." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {
                            slug: "yt-demo",
                            title: "YouTube Demo",
                            source_kind: "youtube",
                            youtube_video_id: "nGFZAe2az9Q",
                            lines: [{ id: 2, german: "Ich liebe Berlin." }],
                          };
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                const actionOrder = speechControlPanel
                  .querySelectorAll(".speech-meaning-card-action-button")
                  .map((button) => button.dataset.action || "");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                const initialInputValue = input.value;
                input.value = "Berlin Mitte!";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();
                await new Promise((resolve) => setTimeout(resolve, 0));
                const statusBeforeTimer = state.vocab.transcriptCorrection.status;
                const editingBeforeTimer = state.vocab.transcriptCorrection.editing;
                timeouts.forEach((callback) => callback());

                console.log(JSON.stringify({
                  correctionButtonVisible: Boolean(correctionButton),
                  actionOrder,
                  inputClassName: input.className,
                  initialInputValue,
                  apiCalls,
                  appliedCount: applied.length,
                  rerenderPractice: applied[0]?.options?.rerenderPractice,
                  statusBeforeTimer,
                  editingBeforeTimer,
                  statusAfterTimer: state.vocab.transcriptCorrection.status,
                }));
            """
        )

        self.assertTrue(result["correctionButtonVisible"])
        self.assertEqual(
            result["actionOrder"][:2],
            ["correct-transcript-word", "copy-speech-meaning-prompt"],
        )
        self.assertIn("speech-transcript-correction-input", result["inputClassName"])
        self.assertEqual(result["initialInputValue"], "berlin,")
        self.assertEqual(
            result["apiCalls"],
            [
                {
                    "slug": "yt-demo",
                    "line_id": 2,
                    "word_index": 2,
                    "replacement": "Berlin Mitte!",
                    "expected_word": "berlin",
                }
            ],
        )
        self.assertEqual(result["appliedCount"], 1)
        self.assertTrue(result["rerenderPractice"])
        self.assertEqual(result["statusBeforeTimer"], "Corrected transcript.")
        self.assertFalse(result["editingBeforeTimer"])
        self.assertEqual(result["statusAfterTimer"], "")

    def test_youtube_speech_meaning_panel_ignores_unchanged_word_correction(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      node.parentNode = this;
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout() {
                    throw new Error("No status timer expected for unchanged correction");
                  },
                  clearTimeout() {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "1";
                word.dataset.surfaceWord = "Walt";
                word.dataset.contextSentence = "Hallo Walt.";
                word.textContent = "Walt";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const state = {
                  vocab: {
                    mode: "vocab",
                    word: "walt",
                    surfaceWord: "Walt",
                    tokenIndex: "1",
                    context: "Hallo Walt.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/[\\p{L}\\p{N}]+/gu)) {
                        segments.push({
                          kind: "word",
                          text: match[0],
                          start: match.index,
                          end: match.index + match[0].length,
                          wordIndex,
                        });
                        wordIndex += 1;
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem() {},
                    clearVocabSaveState() {},
                    currentLine() {
                      return {
                        id: 1,
                        german: "Hallo Walt.",
                        speech_source_lines: [
                          { id: 1, german: "Hallo Walt." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {};
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                input.value = "Walt";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();

                console.log(JSON.stringify({
                  apiCallCount: apiCalls.length,
                  editing: state.vocab.transcriptCorrection.editing,
                  status: state.vocab.transcriptCorrection.status,
                }));
            """
        )

        self.assertEqual(result["apiCallCount"], 0)
        self.assertFalse(result["editing"])
        self.assertEqual(result["status"], "")

    def test_youtube_speech_meaning_panel_clears_deleted_selected_word(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor(element) {
                    this.element = element;
                  }
                  names() {
                    return String(this.element.className || "").split(/\\s+/u).filter(Boolean);
                  }
                  contains(className) {
                    return this.names().includes(className);
                  }
                  add(className) {
                    if (!this.contains(className)) {
                      this.element.className = [...this.names(), className].join(" ");
                    }
                  }
                  toggle(className, force) {
                    const shouldAdd = force === undefined ? !this.contains(className) : Boolean(force);
                    if (shouldAdd) {
                      this.add(className);
                    }
                    return shouldAdd;
                  }
                }

                class HTMLElement {
                  constructor(tagName = "div") {
                    this.tagName = tagName.toUpperCase();
                    this.children = [];
                    this.parentNode = null;
                    this.dataset = {};
                    this.attributes = {};
                    this.className = "";
                    this.disabled = false;
                    this.hidden = false;
                    this.innerHTML = "";
                    this.textContent = "";
                    this.title = "";
                    this.value = "";
                    this.listeners = {};
                    this.classList = new ClassList(this);
                  }
                  append(...nodes) {
                    for (const node of nodes.filter(Boolean)) {
                      node.parentNode = this;
                      this.children.push(node);
                    }
                  }
                  remove() {
                    const siblings = this.parentNode?.children;
                    if (!siblings) {
                      return;
                    }
                    const index = siblings.indexOf(this);
                    if (index >= 0) {
                      siblings.splice(index, 1);
                    }
                    this.parentNode = null;
                  }
                  contains(node) {
                    if (node === this) {
                      return true;
                    }
                    return this.children.some((child) => child.contains(node));
                  }
                  matches(selector) {
                    const classAttribute = selector.match(/^\\.([\\w-]+)(?:\\[data-([\\w-]+)="([^"]*)"\\])?$/u);
                    if (classAttribute) {
                      const [, className, dataName, dataValue] = classAttribute;
                      if (!this.classList.contains(className)) {
                        return false;
                      }
                      if (!dataName) {
                        return true;
                      }
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    const dataAttribute = selector.match(/^\\[data-([\\w-]+)='([^']*)'\\]$/u);
                    if (dataAttribute) {
                      const [, dataName, dataValue] = dataAttribute;
                      const key = dataName.replace(/-([a-z])/gu, (_match, letter) => letter.toUpperCase());
                      return String(this.dataset[key] || "") === dataValue;
                    }
                    if (selector.startsWith(".")) {
                      return this.classList.contains(selector.slice(1));
                    }
                    return this.tagName.toLowerCase() === selector.toLowerCase();
                  }
                  querySelectorAll(selector) {
                    const matches = [];
                    const visit = (node) => {
                      if (node.matches(selector)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    for (const child of this.children) {
                      visit(child);
                    }
                    return matches;
                  }
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  focus() {}
                  select() {}
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super("button");
                  }
                }
                class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super("textarea");
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super("input");
                  }
                }

                const documentRef = {
                  createElement(tagName) {
                    if (tagName === "button") {
                      return new HTMLButtonElement();
                    }
                    if (tagName === "textarea") {
                      return new HTMLTextAreaElement();
                    }
                    if (tagName === "input") {
                      return new HTMLInputElement();
                    }
                    return new HTMLElement(tagName);
                  },
                };
                const timeouts = [];
                const windowRef = {
                  document: documentRef,
                  HTMLElement,
                  HTMLButtonElement,
                  HTMLTextAreaElement,
                  requestAnimationFrame(callback) {
                    callback();
                  },
                  setTimeout(callback, _delay) {
                    timeouts.push(callback);
                    return timeouts.length;
                  },
                  clearTimeout(_timerId) {},
                };

                const { createSpeechMeaningHelpers, createSpeechMeaningsController } = await import("./static/js/speech/meanings.js");
                const sentenceCard = new HTMLElement("div");
                const word = new HTMLElement("span");
                word.className = "sentence-word";
                word.dataset.tokenIndex = "1";
                word.dataset.surfaceWord = "Walt";
                word.dataset.contextSentence = "Hallo Walt.";
                word.textContent = "Walt";
                sentenceCard.append(word);

                const speechControlPanel = new HTMLElement("div");
                const apiCalls = [];
                const state = {
                  vocab: {
                    mode: "vocab",
                    word: "walt",
                    surfaceWord: "Walt",
                    tokenIndex: "1",
                    context: "Hallo Walt.",
                    contextHidden: false,
                    savingCard: false,
                    saveState: "",
                    transcriptCorrection: {
                      editing: false,
                      saving: false,
                      value: "",
                      status: "",
                      error: false,
                    },
                    meaning: {
                      asking: false,
                      saving: false,
                      viewMode: "edit",
                      draftMarkdown: "",
                      status: "",
                      error: false,
                    },
                  },
                };

                const controller = createSpeechMeaningsController({
                  state,
                  helpers: createSpeechMeaningHelpers({
                    tokenizePracticeGerman(text) {
                      const segments = [];
                      let wordIndex = 0;
                      for (const match of String(text || "").matchAll(/\\s+|[\\p{L}\\p{N}]+|[^\\s\\p{L}\\p{N}]+/gu)) {
                        const textValue = match[0];
                        const isWhitespace = /^\\s+$/u.test(textValue);
                        const isWord = /[\\p{L}\\p{N}]/u.test(textValue);
                        segments.push({
                          kind: isWhitespace ? "whitespace" : (isWord ? "word" : "punctuation"),
                          text: textValue,
                          start: match.index,
                          end: match.index + textValue.length,
                          wordIndex: isWord ? wordIndex : null,
                        });
                        if (isWord) {
                          wordIndex += 1;
                        }
                      }
                      return { segments };
                    },
                  }),
                  refs: {
                    sentenceCard,
                    speechControlPanel,
                  },
                  callbacks: {
                    applyUpdatedSavedItem() {
                      word.remove();
                    },
                    clearVocabSaveState() {},
                    currentLine() {
                      return {
                        id: 1,
                        german: "Hallo Walt.",
                        speech_source_lines: [
                          { id: 1, german: "Hallo Walt." },
                        ],
                      };
                    },
                    currentPracticeSourceItem() {
                      return {
                        slug: "yt-demo",
                        source: "https://www.youtube.com/watch?v=nGFZAe2az9Q",
                      };
                    },
                    currentSessionIsSpeech: () => true,
                    emptyVocabMeaningState() {
                      return {
                        asking: false,
                        saving: false,
                        viewMode: "edit",
                        draftMarkdown: "",
                        status: "",
                        error: false,
                      };
                    },
                    getApi() {
                      return {
                        async updateLibraryTranscriptWord(payload) {
                          apiCalls.push(payload);
                          return {};
                        },
                      };
                    },
                    normalizePracticeLineNote(value) {
                      return String(value || "").trim();
                    },
                    normalizeVocabWord(value) {
                      return String(value || "").trim().toLowerCase();
                    },
                    practiceItemIsYouTubeSource(item) {
                      return String(item?.source || "").includes("youtube.com/watch");
                    },
                    renderContextPanel() {
                      controller.renderSpeechMeaningPanel();
                    },
                    renderMarkdownPreview(container, markdown) {
                      container.textContent = markdown;
                    },
                    saveVocabBookmarkIcon() {
                      return "bookmark";
                    },
                    syncSelectedSentenceWord() {},
                  },
                  windowRef,
                });

                controller.renderSpeechMeaningPanel();
                const correctionButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                correctionButton.listeners.click();
                const input = speechControlPanel.querySelector("input");
                const initialValue = input.value;
                input.value = "";
                input.listeners.input();
                const saveButton = speechControlPanel.querySelector("[data-action='correct-transcript-word']");
                saveButton.listeners.click();
                await new Promise((resolve) => setTimeout(resolve, 0));

                console.log(JSON.stringify({
                  initialValue,
                  apiCalls,
                  word: state.vocab.word,
                  surfaceWord: state.vocab.surfaceWord,
                  tokenIndex: state.vocab.tokenIndex,
                  context: state.vocab.context,
                  contextHidden: state.vocab.contextHidden,
                }));
            """
        )

        self.assertEqual(result["initialValue"], "Walt.")
        self.assertEqual(result["apiCalls"][0]["replacement"], "")
        self.assertEqual(result["word"], "")
        self.assertEqual(result["surfaceWord"], "")
        self.assertEqual(result["tokenIndex"], "")
        self.assertEqual(result["context"], "")
        self.assertFalse(result["contextHidden"])


if __name__ == "__main__":
    unittest.main()
