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


if __name__ == "__main__":
    unittest.main()
