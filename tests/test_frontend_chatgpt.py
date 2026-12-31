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
  constructor() { this.value = ''; this.options = []; this.listeners = new Map(); this.dataset = {}; }
  add(option) { this.options.push(option); if (this.options.length === 1) this.value = option.value; }
  replaceChildren() { this.options = []; this.value = ''; }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  emit(name) { this.listeners.get(name)?.({}); }
}
const refs = Object.fromEntries([
  'chatgptStatus', 'chatgptConnectButton', 'chatgptDisconnectButton',
  'chatgptModelField', 'chatgptModelSelect', 'chatgptRefreshModelsButton',
  'chatgptSettings', 'chatgptAccountLabel', 'chatgptSummary', 'chatgptSummaryTitle', 'chatgptSummaryDetail',
  'appInfoAiTabDot',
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
  async cancelChatGPTSignIn() { calls.push(['cancel']); status = { ...status, pending: false }; return { ...status }; },
  async disconnectChatGPT() { calls.push(['disconnect']); status = { ...status, connected: false, ready: false, pending: false, models: [] }; return status; },
  async setChatGPTModel(model) { calls.push(['model', model]); status.model = model; return { ...status, models }; },
};
let changes = 0, visibleModel;
// Mirrors state.serverStatus: loaded at startup, reloaded by onConnectionChanged.
let appStatus = { connected: status.connected, ready: status.ready };
const controller = createChatGPTController({
  refs, api, viewport,
  modelMenu: { sync() { visibleModel = refs.chatgptModelSelect.value; } },
  appConnection: () => appStatus,
  onConnectionChanged: async () => { changes++; appStatus = { connected: status.connected, ready: status.ready }; },
});
controller.bindEvents();
async function flush() { for (let i = 0; i < 12; i++) await Promise.resolve(); }
// Runs every pending timer once, such as a notice's fade.
function runTimers() {
  for (const [id, fn] of [...timers]) { timers.delete(id); fn(); }
}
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

    def test_signin_after_disconnect_reuses_the_saved_registration(self):
        self.run_script(r"""
          refs.chatgptDisconnectButton.emit('click'); await flush();
          assert.equal(refs.chatgptConnectButton.hidden, false);
          assert.equal(refs.chatgptConnectButton.textContent, 'Continue with ChatGPT');
          refs.chatgptConnectButton.emit('click'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'connect'), ['connect', 'one'],
            'the saved registration is reused; the server accepts another person');
          assert.ok(calls.find(call => call[0] === 'navigate')[1].startsWith('http://127.0.0.1:'));
          status = { ...status, connected: true, ready: true, active_account_id: 'two',
            accounts: [...status.accounts, { id: 'two', label: 'Account two' }], pending: false };
          await pollOnce();
          assert.equal(refs.chatgptAccountLabel.textContent, 'Account two');
          assert.equal(alerts.length, 0, 'the welcome is a notice in the card, not a browser alert');
          assert.match(refs.chatgptStatus.textContent, /using your ChatGPT plan/u);
          runTimers();
          assert.match(refs.chatgptStatus.textContent, /Connected/u, 'the welcome gives way to the normal status');
          status = { ...status, ready: false };
          await controller.refresh();
          refs.chatgptConnectButton.emit('click'); await flush();
          status = { ...status, ready: true, pending: false }; await pollOnce();
          assert.doesNotMatch(refs.chatgptStatus.textContent, /using your ChatGPT plan/u,
            'welcome is only shown on first connection');
        """)

    def test_an_unchanged_message_keeps_its_link(self):
        self.run_script("""
          const { setTextWithSettingsLink } = await import('./chatgpt.mjs');
          const message = {
            ownerDocument: { createElement: () => ({ dataset: {} }) },
            querySelector() { return this.link; },
            replaceChildren(...parts) { this.link = parts[1]; },
          };
          const text = 'Connect ChatGPT in Sprechly settings to go on.';
          setTextWithSettingsLink(message, text);
          const { link } = message;
          // The German interface shows another text by now.
          message.textContent = 'Verbinde ChatGPT in den Einstellungen.';
          setTextWithSettingsLink(message, text);
          assert.equal(message.link, link);
          setTextWithSettingsLink(message, `${text} Now.`);
          assert.notEqual(message.link, link);
        """)

    def test_welcome_waits_for_settings_to_be_open_and_survives_a_refresh(self):
        self.run_script(r"""
          const dialog = { open: false };
          refs.chatgptStatus.closest = (selector) => (selector === 'dialog' ? dialog : null);
          refs.chatgptDisconnectButton.emit('click'); await flush();
          refs.chatgptConnectButton.emit('click'); await flush();
          status = { ...status, connected: true, ready: true, pending: false };
          await pollOnce();
          assert.doesNotMatch(refs.chatgptStatus.textContent, /using your ChatGPT plan/u,
            'nothing is shown into a closed Settings dialog');
          assert.equal(storage.get('sprechly-chatgpt-welcome-one'), undefined, 'an unseen welcome is not marked as seen');
          dialog.open = true;
          await controller.refresh();
          assert.match(refs.chatgptStatus.textContent, /using your ChatGPT plan/u, 'opening Settings shows it');
          assert.equal(storage.get('sprechly-chatgpt-welcome-one'), 'true');
          await controller.refresh();
          assert.match(refs.chatgptStatus.textContent, /using your ChatGPT plan/u, 'a refresh leaves the notice up');
          runTimers();
          assert.match(refs.chatgptStatus.textContent, /Connected/u);
          await controller.refresh();
          assert.match(refs.chatgptStatus.textContent, /Connected/u, 'shown once');
        """)

    def test_model_change_in_another_tab_updates_the_menu_with_unchanged_options(self):
        self.run_script(r"""
          const firstOption = refs.chatgptModelSelect.options[0];
          status.models = models;
          status.model = 'large';
          await controller.refresh();
          assert.equal(refs.chatgptModelSelect.options[0], firstOption);
          assert.equal(visibleModel, 'large');
        """)

    def test_model_selection_disconnect_and_popup_blocking(self):
        self.run_script(r"""
          assert.equal(refs.chatgptModelSelect.value, 'small');
          refs.chatgptModelSelect.value = 'large';
          refs.chatgptModelSelect.emit('change'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'model'), ['model', 'large']);
          assert.equal(refs.chatgptModelSelect.value, 'large');
          assert.equal(refs.chatgptStatus.textContent, 'Model updated.');
          runTimers();
          assert.match(refs.chatgptStatus.textContent, /Connected/u, '"Model updated." goes away');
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
          refs.chatgptRefreshModelsButton.emit('click');
          assert.equal(refs.chatgptRefreshModelsButton.disabled, true, 'busy while refreshing');
          assert.equal(refs.chatgptRefreshModelsButton.dataset.busy, 'true');
          await flush();
          assert.deepEqual(calls.at(-1), ['models', true]);
          assert.equal(refs.chatgptRefreshModelsButton.disabled, false);
          assert.equal(refs.chatgptRefreshModelsButton.dataset.busy, 'false');
          assert.equal(refs.chatgptStatus.textContent, 'Models refreshed. 2 available.');
          const [noticeId, clearNotice] = [...timers.entries()].at(-1);
          timers.delete(noticeId); clearNotice();
          assert.match(refs.chatgptStatus.textContent, /^Connected\./u, 'the notice gives way to the normal status');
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
          assert.equal(refs.chatgptModelSelect.disabled, false);
        """)

    def test_connection_summary_follows_the_connection_state(self):
        self.run_script(r"""
          status.models = models;
          await controller.refresh();
          assert.equal(refs.chatgptSettings.dataset.state, 'ready');
          assert.equal(refs.chatgptSummary.dataset.state, 'ready');
          assert.equal(refs.chatgptSummaryTitle.textContent, 'ChatGPT connected');
          assert.equal(refs.chatgptSummaryDetail.textContent, 'Small');
          assert.equal(refs.chatgptAccountLabel.textContent, 'Account one');
          assert.equal(refs.appInfoAiTabDot.hidden, true);
          status = { ...status, ready: false };
          await controller.refresh();
          assert.equal(refs.chatgptSettings.dataset.state, 'attention');
          assert.equal(refs.appInfoAiTabDot.hidden, false);
          assert.equal(refs.appInfoAiTabDot.title, 'ChatGPT needs plan access');
          assert.equal(refs.chatgptConnectButton.textContent, 'Allow plan access');
          assert.equal(refs.chatgptConnectButton.hidden, false);
          refs.chatgptDisconnectButton.emit('click'); await flush();
          assert.equal(refs.chatgptSettings.dataset.state, 'disconnected');
          assert.equal(refs.chatgptSummaryTitle.textContent, 'ChatGPT not connected');
          appStatus = { connected: false, ready: false, provider: 'anthropic_key' };
          await controller.refresh();
          assert.equal(refs.chatgptSummaryTitle.textContent, 'Anthropic API key');
          assert.equal(refs.appInfoAiTabDot.hidden, true);
        """)

    def test_model_refresh_keeps_errors_and_always_finishes(self):
        self.run_script(r"""
          status.error = 'Another sign-in failed';
          refs.chatgptRefreshModelsButton.emit('click'); await flush();
          assert.equal(refs.chatgptStatus.textContent, 'Another sign-in failed');
          delete status.error;
          appStatus = null;
          const failing = createChatGPTController({
            refs, api, viewport, appConnection: () => appStatus,
            onConnectionChanged: async () => { throw new Error('Status reload failed'); },
          });
          failing.bindEvents();
          refs.chatgptRefreshModelsButton.emit('click'); await flush();
          assert.equal(refs.chatgptRefreshModelsButton.disabled, false);
          assert.equal(refs.chatgptRefreshModelsButton.dataset.busy, 'false');
          assert.equal(refs.chatgptStatus.textContent, 'Status reload failed');
        """)

    def test_connect_button_names_its_action_and_signin_can_be_cancelled(self):
        self.run_script(r"""
          assert.equal(refs.chatgptConnectButton.hidden, true, 'nothing to do for the account already in use');
          status = { ...status, ready: false };
          await controller.refresh();
          assert.equal(refs.chatgptConnectButton.textContent, 'Allow plan access');
          assert.equal(refs.chatgptConnectButton.hidden, false);
          refs.chatgptConnectButton.emit('click'); await flush();
          assert.deepEqual(calls.find(call => call[0] === 'connect'), ['connect', 'one'],
            'plan access is asked of the signed-in account');
          assert.equal(refs.chatgptConnectButton.textContent, 'Restart sign-in');
          assert.equal(refs.chatgptDisconnectButton.textContent, 'Cancel sign-in');
          refs.chatgptDisconnectButton.emit('click'); await flush();
          assert.deepEqual(calls.at(-1), ['cancel']);
          assert.equal(calls.filter(call => call[0] === 'disconnect').length, 0);
          assert.equal(refs.chatgptDisconnectButton.textContent, 'Disconnect');
          assert.equal(refs.chatgptStatus.textContent, 'Sign-in cancelled.');
          assert.equal(refs.chatgptSettings.dataset.state, 'attention');
        """)

    def test_settings_open_with_the_app_state_before_the_first_status(self):
        self.run_script(r"""
          const fresh = createChatGPTController({
            refs, api: { ...api, getChatGPTStatus: () => new Promise(() => {}) }, viewport,
            appConnection: () => ({ connected: true, ready: true }),
          });
          void fresh.refresh(); await flush();
          assert.equal(refs.chatgptSummary.dataset.state, 'ready');
          assert.equal(refs.appInfoAiTabDot.hidden, true);
          assert.match(refs.chatgptStatus.textContent, /^Connected\./u);
        """)

    def test_refresh_locks_the_other_controls(self):
        self.run_script(r"""
          refs.chatgptRefreshModelsButton.emit('click');
          assert.equal(refs.chatgptDisconnectButton.disabled, true);
          assert.equal(refs.chatgptConnectButton.disabled, true);
          assert.equal(refs.chatgptModelSelect.disabled, true);
          await flush();
          assert.equal(refs.chatgptDisconnectButton.disabled, false);
        """)

    def test_buttons_wait_for_the_first_status(self):
        self.run_script(r"""
          let resolveStatus;
          const fresh = createChatGPTController({
            refs, viewport, appConnection: () => ({ connected: true, ready: true }),
            api: { ...api, getChatGPTStatus: () => new Promise(resolve => { resolveStatus = resolve; }) },
          });
          void fresh.refresh(); await flush();
          assert.equal(refs.chatgptConnectButton.hidden, true, 'a ready app never offers a fresh sign-in');
          assert.equal(refs.chatgptConnectButton.disabled, true);
          assert.equal(refs.chatgptDisconnectButton.disabled, true);
          resolveStatus({ ...status }); await flush();
          assert.equal(refs.chatgptDisconnectButton.disabled, false);
        """)

    def test_polling_survives_errors_and_failed_cancels(self):
        self.run_script(r"""
          status.pending = true;
          await controller.refresh();
          const failing = api.getChatGPTStatus;
          api.getChatGPTStatus = async () => { throw new Error('Network down'); };
          await pollOnce();
          assert.equal(refs.chatgptStatus.textContent, 'Network down');
          assert.equal(timers.size, 1, 'still checking the pending sign-in');
          assert.equal(refs.chatgptDisconnectButton.textContent, 'Cancel sign-in');
          api.getChatGPTStatus = failing;
          const cancel = api.cancelChatGPTSignIn;
          api.cancelChatGPTSignIn = async () => { throw new Error('Cancel failed'); };
          refs.chatgptDisconnectButton.emit('click'); await flush();
          assert.equal(refs.chatgptStatus.textContent, 'Cancel failed');
          assert.equal(refs.chatgptDisconnectButton.textContent, 'Cancel sign-in', 'the sign-in is still tracked');
          assert.equal(timers.size, 1);
          api.cancelChatGPTSignIn = cancel;
        """)

    def test_polling_stops_when_models_fail_after_signin_completes(self):
        self.run_script(r"""
          status.pending = true;
          await controller.refresh();
          api.getChatGPTModels = async () => { throw new Error('No models are available'); };
          status = { ...status, pending: false, ready: true, models: [] };
          await pollOnce();
          assert.equal(timers.size, 0, 'a finished sign-in is not polled again');
          assert.equal(refs.chatgptStatus.textContent, 'No models are available');
        """)


if __name__ == "__main__":
    unittest.main()
