import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
import assert from 'node:assert/strict';
import { createChatGPTController } from './chatgpt.mjs';

globalThis.Option = class {
  constructor(text, value) { this.text = text; this.value = value; }
};
class Element {
  constructor() { this.value = ''; this.options = []; this.listeners = new Map(); }
  add(option) { this.options.push(option); if (this.options.length === 1) this.value = option.value; }
  replaceChildren() { this.options = []; this.value = ''; }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  emit(name) { this.listeners.get(name)?.({}); }
}
const refs = Object.fromEntries([
  'chatgptStatus', 'chatgptAccountSelect', 'chatgptConnectButton', 'chatgptDisconnectButton',
  'chatgptModelField', 'chatgptModelSelect', 'chatgptRefreshModelsButton',
].map(key => [key, new Element()]));
let status = { accounts: [{ id: 'one', label: 'Account one', connected: true }],
  active_account_id: 'one', connected: true, ready: true, pending: false, models: [], model: '' };
let popupBlocked = false;
const calls = [], timers = new Map(), alerts = [], storage = new Map();
let nextTimer = 0;
const viewport = {
  localStorage: { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value) },
  setTimeout(fn) { const id = ++nextTimer; timers.set(id, fn); return id; },
  clearTimeout(id) { timers.delete(id); },
  addEventListener() {},
  open() { return popupBlocked ? null : { opener: {}, location: { replace(url) { calls.push(['navigate', url]); } }, close() {} }; },
  alert(message) { alerts.push(message); },
};
const models = [{ slug: 'small', display_name: 'Small' }, { slug: 'large', display_name: 'Large' }];
const api = {
  async getChatGPTStatus() { return { ...status }; },
  async getChatGPTModels(options = {}) { calls.push(['models', Boolean(options.refresh)]); return { models, model: status.model || 'small' }; },
  async connectChatGPT(id) { calls.push(['connect', id]); status.pending = true; return { sign_in_url: 'http://127.0.0.1:8000/auth/chatgpt/authorize?ticket=opaque' }; },
  async disconnectChatGPT() { calls.push(['disconnect']); status = { ...status, connected: false, ready: false, pending: false, models: [] }; return status; },
  async setChatGPTModel(model) { calls.push(['model', model]); status.model = model; return { ...status, models }; },
};
let changes = 0;
// Mirrors state.serverStatus: loaded at startup, reloaded by onConnectionChanged.
let appStatus = { connected: status.connected, ready: status.ready };
const controller = createChatGPTController({
  refs, api, viewport,
  appConnection: () => appStatus,
  onConnectionChanged: async () => { changes++; appStatus = { connected: status.connected, ready: status.ready }; },
});
controller.bindEvents();
async function flush() { for (let i = 0; i < 12; i++) await Promise.resolve(); }
async function pollOnce() {
  const [id, fn] = timers.entries().next().value;
  timers.delete(id); fn(); await flush();
}
await controller.refresh();
"""


class FrontendChatGPTTests(unittest.TestCase):
    def run_script(self, script):
        if not shutil.which("node"):
            self.skipTest("Node is required for the ChatGPT controls")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copy(ROOT / "static/js/chatgpt.js", path / "chatgpt.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", HARNESS + script], cwd=path, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_adding_an_account_does_not_reuse_the_active_registration(self):
        self.run_script(r"""
          refs.chatgptAccountSelect.value = '';
          refs.chatgptAccountSelect.emit('change');
          refs.chatgptConnectButton.emit('click'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'connect'), ['connect', '']);
          assert.ok(calls.find(call => call[0] === 'navigate')[1].startsWith('http://127.0.0.1:'));
          status = { ...status, active_account_id: 'two', accounts: [...status.accounts, { id: 'two', label: 'Account two' }], pending: false };
          await pollOnce();
          assert.equal(refs.chatgptAccountSelect.value, 'two');
          assert.match(refs.chatgptStatus.textContent, /Connected/u);
          assert.equal(alerts.length, 1);
          refs.chatgptConnectButton.emit('click'); await flush();
          status.pending = false; await pollOnce();
          assert.equal(alerts.length, 1, 'welcome is only shown on first connection');
        """)

    def test_model_selection_disconnect_and_popup_blocking(self):
        self.run_script(r"""
          assert.equal(refs.chatgptModelSelect.value, 'small');
          refs.chatgptModelSelect.value = 'large';
          refs.chatgptModelSelect.emit('change'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'model'), ['model', 'large']);
          assert.equal(refs.chatgptModelSelect.value, 'large');
          refs.chatgptDisconnectButton.emit('click'); await flush();
          assert.equal(refs.chatgptModelField.hidden, true);
          assert.equal(refs.chatgptDisconnectButton.hidden, true);
          popupBlocked = true;
          refs.chatgptConnectButton.emit('click'); await flush();
          assert.match(refs.chatgptStatus.textContent, /Allow popups/u);
          assert.equal(calls.filter(call => call[0] === 'connect').length, 0);
        """)

    def test_reopening_about_reloads_app_status_only_when_the_connection_changes(self):
        self.run_script(r"""
          assert.equal(changes, 0, 'app status already matches');
          status.models = models;
          const before = calls.length;
          await controller.refresh();
          assert.equal(changes, 0);
          assert.equal(calls.slice(before).filter(call => call[0] === 'models').length, 0,
            'cached models are not refetched on reopen');
          refs.chatgptRefreshModelsButton.emit('click'); await flush();
          assert.deepEqual(calls.at(-1), ['models', true]);
          status = { ...status, connected: false, ready: false, models: [] };
          await controller.refresh();
          assert.equal(changes, 1);
        """)

    def test_first_refresh_syncs_a_change_made_before_about_opened(self):
        self.run_script(r"""
          // The harness's first refresh matched. Simulate a fresh page whose
          // startup status predates a disconnect in another tab.
          appStatus = { connected: true, ready: true };
          status = { ...status, connected: false, ready: false, models: [] };
          await controller.refresh();
          assert.equal(changes, 1);
          assert.deepEqual(appStatus, { connected: false, ready: false });
        """)

    def test_reopening_during_signin_resumes_polling_and_surfaces_cancellation(self):
        self.run_script(r"""
          status.pending = true;
          await controller.refresh();
          assert.equal(timers.size, 1);
          status.pending = false; status.error = 'Sign-in cancelled';
          await pollOnce();
          assert.equal(timers.size, 0);
          assert.match(refs.chatgptStatus.textContent, /cancelled/u);
          assert.equal(alerts.length, 0);
        """)

    def test_connected_models_stay_usable_during_another_signin(self):
        self.run_script(r"""
          status.pending = true;
          status.models = models;
          await controller.refresh();
          assert.equal(refs.chatgptModelSelect.disabled, false);
          assert.equal(refs.chatgptRefreshModelsButton.disabled, false);
          assert.match(refs.chatgptStatus.textContent, /current ChatGPT account is ready/u);
          const firstOption = refs.chatgptModelSelect.options[0];
          await pollOnce();
          assert.equal(refs.chatgptModelSelect.disabled, false);
          assert.equal(refs.chatgptModelSelect.options[0], firstOption,
            'polling must not replace the options while the menu is open');
          refs.chatgptModelSelect.value = 'large';
          refs.chatgptModelSelect.emit('change'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'model'), ['model', 'large']);
          assert.equal(refs.chatgptModelSelect.disabled, false);
          assert.equal(refs.chatgptModelSelect.value, 'large');
          await pollOnce();
          assert.equal(refs.chatgptModelSelect.value, 'large');
        """)

    def test_refresh_stops_stale_signin_polling_after_login_completes(self):
        self.run_script(r"""
          status.pending = true;
          await controller.refresh();
          assert.equal(timers.size, 1);
          status.pending = false;
          await controller.refresh();
          assert.equal(timers.size, 0);
          assert.equal(refs.chatgptAccountSelect.disabled, false);
          assert.equal(refs.chatgptModelSelect.disabled, false);
        """)


if __name__ == "__main__":
    unittest.main()
