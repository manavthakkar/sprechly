import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendCreateControllerTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend create controller")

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

    def test_merging_preview_lines_preserves_pasted_text_formatting(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLElement {};
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                  }
                };
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const originalText = "Erste Zeile.\\n\\nZweite Zeile.\\n  Dritte Zeile.";
                const textInput = new HTMLTextAreaElement();
                textInput.value = originalText;
                const state = {
                  creatingText: false,
                  serverStatus: { api_key_present: true },
                  createPreview: {
                    loading: false,
                    lines: [
                      { text: "Erste Zeile.", speakerSlot: null, speakerName: "" },
                      { text: "Zweite Zeile.", speakerSlot: null, speakerName: "" },
                      { text: "Dritte Zeile.", speakerSlot: null, speakerName: "" },
                    ],
                    lineCount: 3,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const controller = createLibraryCreateController({
                  state,
                  refs: { textInput },
                  root: {},
                  viewport: {},
                  callbacks: {
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                  },
                });

                controller.applyCreatePreviewMerge(0);
                const afterMerge = {
                  textValue: textInput.value,
                  previewLines: state.createPreview.lines.map((line) => line.text),
                };

                controller.undoCreatePreviewMerge();
                const afterUndo = {
                  textValue: textInput.value,
                  previewLines: state.createPreview.lines.map((line) => line.text),
                };

                console.log(JSON.stringify({ afterMerge, afterUndo }));
            """
        )

        self.assertEqual(
            result["afterMerge"],
            {
                "textValue": "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
                "previewLines": ["Erste Zeile. Zweite Zeile.", "Dritte Zeile."],
            },
        )
        self.assertEqual(
            result["afterUndo"],
            {
                "textValue": "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
                "previewLines": ["Erste Zeile.", "Zweite Zeile.", "Dritte Zeile."],
            },
        )

    def test_normalize_create_preview_lines_accepts_multiple_speakers_and_narration(self):
        result = self.run_node_script(
            """
                const { normalizeCreatePreviewLines } = await import("./static/js/library/create.js");
                console.log(JSON.stringify(normalizeCreatePreviewLines([
                  { text: "Erzaehlung.", speaker_slot: null, speaker_name: "" },
                  { text: "Hallo.", speaker_slot: 0, speaker_name: "Harry" },
                  { text: "Guten Abend.", speaker_slot: 2, speaker_name: "Ron" },
                ])));
            """
        )

        self.assertEqual(result, [
            {"text": "Erzaehlung.", "speakerSlot": None, "speakerName": ""},
            {"text": "Hallo.", "speakerSlot": 0, "speakerName": "Harry"},
            {"text": "Guten Abend.", "speakerSlot": 2, "speakerName": "Ron"},
        ])

    def test_speech_mode_script_prefers_saved_original_content(self):
        result = self.run_node_script(
            """
                const {
                  speechAudioGenerationTargetFromItem,
                  speechScriptFromSavedItem,
                } = await import("./static/js/library/speech-create.js");

                const manualWithContent = speechScriptFromSavedItem({
                  source_type: "manual",
                  content: "Erste Zeile.\\n\\nZweite Zeile.\\n  Dritte Zeile.",
                  lines: [
                    { german: "Erste Zeile. Zweite Zeile." },
                    { german: "Dritte Zeile." },
                  ],
                });
                const manualWithoutContent = speechScriptFromSavedItem({
                  source_type: "manual",
                  content: "",
                  lines: [
                    { german: "Erste Zeile. Zweite Zeile." },
                    { german: "Dritte Zeile." },
                  ],
                });
                const manualConversation = speechScriptFromSavedItem({
                  source_type: "manual",
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                  lines: [
                    { german: "Hallo." },
                    { german: "Guten Morgen." },
                  ],
                });
                const speechConversation = speechScriptFromSavedItem({
                  source_type: "speech",
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                  lines: [
                    { german: "Hallo." },
                    { german: "Guten Morgen." },
                  ],
                });
                const speechItem = {
                  slug: "rede",
                  source_type: "speech",
                  content: "Hallo Welt.",
                  lines: [{ german: "Hallo Welt.", audio_url: "" }],
                };
                const eligibleTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: true,
                  currentSessionIsSpeech: true,
                });
                const recordingBlockedTarget = speechAudioGenerationTargetFromItem(speechItem, {
                  apiKeyPresent: true,
                  currentSessionIsSpeech: true,
                  recordingBlocked: true,
                });

                console.log(JSON.stringify({
                  manualWithContent,
                  manualWithoutContent,
                  manualConversation,
                  speechConversation,
                  eligibleSlug: eligibleTarget?.slug || "",
                  recordingBlockedSlug: recordingBlockedTarget?.slug || "",
                }));
            """
        )

        self.assertEqual(
            result["manualWithContent"],
            "Erste Zeile.\n\nZweite Zeile.\n  Dritte Zeile.",
        )
        self.assertEqual(
            result["manualWithoutContent"],
            "Erste Zeile. Zweite Zeile.\nDritte Zeile.",
        )
        self.assertEqual(result["manualConversation"], "Hallo.\nGuten Morgen.")
        self.assertEqual(result["speechConversation"], "Hallo.\nGuten Morgen.")
        self.assertEqual(result["eligibleSlug"], "rede")
        self.assertEqual(result["recordingBlockedSlug"], "rede")

    def test_speech_text_creation_returns_setup_view_to_library(self):
        result = self.run_node_script(
            """
                class ClassList {
                  toggle() {}
                }
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.classList = new ClassList();
                    this.textContent = "";
                  }
                  setAttribute() {}
                };
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};

                const { createLibrarySpeechCreateController } = await import("./static/js/library/speech-create.js");
                const speechTitleInput = new HTMLInputElement();
                speechTitleInput.value = "Speech Demo";
                const speechTextInput = new HTMLTextAreaElement();
                const state = {
                  speech: {
                    text: "Hallo Welt.",
                    loading: false,
                    status: "",
                    error: false,
                    requestId: 0,
                  },
                  speechTags: [],
                  savedLibrary: { query: "alt", tag: "old", selectedSlug: "" },
                };
                const setupViews = [];
                const activeTabs = [];
                const loadedSessions = [];

                const controller = createLibrarySpeechCreateController({
                  state,
                  refs: {
                    speechTitleInput,
                    speechTextInput,
                  },
                  api: {
                    async createLibrarySpeechText(payload) {
                      return { slug: "speech-demo", title: payload.title, source_type: "speech", lines: [] };
                    },
                  },
                  callbacks: {
                    loadItemIntoPractice(_item, options = {}) {
                      loadedSessions.push(options.sessionType || "saved");
                    },
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    setActiveTab(tab) {
                      activeTabs.push(tab);
                    },
                    setSavedPreviewItem() {},
                    setSetupView(view) {
                      setupViews.push(view);
                    },
                    setSpeechTags(tags) {
                      state.speechTags = tags;
                    },
                    syncSetupViewButtons() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                await controller.startSpeechPractice();

                console.log(JSON.stringify({
                  setupViews,
                  activeTabs,
                  loadedSessions,
                  selectedSlug: state.savedLibrary.selectedSlug,
                  status: state.speech.status,
                }));
            """
        )

        self.assertEqual(result["setupViews"], ["library"])
        self.assertEqual(result["activeTabs"], ["practice"])
        self.assertEqual(result["loadedSessions"], ["speech"])
        self.assertEqual(result["selectedSlug"], "speech-demo")
        self.assertEqual(result["status"], "Speech session ready")

    def test_prefilling_audio_creation_from_speech_item_sends_replace_slug(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement();
                promptInput.value = "Prompt";
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                const secondaryVoiceSelect = new HTMLSelectElement("ash");
                secondaryVoiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "old", tag: "old", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "rede", title: "Rede", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "rede",
                  title: "Rede",
                  source: "notes",
                  tags: ["Speech"],
                  conversation_enabled: true,
                  content: "Anna: Hallo.\\nBen: Guten Morgen.",
                });
                const prefill = {
                  title: titleInput.value,
                  source: sourceInput.value,
                  text: textInput.value,
                  conversation: conversationToggle.checked,
                  tags: state.createTags,
                  replaceSlug: state.createReplaceSlug,
                };

                await controller.createFromText();

                console.log(JSON.stringify({
                  prefill,
                  payload: payloads[0],
                  replaceSlugAfterSave: state.createReplaceSlug,
                }));
            """
        )

        self.assertEqual(
            result["prefill"],
            {
                "title": "Rede",
                "source": "notes",
                "text": "Anna: Hallo.\nBen: Guten Morgen.",
                "conversation": True,
                "tags": ["Speech"],
                "replaceSlug": "rede",
            },
        )
        self.assertEqual(result["payload"]["replace_slug"], "rede")
        self.assertTrue(result["payload"]["conversation_enabled"])
        self.assertEqual(result["payload"]["secondary_voice"], "ash")
        self.assertEqual(result["payload"]["tags"], ["Speech"])
        self.assertEqual(result["replaceSlugAfterSave"], "")

    def test_prefilling_audio_creation_from_speech_item_populates_all_speaker_rows(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.children = [];
                    this.parent = null;
                    this.className = "";
                    this.dataset = {};
                    this.hidden = false;
                    this.disabled = false;
                    this.textContent = "";
                  }
                  append(...nodes) {
                    for (const node of nodes) {
                      node.parent = this;
                      this.children.push(node);
                    }
                  }
                  remove() {
                    if (!this.parent) {
                      return;
                    }
                    this.parent.children = this.parent.children.filter((child) => child !== this);
                  }
                  setAttribute() {}
                  querySelector(selector) {
                    return this.querySelectorAll(selector)[0] || null;
                  }
                  querySelectorAll(selector) {
                    const className = selector.startsWith(".") ? selector.slice(1) : "";
                    const matches = [];
                    const visit = (node) => {
                      if (className && String(node.className || "").split(/\\s+/u).includes(className)) {
                        matches.push(node);
                      }
                      for (const child of node.children || []) {
                        visit(child);
                      }
                    };
                    visit(this);
                    return matches;
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [];
                  }
                  replaceChildren(...nodes) {
                    this.children = nodes;
                    this.options = nodes;
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                class HTMLTextAreaElement extends HTMLInputElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const root = {
                  createElement(tag) {
                    if (tag === "input") {
                      return new HTMLInputElement();
                    }
                    if (tag === "select") {
                      return new HTMLSelectElement();
                    }
                    if (tag === "button") {
                      return new HTMLButtonElement();
                    }
                    return new HTMLElement();
                  },
                };
                const voiceOptions = ["alloy", "echo", "nova", "onyx"].map((voice) => ({
                  value: voice,
                  textContent: voice,
                }));
                function speakerRow(name = "", voice = "") {
                  const row = root.createElement("div");
                  row.className = "saved-create-speaker-row";
                  const nameInput = new HTMLInputElement(name);
                  nameInput.className = "conversation-speaker-name-input";
                  const voiceInput = new HTMLSelectElement(voice);
                  voiceInput.className = "conversation-speaker-voice-select";
                  voiceInput.options = [...voiceOptions];
                  row.append(nameInput, voiceInput);
                  return row;
                }

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement("Prompt");
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                voiceSelect.options = [...voiceOptions];
                const secondaryVoiceSelect = new HTMLSelectElement("echo");
                secondaryVoiceSelect.options = [...voiceOptions];
                const conversationSpeakerList = new HTMLElement();
                conversationSpeakerList.append(speakerRow(), speakerRow());
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "echo",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                    conversationSpeakerList,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "rede", title: "Rede", lines: [] };
                    },
                  },
                  root,
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "rede",
                  title: "Rede",
                  conversation_enabled: true,
                  content: "Harry: Hallo.\\nSara: Hallo.\\nRon: Abend.",
                  speaker_voices: [
                    { name: "Harry", voice: "echo" },
                    { name: "Sara", voice: "nova" },
                    { name: "Ron", voice: "onyx" },
                  ],
                });
                const rowCountAfterPrefill = conversationSpeakerList
                  .querySelectorAll(".saved-create-speaker-row")
                  .length;
                await controller.createFromText();

                console.log(JSON.stringify({
                  rowCountAfterPrefill,
                  payload: payloads[0],
                }));
            """
        )

        self.assertEqual(result["rowCountAfterPrefill"], 3)
        self.assertEqual(result["payload"]["conversation_speakers"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "nova"},
            {"name": "Ron", "voice": "onyx"},
        ])

    def test_conversation_creation_sends_speaker_voice_rows(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLInputElement extends HTMLElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.checked = false;
                    this.disabled = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super(value);
                    this.options = [];
                  }
                }
                class HTMLTextAreaElement extends HTMLInputElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                class SpeakerRow extends HTMLElement {
                  constructor(name, voice) {
                    super();
                    this.nameInput = new HTMLInputElement(name);
                    this.voiceInput = new HTMLSelectElement(voice);
                  }
                  querySelector(selector) {
                    if (selector === ".conversation-speaker-name-input") {
                      return this.nameInput;
                    }
                    if (selector === ".conversation-speaker-voice-select") {
                      return this.voiceInput;
                    }
                    return null;
                  }
                }
                class SpeakerList extends HTMLElement {
                  constructor(rows) {
                    super();
                    this.rows = rows;
                  }
                  querySelectorAll(selector) {
                    return selector === ".saved-create-speaker-row" ? this.rows : [];
                  }
                }

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement("Dialog");
                const textInput = new HTMLTextAreaElement("Harry: Hallo.\\nSara: Hallo.\\nRon: Abend.");
                const promptInput = new HTMLTextAreaElement("Prompt");
                const conversationToggle = new HTMLInputElement();
                conversationToggle.checked = true;
                const voiceSelect = new HTMLSelectElement("alloy");
                const conversationSpeakerList = new SpeakerList([
                  new SpeakerRow("Harry", "echo"),
                  new SpeakerRow("Sara", "nova"),
                  new SpeakerRow("Ron", "onyx"),
                ]);
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    conversationSpeakerList,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "dialog", title: "Dialog", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                await controller.createFromText();
                console.log(JSON.stringify(payloads[0]));
            """
        )

        self.assertTrue(result["conversation_enabled"])
        self.assertEqual(result["voice"], "alloy")
        self.assertEqual(result["secondary_voice"], "nova")
        self.assertEqual(result["conversation_speakers"], [
            {"name": "Harry", "voice": "echo"},
            {"name": "Sara", "voice": "nova"},
            {"name": "Ron", "voice": "onyx"},
        ])

    def test_unavailable_speech_audio_button_can_trigger_generation_flow(self):
        result = self.run_node_script(
            """
                class HTMLElement {}
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.dataset = {};
                    this.attributes = {};
                    this.listeners = {};
                    this.classList = { toggle() {} };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = value;
                  }
                  addEventListener(name, listener) {
                    this.listeners[name] = listener;
                  }
                  async click() {
                    await this.listeners.click?.({ target: this });
                  }
                }
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const speechAudioToggleButton = new HTMLButtonElement();
                const state = {
                  speech: {
                    audioEnabled: false,
                    speed: 1,
                    wordIndex: -1,
                    audioSourceIndex: -1,
                    audioRequestId: 0,
                  },
                  sessionRecordingMode: false,
                  compareSourceAudioPlaying: false,
                };
                let unavailableClicks = 0;
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { speechAudioToggleButton },
                  windowRef: { HTMLElement, HTMLButtonElement },
                  callbacks: {
                    currentLine: () => ({ id: 1, german: "Hallo Welt.", audio_url: "" }),
                    currentSessionIsSpeech: () => true,
                    handleSpeechSourceAudioUnavailable: async () => {
                      unavailableClicks += 1;
                    },
                    speechSourceAudioUnavailableActionAvailable: () => true,
                  },
                });

                controller.syncSpeechAudioToggle();
                controller.bindEvents();
                await speechAudioToggleButton.click();

                console.log(JSON.stringify({
                  disabled: speechAudioToggleButton.disabled,
                  mode: speechAudioToggleButton.dataset.audioMode,
                  label: speechAudioToggleButton.attributes["aria-label"],
                  unavailableClicks,
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "disabled": False,
                "mode": "unavailable",
                "label": "Source audio unavailable",
                "unavailableClicks": 1,
            },
        )

    def test_resetting_create_composer_clears_stale_replace_slug(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};
                globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
                globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                };
                globalThis.HTMLSelectElement = class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                    this.selectedIndex = 0;
                  }
                };
                globalThis.HTMLTextAreaElement = class HTMLTextAreaElement extends HTMLInputElement {};
                globalThis.HTMLOListElement = class HTMLOListElement extends HTMLElement {};

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                const sourceInput = new HTMLInputElement();
                const tagsInput = new HTMLInputElement();
                const textInput = new HTMLTextAreaElement();
                const promptInput = new HTMLTextAreaElement();
                promptInput.value = "Prompt";
                const conversationToggle = new HTMLInputElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                voiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const secondaryVoiceSelect = new HTMLSelectElement("ash");
                secondaryVoiceSelect.options = [{ value: "alloy" }, { value: "ash" }];
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true },
                  defaultVoice: "alloy",
                  defaultSecondaryVoice: "ash",
                  defaultVoicePrompt: "Prompt",
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: [],
                    lineCount: 0,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    sourceInput,
                    tagsInput,
                    textInput,
                    promptInput,
                    conversationToggle,
                    voiceSelect,
                    secondaryVoiceSelect,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return { slug: "neu", title: "Neu", lines: [] };
                    },
                  },
                  root: {},
                  viewport: {},
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                controller.prefillCreateFromSavedSpeechItem({
                  slug: "alte-rede",
                  title: "Alte Rede",
                  content: "Alter Text.",
                });
                controller.resetCreateTextComposer();
                titleInput.value = "Neu";
                textInput.value = "Neuer Text.";

                await controller.createFromText();

                console.log(JSON.stringify({
                  replaceSlugBeforeSave: state.createReplaceSlug,
                  payload: payloads[0],
                }));
            """
        )

        self.assertEqual(result["replaceSlugBeforeSave"], "")
        self.assertNotIn("replace_slug", result["payload"])

    def test_audio_creation_progress_polling_updates_line_count(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.hidden = false;
                    this.textContent = "";
                    this.attributes = {};
                    this.style = {};
                    this.classList = {
                      toggles: {},
                      toggle: (name, value) => {
                        this.classList.toggles[name] = Boolean(value);
                      },
                    };
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = value;
                  }
                  removeAttribute(name) {
                    delete this.attributes[name];
                  }
                }
                class HTMLButtonElement extends HTMLElement {
                  constructor() {
                    super();
                    this.disabled = false;
                    this.textContent = "Generate";
                  }
                }
                class HTMLInputElement extends HTMLElement {
                  constructor() {
                    super();
                    this.value = "";
                    this.checked = false;
                    this.disabled = false;
                  }
                }
                class HTMLSelectElement extends HTMLInputElement {
                  constructor(value = "") {
                    super();
                    this.value = value;
                    this.options = [];
                  }
                }
                class HTMLTextAreaElement extends HTMLInputElement {}
                class HTMLOListElement extends HTMLElement {}
                globalThis.HTMLElement = HTMLElement;
                globalThis.HTMLButtonElement = HTMLButtonElement;
                globalThis.HTMLInputElement = HTMLInputElement;
                globalThis.HTMLSelectElement = HTMLSelectElement;
                globalThis.HTMLTextAreaElement = HTMLTextAreaElement;
                globalThis.HTMLOListElement = HTMLOListElement;

                const { createLibraryCreateController } = await import("./static/js/library/create.js");
                const titleInput = new HTMLInputElement();
                titleInput.value = "Demo";
                const textInput = new HTMLTextAreaElement();
                textInput.value = "Satz 1. Satz 2.";
                const promptInput = new HTMLTextAreaElement();
                const voiceSelect = new HTMLSelectElement("alloy");
                const saveTextButton = new HTMLButtonElement();
                const createAudioProgress = new HTMLElement();
                const createAudioProgressFill = new HTMLElement();
                const createAudioProgressLabel = new HTMLElement();
                const scheduled = [];
                const viewport = {
                  setTimeout(callback) {
                    scheduled.push(callback);
                    return scheduled.length;
                  },
                  clearTimeout() {},
                  crypto: {
                    randomUUID() {
                      return "create-progress-test";
                    },
                  },
                };
                const state = {
                  creatingText: false,
                  createReplaceSlug: "",
                  serverStatus: { api_key_present: true },
                  createTags: [],
                  savedLibrary: { query: "", tag: "", selectedSlug: "" },
                  createPreview: {
                    loading: false,
                    lines: Array.from({ length: 21 }, (_value, index) => ({
                      text: `Satz ${index + 1}.`,
                      speakerSlot: null,
                      speakerName: "",
                    })),
                    lineCount: 21,
                    undoStack: [],
                    message: "",
                    stale: false,
                    requestId: 0,
                  },
                };
                const payloads = [];
                let resolveCreate;
                const createPromise = new Promise((resolve) => {
                  resolveCreate = resolve;
                });
                const controller = createLibraryCreateController({
                  state,
                  refs: {
                    titleInput,
                    textInput,
                    promptInput,
                    voiceSelect,
                    saveTextButton,
                    createAudioProgress,
                    createAudioProgressFill,
                    createAudioProgressLabel,
                  },
                  api: {
                    async createLibraryFromText(payload) {
                      payloads.push(payload);
                      return createPromise;
                    },
                    async getLibraryTextCreateProgress(operationId) {
                      return {
                        operation_id: operationId,
                        active: true,
                        phase: "generating_audio",
                        current: 6,
                        total: 21,
                      };
                    },
                  },
                  root: {},
                  viewport,
                  callbacks: {
                    loadItemIntoPractice() {},
                    normalizeSavedPreviewItem: (item) => item,
                    refreshLibrary: async () => {},
                    renderSavedLibraryList() {},
                    renderSuggestedTagPicker() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    setActiveTab() {},
                    setCreateTags(tags) {
                      state.createTags = tags;
                    },
                    setSavedPreviewItem() {},
                    setSetupView() {},
                    setSourceStatus(value) {
                      state.sourceStatus = value;
                    },
                    syncSetupViewButtons() {},
                    syncTagAddButtonState() {},
                    tagEditorValues: (tags) => tags,
                  },
                });

                const task = controller.createFromText();
                await Promise.resolve();
                const beforePoll = {
                  hidden: createAudioProgress.hidden,
                  label: createAudioProgressLabel.textContent,
                  width: createAudioProgressFill.style.width,
                  progressId: payloads[0]?.progress_id || "",
                  lineTexts: payloads[0]?.line_texts?.length || 0,
                };

                await scheduled.shift()();
                const afterPoll = {
                  hidden: createAudioProgress.hidden,
                  label: createAudioProgressLabel.textContent,
                  width: createAudioProgressFill.style.width,
                  status: state.sourceStatus,
                };

                resolveCreate({ slug: "demo", title: "Demo", lines: [] });
                await task;

                console.log(JSON.stringify({
                  beforePoll,
                  afterPoll,
                  afterSaveHidden: createAudioProgress.hidden,
                }));
            """
        )

        self.assertEqual(
            result["beforePoll"],
            {
                "hidden": False,
                "label": "0/21",
                "width": "0%",
                "progressId": "create-progress-test",
                "lineTexts": 21,
            },
        )
        self.assertEqual(result["afterPoll"]["hidden"], False)
        self.assertEqual(result["afterPoll"]["label"], "6/21")
        self.assertEqual(result["afterPoll"]["width"], "28.57142857142857%")
        self.assertEqual(result["afterPoll"]["status"], "Generating audio... 6/21")
        self.assertTrue(result["afterSaveHidden"])


if __name__ == "__main__":
    unittest.main()
