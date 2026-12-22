import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';
import { createSpeechShortcutHandler } from './static/js/speech/shortcuts.js';

function setup({ active = true, expandable = active, loaded = true, word = 2, count = 5, checkpoint = true, english = true } = {}) {
  const calls = [];
  const handler = createSpeechShortcutHandler({
    callbacks: {
      speechSessionActive: () => active,
      speechTextLoaded: () => loaded,
      currentWordIndex: () => word,
      speechWordCount: () => count,
      toggleSpeechMark: async () => { calls.push('mark'); },
      toggleCheckpointAtWord: (index) => { calls.push(`checkpoint:${index}`); return checkpoint; },
      toggleEnglish: () => { calls.push('english'); return english; },
      expansionAvailable: () => expandable,
      toggleExpansion: () => { calls.push('expand'); },
    },
  });
  const press = async (key) => {
    const event = { key, prevented: false, preventDefault() { this.prevented = true; } };
    const handled = await handler.handleKey(event);
    return { handled, prevented: event.prevented };
  };
  return { calls, press };
}
"""


class FrontendSpeechShortcutTests(unittest.TestCase):
    def run_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise speech shortcuts")
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copytree(ROOT / "static" / "js", root / "static" / "js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_letters_dispatch_to_their_actions(self):
        self.run_script("""
          const h = setup();
          for (const key of ['M', 'c', 'e', 'q']) {
            assert.deepEqual(await h.press(key), { handled: true, prevented: true });
          }
          assert.deepEqual(h.calls, ['mark', 'checkpoint:2', 'english', 'expand']);
          assert.deepEqual(await h.press('x'), { handled: false, prevented: false });
        """)

    def test_checkpoint_uses_the_nearest_real_word(self):
        self.run_script("""
          const before = setup({ word: -1 }); await before.press('c');
          const after = setup({ word: 5, count: 5 }); await after.press('c');
          assert.deepEqual([...before.calls, ...after.calls], ['checkpoint:0', 'checkpoint:4']);
        """)

    def test_unavailable_actions_fall_through(self):
        self.run_script("""
          const h = setup({ checkpoint: false, english: false });
          assert.deepEqual(await h.press('c'), { handled: false, prevented: false });
          assert.deepEqual(await h.press('e'), { handled: false, prevented: false });
          const empty = setup({ loaded: false });
          assert.deepEqual(await empty.press('m'), { handled: false, prevented: false });
          // Q works before a text is loaded, like the expand button.
          assert.deepEqual(await empty.press('q'), { handled: true, prevented: true });
          const elsewhere = setup({ active: false });
          assert.deepEqual(await elsewhere.press('q'), { handled: false, prevented: false });
          assert.deepEqual(elsewhere.calls, []);
          // In Repeat mode only Q applies, to the practice cards.
          const repeat = setup({ active: false, expandable: true });
          assert.deepEqual(await repeat.press('q'), { handled: true, prevented: true });
          assert.deepEqual(await repeat.press('m'), { handled: false, prevented: false });
          assert.deepEqual(repeat.calls, ['expand']);
        """)


if __name__ == "__main__":
    unittest.main()
