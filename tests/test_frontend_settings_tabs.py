import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = r"""
import assert from 'node:assert/strict';
import { createSettingsTabs } from './settings-tabs.mjs';

class Element {
  constructor(id, attrs = {}) {
    this.id = id; this.attrs = { ...attrs }; this.dataset = {}; this.hidden = false; this.tabIndex = 0;
    this.listeners = new Map(); this.focused = false;
  }
  getAttribute(name) { return this.attrs[name] ?? null; }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  emit(name, event = {}) { this.listeners.get(name)?.({ currentTarget: this, preventDefault() {}, ...event }); }
  focus() { this.focused = true; }
}
const general = new Element('tabGeneral', { 'aria-controls': 'panelGeneral', 'aria-selected': 'true' });
general.dataset.settingsTab = 'general';
const ai = new Element('tabAi', { 'aria-controls': 'panelAi', 'aria-selected': 'false' });
ai.dataset.settingsTab = 'ai';
const opener = new Element('summary');
opener.dataset.settingsOpen = 'ai';
const panels = { panelGeneral: new Element('panelGeneral'), panelAi: new Element('panelAi') };
panels.panelAi.hidden = true;
const root = {
  ownerDocument: { getElementById: id => panels[id] || null },
  querySelectorAll: selector => (selector.includes('role="tab"') ? [general, ai] : [opener]),
};

const tabs = createSettingsTabs({ root });
tabs.bindEvents();

ai.emit('click');
assert.equal(ai.getAttribute('aria-selected'), 'true');
assert.equal(general.getAttribute('aria-selected'), 'false');
assert.equal(panels.panelAi.hidden, false);
assert.equal(panels.panelGeneral.hidden, true);
assert.equal(ai.tabIndex, 0);
assert.equal(general.tabIndex, -1);

ai.emit('keydown', { key: 'ArrowDown' });
assert.equal(general.getAttribute('aria-selected'), 'true');
assert.equal(general.focused, true);
general.emit('keydown', { key: 'End' });
assert.equal(ai.getAttribute('aria-selected'), 'true');
general.emit('keydown', { key: 'x' });
assert.equal(ai.getAttribute('aria-selected'), 'true', 'other keys do nothing');

tabs.select('general');
opener.emit('click');
assert.equal(ai.getAttribute('aria-selected'), 'true');
assert.equal(panels.panelGeneral.hidden, true);
"""


class FrontendSettingsTabsTests(unittest.TestCase):
    def test_tabs_switch_panels_by_click_keyboard_and_opener(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the settings tabs")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copy(ROOT / "static/js/settings-tabs.js", path / "settings-tabs.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], cwd=path,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
