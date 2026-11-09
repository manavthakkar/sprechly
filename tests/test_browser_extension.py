import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "browser-extension"

HARNESS = """
import assert from 'node:assert/strict';
import { webcrypto as crypto } from 'node:crypto';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const store = {};
const listeners = {};
const badge = { text: '' };
const event = (name) => ({ addListener(callback) { listeners[name] = callback; } });
const chrome = {
  storage: { local: {
    async get(key) { return key in store ? { [key]: structuredClone(store[key]) } : {}; },
    async set(values) { Object.assign(store, structuredClone(values)); },
  } },
  action: {
    async setBadgeText({ text }) { badge.text = text; },
    async setBadgeBackgroundColor() {},
  },
  runtime: { onMessage: event('message') },
  contextMenus: { onClicked: event('menu'), create(entry, done) { menus.push(entry.id); done(); } },
  commands: { onCommand: event('command') },
  alarms: {
    onAlarm: event('alarm'),
    async get() { return alarm; },
    async clear() { alarm = undefined; },
    create(name) { alarm = { name }; },
  },
  scripting: { async executeScript() { return [{ result: scripted }]; } },
  tabs: { async query() { return []; } },
};

let alarm;
const menus = [];
let scripted = null;
let server = null; // null: nothing listening
const posts = [];
async function fetch(url, options = {}) {
  if (!server) throw new TypeError('fetch failed');
  const reply = (status, body) => ({ ok: status < 400, status, async json() { return body; } });
  if (url === server.origin + '/api/vocab/basket' && !options.method) return reply(200, server.basket);
  if (url === server.origin + '/api/vocab/basket/add' && options.method === 'POST') {
    posts.push(JSON.parse(options.body));
    return reply(200, { ok: true, items: [], added: 1 });
  }
  return reply(404, { error: 'Not found' });
}

const timers = [];
const context = vm.createContext({
  chrome, fetch, crypto, URL, AbortSignal, console, setTimeout: (callback) => timers.push(callback),
});
vm.runInContext(readFileSync(process.argv[2], 'utf8'), context);

const ask = (message) => new Promise((resolve) => listeners.message(message, {}, resolve));

assert.deepEqual(menus, ['sprechly-save-word', 'sprechly-save-selection']);

// Words wait while Sprechly is not running. Hyphenation marks from the page are dropped.
await ask({ type: 'add', word: '  der   Zusammenhang ', sentence: 'Ich sehe den Zusammenhang nicht.' });
await ask({ type: 'add', word: 'Der Zusammenhang' });
await ask({ type: 'add', word: 'aller\u00addings\u200b' });
await ask({ type: 'add', word: '   ' });
let state = await ask({ type: 'state' });
assert.deepEqual(state.pending.map((item) => item.word), ['allerdings', 'der Zusammenhang']);
assert.equal(state.pending[1].sentence, 'Ich sehe den Zusammenhang nicht.');
assert.equal(state.server, 'http://127.0.0.1:8000');
assert.equal(badge.text, '2');
assert.equal(alarm.name, 'sprechly-send');

let result = await ask({ type: 'send' });
assert.equal(result.state, 'offline');
assert.equal(result.pending.length, 2);

// Another app on the port is not mistaken for Sprechly.
server = { origin: 'http://127.0.0.1:8000', basket: { hello: 'world' } };
result = await ask({ type: 'send' });
assert.equal(result.state, 'offline');
assert.equal(posts.length, 0);

// Once Sprechly answers, everything is sent with its sentence and cleared.
server.basket = { items: [] };
result = await ask({ type: 'send' });
assert.equal(result.state, 'sent');
assert.equal(result.sent, 2);
assert.deepEqual(posts, [{
  words: ['allerdings', 'der Zusammenhang'],
  sentences: ['', 'Ich sehe den Zusammenhang nicht.'],
}]);
assert.deepEqual(result.pending, []);
assert.equal(badge.text, '');
assert.equal(alarm, undefined);
assert.equal((await ask({ type: 'send' })).state, 'empty');

// The context menu uses the page's sentence and sends straight away.
scripted = { word: 'Umstand', sentence: 'Unter diesen Umständen geht es nicht.' };
listeners.menu({ menuItemId: 'sprechly-save-selection', frameId: 0, selectionText: 'Umstand' }, { id: 7 });
await new Promise((resolve) => setTimeout(resolve, 20));
assert.deepEqual(posts[1], { words: ['Umstand'], sentences: ['Unter diesen Umständen geht es nicht.'] });
// The count would vanish at once, so a tick confirms the word arrived.
assert.equal(badge.text, '✓');
await timers.pop()();
assert.equal(badge.text, '');

// The word-only entry leaves the sentence out, and a saved sentence can be dropped.
server = null;
listeners.menu({ menuItemId: 'sprechly-save-word', frameId: 0, selectionText: 'Umstand' }, { id: 7 });
scripted = { word: 'Anlass', sentence: 'Aus diesem Anlass feiern wir.' };
listeners.command('save-selection', { id: 7 });
await new Promise((resolve) => setTimeout(resolve, 20));
state = await ask({ type: 'state' });
assert.deepEqual(state.pending.map((item) => [item.word, item.sentence]), [
  ['Anlass', 'Aus diesem Anlass feiern wir.'], ['Umstand', ''],
]);
state = await ask({ type: 'clear-sentence', id: state.pending[0].id });
assert.equal(state.pending[0].sentence, '');
await ask({ type: 'remove', id: state.pending[0].id });
await ask({ type: 'remove', id: state.pending[1].id });

// A shortcut with nothing readable to save says so on the icon.
scripted = null;
listeners.command('save-word', { id: 7 });
await new Promise((resolve) => setTimeout(resolve, 20));
assert.equal(badge.text, '!');
await timers.pop()();
assert.equal(badge.text, '');

// Removing and the server address.
server = null;
await ask({ type: 'add', word: 'eins' });
state = await ask({ type: 'add', word: 'zwei' });
state = await ask({ type: 'remove', id: state.pending[0].id });
assert.deepEqual(state.pending.map((item) => item.word), ['eins']);
assert.ok((await ask({ type: 'set-server', server: 'https://example.com' })).error);
assert.equal((await ask({ type: 'set-server', server: 'localhost:8011/' })).server, 'http://localhost:8011');
server = { origin: 'http://localhost:8011', basket: { items: [] } };
assert.equal((await ask({ type: 'send' })).state, 'sent');
"""


class BrowserExtensionTest(unittest.TestCase):
    def test_manifest_references_existing_files(self):
        manifest = json.loads((EXTENSION_DIR / "manifest.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["manifest_version"], 3)
        referenced = [
            manifest["background"]["service_worker"],
            *manifest["background"]["scripts"],
            manifest["action"]["default_popup"],
            "popup.js",
            "popup.css",
            *manifest["icons"].values(),
            *manifest["action"]["default_icon"].values(),
        ]
        for name in referenced:
            self.assertTrue((EXTENSION_DIR / name).is_file(), name)
        self.assertEqual(manifest["host_permissions"], ["http://127.0.0.1/*", "http://localhost/*"])

    @unittest.skipUnless(shutil.which("node"), "node is required")
    def test_words_wait_until_sprechly_runs(self):
        result = subprocess.run(
            ["node", "--input-type=module", "-", str(EXTENSION_DIR / "background.js")],
            input=HARNESS,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
