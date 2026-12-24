import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
EXTENSION_DIR = ROOT / "browser-extension"

HARNESS = r"""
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
  scripting: { async executeScript({ func, args = [] }) {
    return [{ result: scripted === undefined ? func(...args) : scripted }];
  } },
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
    const post = JSON.parse(options.body);
    posts.push(post);
    post.words.forEach((word, index) => {
      const sentence = post.sentences[index];
      const existing = server.basket.items.find(item => item.word === word);
      if (!existing) server.basket.items.push({id: 'remote-' + word, word, sentence});
      else if (sentence || post.replace_ids?.includes(existing.id)) existing.sentence = sentence;
    });
    if (server.duringPost) await server.duringPost();
    return reply(200, { ok: true, items: server.basket.items, added: 1 });
  }
  return reply(404, { error: 'Not found' });
}

const timers = [];
const context = vm.createContext({
  chrome, fetch, crypto, TextEncoder, URL, AbortSignal, console, setTimeout: (callback) => timers.push(callback),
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

// Only the version that was sent can be removed after the server replies.
await ask({ type: 'add', word: 'Haus', sentence: 'Ein Haus.' });
await ask({ type: 'add', word: 'Baum' });
server.duringPost = () => ask({ type: 'add', word: 'Haus', sentence: 'Mein Haus.' });
result = await ask({ type: 'send' });
assert.deepEqual(result.pending.map(item => item.sentence), ['Mein Haus.']);
assert.equal(badge.text, '1');
assert.equal(alarm.name, 'sprechly-send');
const id = result.pending[0].id;
server.duringPost = () => {
  server.basket.items = [{ id: 'remote', word: 'Haus', sentence: 'Mein Haus.' }];
  return ask({ type: 'clear-sentence', id });
};
result = await ask({ type: 'send' });
assert.deepEqual(posts.at(-1).sentences, ['Mein Haus.']);
assert.deepEqual(result.pending.map(item => item.sentence), ['']);
server.duringPost = null;
result = await ask({ type: 'send' });
assert.deepEqual(posts.at(-1), { words: ['Haus'], sentences: [''], replace_ids: ['remote'] });
assert.deepEqual(result.pending, []);
assert.equal(badge.text, '');
assert.equal(alarm, undefined);

// A committed POST whose reply disappears may still need a later clear.
server.basket.items = [];
state = await ask({type:'add', word:'Haus', sentence:'Mein Haus.'});
const lostId = state.pending[0].id;
server.duringPost = async () => {
  await ask({type:'clear-sentence', id:lostId});
  throw new TypeError('reply lost');
};
assert.equal((await ask({type:'send'})).state, 'offline');
assert.equal(server.basket.items[0].sentence, 'Mein Haus.');
assert.ok(!JSON.stringify(store).includes('Mein Haus.'));
server.duringPost = () => { server.basket.items[0].sentence = 'Anderes Haus.'; };
result = await ask({type:'send'});
assert.deepEqual(posts.at(-1).replace_ids, ['remote-Haus']);
assert.equal(result.state, 'error');
assert.equal(result.pending.length, 1);
server.duringPost = null;
await ask({type:'send'});
assert.equal(posts.at(-1).replace_ids, undefined);
assert.equal(server.basket.items[0].sentence, 'Anderes Haus.');
server.basket.items[0].sentence = 'Mein Haus.';
result = await ask({type:'send'});
assert.deepEqual(posts.at(-1).replace_ids, ['remote-Haus']);
assert.equal(server.basket.items[0].sentence, '');
assert.deepEqual(result.pending, []);
// An ordinary word-only save leaves a sentence from the app alone.
server.basket.items[0].sentence = 'Aus der App.';
await ask({type:'add', word:'Haus'});
assert.equal((await ask({type:'send'})).state, 'sent');
assert.equal(server.basket.items[0].sentence, 'Aus der App.');

// Run the actual page reader, including the right-click text Firefox supplies.
server = null;
scripted = undefined;
const body = { tagName: 'BODY' };
const mail = { nodeType: 1, tagName: 'DIV', parentElement: body };
const inline = { nodeType: 1, tagName: 'DIV', parentElement: mail };
const range = { commonAncestorContainer: inline, startContainer: inline, startOffset: 0 };
const selection = { rangeCount: 1, toString: () => 'Haus', getRangeAt: () => range };
let lead = '';
Object.assign(context, {
  Node: { ELEMENT_NODE: 1 },
  window: { getSelection: () => selection },
  getComputedStyle: (node) => ({ display: node === inline ? 'inline' : 'block' }),
  document: {
    activeElement: mail, body,
    createRange: () => ({ selectNodeContents() {}, setEnd() {}, toString: () => lead }),
  },
});
const sentence = 'Ich sehe ein Haus am Fluss.';
const prefix = 'Angebote für Sie.'.repeat(60) + 'Das Haus ist rot.';
lead = prefix + 'Ich sehe ein ';
mail.textContent = prefix + sentence + 'Viele Grüße';
mail.innerText = 'Angebote für Sie.\n'.repeat(60) + 'Das Haus ist rot.\n' + sentence + '\nViele Grüße';
inline.textContent = inline.innerText = 'Haus';
// Re-selecting a word already in the queue should fill its missing sentence in place.
await ask({ type: 'add', word: 'Haus' });
await context.saveSelection({ id: 7 }, 0, 'Haus', true);
state = await ask({ type: 'state' });
assert.deepEqual(state.pending.map(({ word, sentence }) => [word, sentence]), [['Haus', sentence]]);
await ask({ type: 'clear-sentence', id: state.pending[0].id });

// The unrendered preview and both visible sentences contain Haus.
const nodes = ['Verstecktes Haus.', prefix + 'Ich sehe ein ', 'Haus', ' am Fluss.'].map(
  (data,i) => ({data, parentElement:mail, i}),
);
range.startContainer = nodes[2];
mail.textContent = nodes.map(node => node.data).join('');
lead = nodes[0].data + nodes[1].data;
context.NodeFilter = { SHOW_TEXT: 4 };
context.document.createTreeWalker = () => ({
  index:0, nextNode() { return this.currentNode = nodes[this.index++]; },
});
context.document.createRange = () => ({
  selectNodeContents(node) { this.node = node; }, setEnd() {}, toString: () => lead,
  intersectsNode: node => node.i < 2, getClientRects() { return this.node.i ? [{}] : []; },
});
context.getComputedStyle = node => ({display:node===inline?'inline':'block',visibility:'visible'});
assert.equal(context.readSelection('Haus').sentence, sentence);

// A hidden email preview must never be part of the sentence.
range.commonAncestorContainer = mail;
mail.textContent = 'hidden'.repeat(150) + sentence;
mail.innerText = sentence;
lead = 'hidden'.repeat(150) + 'Ich sehe ein ';
assert.equal(context.readSelection().sentence, sentence);
mail.innerText = 'Ein langer Text, '.repeat(60) + sentence;
const excerpt = context.readSelection().sentence;
assert.ok(excerpt.endsWith(sentence) && excerpt.length <= 600);
mail.innerText = sentence;
selection.rangeCount = 0;
selection.toString = () => '';
await context.saveSelection({ id: 7 }, 0, 'Haus', true);
state = await ask({ type: 'state' });
assert.equal(state.pending[0].sentence, sentence);
mail.innerText = 'Ein Haus. Noch ein Haus.';
assert.equal(context.readSelection('Haus').sentence, '');
mail.innerText = sentence;
body.innerText = sentence;
context.document.activeElement = body;
assert.equal(context.readSelection('Haus').sentence, '');

const fieldText = 'Das Haus ist rot. ' + sentence;
const start = fieldText.lastIndexOf('Haus');
context.document.activeElement = { value: fieldText, selectionStart: start, selectionEnd: start + 4 };
assert.equal(context.readSelection().sentence, sentence);
"""


YOUTUBE_HARNESS = r"""
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const handlers = {};
const sent = [];
const element = () => ({
  classList: { toggle() {} }, style: {}, setAttribute() {}, append() {},
  addEventListener() {}, getBoundingClientRect: () => ({ left: 0, top: 0 }),
});
const video = { paused: false, pause() { this.paused = true; }, async play() { this.paused = false; } };
const text = { data: '3 E-Mail-Adressen für Überraschung!' };
let track = { languageCode: 'de-AT' };
const player = {
  ...element(), dataset: {}, style: { setProperty(name, value) { this[name] = value; } },
  getOption: () => track,
  dispatchEvent: () => handlers['sprechly-caption-language']({ target: player }),
  querySelectorAll: () => [{}],
  querySelector: () => video,
};
const caption = { closest: () => ({ closest: () => player }) };
const elsewhere = { closest: () => null };
const context = vm.createContext({
  document: {
    createElement: element, documentElement: element(),
    addEventListener(name, callback) { handlers[name] = callback; },
    createTreeWalker: () => ({ currentNode: text, done: false, nextNode() { return !this.done && (this.done = true); } }),
    // Every character is 10px wide.
    createRange: () => ({
      setStart(node, at) { this.from = at; }, setEnd(node, at) { this.to = at; },
      getClientRects() { return [{ left: this.from * 10, right: this.to * 10, top: 0, bottom: 20 }]; },
    }),
  },
  getComputedStyle: () => ({ marginTop: '0px', marginBottom: '70px' }),
  NodeFilter: {}, CustomEvent: class {}, setTimeout() {}, clearTimeout() {},
  chrome: { runtime: { async sendMessage(message) { sent.push(message); return {}; } } },
});
for (const file of process.argv.slice(2)) vm.runInContext(readFileSync(file, 'utf8'), context);

const at = (character, target = caption) => ({
  target, clientX: character * 10 + 5, clientY: 10, button: 0, buttons: 0,
  preventDefault() {}, stopImmediatePropagation() {},
});
const click = async (character) => {
  handlers.mousedown(at(character));
  handlers.click(at(character));
  await new Promise((resolve) => setTimeout(resolve, 5));
};

handlers.mousemove(at(4));
assert.equal(video.paused, true);
// The captions are held in place until the pointer leaves, so they cannot slide out from under it.
assert.equal('sprechlyHold' in player.dataset, true);
assert.equal(player.style['--sprechly-caption-bottom'], '70px');
await click(4);
await click(0); // a number on its own
await click(24);
assert.deepEqual(sent.filter((message) => message.type === 'add').map((message) => ({ ...message })), [
  { type: 'add', word: 'E-Mail-Adressen' }, { type: 'add', word: 'Überraschung' },
]);
handlers.mousemove(at(6, elsewhere));
assert.equal(video.paused, false);
assert.equal('sprechlyHold' in player.dataset, false);

// A click on a caption that appeared under a resting pointer pauses too, and leaving resumes.
await click(4);
assert.equal(video.paused, true);
handlers.mousemove(at(7, elsewhere));
assert.equal(video.paused, false);

// Slipping off the captions and straight back: the late play event must not cancel the new pause.
handlers.mousemove(at(4));
handlers.mousemove(at(7, elsewhere));
handlers.mousemove(at(4));
handlers.play({ target: video });
handlers.mousemove(at(7, elsewhere));
assert.equal(video.paused, false);

// Dragged captions are no longer held, so they stay where they are dropped.
handlers.mousemove(at(4));
handlers.mousemove({ ...at(5), buttons: 1 });
assert.equal('sprechlyHold' in player.dataset, false);
handlers.mousemove(at(7, elsewhere));

// Moving the captions is not a click on a word.
sent.length = 0;
handlers.mousedown(at(4));
handlers.click(at(9));
// Captions in another language, also when translated from German, are left alone.
track = { languageCode: 'de', translationLanguage: { languageCode: 'en' } };
handlers.mousemove(at(5));
await click(4);
assert.equal(video.paused, false);
assert.equal(sent.length, 0);
"""


class BrowserExtensionTest(unittest.TestCase):
    def test_both_install_links_use_the_packaged_extension(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        links = re.findall(r'href="/(assets/browser-extension/[^"]+\.xpi)"\s+target="_blank" rel="opener"', page)
        self.assertEqual(len(links), 1)
        self.assertRegex(page, rf'href="/{re.escape(links[0])}"\s+download="sprechly-basket\.zip"')
        with ZipFile(ROOT / links[0]) as extension:
            manifest = json.loads(extension.read("manifest.json"))
            self.assertIn(manifest["background"]["service_worker"], extension.namelist())
        packaged = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"share/sprechly-assets/assets/browser-extension" = ["assets/browser-extension/*.xpi"]', packaged)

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
            *(name for entry in manifest["content_scripts"] for name in entry["js"] + entry.get("css", [])),
            *manifest["action"]["default_icon"].values(),
        ]
        for name in referenced:
            self.assertTrue((EXTENSION_DIR / name).is_file(), name)
        self.assertEqual(manifest["host_permissions"], ["http://127.0.0.1/*", "http://localhost/*"])

    @unittest.skipUnless(shutil.which("node"), "node is required")
    def test_clicking_a_german_youtube_caption_saves_the_word(self):
        scripts = [str(EXTENSION_DIR / name) for name in ("youtube-language.js", "youtube.js")]
        result = subprocess.run(
            ["node", "--input-type=module", "-", *scripts],
            input=YOUTUBE_HARNESS,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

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
