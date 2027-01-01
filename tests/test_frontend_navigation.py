import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendNavigationTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the frontend navigation controller")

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

    def test_practice_empty_state_and_loaded_sessions_survive_tab_switches(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() {
                    this.classList = { toggle() {} };
                    this.style = {};
                  }
                  setAttribute() {}
                  focus() {}
                };
                const { createNavigationController } = await import("./static/js/navigation.js");
                const state = {
                  activeTab: "setup",
                  currentItem: null,
                  practiceSessionType: "saved",
                  currentIndex: 0,
                  sessionStatus: "paused",
                  speech: { playing: false, wordIndex: 0 },
                };
                const page = { title: "Sprechly | Deutsch Sprechen" };
                const titles = [];
                const refs = {};
                for (const name of ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"]) {
                  refs[`${name}TabButton`] = new HTMLElement();
                  refs[`${name}TabPanel`] = new HTMLElement();
                }
                refs.practiceEmptyState = new HTMLElement();
                refs.practicePanel = new HTMLElement();
                refs.practiceLayout = new HTMLElement();
                const controller = createNavigationController({
                  state,
                  refs,
                  viewport: { scrollTo() {}, document: page },
                  callbacks: {
                    currentLines: () => state.currentItem?.lines || [],
                    currentPracticeTitle: () => state.currentItem?.title || "",
                    currentSessionIsSpeech: () => state.practiceSessionType === "speech",
                    hasActiveRepeatWindow: () => false,
                    stopVoicePreview() {},
                    schedulePracticeLayoutUpdate() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                  },
                });
                const snapshots = [];
                function snapshot() {
                  titles.push(page.title);
                  snapshots.push({
                    empty: !refs.practiceEmptyState.hidden,
                    player: !refs.practicePanel.hidden,
                    practiceEnabled: !refs.practiceTabButton.disabled,
                    practiceVisible: controller.practiceTabIsVisible(),
                  });
                }

                controller.syncTabUi();
                snapshot();
                await controller.activateTab("practice");
                snapshot();
                state.currentItem = { lines: [] };
                controller.syncTabUi();
                snapshot();

                const sessions = [];
                for (const mode of ["saved", "speech"]) {
                  state.currentItem = { slug: mode, title: mode === "saved" ? "Im Café" : "", lines: [{ id: 1 }, { id: 2 }] };
                  state.practiceSessionType = mode;
                  state.currentIndex = 1;
                  state.speech.wordIndex = 7;
                  controller.syncTabUi();
                  snapshot();
                  await controller.activateTab("setup");
                  titles.push(page.title);
                  await controller.activateTab("practice");
                  snapshot();
                  sessions.push({
                    slug: state.currentItem.slug,
                    mode: state.practiceSessionType,
                    line: state.currentIndex,
                    word: state.speech.wordIndex,
                  });
                }

                state.currentItem = null;
                controller.syncTabUi();
                snapshot();
                console.log(JSON.stringify({ snapshots, sessions, titles }));
            """
        )

        empty = {"empty": True, "player": False, "practiceEnabled": True, "practiceVisible": True}
        loaded = {**empty, "empty": False, "player": True}
        self.assertEqual(result["snapshots"], [
            {**empty, "practiceVisible": False}, empty, empty,
            loaded, loaded, loaded, loaded, empty,
        ])
        default = "Sprechly | Deutsch Sprechen"
        text = "Im Café | Sprechly"
        # A text without a name keeps the usual title.
        self.assertEqual(result["titles"], [default] * 3 + [text, default, text] + [default] * 4)
        self.assertEqual(result["sessions"], [
            {"slug": "saved", "mode": "saved", "line": 1, "word": 7},
            {"slug": "speech", "mode": "speech", "line": 1, "word": 7},
        ])

    def test_switching_tabs_lets_go_of_a_hidden_button_only(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  classList = { toggle() {} };
                  style = {};
                  setAttribute() {}
                };
                const { createNavigationController } = await import("./static/js/navigation.js");
                const refs = {};
                for (const name of ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"]) {
                  refs[`${name}TabButton`] = new HTMLElement();
                  refs[`${name}TabPanel`] = new HTMLElement();
                }
                const blurred = [];
                // Older browsers have no checkVisibility, and the tab must still switch.
                for (const visible of [false, true, undefined]) {
                  const activeElement = { blur: () => blurred.push(visible) };
                  if (visible !== undefined) activeElement.checkVisibility = () => visible;
                  createNavigationController({
                    state: { activeTab: "setup" },
                    refs,
                    viewport: { scrollTo() {}, document: { activeElement } },
                    callbacks: { currentLines: () => [], schedulePracticeLayoutUpdate() {} },
                  }).setActiveTab("practice");
                }
                console.log(JSON.stringify(blurred));
            """
        )
        self.assertEqual(result, [False])

    def test_a_hidden_tab_cannot_be_opened(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  classList = { toggle() {} };
                  style = {};
                  setAttribute() {}
                  focus() { focused.push(this.name); }
                };
                const focused = [];
                const { createNavigationController } = await import("./static/js/navigation.js");
                const refs = {};
                for (const name of ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"]) {
                  refs[`${name}TabButton`] = Object.assign(new HTMLElement(), { name, hidden: ["stats", "tagebuch"].includes(name) });
                  refs[`${name}TabPanel`] = new HTMLElement();
                }
                const state = { activeTab: "setup", vocabDeck: {} };
                const loaded = [];
                const controller = createNavigationController({
                  state, refs, viewport: { scrollTo() {}, document: {} },
                  callbacks: new Proxy({ currentLines: () => [] }, {
                    get: (known, name) => known[name] || (() => { loaded.push(name); }),
                  }),
                });
                const opened = [];
                for (const name of ["stats", "tagebuch", "vocab"]) {
                  await controller.activateTab(name);
                  opened.push(state.activeTab);
                }
                for (const [key, name] of [["ArrowRight", "vocab"], ["ArrowLeft", "setup"]]) {
                  controller.handleTabNavigationKey({ key, currentTarget: refs[`${name}TabButton`], preventDefault() {} });
                  await new Promise(setImmediate);
                }
                console.log(JSON.stringify({ opened, focused, loaded: loaded.filter((name) => /stats|tagebuch/i.test(name)) }));
            """
        )
        self.assertEqual(result["opened"], ["setup", "setup", "vocab"])
        self.assertEqual(result["focused"], ["setup", "vocab"])
        self.assertEqual(result["loaded"], [])

    def test_leaving_vocab_tab_stops_vocab_review_audio(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                class FakeClassList {
                  toggle() {}
                }

                class FakeElement extends HTMLElement {
                  constructor() {
                    super();
                    this.classList = new FakeClassList();
                    this.disabled = false;
                    this.hidden = false;
                    this.style = {};
                    this.tabIndex = 0;
                    this.focused = false;
                    this.attributes = {};
                  }
                  focus() {
                    this.focused = true;
                  }
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                const { createNavigationController } = await import("./static/js/navigation.js");

                const state = {
                  activeTab: "vocab",
                  statsNeedsRefresh: false,
                  vocabDeck: { needsRefresh: false },
                  tagebuch: { needsRefresh: false },
                  sessionStatus: "idle",
                  speech: { playing: false },
                };
                const refs = {
                  setupTabButton: new FakeElement(),
                  practiceTabButton: new FakeElement(),
                  speakingTabButton: new FakeElement(),
                  vocabTabButton: new FakeElement(),
                  statsTabButton: new FakeElement(),
                  tagebuchTabButton: new FakeElement(),
                  setupTabPanel: new FakeElement(),
                  practiceTabPanel: new FakeElement(),
                  speakingTabPanel: new FakeElement(),
                  vocabTabPanel: new FakeElement(),
                  statsTabPanel: new FakeElement(),
                  tagebuchTabPanel: new FakeElement(),
                  practiceLayout: new FakeElement(),
                  practicePanel: new FakeElement(),
                };
                const events = [];

                const controller = createNavigationController({
                  state,
                  refs,
                  viewport: {
                    scrollTo(options) {
                      events.push({ type: "scroll", top: options.top, left: options.left });
                    },
                  },
                  callbacks: {
                    cancelCompareSourceAudioPlayback() {},
                    currentLines() { return []; },
                    currentSessionIsSpeech() { return false; },
                    hasActiveRepeatWindow() { return false; },
                    interruptCurrentLoop() {},
                    pauseSessionRecordingPlayback() {},
                    pauseSpeechWordPlayback() {},
                    refreshStatsSummary() {},
                    refreshTagebuchEntries() {},
                    refreshVocabDeckData() {},
                    schedulePracticeLayoutUpdate() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    scheduleStatsPanelLayoutUpdate() {
                      events.push({ type: "stats-layout" });
                    },
                    scheduleVocabDeckLayoutUpdate() {},
                    setPhase() {},
                    setSessionStatus() {},
                    stopVocabReviewAudio() {
                      events.push({ type: "stop-vocab-audio" });
                    },
                    stopVoicePreview() {},
                    updateTransportControls() {},
                    updateTransportMetadata() {},
                  },
                });

                await controller.activateTab("stats");

                console.log(JSON.stringify({
                  activeTab: state.activeTab,
                  events,
                }));
            """
        )

        self.assertEqual(result["activeTab"], "stats")
        self.assertEqual(
            [event["type"] for event in result["events"]],
            ["stop-vocab-audio", "scroll", "stats-layout"],
        )

    def test_activating_the_tagebuch_tab_hides_the_other_panels(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {};

                class FakeClassList {
                  toggle() {}
                }

                class FakeElement extends HTMLElement {
                  constructor(name) {
                    super();
                    this.name = name;
                    this.classList = new FakeClassList();
                    this.disabled = false;
                    this.hidden = false;
                    this.style = {};
                    this.tabIndex = 0;
                    this.attributes = {};
                  }
                  focus() {}
                  setAttribute(name, value) {
                    this.attributes[name] = String(value);
                  }
                }

                const { createNavigationController } = await import("./static/js/navigation.js");

                const state = {
                  activeTab: "setup",
                  statsNeedsRefresh: false,
                  vocabDeck: { needsRefresh: false },
                  // Startup already loaded the summaries. Opening Writing must still check for a draft.
                  tagebuch: { needsRefresh: false },
                  sessionStatus: "idle",
                  speech: { playing: false },
                };
                const panelNames = ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"];
                const refs = {};
                for (const name of panelNames) {
                  refs[`${name}TabButton`] = new FakeElement(`${name}Button`);
                  refs[`${name}TabPanel`] = new FakeElement(`${name}Panel`);
                }
                refs.practiceLayout = new FakeElement("practiceLayout");
                refs.practicePanel = new FakeElement("practicePanel");

                const events = [];
                const controller = createNavigationController({
                  state,
                  refs,
                  viewport: { scrollTo() {} },
                  callbacks: {
                    currentLines: () => [],
                    currentSessionIsSpeech: () => false,
                    hasActiveRepeatWindow: () => false,
                    refreshTagebuchEntries(options) {
                      events.push({ type: "refresh-tagebuch", silent: options.silent });
                    },
                    schedulePracticeLayoutUpdate() {},
                    scheduleSavedLibraryLayoutUpdate() {},
                    scheduleStatsPanelLayoutUpdate() {},
                    scheduleTagebuchPanelLayoutUpdate() {
                      events.push({ type: "tagebuch-layout" });
                    },
                    scheduleVocabDeckLayoutUpdate() {},
                    stopVoicePreview() {},
                  },
                });

                await controller.activateTab("tagebuch");

                console.log(JSON.stringify({
                  activeTab: state.activeTab,
                  events,
                  hidden: panelNames.map((name) => [name, refs[`${name}TabPanel`].hidden]),
                  tagebuchVisible: controller.tagebuchTabIsVisible(),
                  nameForButton: controller.activeTabButton().name,
                }));
            """
        )

        self.assertEqual(result["activeTab"], "tagebuch")
        self.assertEqual(
            result["events"],
            [{"type": "tagebuch-layout"}, {"type": "refresh-tagebuch", "silent": False}],
        )
        self.assertEqual(
            result["hidden"],
            [["setup", True], ["practice", True], ["speaking", True], ["vocab", True], ["stats", True],
             ["tagebuch", False]],
        )
        self.assertTrue(result["tagebuchVisible"])
        self.assertEqual(result["nameForButton"], "tagebuchButton")

    def test_the_speaking_tab_loads_on_entering_and_saves_on_leaving(self):
        result = self.run_node_script(
            """
                globalThis.HTMLElement = class HTMLElement {
                  constructor() { this.classList = { toggle() {} }; this.style = {}; this.hidden = false; }
                  setAttribute() {}
                  focus() {}
                };
                const { createNavigationController } = await import("./static/js/navigation.js");
                const refs = {};
                for (const name of ["setup", "practice", "speaking", "vocab", "stats", "tagebuch"]) {
                  refs[`${name}TabButton`] = new HTMLElement();
                  refs[`${name}TabPanel`] = new HTMLElement();
                }
                const state = { activeTab: "practice", vocabDeck: {}, tagebuch: {}, speech: {} };
                const events = [];
                const log = (name) => () => { events.push(`${name} in ${state.activeTab}`); };
                const controller = createNavigationController({
                  state, refs, viewport: { scrollTo() {} },
                  callbacks: {
                    currentLines: () => [], stopVoicePreview() {}, scheduleSavedLibraryLayoutUpdate() {},
                    enterSpeaking: log("enter"), leaveSpeaking: log("leave"), scheduleSpeakingPanelLayoutUpdate: log("layout"),
                  },
                });
                // The arrow keys walk through the tabs in the order they are shown.
                controller.handleTabNavigationKey({
                  key: "ArrowRight", currentTarget: refs.practiceTabButton, preventDefault() {},
                });
                await new Promise((resolve) => setTimeout(resolve));
                const visible = controller.speakingTabIsVisible();
                await controller.activateTab("speaking");
                await controller.activateTab("setup");
                console.log(JSON.stringify({ events, visible, after: controller.speakingTabIsVisible() }));
            """
        )
        self.assertEqual(result["events"], ["layout in speaking", "enter in speaking", "leave in speaking"])
        self.assertEqual((result["visible"], result["after"]), (True, False))

    def test_terminating_active_practice_pauses_regular_and_speech_playback(self):
        result = self.run_node_script(
            """
                const { createNavigationController } = await import("./static/js/navigation.js");
                const events = [];
                const regularState = {
                  sessionStatus: "running",
                  speech: { playing: false },
                  paused: false,
                };
                const regularController = createNavigationController({
                  state: regularState,
                  refs: {},
                  callbacks: {
                    currentLines: () => [{ id: 1 }],
                    currentSessionIsSpeech: () => false,
                    hasActiveRepeatWindow: () => true,
                    async interruptCurrentLoop(options) {
                      events.push({ type: "interrupt", persistRecording: options.persistRecording });
                    },
                    setSessionStatus(status) {
                      events.push({ type: "status", status });
                    },
                    setPhase(text) {
                      events.push({ type: "phase", text });
                    },
                  },
                  viewport: {},
                });

                await regularController.terminateActivePracticeSession();

                const speechState = {
                  sessionStatus: "ready",
                  speech: { playing: true },
                };
                const speechController = createNavigationController({
                  state: speechState,
                  refs: {},
                  callbacks: {
                    currentLines: () => [{ id: 1 }],
                    currentSessionIsSpeech: () => true,
                    hasActiveRepeatWindow: () => false,
                    async pauseSpeechWordPlayback() {
                      events.push({ type: "pause-speech" });
                    },
                  },
                  viewport: {},
                });

                await speechController.terminateActivePracticeSession();

                console.log(JSON.stringify({
                  events,
                  regularPaused: regularState.paused,
                }));
            """
        )

        self.assertEqual(
            result["events"],
            [
                {"type": "interrupt", "persistRecording": True},
                {"type": "status", "status": "paused"},
                {"type": "phase", "text": "Paused"},
                {"type": "pause-speech"},
            ],
        )
        self.assertTrue(result["regularPaused"])

    def test_opening_settings_pauses_active_practice(self):
        app_source = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

        # The logo, the "?" key and settings links all open Settings through this function.
        self.assertIn("function openAppInfoDialog() {\n  void pauseActivePractice();\n", app_source)
        self.assertEqual(app_source.count("appInfoDialog.showModal()"), 1)

    def test_pausing_active_practice_preserves_recording_review_playback(self):
        result = self.run_node_script(
            """
                const { createNavigationController } = await import("./static/js/navigation.js");
                const events = [];

                function createController(state, label) {
                  return createNavigationController({
                    state,
                    refs: {},
                    callbacks: {
                      async cancelCompareSourceAudioPlayback(options) {
                        events.push({ type: "cancel-compare", label, options });
                      },
                      currentLines: () => [{ id: 1 }],
                      currentSessionIsSpeech: () => true,
                      hasActiveRepeatWindow: () => false,
                      interruptCurrentLoop() {
                        events.push({ type: "unexpected-interrupt", label });
                      },
                      pauseSessionRecordingPlayback() {
                        events.push({ type: "pause-recording", label });
                      },
                      pauseSpeechWordPlayback() {
                        events.push({ type: "unexpected-speech-pause", label });
                      },
                      stopVoicePreview() {
                        events.push({ type: "stop-preview", label });
                      },
                      updateTransportControls() {},
                      updateTransportMetadata() {},
                    },
                    viewport: {},
                  });
                }

                const recordingState = {
                  sessionRecordingMode: true,
                  isPlayingSessionRecording: true,
                  compareSourceAudioPlaying: false,
                  sessionStatus: "ready",
                  speech: { playing: false },
                };
                await createController(recordingState, "recording").pauseActivePractice();

                const comparisonState = {
                  sessionRecordingMode: true,
                  isPlayingSessionRecording: true,
                  compareSourceAudioPlaying: true,
                  sessionStatus: "ready",
                  speech: { playing: false },
                };
                await createController(comparisonState, "comparison").pauseActivePractice();

                console.log(JSON.stringify({
                  events,
                  recordingModePreserved: recordingState.sessionRecordingMode,
                  comparisonModePreserved: comparisonState.sessionRecordingMode,
                }));
            """
        )

        self.assertEqual(
            result["events"],
            [
                {"type": "stop-preview", "label": "recording"},
                {"type": "pause-recording", "label": "recording"},
                {"type": "stop-preview", "label": "comparison"},
                {
                    "type": "cancel-compare",
                    "label": "comparison",
                    "options": {
                        "statusPhase": "Recording paused",
                        "statusDetail": (
                            "Return to Practice and press play to hear your stitched session audio."
                        ),
                    },
                },
            ],
        )
        self.assertTrue(result["recordingModePreserved"])
        self.assertTrue(result["comparisonModePreserved"])


if __name__ == "__main__":
    unittest.main()
