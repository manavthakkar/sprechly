import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
import assert from 'node:assert/strict';
import { createWordCheckController } from './static/js/practice/word-check.js';

function element(tag = 'div') {
  return {
    tag, hidden: false, textContent: '', children: [], attributes: {},
    addEventListener(name, listener) { this[name] = listener; },
    setAttribute(name, value) { this.attributes[name] = value; },
    replaceChildren(...children) { this.children = children; },
  };
}
globalThis.document = { createElement: element };
const stored = {};
globalThis.window = { localStorage: { setItem: (key, value) => { stored[key] = value; } } };

const refs = Object.fromEntries(
  ['panel', 'title', 'sentence', 'heard', 'heardText', 'timeHint', 'againButton', 'toggleButton', 'toggleNote']
    .map(name => [name, element()]),
);
refs.panel.hidden = true;
const state = {
  recordingEnabled: true, wordCheckEnabled: true, localProvider: { status: { recognition: { model: 'german-small' } } },
};
const calls = [];
let reply = null;
const check = createWordCheckController({
  state, refs, toWav: async blob => `wav of ${blob.name}`,
  api: { recognizeSpeech: async (wav, options) => { calls.push([wav, options.expected]); return reply(); } },
  callbacks: {
    openDownloads: opener => calls.push(['downloads', opener === refs.toggleButton]),
    repeatLine: index => calls.push(['repeat', index]),
    setRecordingEnabled: async enabled => { state.recordingEnabled = enabled; calls.push(['recording', enabled]); },
  },
});
const answer = (words, { text = 'x', end = 1, seconds = 3 } = {}) => () => ({
  text, duration_seconds: seconds, words: text ? [{ word: text, start: 0, end }] : [],
  expected_words: words.map(([word, understood]) => ({ text: word, understood })),
});
const turn = { blob: { size: 5, name: 'turn' }, lineIndex: 2 };
const line = { german: 'Wo ist Lena?' };
const marked = () => refs.sentence.children.filter(child => child.tag === 'mark').map(child => child.textContent);
"""


@unittest.skipUnless(shutil.which("node"), "Node is required for the word check")
class FrontendWordCheckTests(unittest.TestCase):
    def run_node(self, script):
        with TemporaryDirectory() as directory:
            shutil.copytree(ROOT / "static" / "js", Path(directory) / "static" / "js")
            (Path(directory) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(["node", "--input-type=module", "-e", HARNESS + script], cwd=directory,
                                    capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_sentence_shows_the_words_the_app_did_not_understand(self):
        self.run_node("""
          reply = answer([['Wo', true], ['ist', true], ['Lena?', false]], { text: 'Wo ist Lea?' });
          assert.equal(await check.check(turn, line), false);
          assert.deepEqual(calls, [['wav of turn', 'Wo ist Lena?']]);
          assert.deepEqual([refs.panel.hidden, refs.sentence.hidden, refs.heard.hidden], [false, false, false]);
          assert.deepEqual([marked(), refs.heardText.textContent], [['Lena?'], 'Wo ist Lea?']);
          assert.match(refs.title.textContent, /did not understand/);
          assert.doesNotMatch(refs.title.textContent, /wrong|mistake/i);
          assert.equal(refs.timeHint.hidden, true);
          refs.againButton.click();
          assert.deepEqual(calls.at(-1), ['repeat', 2]);

          reply = answer([['Wo', true], ['ist', true], ['Lena?', true]]);
          assert.equal(await check.check(turn, line), true);
          assert.deepEqual([marked(), refs.heard.hidden], [[], true]);
          assert.match(refs.title.textContent, /every word/);
        """)

    def test_a_cut_off_or_silent_recording_gets_its_own_hint(self):
        self.run_node("""
          reply = answer([['Wo', true], ['ist', true], ['Lena?', false]], { text: 'Wo ist', end: 2.95, seconds: 3 });
          await check.check(turn, line);
          assert.equal(refs.timeHint.hidden, false);
          // A missed word in the middle has nothing to do with the time.
          reply = answer([['Wo', true], ['ist', false], ['Lena?', true]], { end: 2.95, seconds: 3 });
          await check.check(turn, line);
          assert.equal(refs.timeHint.hidden, true);
          reply = answer([['Wo', false]], { text: '' });
          assert.equal(await check.check(turn, line), false);
          assert.match(refs.title.textContent, /microphone/);
          assert.deepEqual([refs.sentence.hidden, refs.againButton.hidden], [true, false]);
        """)

    def test_nothing_is_sent_without_recording_model_or_permission(self):
        self.run_node("""
          reply = () => assert.fail('nothing may be sent');
          for (const change of [
            () => { state.recordingEnabled = false; }, () => { state.wordCheckEnabled = false; },
            () => { state.localProvider.status = null; },
          ]) {
            const before = structuredClone(state);
            change();
            assert.equal(await check.check(turn, line), null);
            Object.assign(state, before);
          }
          assert.equal(await check.check({ blob: null, lineIndex: 2 }, line), null);
          assert.equal(refs.panel.hidden, true);
        """)

    def test_a_late_answer_or_a_problem_never_blocks_the_next_line(self):
        self.run_node("""
          let finish;
          reply = () => new Promise(resolve => { finish = () => resolve(answer([['Wo', false]])()); });
          const late = check.check(turn, line);
          await new Promise(setImmediate);
          assert.match(refs.title.textContent, /Checking/);
          assert.equal(refs.againButton.hidden, true);
          check.clear();
          finish();
          assert.equal(await late, null);
          assert.equal(refs.panel.hidden, true);

          reply = () => { throw new Error('Speech recognition stopped.'); };
          assert.equal(await check.check(turn, line), null);
          assert.deepEqual([refs.panel.hidden, refs.title.textContent], [false, 'Speech recognition stopped.']);
        """)

    def test_the_switch_says_what_will_happen(self):
        self.run_node("""
          const label = () => [refs.toggleButton.textContent, refs.toggleButton.attributes['aria-pressed'], refs.toggleNote.textContent];
          check.renderToggle();
          assert.deepEqual(label(), ['On', 'true', 'after each recording']);
          await refs.toggleButton.click();
          assert.deepEqual(label(), ['Off', 'false', 'after each recording']);
          assert.equal(stored['sprechly-word-check'], 'false');
          // Without a recording there is nothing to check, so switching it on also records.
          state.recordingEnabled = false;
          await refs.toggleButton.click();
          assert.deepEqual(calls, [['recording', true]]);
          assert.equal(label()[0], 'On');
          state.localProvider.status = { recognition: { model: '' } };
          await refs.toggleButton.click();
          assert.deepEqual(calls.at(-1), ['downloads', true]);
          check.renderToggle();
          assert.deepEqual(label(), ['Off', 'false', 'needs a download']);
          assert.equal(refs.toggleButton.disabled, false);
        """)

    def test_where_nothing_can_be_downloaded_the_switch_names_the_computer(self):
        self.run_node("""
          const toggle = element();
          const note = element();
          const phone = createWordCheckController({
            state, refs: { ...refs, toggleButton: toggle, toggleNote: note }, api: {}, callbacks: { canDownload: () => false },
          });
          phone.renderToggle();
          assert.deepEqual([toggle.disabled, note.textContent], [false, 'after each recording']);
          state.localProvider.status = { recognition: { model: '' } };
          phone.renderToggle();
          assert.deepEqual([toggle.disabled, toggle.textContent, note.textContent], [true, 'Off', 'needs a download on your computer']);
        """)


if __name__ == "__main__":
    unittest.main()
