import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendSpeechPlaybackPerformanceTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise speech playback")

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

    def test_resume_holds_scroll_and_highlight_until_audio_seek_settles(self):
        result = self.run_node_script(
            """
                class HTMLElement {
                  constructor() {
                    this.classList = { add() {}, remove() {}, toggle() {} };
                    this.style = {};
                    this.offsetHeight = 20;
                    this.offsetTop = 0;
                  }
                }
                class HTMLButtonElement extends HTMLElement {}
                const words = Array.from({ length: 10 }, (_, index) => {
                  const word = new HTMLElement(); word.offsetTop = index * 100; return word;
                });
                const copy = new HTMLElement();
                copy.querySelectorAll = () => words;
                const card = new HTMLElement();
                card.querySelector = () => copy;
                card.clientHeight = 200;
                card.scrollHeight = 1200;
                card.scrollTop = 580;
                let frame, tick, resolvePlay, targetTime;
                const listeners = new Map();
                let storedTime = 0;
                const audio = {
                  duration: 10, src: '/speech.wav', currentSrc: '/speech.wav', seeking: false,
                  get currentTime() { return storedTime; },
                  set currentTime(value) { targetTime = value; this.seeking = true; },
                  getAttribute() { return this.src; },
                  addEventListener(name, callback) { listeners.set(name, callback); },
                  removeEventListener() {}, load() {}, pause() {},
                  play() { return new Promise(resolve => { resolvePlay = resolve; }); },
                };
                const state = { audio, speech: {
                  wordIndex: 6, pendingResumeWordIndex: 6, speed: 1,
                  audioEnabled: true, autoscrollEnabled: true, playing: false,
                  audioSourceIndex: -1, audioRequestId: 0,
                } };
                const line = { german: 'null eins zwei drei vier fünf sechs sieben acht neun',
                  audio_url: '/speech.wav' };
                const { createSpeechPlaybackController } = await import('./static/js/speech/playback.js');
                const controller = createSpeechPlaybackController({ state,
                  refs: { sentenceCard: card }, windowRef: {
                    HTMLElement, HTMLButtonElement,
                    location: { href: 'http://localhost/' }, performance: { now: () => 1000 },
                    getComputedStyle: () => ({ lineHeight: '20px' }),
                    requestAnimationFrame(callback) { frame = callback; return 1; },
                    cancelAnimationFrame() {},
                    setInterval(callback) { tick = callback; return 1; },
                    clearInterval() {}, clearTimeout() {},
                  }, callbacks: {
                    currentLine: () => line, currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman(text) {
                      return { segments: text.split(' ').map((text, wordIndex) => ({
                        text, wordIndex, kind: 'word',
                      })) };
                    },
                  },
                });
                const playing = controller.startSpeechWordPlayback();
                await Promise.resolve();
                await Promise.resolve();
                frame(1016);
                const pendingScroll = card.scrollTop;
                listeners.get('loadedmetadata')();
                tick();
                const pendingWord = state.speech.wordIndex;
                frame(1032);
                const metadataScroll = card.scrollTop;
                storedTime = targetTime;
                audio.seeking = false;
                resolvePlay();
                await playing;
                tick();
                frame(1048);
                const settledScroll = card.scrollTop;
                storedTime = 6.2;
                frame(1064);
                console.log(JSON.stringify({ pendingScroll, pendingWord, metadataScroll,
                  settledScroll, movingScroll: card.scrollTop }));
            """
        )
        self.assertEqual(result["pendingScroll"], 580)
        self.assertEqual(result["metadataScroll"], 580)
        self.assertEqual(result["pendingWord"], 6)
        self.assertEqual(result["settledScroll"], 580)
        self.assertGreater(result["movingScroll"], 580)

    def test_long_transcript_reuses_word_nodes_and_updates_highlight_incrementally(self):
        result = self.run_node_script(
            """
                class ClassList {
                  constructor() { this.values = new Set(); this.operations = 0; }
                  add(...names) { this.operations += names.length; names.forEach((name) => this.values.add(name)); }
                  remove(...names) { this.operations += names.length; names.forEach((name) => this.values.delete(name)); }
                  toggle(name, enabled) {
                    this.operations += 1;
                    if (enabled) this.values.add(name); else this.values.delete(name);
                  }
                  contains(name) { return this.values.has(name); }
                }
                class HTMLElement {
                  constructor() { this.classList = new ClassList(); }
                }
                class HTMLButtonElement extends HTMLElement {}
                const words = Array.from({ length: 7000 }, () => new HTMLElement());
                let queries = 0;
                const copy = new HTMLElement();
                copy.querySelectorAll = () => { queries += 1; return words; };
                const sentenceCard = new HTMLElement();
                sentenceCard.querySelector = () => copy;
                sentenceCard.querySelectorAll = () => { throw new Error("uncached container query"); };
                const idleCallbacks = [];
                const windowRef = {
                  HTMLElement,
                  HTMLButtonElement,
                  SVGElement: class {},
                  requestIdleCallback: (callback) => idleCallbacks.push(callback),
                };
                const state = { speech: { wordIndex: 0 } };
                const line = { german: "long transcript" };
                let tokenizations = 0;
                const tokenizePracticeGerman = () => {
                  tokenizations += 1;
                  return {
                    segments: words.map((_word, wordIndex) => ({ kind: "word", wordIndex, text: "Wort" })),
                  };
                };

                const { createSpeechPlaybackController } = await import("./static/js/speech/playback.js");
                const controller = createSpeechPlaybackController({
                  state,
                  refs: { sentenceCard },
                  callbacks: {
                    currentLine: () => line,
                    currentSessionIsSpeech: () => true,
                    tokenizePracticeGerman,
                  },
                  windowRef,
                });
                controller.applySpeechWordHighlight();
                const firstOperations = words.reduce((sum, word) => sum + word.classList.operations, 0);
                state.speech.wordIndex = 1;
                controller.applySpeechWordHighlight();
                const secondOperations = words.reduce((sum, word) => sum + word.classList.operations, 0);
                controller.applySpeechWordHighlight();
                const repeatedOperations = words.reduce((sum, word) => sum + word.classList.operations, 0);
                state.speech.wordIndex = 6500;
                controller.applySpeechWordHighlight();
                const jumpOperations = words.reduce((sum, word) => sum + word.classList.operations, 0);
                while (idleCallbacks.length) {
                  idleCallbacks.shift()({ timeRemaining: () => 50 });
                }
                const firstWordCount = controller.speechWordCount();
                const secondWordCount = controller.speechWordCount();

                console.log(JSON.stringify({
                  queries,
                  firstOperations,
                  incrementalOperations: secondOperations - firstOperations,
                  repeatedOperations: repeatedOperations - secondOperations,
                  immediateJumpOperations: jumpOperations - repeatedOperations,
                  firstSpoken: words[0].classList.contains("spoken"),
                  jumpedActive: words[6500].classList.contains("active"),
                  reconciledSpoken: words[4000].classList.contains("spoken"),
                  reconciledFuture: words[6800].classList.contains("spoken"),
                  firstWordCount,
                  secondWordCount,
                  tokenizations,
                }));
            """
        )

        self.assertEqual(result["queries"], 1)
        self.assertEqual(result["firstOperations"], 14000)
        self.assertLessEqual(result["incrementalOperations"], 6)
        self.assertEqual(result["repeatedOperations"], 0)
        self.assertLessEqual(result["immediateJumpOperations"], 500)
        self.assertTrue(result["firstSpoken"])
        self.assertTrue(result["jumpedActive"])
        self.assertTrue(result["reconciledSpoken"])
        self.assertFalse(result["reconciledFuture"])
        self.assertEqual(result["firstWordCount"], 7000)
        self.assertEqual(result["secondWordCount"], 7000)
        self.assertEqual(result["tokenizations"], 1)


if __name__ == "__main__":
    unittest.main()
