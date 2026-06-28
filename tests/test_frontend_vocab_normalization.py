import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]


class FrontendVocabNormalizationTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise frontend vocab normalization")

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

    def test_normalize_vocab_lemma_preserves_compact_article_pair(self):
        result = self.run_node_script(
            """
                const { normalizeVocabLemma } = await import("./static/js/vocab/normalization.js");

                console.log(JSON.stringify({
                  spaced: normalizeVocabLemma("der / die Überlebende"),
                  tight: normalizeVocabLemma("der/die Überlebende"),
                }));
            """
        )

        self.assertEqual(result["spaced"], "der / die Überlebende")
        self.assertEqual(result["tight"], "der / die Überlebende")

    def test_normalize_vocab_lemma_uses_first_article_slash_alternative(self):
        result = self.run_node_script(
            """
                const { normalizeVocabLemma } = await import("./static/js/vocab/normalization.js");

                console.log(JSON.stringify({
                  articleAlternative: normalizeVocabLemma("der Grund / die Ursache"),
                  verbAlternative: normalizeVocabLemma("sprechen / reden"),
                }));
            """
        )

        self.assertEqual(result["articleAlternative"], "der Grund")
        self.assertEqual(result["verbAlternative"], "sprechen")


if __name__ == "__main__":
    unittest.main()
