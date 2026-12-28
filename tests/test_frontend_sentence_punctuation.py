import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { tokenizePracticeGerman } from './static/js/practice/text-context.js';

class Node {
  constructor(text = '') { this.text = text; this.children = []; this.dataset = {}; this.className = ''; }
  get lastChild() { return this.children.at(-1); }
  get textContent() { return this.text + this.children.map(child => child.textContent).join(''); }
  append(child) { this.children.push(typeof child === 'string' ? new Node(child) : child); }
}
const app = readFileSync('./static/js/app.js', 'utf8');
const source = ['createAnnotatedTokenContent', 'createPracticeGermanFragment'].map((name) => {
  const start = app.indexOf(`function ${name}(`);
  return app.slice(start, app.indexOf('\n}\n', start) + 3);
}).join('\n');
const render = runInNewContext(`${source}; createPracticeGermanFragment`, {
  document: {
    createDocumentFragment: () => new Node(), createElement: () => new Node(),
    createTextNode: text => new Node(text),
  },
  tokenizePracticeGerman, grammarHintsForLine: () => [], grammarHintMap: () => new Map(),
  createSpeechMeaningRenderLookup: () => ({
    contextRangeForSegment: () => ({ context: '' }), contextForSegment: () => '',
    hasMeaningForSegment: () => false, hasMarkForSegment: () => false,
  }),
  speechConversationTurnsForRender: () => [],
});
const german = '„Hallo“, sagte er. "Gut..."';
const runs = root => root.children.filter(child => child.className === 'sentence-punctuation')
  .map(child => child.textContent);

const sentence = render(german, {}, { interactive: true });
assert.equal(sentence.textContent, german);
assert.deepEqual(runs(sentence), ['„', '“,', '.', '"', '..."']);

const transcript = render(german, {});
assert.equal(transcript.textContent, german);
assert.deepEqual(runs(transcript), []);
"""


class FrontendSentencePunctuationTests(unittest.TestCase):
    def test_each_run_of_punctuation_gets_one_span_beside_its_word(self):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the sentence markup")
        with TemporaryDirectory() as temp_dir:
            (Path(temp_dir) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            shutil.copytree(ROOT / "static" / "js", Path(temp_dir) / "static" / "js")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", SCRIPT],
                cwd=temp_dir, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
