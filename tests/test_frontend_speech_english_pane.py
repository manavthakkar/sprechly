import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';
import {
  createSpeechEnglishPaneController,
  englishSnippetIndexAtTime,
} from './static/js/speech/english-pane.js';
import { lineEnglishSegments, splitSentences } from './static/js/speech/line-english.js';

class Element {
  constructor(tag = 'div') {
    this.tagName = tag; this.hidden = false; this.disabled = false; this.attributes = {}; this.style = {};
    this.children = []; this.dataset = {}; this.events = new Map(); this.scrollTop = 0;
    this.offsetTop = 0; this.offsetHeight = 20; this.clientHeight = 100; this.scrollHeight = 1000;
    const classes = new Set();
    this.classList = {
      add: name => classes.add(name), remove: name => classes.delete(name),
      contains: name => classes.has(name),
      toggle(name, enabled) { if (enabled) classes.add(name); else classes.delete(name); },
    };
  }
  append(child) { child.offsetTop = this.children.length * 20; this.children.push(child); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  addEventListener(name, callback) {
    const listeners = this.events.get(name) || []; listeners.push(callback); this.events.set(name, listeners);
  }
  emit(type, key) { for (const listener of this.events.get(type) || []) listener({ type, key }); }
  scrollTo({ top, behavior }) { this.scrollTop = top; this.lastBehavior = behavior; }
}

class Dialog extends Element {
  constructor() { super('dialog'); this.open = false; }
  showModal() { this.open = true; }
  close() { this.open = false; this.emit('close'); }
}

function setup({ snippets = null, stored = null, apiKey = true, provider = "chatgpt", dialog = true, lineEnglish = [] } = {}) {
  const storage = new Map();
  if (stored !== null) storage.set('sprechly-speech-english-visible', String(stored));
  const timers = new Map();
  let nextTimer = 0, time = 0;
  const windowRef = Object.assign(new Element(), {
    performance: { now: () => time },
    document: { createElement: tag => new Element(tag) },
    localStorage: { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value) },
    setTimeout(callback) { const id = ++nextTimer; timers.set(id, callback); return id; },
    clearTimeout(id) { timers.delete(id); },
    confirm: () => false,
  });
  globalThis.window = windowRef;
  let item = {
    slug: 'demo', source_kind: 'youtube', youtube_video_id: 'c4nE091F970', word_count: 1234,
    lines: [{
      german: 'Eins zwei drei vier',
      word_timings: [0, 1, 2, 3].map(index => ({ word_index: index, start: index * 2 })),
      ...(snippets ? { english_snippets: snippets } : {}),
    }],
  };
  let speech = true, wordIndex = -1, layoutChanges = 0, key = apiKey;
  const requests = [], progress = { current: 0, total: 0 };
  let finishTranslation = null;
  const panel = new Element(), pane = new Element(), button = new Element('button');
  pane.parentElement = panel;
  // Content height in px at the snippet's current font scale; fits by default.
  let contentHeight = () => 100;
  Object.defineProperty(pane, 'scrollHeight', {
    get: () => contentHeight(Number.parseFloat(pane.children[0]?.style.fontSize) || 1),
  });
  const card = new Element(), label = new Element('span');
  card.querySelector = selector => selector === 'span' ? label : null;
  const refs = { speechEnglishPane: pane, speechEnglishToggleButton: button, speechEnglishCard: card };
  if (dialog) {
    Object.assign(refs, {
      englishTranslationDialog: new Dialog(), englishTranslationDialogText: new Element('p'),
      confirmEnglishTranslationButton: new Element('button'), cancelEnglishTranslationButton: new Element('button'),
    });
  }
  const controller = createSpeechEnglishPaneController({
    refs,
    callbacks: {
      currentSessionIsSpeech: () => speech,
      currentItem: () => item,
      speechWordIndex: () => wordIndex,
      speechLineEnglish: () => lineEnglish,
      apiKeyPresent: () => key,
      aiProvider: () => provider,
      translateEnglish: (slug, progressId, provider) => {
        requests.push({ slug, progressId, provider });
        return new Promise((resolve, reject) => { finishTranslation = { resolve, reject }; });
      },
      getProgress: async () => ({ ...progress }),
      onItemUpdated: updated => { item = updated; },
      onLayoutChange: () => layoutChanges++,
    },
    windowRef,
  });
  controller.bindEvents();
  const flush = () => new Promise(resolve => setImmediate(resolve));
  return {
    controller, panel, pane, button, card, label, refs, requests, storage, progress, flush,
    pressE: () => controller.toggleVisibility({ fromKey: true }),
    releaseE(ms) { time += ms; windowRef.emit('keyup', 'e'); },
    get item() { return item; }, setItem(next) { item = next; },
    setProvider(value) { provider = value; },
    setSpeech(value) { speech = value; }, setWord(value) { wordIndex = value; }, setApiKey(value) { key = value; },
    setContentHeight(fn) { contentHeight = fn; },
    get layoutChanges() { return layoutChanges; },
    get finishTranslation() { return finishTranslation; },
    async runTimers() { const pending = [...timers.entries()]; timers.clear(); for (const [, cb] of pending) await cb(); },
    shown: () => pane.children.map(child => child.textContent),
  };
}

const SNIPPETS = [
  { start: 0, end: 3, text: 'One two' },
  { start: 3, end: 5.5, text: 'Three' },
  { start: 5.5, end: 8, text: 'Four' },
];
"""


class FrontendSpeechEnglishPaneTests(unittest.TestCase):
    def run_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the English pane")
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copytree(ROOT / "static" / "js", root / "static" / "js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_snippet_lookup_uses_last_start_at_or_before_time(self):
        self.run_script("""
          assert.equal(englishSnippetIndexAtTime(SNIPPETS, -1), -1);
          assert.equal(englishSnippetIndexAtTime(SNIPPETS, 0), 0);
          assert.equal(englishSnippetIndexAtTime(SNIPPETS, 4.9), 1);
          assert.equal(englishSnippetIndexAtTime(SNIPPETS, 99), 2);
          assert.equal(englishSnippetIndexAtTime([], 1), -1);
        """)

    def test_splits_the_column_and_follows_the_current_word(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS });
          h.controller.render();
          assert.equal(h.pane.hidden, false);
          assert.equal(h.panel.classList.contains('speech-english-split'), true);
          assert.equal(h.layoutChanges, 1);
          assert.equal(h.button.hidden, false); assert.equal(h.button.disabled, false);
          assert.equal(h.button.attributes['aria-pressed'], 'true');
          // Only the current sentence is shown; before the first word, the first one.
          assert.deepEqual(h.shown(), ['One two']);
          h.setWord(0); h.controller.sync(); assert.deepEqual(h.shown(), ['One two']);
          h.setWord(2); h.controller.sync(); assert.deepEqual(h.shown(), ['Three']);
          h.setWord(3); h.controller.sync(); assert.deepEqual(h.shown(), ['Four']);
          assert.equal(h.pane.scrollTop, 0); assert.equal(h.pane.lastBehavior, undefined);
          // Item replacements with the same English keep the rendered line.
          const line = h.pane.children[0];
          h.setItem({ ...h.item, lines: [{ ...h.item.lines[0] }] }); h.controller.render();
          assert.equal(h.pane.children[0], line); assert.deepEqual(h.shown(), ['Four']);
        """)

    def test_words_without_english_leave_the_pane_blank(self):
        self.run_script("""
          // Words start at 0, 2, 4, 6; nothing covers the word at 4.
          const h = setup({ snippets: [{ start: 0, end: 2.5, text: 'One two' }, { start: 6, end: 7, text: 'Four' }] });
          h.controller.render();
          h.setWord(1); h.controller.sync(); assert.deepEqual(h.shown(), ['One two']);
          h.setWord(2); h.controller.sync(); assert.deepEqual(h.shown(), ['']);
          h.setWord(3); h.controller.sync(); assert.deepEqual(h.shown(), ['Four']);
        """)

    def test_words_before_the_first_english_leave_the_pane_blank(self):
        self.run_script("""
          // Words start at 0, 2, 4, 6; the opening words (noise or untranslated) have no English.
          const h = setup({ snippets: [{ start: 4, end: 7, text: 'Three four' }] });
          h.controller.render();
          // Before playback reaches a word, the first sentence is shown.
          assert.deepEqual(h.shown(), ['Three four']);
          h.setWord(0); h.controller.sync(); assert.deepEqual(h.shown(), ['']);
          h.setWord(1); h.controller.sync(); assert.deepEqual(h.shown(), ['']);
          h.setWord(2); h.controller.sync(); assert.deepEqual(h.shown(), ['Three four']);
        """)

    def test_long_sentences_shrink_to_fit_without_scrolling(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS });
          // 'Three' overflows at full size and fits from 0.8em; 'Four' never fits.
          h.setContentHeight(scale => {
            const text = h.pane.children[0]?.textContent;
            if (text === 'Three') return scale > 0.8 ? 150 : 100;
            if (text === 'Four') return 500;
            return 100;
          });
          h.controller.render();
          assert.equal(h.pane.children[0].style.fontSize, '');
          h.setWord(2); h.controller.sync();
          assert.equal(h.pane.children[0].style.fontSize, '0.80em');
          h.setWord(3); h.controller.sync();
          assert.equal(h.pane.children[0].style.fontSize, '0.60em');
          // A short sentence goes back to full size.
          h.setWord(0); h.controller.sync();
          assert.equal(h.pane.children[0].style.fontSize, '');
        """)

    def test_toggle_hides_the_pane_and_is_remembered(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS });
          h.controller.render(); h.button.emit('click');
          assert.equal(h.pane.hidden, true);
          assert.equal(h.panel.classList.contains('speech-english-split'), false);
          assert.equal(h.button.attributes['aria-pressed'], 'false');
          assert.equal(h.button.title, 'Show English text (E)');
          assert.equal(h.storage.get('sprechly-speech-english-visible'), 'false');
          const again = setup({ snippets: SNIPPETS, stored: false }); again.controller.render();
          assert.equal(again.pane.hidden, true); assert.equal(again.button.disabled, false);
        """)

    def test_only_a_tap_saves_the_english_preference(self):
        self.run_script("""
          for (const stored of [false, true]) {
            for (const ms of [349, 350, 351]) {
              const h = setup({ snippets: SNIPPETS, stored });
              h.controller.render();
              assert.equal(h.pressE(), true);
              window.emit('keyup', 'ArrowRight');
              assert.equal(h.pane.hidden, stored, 'changes immediately');
              assert.equal(h.storage.get('sprechly-speech-english-visible'), String(stored));
              h.releaseE(ms);
              h.releaseE(900);
              const expected = ms < 350 ? !stored : stored;
              assert.equal(h.pane.hidden, !expected);
              assert.equal(h.storage.get('sprechly-speech-english-visible'), String(expected));
            }
          }
        """)

    def test_leaving_speech_or_losing_focus_cancels_the_peek(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS, stored: false });
          h.controller.render();
          h.pressE();
          h.setSpeech(false); h.controller.render();
          h.releaseE(900);
          h.setSpeech(true); h.controller.render();
          assert.equal(h.pane.hidden, true);
          h.pressE();
          window.emit('blur');
          assert.equal(h.pane.hidden, true);
          h.releaseE(100);
          assert.equal(h.storage.get('sprechly-speech-english-visible'), 'false');
        """)

    def test_switching_texts_or_clicking_the_button_ends_the_peek(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS, stored: false });
          h.controller.render();
          h.pressE();
          h.setItem({ ...h.item, slug: 'other' }); h.controller.render();
          assert.equal(h.pane.hidden, true);
          h.releaseE(100);
          h.pressE();
          h.button.emit('click');
          h.releaseE(900);
          assert.equal(h.pane.hidden, true);
          assert.equal(h.storage.get('sprechly-speech-english-visible'), 'false');
        """)

    def test_e_key_toggles_saved_english_but_never_starts_a_translation(self):
        self.run_script("""
          const h = setup({ snippets: SNIPPETS });
          h.controller.render();
          assert.equal(h.button.attributes['aria-keyshortcuts'], 'E');
          assert.equal(h.pressE(), true); h.releaseE(100);
          assert.equal(h.pane.hidden, true);
          assert.equal(h.storage.get('sprechly-speech-english-visible'), 'false');
          assert.equal(h.pressE(), true); h.releaseE(100);
          assert.equal(h.pane.hidden, false);
          const untranslated = setup(); untranslated.controller.render();
          assert.equal(untranslated.button.attributes['aria-keyshortcuts'], undefined);
          assert.equal(untranslated.pressE(), false); await untranslated.flush();
          assert.equal(untranslated.refs.englishTranslationDialog.open, false);
          assert.equal(untranslated.requests.length, 0);
          // Missing English is reported, so E can say how to make it.
          assert.equal(untranslated.controller.englishMissing(), true);
          assert.equal(h.controller.englishMissing(), false);
          h.setSpeech(false);
          assert.equal(h.pressE(), false);
          assert.equal(h.controller.englishMissing(), false, 'only a YouTube text in Speech mode');
        """)

    def test_button_is_hidden_outside_youtube_speech_and_greyed_out_without_api_key(self):
        self.run_script("""
          const h = setup({ apiKey: false });
          h.controller.render();
          assert.equal(h.card.hidden, false);
          assert.equal(h.button.hidden, false); assert.equal(h.button.disabled, true);
          assert.match(h.button.title, /Connect ChatGPT or allow your API key for AI features in Sprechly settings/);
          assert.equal(h.pane.hidden, true);
          h.button.emit('click'); await h.flush();
          assert.equal(h.refs.englishTranslationDialog.open, false); assert.equal(h.requests.length, 0);
          // Saved English still toggles without a key.
          const saved = setup({ snippets: SNIPPETS, apiKey: false }); saved.controller.render();
          assert.equal(saved.button.disabled, false); assert.equal(saved.pane.hidden, false);
          h.setItem({ source_type: 'speech', lines: [] }); h.controller.render();
          assert.equal(h.card.hidden, true);
          assert.equal(h.button.hidden, true);
          h.setItem(saved.item); h.setSpeech(false); h.controller.render();
          assert.equal(h.card.hidden, true);
          assert.equal(h.button.hidden, true); assert.equal(h.pane.hidden, true);
        """)

    def test_easy_german_episodes_can_be_translated(self):
        self.run_script("""
          const h = setup();
          h.setItem({ ...h.item, source_kind: 'easy_german_podcast', youtube_video_id: '' });
          h.controller.render();
          assert.equal(h.card.hidden, false); assert.equal(h.controller.englishMissing(), true);
          h.button.emit('click'); await h.flush();
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(h.requests[0].slug, 'demo');
          h.finishTranslation.resolve({ ...h.item, lines: [{ ...h.item.lines[0], english_snippets: SNIPPETS }] });
          await h.flush();
          assert.equal(h.pane.hidden, false); assert.deepEqual(h.shown(), ['One two']);
        """)

    def test_multi_line_texts_show_their_saved_line_english(self):
        self.run_script("""
          const lineEnglish = [
            { startWordIndex: 0, endWordIndex: 2, text: 'One two' },
            { startWordIndex: 2, endWordIndex: 3, text: '' },
            { startWordIndex: 3, endWordIndex: 5, text: 'Four five' },
          ];
          const h = setup({ lineEnglish });
          h.setItem({ slug: 'werden', source_type: 'manual', lines: [] });
          h.controller.render();
          assert.equal(h.button.hidden, false); assert.equal(h.button.disabled, false);
          assert.equal(h.button.title, 'Hide English text (E)');
          assert.equal(h.pane.hidden, false);
          assert.equal(h.panel.classList.contains('speech-english-split'), true);
          assert.deepEqual(h.shown(), ['One two']);
          h.setWord(1); h.controller.sync(); assert.deepEqual(h.shown(), ['One two']);
          h.setWord(2); h.controller.sync(); assert.deepEqual(h.shown(), ['']);
          h.setWord(4); h.controller.sync(); assert.deepEqual(h.shown(), ['Four five']);
          h.setWord(5); h.controller.sync(); assert.deepEqual(h.shown(), ['Four five']);
          // A same-length edit to a middle line's English still reaches the pane.
          lineEnglish[0] = { ...lineEnglish[0], text: 'One too' };
          h.setWord(0); h.controller.render(); assert.deepEqual(h.shown(), ['One too']);
          h.setWord(4); h.controller.sync(); assert.deepEqual(h.shown(), ['Four five']);
          // E and the button only show or hide it; nothing is ever translated.
          assert.equal(h.controller.toggleVisibility(), true); assert.equal(h.pane.hidden, true);
          assert.equal(h.controller.englishMissing(), false);
          h.button.emit('click'); await h.flush();
          assert.equal(h.pane.hidden, false); assert.equal(h.requests.length, 0);
          assert.equal(h.refs.englishTranslationDialog.open, false);
          // Texts without line English, with only one piece of English, or outside Speech mode get no button.
          const none = setup({ lineEnglish: lineEnglish.map(line => ({ ...line, text: '' })) });
          none.setItem({ slug: 'plain', lines: [] }); none.controller.render();
          assert.equal(none.button.hidden, true); assert.equal(none.pane.hidden, true);
          const single = setup({ lineEnglish: [lineEnglish[0]] });
          single.setItem({ slug: 'one', lines: [] }); single.controller.render();
          assert.equal(single.button.hidden, true);
          h.setSpeech(false); h.controller.render();
          assert.equal(h.button.hidden, true); assert.equal(h.pane.hidden, true);
        """)

    def test_long_lines_split_into_sentence_pairs(self):
        self.run_script("""
          assert.deepEqual(
            splitSentences('Im 20. Jahrhundert stieg sie, z. B. um 100.000 Menschen. Dr. Weber sagt: Ja! und dann? Gut.'),
            ['Im 20. Jahrhundert stieg sie, z. B. um 100.000 Menschen.', 'Dr. Weber sagt: Ja! und dann?', 'Gut.'],
          );
          assert.deepEqual(splitSentences('It rose, e.g. by Mr. Smith. Fine.'), ['It rose, e.g. by Mr. Smith.', 'Fine.']);
          const countWords = text => text.split(/\\s+/u).filter(Boolean).length;
          const long = word => `${word} ${'more '.repeat(40).trim()}.`;
          const longDe = word => `${word} ${'mehr '.repeat(40).trim()}.`;
          const german = `${longDe('Eins')} ${longDe('Vier')}`;
          const english = `${long('One')} ${long('Four')}`;
          assert.deepEqual(
            lineEnglishSegments({ german, english, startWordIndex: 10, endWordIndex: 92, countWords }),
            [
              { startWordIndex: 10, endWordIndex: 51, text: long('One') },
              { startWordIndex: 51, endWordIndex: 92, text: long('Four') },
            ],
          );
          const whole = (text, endWordIndex = 92) => [{ startWordIndex: 10, endWordIndex, text }];
          // Short English, unequal sentence counts or word counts that do not add up keep the line whole.
          assert.deepEqual(
            lineEnglishSegments({ german, english: 'One. Four.', startWordIndex: 10, endWordIndex: 92, countWords }),
            whole('One. Four.'),
          );
          const three = `${english} ${long('Six')}`;
          assert.deepEqual(
            lineEnglishSegments({ german, english: three, startWordIndex: 10, endWordIndex: 92, countWords }),
            whole(three),
          );
          assert.deepEqual(
            lineEnglishSegments({ german, english, startWordIndex: 10, endWordIndex: 93, countWords }),
            whole(english, 93),
          );
          // Sentences split differently in each language can match in count but not in length.
          const shifted = `Hi there. ${long('Four')} ${long('Five')}`;
          assert.deepEqual(
            lineEnglishSegments({
              german: `${longDe('Eins')} ${longDe('Vier')} Fünf.`, english: shifted,
              startWordIndex: 10, endWordIndex: 93, countWords,
            }),
            whole(shifted, 93),
          );
          // Very short pairs are not compared by length.
          const greeting = `Yes, of course. ${long('Four')}`;
          assert.deepEqual(
            lineEnglishSegments({ german: `Ja. ${longDe('Vier')}`, english: greeting, startWordIndex: 0, endWordIndex: 42, countWords }),
            [
              { startWordIndex: 0, endWordIndex: 1, text: 'Yes, of course.' },
              { startWordIndex: 1, endWordIndex: 42, text: long('Four') },
            ],
          );
        """)

    def test_english_too_long_to_fit_becomes_scrollable(self):
        self.run_script("""
          const lineEnglish = [
            { startWordIndex: 0, endWordIndex: 2, text: 'Short' },
            { startWordIndex: 2, endWordIndex: 4, text: 'Very long' },
          ];
          const h = setup({ lineEnglish });
          h.setItem({ slug: 'interview', lines: [] });
          h.setContentHeight(scale => (h.shown()[0] === 'Very long' ? 400 * scale : 100));
          h.controller.render();
          assert.equal(h.pane.classList.contains('is-scrollable'), false);
          h.setWord(2); h.controller.sync();
          assert.equal(h.pane.classList.contains('is-scrollable'), true);
          assert.equal(h.pane.children[0].style.fontSize, '0.60em');
          h.pane.scrollTop = 50;
          h.setWord(0); h.controller.sync();
          assert.equal(h.pane.classList.contains('is-scrollable'), false); assert.equal(h.pane.scrollTop, 0);
        """)

    def test_translation_asks_first_and_cancel_sends_nothing(self):
        self.run_script("""
          const h = setup();
          h.controller.render();
          assert.equal(h.button.disabled, false);
          assert.equal(h.button.title, 'Translate to English with ChatGPT');
          assert.equal(h.button.attributes['aria-pressed'], 'false');
          h.button.emit('click'); await h.flush();
          const dialog = h.refs.englishTranslationDialog;
          assert.equal(dialog.open, true);
          assert.match(h.refs.englishTranslationDialogText.textContent, /1,234 words.*ChatGPT plan.*usage limits/su);
          h.refs.cancelEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(dialog.open, false); assert.equal(h.requests.length, 0);
          // Closing with Escape also cancels.
          h.button.emit('click'); await h.flush(); dialog.close(); await h.flush();
          assert.equal(h.requests.length, 0);
          // Without dialog support it falls back to a browser confirm.
          const plain = setup({ dialog: false }); plain.controller.render();
          plain.button.emit('click'); await plain.flush(); assert.equal(plain.requests.length, 0);
        """)

    def test_translation_discloses_api_charges_and_requires_current_provider(self):
        self.run_script("""
          const h = setup();
          h.controller.render();
          h.button.emit('click'); await h.flush();
          h.setProvider("api_key");
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(h.requests.length, 0);
          h.controller.render();
          assert.match(h.button.title, /paid API key/);
          h.button.emit('click'); await h.flush();
          const text = h.refs.englishTranslationDialogText.textContent;
          assert.match(text, /1,234 words.*OpenAI bills each request.*API key/su);
          assert.doesNotMatch(text, /ChatGPT/);
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(h.requests.length, 1);
          // The server refuses the job if the provider changes after this confirmation.
          assert.equal(h.requests[0].provider, 'api_key');
        """)

    def test_confirmed_translation_shows_progress_then_the_english(self):
        self.run_script("""
          const h = setup({ stored: false });
          h.controller.render();
          h.button.emit('click'); await h.flush();
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(h.requests.length, 1); assert.equal(h.requests[0].slug, 'demo');
          assert.match(h.requests[0].progressId, /^english-demo-/u);
          // The pane shows progress even though English was hidden before.
          assert.equal(h.pane.hidden, false); assert.deepEqual(h.shown(), ['Translating to English…']);
          assert.equal(h.button.disabled, true);
          Object.assign(h.progress, { current: 40, total: 157 }); await h.runTimers();
          assert.deepEqual(h.shown(), ['Translating to English… 40 / 157']);
          assert.equal(h.button.title, 'Translating to English… 40 / 157');
          assert.equal(h.pressE(), false);
          h.finishTranslation.resolve({ ...h.item, lines: [{ ...h.item.lines[0], english_snippets: SNIPPETS }] });
          await h.flush();
          h.releaseE(900);
          assert.equal(h.pane.hidden, false, 'an ignored press cannot hide the completed translation');
          assert.equal(h.button.textContent, 'On');
          assert.deepEqual(h.shown(), ['One two']); assert.equal(h.button.disabled, false);
          assert.equal(h.button.attributes['aria-pressed'], 'true');
          assert.equal(h.storage.get('sprechly-speech-english-visible'), 'true');
          await h.runTimers(); assert.deepEqual(h.shown(), ['One two']);
        """)

    def test_other_texts_still_toggle_while_one_is_translating(self):
        self.run_script("""
          const h = setup();
          h.controller.render();
          h.button.emit('click'); await h.flush();
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          const translated = { ...h.item, slug: 'other', lines: [{ ...h.item.lines[0], english_snippets: SNIPPETS }] };
          h.setItem(translated); h.controller.render();
          assert.equal(h.button.disabled, false); assert.equal(h.pane.hidden, false);
          h.button.emit('click'); await h.flush();
          assert.equal(h.pane.hidden, true); assert.equal(h.storage.get('sprechly-speech-english-visible'), 'false');
          // A second untranslated text cannot start another translation meanwhile.
          h.setItem({ ...h.item, slug: 'third', lines: [{ ...h.item.lines[0], english_snippets: undefined }] });
          h.controller.render(); assert.equal(h.button.disabled, true);
          h.button.emit('click'); await h.flush();
          assert.equal(h.refs.englishTranslationDialog.open, false); assert.equal(h.requests.length, 1);
        """)

    def test_failed_translation_saves_nothing_and_can_be_retried(self):
        self.run_script("""
          const h = setup();
          h.controller.render();
          h.button.emit('click'); await h.flush();
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          h.finishTranslation.reject(new Error('OPENAI_API_KEY is not set.')); await h.flush();
          assert.equal(h.pane.hidden, true); assert.equal(h.button.disabled, false);
          assert.equal(h.button.title, 'OPENAI_API_KEY is not set. Click to try again.');
          h.button.emit('click'); await h.flush();
          h.refs.confirmEnglishTranslationButton.emit('click'); await h.flush();
          assert.equal(h.requests.length, 2);
        """)


if __name__ == "__main__":
    unittest.main()
