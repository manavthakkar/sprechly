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


if __name__ == "__main__":
    unittest.main()
