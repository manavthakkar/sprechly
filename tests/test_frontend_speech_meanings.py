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


if __name__ == "__main__":
    unittest.main()
