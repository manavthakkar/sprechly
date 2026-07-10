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
                  sessionStatus: "idle",
                  speech: { playing: false },
                };
                const refs = {
                  setupTabButton: new FakeElement(),
                  practiceTabButton: new FakeElement(),
                  vocabTabButton: new FakeElement(),
                  statsTabButton: new FakeElement(),
                  setupTabPanel: new FakeElement(),
                  practiceTabPanel: new FakeElement(),
                  vocabTabPanel: new FakeElement(),
                  statsTabPanel: new FakeElement(),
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


if __name__ == "__main__":
    unittest.main()
