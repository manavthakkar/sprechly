import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

SCRIPT = """
import assert from 'node:assert/strict';
import { createSpeechRoleController } from './static/js/speech/role.js';

globalThis.document = { addEventListener() {} };
globalThis.MutationObserver = class { observe() {} };
globalThis.Option = class { dataset = {}; constructor(text, value) { this.text = text; this.value = value; } };
const select = {
  value: '', options: [], listeners: {},
  addEventListener(name, listener) { this.listeners[name] = listener; },
  replaceChildren(...options) { this.options = options; this.value = options[0].value; },
};
const card = { hidden: true };
const turn = (speaker_name, start_word_index, end_word_index) => ({ speaker_name, start_word_index, end_word_index });
const cafe = [turn('Jonas', 0, 6), turn('Mia', 6, 12), turn('Jonas', 12, 18)];
let item = 'cafe', turns = cafe, audio = true, changes = 0;
const role = createSpeechRoleController({
  refs: { speechRoleCard: card, speechRoleSelect: select },
  callbacks: {
    currentItemKey: () => item, currentTurns: () => turns, audioAvailable: () => audio,
    onChange: () => { changes += 1; },
  },
});

role.sync();
assert.equal(card.hidden, false);
assert.deepEqual(select.options.map((option) => option.text), ['Off', 'Jonas', 'Mia']);
assert.equal(role.isMyTurn(6), false, 'off by default');

select.value = 'Mia';
select.listeners.change();
assert.equal(changes, 2);
assert.deepEqual([-1, 5, 6, 11, 12, 18].map(role.isMyTurn), [false, false, true, true, false, false]);

role.sync();
assert.equal(select.value, 'Mia', 'drawing the same text again keeps the role');

turns = [];
role.sync();
assert.equal(card.hidden, true, 'Repeat mode has no turns');
turns = cafe;
role.sync();
assert.equal(card.hidden, false);
assert.equal(select.value, 'Mia', 'coming back from Repeat mode keeps the role');
assert.equal(role.isMyTurn(6), true);

item = 'other';
role.sync();
assert.equal(select.value, '', 'another text starts with the role off');

select.value = 'Mia';
audio = false;
role.sync();
assert.equal(card.hidden, true);
assert.equal(role.isMyTurn(6), false, 'no audio, nothing to mute');

audio = true;
turns = [turn('Mia', 0, 6), turn('', 6, 12)];
role.sync();
assert.equal(card.hidden, true, 'one named speaker is not a conversation');
assert.equal(role.isMyTurn(0), false, 'a hidden role never mutes');

item = 'plain';
turns = [];
role.sync();
item = 'other';
turns = cafe;
role.sync();
assert.equal(select.value, '', 'a text opened in between clears the role');
"""


class FrontendSpeechRoleTests(unittest.TestCase):
    def test_role_is_limited_to_the_chosen_speakers_turns(self):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the speech role")
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copytree(ROOT / "static" / "js", root / "static" / "js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", SCRIPT],
                cwd=root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
