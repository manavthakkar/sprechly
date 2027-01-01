import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from sprechly.phone_access import PhoneLogin, WrongCode

ROOT = Path(__file__).resolve().parents[1]
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
LOGIN_PAGE = (ROOT / "static" / "phone-login.html").read_text(encoding="utf-8")

HARNESS = r"""
import assert from 'node:assert/strict';

const ids = new Set(IDS);
function element() {
  const found = {};
  return {
    hidden: false, disabled: false, textContent: '', attributes: {},
    addEventListener(name, listener) { this[name] = listener; },
    setAttribute(name, value) { this.attributes[name] = String(value); },
    querySelector(selector) {
      assert(selector[0] !== '#' || ids.has(selector.slice(1)), `no element ${selector}`);
      return found[selector] ||= element();
    },
  };
}
const settle = () => new Promise(setImmediate);
"""

CARD = r"""
const { bindPhoneAccess } = await import('./static/js/phone-access.js');
const timers = new Map();
globalThis.window = {
  setTimeout: (callback, delay) => { timers.set(callback, delay); return callback; },
  clearTimeout: callback => timers.delete(callback),
};
globalThis.document = { documentElement: { dataset: {} } };
const dialog = element();
dialog.open = true;
const part = id => dialog.querySelector(id);
const on = changes => ({
  enabled: true, language: 'en', links: ['https://192.168.1.20:8484'], port: 8484, code: '04821739', locked: false,
  qr: { size: 33, path: 'M0 0h1v1h-1z' }, phones: 0, ...changes,
});
let reply = { enabled: false };
const calls = [];
const answer = async call => { calls.push(call); if (reply instanceof Error) throw reply; return reply; };
const card = bindPhoneAccess(dialog, { api: {
  getPhoneAccess: () => answer('status'), setPhoneAccess: (enabled, language) => answer([enabled, language]),
} });
const click = () => part('#phoneAccessToggle').click();
part('#phoneAccessDetails').hidden = true;
const label = () => [part('#phoneAccessToggle').textContent, part('#phoneAccessToggle').attributes['aria-pressed']];
const message = () => part('#phoneAccessMessage').textContent;
"""

LOGIN = r"""
import vm from 'node:vm';

const texts = Object.fromEntries([...PAGE.matchAll(/<(label|button|p class="hint")[^>]*>([^<]+)</g)]
  .map(([, tag, text]) => [tag.split(' ')[0], text]));
const script = PAGE.match(/<script>([\s\S]*?)<\/script>/)[1];
async function open({ language = 'en', hash = '', reply = { ok: true } } = {}) {
  const nodes = { '#code': element(), '#message': element(), form: element(), button: element() };
  const shown = [element(), nodes.button, element()];
  shown.forEach((node, index) => { node.textContent = [texts.label, texts.button, texts.p][index]; });
  const page = { nodes, shown, sent: [], address: '/login' + hash, root: { dataset: { phone: language }, lang: 'en' }, reply };
  vm.runInNewContext(script, {
    document: {
      documentElement: page.root, querySelector: selector => nodes[selector],
      querySelectorAll: selector => { assert.equal(selector, 'label, button, .hint'); return shown; },
    },
    location: { hash, replace: address => { page.address = address; } },
    history: { replaceState: (_state, _title, address) => { page.address = address; } },
    window: { addEventListener() {} },
    fetch: async (path, options) => {
      page.sent.push([path, options.method, options.headers['Content-Type'], JSON.parse(options.body)]);
      if (page.reply instanceof Error) throw page.reply;
      return page.reply;
    },
  });
  page.submit = async code => { nodes['#code'].value = code; nodes.form.submit({ preventDefault() {} }); await settle(); };
  await settle();
  return page;
}
const refusal = error => ({ ok: false, json: async () => ({ error }) });
"""


def login_errors():
    """Every reason the server gives on the login page."""
    now = [0]
    login = PhoneLogin(clock=lambda: now[0])
    found = {}
    for number in range(100):
        try:
            login.open_session("same address" if number < 6 else str(number), "")
        except WrongCode as error:
            found[str(error)] = True
    return list(found)


@unittest.skipUnless(shutil.which("node"), "Node is required for the page on the phone")
class FrontendPhoneTests(unittest.TestCase):
    def run_node(self, script, **values):
        values["IDS"] = re.findall(r'\bid="([^"]+)"', INDEX)
        constants = "".join(f"const {name} = {json.dumps(value)};\n" for name, value in values.items())
        with TemporaryDirectory() as directory:
            shutil.copytree(ROOT / "static" / "js", Path(directory) / "static" / "js")
            (Path(directory) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            # The script with all ids is too long for a command line on Windows.
            (Path(directory) / "test.mjs").write_text(constants + HARNESS + script, encoding="utf-8")
            result = subprocess.run(["node", "test.mjs"], cwd=directory, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_card_shows_how_to_open_the_page(self):
        self.run_node(CARD + """
          card.refresh();
          await settle();
          assert.deepEqual([label(), part('#phoneAccessDetails').hidden, message(), timers.size], [['Off', 'false'], true, '', 0]);

          reply = on({ phones: 1 });
          await click();
          assert.deepEqual(calls, ['status', [true, 'en']]);
          assert.deepEqual([label(), part('#phoneAccessDetails').hidden], [['On', 'true'], false]);
          assert.equal(part('#phoneAccessAddress').textContent, 'https://192.168.1.20:8484');
          assert.equal(part('#phoneAccessCode').textContent, '0482 1739');
          assert.equal(part('#phoneAccessCount').textContent, '1');
          assert.equal(part('#phoneAccessOtherAddress').hidden, true);
          // The light border around the code is part of the picture, a reader needs it.
          assert.equal(part('#phoneAccessQr').attributes.viewBox, '-4 -4 41 41');
          assert.equal(part('#phoneAccessQr').querySelector('path').attributes.d, 'M0 0h1v1h-1z');

          reply = on({ links: ['https://192.168.1.20:8484', 'https://10.0.0.5:8484'] });
          card.refresh();
          await settle();
          assert.equal(part('#phoneAccessAddress').textContent, 'https://192.168.1.20:8484\\nhttps://10.0.0.5:8484');
          assert.equal(part('#phoneAccessOtherAddress').hidden, false);

          reply = { enabled: false };
          await click();
          assert.deepEqual(calls.at(-1), [false, 'en']);
          assert.deepEqual([label(), part('#phoneAccessDetails').hidden, timers.size], [['Off', 'false'], true, 0]);
        """)

    def test_the_card_follows_changes_only_while_settings_is_open(self):
        self.run_node(CARD + """
          reply = on({ phones: 1 });
          await click();
          assert.deepEqual([...timers.values()], [5000]);
          reply = on({ phones: 2 });
          const [again] = timers.keys();
          timers.clear();
          again();
          await settle();
          assert.equal(part('#phoneAccessCount').textContent, '2');
          assert.equal(timers.size, 1);

          const count = calls.length;
          dialog.open = false;
          [...timers.keys()][0]();
          dialog.open = true;
          dialog.querySelector('[data-phone-access]').hidden = true;
          card.refresh();
          await settle();
          assert.equal(calls.length, count);
        """)

    def test_the_phone_gets_the_language_of_the_app(self):
        self.run_node(CARD + """
          document.documentElement.dataset.uiLanguage = 'de';
          reply = on({ language: 'de' });
          await click();
          card.refresh();
          await settle();
          assert.deepEqual(calls, [[true, 'de'], 'status']);
          document.documentElement.dataset.uiLanguage = 'en';
          card.refresh();
          await settle();
          assert.deepEqual(calls, [[true, 'de'], 'status', 'status', [true, 'en']]);

          document.documentElement.dataset.uiLanguage = 'de';
          reply = { enabled: false };
          card.refresh();
          await settle();
          assert.equal(calls.at(-1), 'status');
        """)

    def test_problems_are_shown_and_old_answers_ignored(self):
        self.run_node(CARD + """
          reply = new Error('No network.');
          await click();
          assert.deepEqual([part('#phoneAccessDetails').hidden, message(), timers.size], [true, 'No network.', 0]);
          reply = on();
          await click();
          assert.equal(message(), '');
          reply = on({ locked: true });
          card.refresh();
          await settle();
          assert.match(message(), /Too many wrong codes/);
          assert.equal(part('#phoneAccessDetails').hidden, false);
          reply = on({ links: [], qr: { size: 0, path: '' } });
          card.refresh();
          await settle();
          assert.match(message(), /not in a network/);
          assert.equal(part('#phoneAccessDetails').hidden, true);

          let late;
          reply = new Promise(resolve => { late = resolve; });
          card.refresh();
          reply = { enabled: false };
          await Promise.all([click(), click()]);
          late(on());
          await settle();
          assert.deepEqual([calls.filter(Array.isArray).length, label()[0]], [3, 'Off']);
        """)

    def test_the_card_is_for_this_computer_only(self):
        section = re.search(r"<section[^>]*data-phone-access[^>]*>", INDEX).group()
        self.assertRegex(section, r"\shidden>$")
        app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        self.assertIn('querySelector("[data-phone-access]").hidden = !payload.local_app_request;', app)

    def test_only_the_page_on_a_phone_is_changed(self):
        self.run_node("""
          const { onPhone, setUpPhonePage } = await import('./static/js/phone-view.js');
          const { getSystemStatus } = await import('./static/js/api.js');
          let phone = false;
          globalThis.window = { screen: {} };
          globalThis.document = { documentElement: { hasAttribute: name => name === 'data-phone' && phone } };
          let status = 200;
          globalThis.fetch = async () => {
            if (!status) throw new TypeError('no network');
            return { ok: status === 200, status, headers: new Map(), text: async () => '{"error": "x"}' };
          };
          const parts = {
            hiddenTabButtons: [element(), element()], settingsButton: element(), offlineNotice: element(), signInNotice: element(),
          };
          parts.offlineNotice.hidden = parts.signInNotice.hidden = true;
          const notices = async value => {
            status = value;
            await getSystemStatus().catch(() => {});
            return [!parts.offlineNotice.hidden, !parts.signInNotice.hidden];
          };

          setUpPhonePage(parts);
          assert.equal(onPhone(), false);
          assert.deepEqual([parts.hiddenTabButtons.map(button => button.hidden), parts.settingsButton.inert], [[false, false], undefined]);
          assert.deepEqual([await notices(0), await notices(401), await notices(200)], [[false, false], [false, false], [false, false]]);

          phone = true;
          setUpPhonePage(parts);
          assert.equal(onPhone(), true);
          assert.deepEqual([parts.hiddenTabButtons.map(button => button.hidden), parts.settingsButton.inert], [[true, true], true]);
          assert.deepEqual(await notices(0), [true, false]);
          assert.deepEqual(await notices(401), [false, true]);
          assert.deepEqual(await notices(0), [true, true]);
          assert.deepEqual(await notices(200), [false, false]);
        """)

    def test_a_phone_held_sideways_gets_the_layout_for_small_screens(self):
        self.run_node("""
          const { setUpPhonePage } = await import('./static/js/phone-view.js');
          const viewport = { content: 'upright' };
          const screen = { width: 390, height: 844, orientation: Object.assign(element(), { type: 'portrait-primary' }) };
          globalThis.window = { screen };
          globalThis.document = {
            documentElement: { hasAttribute: () => true },
            querySelector: selector => { assert.equal(selector, 'meta[name="viewport"]'); return viewport; },
          };
          setUpPhonePage({ hiddenTabButtons: [], settingsButton: element() });
          assert.equal(viewport.content, 'upright');
          const turned = (type, width, height) => {
            Object.assign(screen, { width, height });
            screen.orientation.type = type;
            screen.orientation.change();
            return viewport.content;
          };
          // Android swaps the two numbers, iPhones don't.
          assert.match(turned('landscape-primary', 844, 390), /^width=720,/);
          assert.equal(turned('portrait-primary', 390, 844), 'upright');
          assert.match(turned('landscape-secondary', 390, 844), /^width=720,/);
          // A small phone is narrow enough as it is, and a tablet has room for the other layout.
          assert.equal(turned('landscape-primary', 667, 375), 'upright');
          assert.equal(turned('landscape-primary', 1180, 820), 'upright');
        """)

    def test_sounds_are_fetched_whole_on_a_phone(self):
        self.run_node("""
          const { playableUrl, withPlayableSounds } = await import('./static/js/phone-view.js');
          let phone = false;
          globalThis.document = { documentElement: { hasAttribute: () => phone } };
          URL.createObjectURL = sound => `blob:${sound}`;
          const fetched = [];
          let broken = false;
          const fetchBlob = async url => { fetched.push(url); if (broken) throw new Error('lost'); return url; };
          const item = { slug: 'am-see', lines: [
            { german: 'Hallo.', audio_url: '/library/am-see/audio/001.mp3', audio_cache_key: 'a' }, { german: 'Und du?', audio_url: '' },
          ] };

          assert.equal(await playableUrl('/x.mp3', fetchBlob), '/x.mp3');
          assert.deepEqual(fetched, []);
          phone = true;
          const ready = await withPlayableSounds(item, fetchBlob);
          assert.equal(ready.slug, 'am-see');
          assert.match(ready.lines[0].audio_url, /^blob:.*001\\.mp3.*a$/);
          assert.deepEqual([ready.lines[0].german, ready.lines[1].audio_url], ['Hallo.', '']);
          assert.equal(item.lines[0].audio_url, '/library/am-see/audio/001.mp3');
          await withPlayableSounds(item, fetchBlob);
          assert.equal(fetched.length, 1);

          // Without an answer the player tries the address itself, and the next try fetches again.
          broken = true;
          assert.equal(await playableUrl('/y.mp3', fetchBlob), '/y.mp3');
          broken = false;
          assert.equal(await playableUrl('/y.mp3', fetchBlob), 'blob:/y.mp3');
        """)

    def test_the_login_page_signs_in_with_the_typed_or_the_scanned_code(self):
        self.run_node(LOGIN + """
          const typed = await open();
          assert.deepEqual([typed.sent, typed.address], [[], '/login']);
          await typed.submit('1234 5678');
          assert.deepEqual([typed.sent, typed.address], [[['/login', 'POST', 'application/json', { code: '1234 5678' }]], '/']);

          const scanned = await open({ hash: '#code=12345678', reply: refusal('No.') });
          assert.deepEqual(scanned.sent.map(call => call[3]), [{ code: '12345678' }]);
          // A code that was used must not stay in the address.
          assert.equal(scanned.address, '/login');
          assert.equal(scanned.nodes['#message'].textContent, 'No.');
          assert.equal(scanned.nodes.button.disabled, false);
          assert.deepEqual((await open({ hash: '#code=x' })).sent, []);
        """, PAGE=LOGIN_PAGE)

    def test_the_login_page_speaks_german_after_a_german_switch(self):
        errors = login_errors()
        self.assertEqual(len(errors), 3)
        self.run_node(LOGIN + """
          for (const language of ['en', 'de']) {
            const german = language === 'de';
            const page = await open({ language });
            const seen = [];
            const compare = (text, english) => {
              seen.push(text);
              if (german) assert.notEqual(text, english); else assert.equal(text, english);
            };
            assert.equal(page.root.lang, german ? 'de-CH' : 'en');
            [texts.label, texts.button, texts.p].forEach((text, index) => { assert.ok(text); compare(page.shown[index].textContent, text); });
            for (const error of ERRORS) {
              page.reply = refusal(error);
              await page.submit('1');
              compare(page.nodes['#message'].textContent, error);
            }
            page.reply = new Error('no network');
            await page.submit('1');
            compare(page.nodes['#message'].textContent, 'Could not reach Sprechly. Check that phone access is still on.');
            page.reply = { ok: true };
            await page.submit('1');
            compare(page.nodes['#message'].textContent, 'Signing in…');
            assert.equal(new Set(seen).size, 8);
            if (german) {
              assert.deepEqual(seen.slice(0, 2), ['Zugangscode', 'Weiter']);
              assert.doesNotMatch(seen.join(' '), /ß|\\b(the|your|code is|turn|check)\\b/i);
            }
          }
        """, PAGE=LOGIN_PAGE, ERRORS=errors)

    def test_the_login_page_needs_no_other_file(self):
        self.assertNotRegex(LOGIN_PAGE, r'(?:src|href)="(?!data:,")|@import|url\(|https?://')
        # The server puts its mark right behind "<html ".
        self.assertIn('<html lang="en">', LOGIN_PAGE)
        self.assertIn('<html lang="en"', INDEX)
        # The style sheets and modules are packaged by pattern, this page by name.
        self.assertIn('"static/phone-login.html"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    def test_hidden_controls_still_exist(self):
        css = (ROOT / "static/css/features/phone.css").read_text(encoding="utf-8")
        hidden = css.partition(":is(")[2].partition("display: none")[0]
        ids = re.findall(r"#([\w-]+)", hidden)
        others = re.findall(r"(?:\.|\[)([a-z][\w-]+)", hidden)
        self.assertGreater(min(len(ids), len(others)), 5)
        self.assertLessEqual(set(ids), set(re.findall(r'\bid="([^"]+)"', INDEX)))
        source = INDEX + "".join(path.read_text(encoding="utf-8") for path in (ROOT / "static/js").rglob("*.js"))
        for name in others:
            with self.subTest(name):
                self.assertRegex(source, rf"(?<![\w.-]){name}(?![\w-])")


if __name__ == "__main__":
    unittest.main()
