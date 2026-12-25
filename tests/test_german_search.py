import json
import shutil
import subprocess
import unittest
from pathlib import Path

from sprechly.text_processing import german_search_pattern

ROOT = Path(__file__).resolve().parents[1]

CASES = [
    ("Frühstück in Köln", "fruhstuck", True),
    ("Frühstück in Köln", "fruehstueck", True),
    ("Frühstück in Köln", "Fru", True),
    ("Frühstück in Köln", " KÖLN ", True),
    ("ÜBER UNS", "uber", True),
    ("Die Straße", "strasse", True),
    ("Die Straße", "stras", True),
    ("Die Strasse", "straße", True),
    ("im Café", "cafe", True),
    ("Noël und Michaël", "noel und michael", True),
    ("eine neue Tasse", "neue tasse", True),
    ("Es ist schon spät", "schön", False),
    ("Frühstück", "frühstuk", False),
    ("Was? (Teil 1.5)", "? (teil 1.5)", True),
    ("Teil 125", "1.5", False),
    ("a-b [c] {d} x/y \\ ^$|*+", "a-b [c] {d} x/y \\ ^$|*+", True),
    ("anything", "", True),
]


class GermanSearchTests(unittest.TestCase):
    def test_server_search(self):
        for text, query, expected in CASES:
            with self.subTest(text=text, query=query):
                self.assertEqual(bool(german_search_pattern(query).search(text)), expected)

    def test_page_search_agrees_with_the_server(self):
        if shutil.which("node") is None:
            self.skipTest("node is required for frontend helper tests")
        source = (ROOT / "static/js/german-search.js").read_text(encoding="utf-8")
        script = source + f"""
            console.log(JSON.stringify({json.dumps(CASES)}.map(([text, query]) => germanTextMatcher(query)(text))));
        """
        completed = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), [expected for _, _, expected in CASES])


if __name__ == "__main__":
    unittest.main()
