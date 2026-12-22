import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendSpeechCheckpointTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend speech checkpoint helpers")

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

    def test_checkpoint_storage_is_normalized_per_text(self):
        result = self.run_node_script(
            """
                const {
                  normalizeSpeechCheckpoints,
                  readSpeechCheckpoint,
                  writeSpeechCheckpoint,
                } = await import("./static/js/speech/checkpoint.js");

                const first = writeSpeechCheckpoint("{}", "alpha", 12, 40, "t1");
                const replaced = writeSpeechCheckpoint(first, "alpha", 30, 40, "t2");
                const both = writeSpeechCheckpoint(replaced, "beta", 0, 5, "t3");
                const cleared = writeSpeechCheckpoint(both, "alpha", -1, 0);

                console.log(JSON.stringify({
                  badJson: normalizeSpeechCheckpoints("{not json"),
                  dropsInvalid: normalizeSpeechCheckpoints({
                    ok: { word_index: 1, total_words: 3 },
                    outOfRange: { word_index: 3, total_words: 3 },
                    negative: { word_index: -1, total_words: 3 },
                    junk: "x",
                  }),
                  replaced: readSpeechCheckpoint(replaced, "alpha", 40),
                  otherText: readSpeechCheckpoint(both, "beta", 5),
                  editedText: readSpeechCheckpoint(both, "alpha", 41),
                  cleared: Object.keys(cleared),
                  roundTrip: readSpeechCheckpoint(JSON.stringify(both), "alpha", 40),
                }));
            """
        )

        self.assertEqual(result["badJson"], {})
        self.assertEqual(
            result["dropsInvalid"],
            {"ok": {"word_index": 1, "total_words": 3, "updated_at": ""}},
        )
        self.assertEqual(result["replaced"], 30)
        self.assertEqual(result["otherText"], 0)
        self.assertIsNone(result["editedText"])
        self.assertEqual(result["cleared"], ["beta"])
        self.assertEqual(result["roundTrip"], 30)

    def test_line_start_word_index_finds_first_word_on_pointer_line(self):
        result = self.run_node_script(
            """
                const {
                  lineStartForWord,
                  lineStartWordIndex,
                } = await import("./static/js/speech/checkpoint.js");

                // Three visual lines: words 0-2, 3-6, 7-8 (line height 30, text 20 tall).
                const tops = [5, 5, 5, 35, 35, 35.5, 35, 65, 65];
                const boxAt = (index) => ({ top: tops[index], bottom: tops[index] + 20 });

                console.log(JSON.stringify({
                  firstLine: lineStartWordIndex(tops.length, boxAt, 12),
                  aboveText: lineStartWordIndex(tops.length, boxAt, 0),
                  secondLine: lineStartWordIndex(tops.length, boxAt, 50),
                  leading: lineStartWordIndex(tops.length, boxAt, 30),
                  lastLine: lineStartWordIndex(tops.length, boxAt, 80),
                  belowText: lineStartWordIndex(tops.length, boxAt, 200),
                  empty: lineStartWordIndex(0, boxAt, 10),
                  cursorLine: lineStartForWord(5, boxAt),
                }));
            """
        )

        self.assertEqual(
            result,
            {
                "firstLine": 0,
                "aboveText": 0,
                "secondLine": 3,
                "leading": 3,
                "lastLine": 7,
                "belowText": -1,
                "empty": -1,
                "cursorLine": 3,
            },
        )

    def test_toggle_at_line_of_word_sets_and_removes_the_line_checkpoint(self):
        result = self.run_node_script(
            """
                const { createSpeechCheckpointController } = await import("./static/js/speech/checkpoint.js");

                let pops = 0;
                class FakeElement {
                  animate() { pops++; }
                  constructor(top = 0) {
                    this.top = top; this.style = {}; this.dataset = {}; this.hidden = false; this.children = [];
                    this.offsetHeight = 100; this.disabled = false;
                    const classes = new Set();
                    this.classList = { contains: (name) => classes.has(name), add: (name) => classes.add(name) };
                  }
                  getBoundingClientRect() { return { top: this.top, bottom: this.top + 20, height: 100 }; }
                  getClientRects() { return this.laidOut === false ? [] : [this.getBoundingClientRect()]; }
                  querySelector() { return copy; }
                  prepend() {}
                  append() {}
                  addEventListener() {}
                  setAttribute() {}
                  remove() {}
                }
                const storage = new Map();
                const copy = new FakeElement(0);
                const card = new FakeElement(0);
                const button = new FakeElement(0);
                // Two visual lines: words 0-2 and 3-5.
                const words = [5, 5, 5, 35, 35, 35].map((top) => new FakeElement(top));
                const announced = [];
                let slug = "demo";
                const controller = createSpeechCheckpointController({
                  refs: { sentenceCard: card, speechCheckpointButton: button },
                  callbacks: {
                    currentCheckpointSlug: () => slug,
                    currentSessionIsSpeech: () => true,
                    speechWordCount: () => words.length,
                    speechWordElements: () => words,
                    announce: (text) => announced.push(text),
                  },
                  windowRef: {
                    HTMLElement: FakeElement,
                    Element: FakeElement,
                    document: { createElement: () => new FakeElement() },
                    localStorage: { getItem: (key) => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
                    requestAnimationFrame: () => 0,
                  },
                });

                const results = {};
                controller.render();
                results.set = controller.toggleAtLineOfWord(4);
                results.afterSet = controller.checkpointWordIndex();
                const beforeJump = pops;
                await controller.goTo();
                if (pops - beforeJump !== 3) throw Error("Highlight only the checkpoint line");
                pops = beforeJump;
                results.buttonEnabled = !button.disabled;
                results.moved = controller.toggleAtLineOfWord(1) && controller.checkpointWordIndex();
                results.removed = controller.toggleAtLineOfWord(2) && controller.checkpointWordIndex();
                results.missingWord = controller.toggleAtLineOfWord(9);
                globalThis.matchMedia = query => ({ matches: query === "(prefers-reduced-motion: reduce)" });
                controller.toggleAtLineOfWord(4);
                results.pops = pops;
                words.forEach((word) => { word.laidOut = false; });
                results.hiddenText = controller.toggleAtLineOfWord(1);
                results.keptCheckpoint = controller.checkpointWordIndex();
                results.announced = [...announced];
                // Without a text to store it under, nothing is set or announced.
                slug = "";
                announced.length = 0;
                results.withoutSlug = [controller.toggleAtLineOfWord(4), controller.toggleAtLineOfWord(4), [...announced]];
                console.log(JSON.stringify(results));
            """
        )

        self.assertEqual(
            result,
            {
                "set": True, "afterSet": 3, "buttonEnabled": True, "moved": 0, "removed": None,
                "pops": 2,
                "missingWord": False, "hiddenText": False, "keptCheckpoint": 3,
                # Each toggle says what it did; one that could not act says nothing.
                "announced": ["Checkpoint set", "Checkpoint set", "Checkpoint removed", "Checkpoint set"],
                "withoutSlug": [False, False, []],
            },
        )


if __name__ == "__main__":
    unittest.main()
