import calendar
import html
import json
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DICTIONARIES = sorted((ROOT / "static/js/i18n/german").glob("*.js"))
ATTRIBUTES = ("aria-label", "title", "placeholder", "alt", "aria-valuetext", "aria-description")
INLINE = set("a b br button code em i kbd mark small span strong svg".split())
VOID = set("area br col hr img input link meta path source track use".split())
WORD = re.compile(r"[^\W\d_]{2,}")
# What Chrome, Edge and Firefox say when a recording or the sound does not start.
BROWSER_MESSAGES = {
    "Permission denied", "Permission dismissed", "Permission denied by system", "Requested device not found",
    "Could not start audio source", "Could not start video source",
    "The request is not allowed by the user agent or the platform in the current context.",
    "The object can not be found here.",
    "play() failed because the user didn't interact with the document first. https://goo.gl/xdpnfi",
    "The play method is not allowed by the user agent or the platform in the current context, "
    "possibly because the user denied permission.",
    "Failed to load because no supported source was found.",
    "The media resource indicated by the src attribute or assigned media provider object was not suitable.",
    "Unable to decode audio data", "The buffer passed to decodeAudioData contains an unknown content type.",
}

# A small page that behaves like the browser's for what the page translator needs.
FAKE_PAGE = r"""
import assert from 'node:assert/strict';
import { createTranslator } from './static/js/i18n/translator.js';
import { createPageTranslator } from './static/js/i18n/page.js';

class Text {
  nodeType = 3;
  constructor(data) { this.data = data; }
  get textContent() { return this.data; }
}
class Element {
  nodeType = 1; childNodes = []; parentElement = null; isConnected = true; id = ''; className = '';
  constructor(tag, attributes, ...children) {
    this.tagName = tag.toUpperCase();
    this.attributes = { ...attributes };
    this.replaceChildren(...children);
  }
  get children() { return this.childNodes.filter(node => node.nodeType === 1); }
  get childElementCount() { return this.children.length; }
  get textContent() { return this.childNodes.map(node => node.textContent).join(''); }
  set textContent(text) { this.replaceChildren(text); }
  replaceChildren(...children) {
    this.childNodes = children.map(child => (typeof child === 'string' ? new Text(child) : child));
    for (const child of this.childNodes) child.parentElement = this;
  }
  getAttribute(name) { return this.attributes[name] ?? null; }
  setAttribute(name, value) { this.attributes[name] = value; }
  matches(selector) {
    return selector.split(', ').some(part => {
      const [, name, value] = /^\[([\w-]+)(?:=(\w+))?\]$/.exec(part) || [];
      return name ? name in this.attributes && (!value || this.attributes[name] === value) : this.tagName === part.toUpperCase();
    });
  }
  closest(selector) { return this.matches(selector) ? this : this.parentElement?.closest(selector) ?? null; }
}
const make = (tag, attributes, ...children) => new Element(tag, attributes, ...children);
let changed;
class Observer {
  constructor(listener) { changed = listener; }
  observe() {}
  takeRecords() {}
}
const translate = (dictionary, page) => {
  const translator = createTranslator(dictionary);
  const skip = 'textarea, [lang=de], [data-english-only]';
  createPageTranslator({ translator, skip, root: { documentElement: page }, Observer }).start();
  return translator;
};
"""


class PageTexts(HTMLParser):
    """The texts of index.html the way the page translator reads them."""

    def __init__(self):
        super().__init__()
        self.stack = [{"tag": "", "skip": False, "nodes": []}]
        self.elements = []
        self.attributes = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        parent = self.stack[-1]
        if not parent["skip"] and "data-english-only" not in attrs:
            self.attributes += [attrs[name] for name in ATTRIBUTES if attrs.get(name)]
        element = {"tag": tag, "nodes": [], "skip": (
            parent["skip"] or tag in ("script", "style", "code") or attrs.get("lang") in ("de", "en") or "data-english-only" in attrs
        )}
        if tag == "html":
            element["skip"] = False
        parent["nodes"].append(element)
        element["parent"] = parent
        if tag not in VOID:
            self.stack.append(element)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag not in VOID:
            element = self.stack.pop()
            assert element["tag"] == tag, f"</{tag}> closes <{element['tag']}>"
            if not element["skip"]:
                self.elements.append(element)

    def handle_data(self, data):
        self.stack[-1]["nodes"].append(data)

    @staticmethod
    def text(element):
        return " ".join("".join(
            node if isinstance(node, str) else PageTexts.text(node) for node in element["nodes"]).split())

    def wanted(self):
        result = [{"markup": [], "texts": [text]} for text in self.attributes]
        for element in self.elements:
            texts = [" ".join(node.split()) for node in element["nodes"] if isinstance(node, str) and node.strip()]
            if not texts:
                continue
            # A sentence that is translated as a whole brings the texts of its links and keys along.
            sentences = [self.sentence(part) for part in (element, element["parent"])]
            result.append({"markup": [sentence for sentence in sentences if sentence], "texts": texts})
        return result

    @staticmethod
    def sentence(element):
        children = [node for node in element["nodes"] if not isinstance(node, str)]
        if not children or any(child["tag"] not in INLINE for child in children):
            return ""
        numbers = iter(range(len(children)))
        return " ".join("".join(
            node if isinstance(node, str) else PageTexts.mark(node, next(numbers)) for node in element["nodes"]).split())

    @staticmethod
    def mark(child, number):
        text = PageTexts.text(child)
        nested = any(not isinstance(node, str) for node in child["nodes"])
        return f"<{number}/>" if nested or not text else f"<{number}>{text}</{number}>"


@unittest.skipUnless(shutil.which("node"), "Node is required for the German interface")
class FrontendGermanUiTests(unittest.TestCase):
    maxDiff = None

    def run_node(self, script, data=None):
        result = subprocess.run(["node", "--no-warnings", "--input-type=module", "-e", script], cwd=ROOT,
                                input=json.dumps(data), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def dictionaries(self):
        names = [path.stem for path in DICTIONARIES]
        return self.run_node(f"""
          const texts = {{}};
          for (const name of {json.dumps(names)}) texts[name] = (await import(`./static/js/i18n/german/${{name}}.js`)).default;
          console.log(JSON.stringify(texts));
        """)

    def test_every_text_of_the_page_has_a_german_version(self):
        page = PageTexts()
        page.feed((ROOT / "index.html").read_text(encoding="utf-8"))
        missing = self.run_node("""
          import { readFileSync } from 'node:fs';
          globalThis.document = { documentElement: { dataset: { uiLanguage: 'de' } } };
          const { translator } = await import('./static/js/i18n/text.js');
          const known = text => !/\\p{L}{2,}/u.test(text) || translator.translate(text) !== null;
          console.log(JSON.stringify(JSON.parse(readFileSync(0, 'utf8')).filter(({ markup, texts }) =>
            !markup.some(known) && !texts.every(known)).map(({ markup, texts }) => markup[0] || texts.join(' | '))));
        """, page.wanted())
        self.assertEqual(missing, [])

    def test_german_texts_use_swiss_spelling_and_keep_every_part(self):
        seen = {}
        for name, texts in self.dictionaries().items():
            for english, german in texts.items():
                with self.subTest(english=english):
                    self.assertNotIn(english, seen, f"also in {seen.get(english)}.js")
                    seen[english] = name
                    self.assertTrue(german.strip())
                    self.assertNotRegex(german, "[ß—–→;\"“”„]")
                    self.assertEqual(english, " ".join(english.split()))
                    parts = [set(re.findall(r"\{(\w+)", text)) for text in (german, english)]
                    self.assertLessEqual(parts[0], parts[1])
                    tags = [sorted(re.findall(r"<\d+/?>", text)) for text in (german, english)]
                    self.assertEqual(tags[0], tags[1])

    def test_a_german_text_is_never_translated_again(self):
        texts = {english: german for part in self.dictionaries().values() for english, german in part.items()}
        twice = {german: texts[german] for german in texts.values() if texts.get(german, german) != german}
        self.assertEqual(twice, {})

    # Whoever changes an English text finds out here that its German one no longer applies.
    def test_every_english_text_still_exists_in_the_app(self):
        files = [ROOT / "index.html", ROOT / "server.py", *(ROOT / "sprechly").rglob("*.py")]
        files += [path for path in (ROOT / "static/js").rglob("*.js") if "i18n/german" not in path.as_posix()]
        source = html.unescape("\n".join(path.read_text(encoding="utf-8") for path in files))
        source = re.sub(r"[\"'`]\s*\+?\s*f?[\"'`]", "", source).replace("\\'", "'")
        for name, value in re.findall(r'^(?:export const )?([A-Z_]{4,}) = "([^"\n]+)"', source, re.MULTILINE):
            source = source.replace(f"{{{name}}}", value)
        # Once with the tags, for the texts in attributes, and once without, for sentences with a link inside.
        months = " ".join([*calendar.month_name, *calendar.month_abbr])
        source = f"{source} {re.sub(r'</?[a-z][^<>]*>', ' ', source)} {months}"

        def words_of(text):
            # Without a last "s", because the code often adds it only for more than one.
            return [word.removesuffix("s") for word in re.findall(r"\w+(?:['’]\w+)*", text)]

        source_words = words_of(source.casefold())
        source = f" {' '.join(source_words)} "
        places = {}
        for place, word in enumerate(source_words):
            places.setdefault(word, []).append(place)

        def exists(piece):
            words = words_of(piece.casefold())
            length = max(1, (len(words) + 1) // 2)
            if any(f" {' '.join(words[start:start + length])} " in source for start in range(len(words) - length + 1)):
                return True
            # The code puts some texts together, such as "Recorded 1 line": then all words are close to each other.
            rarest = min(words, key=lambda word: len(places.get(word, ())))
            return any(set(words) <= set(source_words[max(0, place - 60):place + 60]) for place in places.get(rarest, ()))

        gone = [f"{name}.js: {english}" for name, texts in self.dictionaries().items() for english in texts
                if english not in BROWSER_MESSAGES and not all(
                    exists(piece) for piece in re.split(r"\{\w+\}|<\d+/?>|</\d+>|(?<=[.!?…]) ", english) if WORD.search(piece))]
        self.assertEqual(gone, [])

    def test_numbers_names_parts_and_sentences_are_found(self):
        self.run_node("""
          import assert from 'node:assert/strict';
          import { createTranslator } from './static/js/i18n/translator.js';
          const { missing, report, translate, translateLines } = createTranslator({
            Words: 'Wörter', 'Try again': 'Nochmal versuchen', 'Try again.': 'Versuch es nochmal.',
            'Could not load stats.': 'Das hat nicht geklappt.', '{n} words': '{n} Wörter', '1 word': '1 Wort',
            'Delete {title}': '«{title}» löschen', 'Open {section:t}': 'x', '{day} • {n} words': '{day:t}: {n} Wörter',
            Monday: 'Montag', 'Press <0>E</0> to stop.': 'Mit <0>E</0> hörst du auf.',
            'No answer. Wait a moment.': 'Keine Antwort. Warte kurz.',
          });
          assert.equal(translate('  Words\\n '), 'Wörter');
          assert.equal(translate('1 word'), '1 Wort');
          assert.equal(translate('1,204 words'), '1,204 Wörter');
          assert.equal(translate('Monday • 3 words'), 'Montag: 3 Wörter');
          assert.equal(translate('Delete Words'), '«Words» löschen');
          assert.equal(translate('Words · 3 words'), 'Wörter · 3 Wörter');
          assert.equal(translate('Could not load stats. Try again.'), 'Das hat nicht geklappt. Versuch es nochmal.');
          assert.equal(translate('Could not load stats'), 'Das hat nicht geklappt');
          assert.equal(translate('Could not load stats. No answer. Wait a moment. Try again.'),
            'Das hat nicht geklappt. Keine Antwort. Warte kurz. Versuch es nochmal.');
          assert.equal(translate('No answer. Wait a moment. Mein Text.'), null);
          assert.equal(translate('Press <0>E</0> to stop.'), 'Mit <0>E</0> hörst du auf.');
          assert.equal(translateLines('Words\\nMein Text'), 'Wörter\\nMein Text');
          for (const text of ['Mein Text', 'Words and more', 'Mein Text · Words', '12', '']) assert.equal(translate(text), null);
          report('Mein Text', 'title');
          report('Wörter', 'title');
          report('lea@example.com', 'title');
          assert.deepEqual([...missing], ['title: Mein Text']);
        """)

    def test_the_status_line_keeps_a_title_and_replaces_unknown_errors(self):
        app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
        function = app[app.index("function renderHeaderStatus()"):app.index("function setRecordingStatus(")]
        self.run_node(function + """
          import assert from 'node:assert/strict';
          globalThis.document = { documentElement: { dataset: { uiLanguage: 'de' } } };
          const { uiError, uiText } = await import('./static/js/i18n/text.js');
          const warnings = [];
          console.warn = text => warnings.push(text);
          var practiceTitle = { dataset: {} }, state, speech, lines = [1];
          var currentPracticeTitle = () => 'Conversation', currentLines = () => lines, currentSessionIsSpeech = () => speech;
          const shown = (isSpeech, statusPhase, statusDetail, statusRecording = '') => {
            speech = isSpeech;
            state = { statusPhase, statusDetail, statusRecording };
            renderHeaderStatus();
            return practiceTitle.textContent;
          };
          assert.equal(shown(true, 'Conversation', ''), 'Conversation');
          assert.equal(shown(false, 'Conversation', ''), 'Conversation');
          assert.equal(shown(false, 'Paused', ''), `Conversation • ${uiText('Paused')}`);
          assert.equal(shown(true, 'Playback failed', 'Unable to decode audio data'),
            `${uiText('Playback failed')} • ${uiText('Unable to decode audio data')}`);
          assert.deepEqual(warnings, []);
          assert.equal(shown(true, 'Playback failed', 'E_UNSUPPORTED: demuxer'),
            `${uiText('Playback failed')} • ${uiText('Something went wrong. Try again.')}`);
          assert.deepEqual(warnings, ['E_UNSUPPORTED: demuxer']);
          for (const text of ['Playback failed', 'Paused', 'Unable to decode audio data']) assert.notEqual(uiText(text), text);
        """)

    def test_only_the_words_of_the_app_are_translated(self):
        self.run_node(FAKE_PAGE + """
          const link = make('a', {}, 'Settings');
          const card = make('p', { lang: 'de', title: 'Save' }, 'Settings');
          const word = make('p', { lang: 'de', title: 'Save' }, 'Save');
          const field = make('textarea', { placeholder: 'Save' }, 'Settings');
          const hidden = make('p', { 'data-english-only': '' }, 'Save');
          const page = make('html', {}, make('button', { 'aria-label': 'Save' }, ' Save '),
            make('p', {}, 'Open ', link, ' first.'), card, word, field, hidden);
          const { missing } = translate({
            Save: 'Speichern', Settings: 'Einstellungen', 'Open <0>Settings</0> first.': 'Zuerst die <0>Einstellungen</0> öffnen.',
          }, page);
          const [button, sentence] = page.children;
          assert.equal(button.textContent, ' Speichern ');
          assert.equal(button.getAttribute('aria-label'), 'Speichern');
          assert.equal(sentence.textContent, 'Zuerst die Einstellungen öffnen.');
          assert.equal(sentence.children[0], link);
          assert.deepEqual([card.textContent, card.getAttribute('title')], ['Settings', 'Speichern']);
          assert.deepEqual([field.textContent, field.getAttribute('placeholder')], ['Settings', 'Speichern']);
          // This tooltip only repeats what the learner wrote.
          assert.deepEqual([word.textContent, word.getAttribute('title')], ['Save', 'Save']);
          assert.equal(hidden.textContent, 'Save');
          assert.deepEqual([...missing], []);

          // Later changes, as the browser reports them.
          const added = make('p', {}, 'Save');
          const part = make('span', {}, 'Save');
          page.replaceChildren(...page.childNodes, added);
          card.replaceChildren(part);
          button.setAttribute('aria-label', 'Settings');
          link.childNodes[0].data = 'Save';
          changed([
            { type: 'childList', target: page, addedNodes: [added] },
            { type: 'childList', target: card, addedNodes: [part] },
            { type: 'attributes', target: button, attributeName: 'aria-label' },
            { type: 'characterData', target: link.childNodes[0], addedNodes: [] },
          ]);
          assert.equal(added.textContent, 'Speichern');
          assert.equal(part.textContent, 'Save');
          assert.equal(button.getAttribute('aria-label'), 'Einstellungen');
          assert.equal(link.textContent, 'Speichern');
        """)

    def test_the_saved_choice_or_the_browser_decides_the_language(self):
        head = re.search(r"<script>(.*?)</script>", (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[1]
        self.run_node("""
          import assert from 'node:assert/strict';
          import { readFileSync } from 'node:fs';
          import vm from 'node:vm';
          import { bindLanguageSelect, UI_LANGUAGE_STORAGE_KEY } from './static/js/i18n/language.js';
          const head = JSON.parse(readFileSync(0, 'utf8'));
          const load = (saved, language, broken = false) => {
            const documentElement = { lang: 'en', dataset: {}, style: { setProperty() {} }, setAttribute() {} };
            const localStorage = { getItem: key => {
              if (broken) throw Error('blocked');
              return key === UI_LANGUAGE_STORAGE_KEY ? saved : null;
            } };
            vm.runInNewContext(head, { document: { documentElement }, window: { localStorage, navigator: { language }, innerWidth: 900 } });
            return [documentElement.lang, documentElement.dataset.uiLanguage ?? 'en'];
          };
          assert.deepEqual(load(null, 'de-CH'), ['de-CH', 'de']);
          assert.deepEqual(load(null, 'fr-CH'), ['en', 'en']);
          assert.deepEqual(load('en', 'de-CH'), ['en', 'en']);
          assert.deepEqual(load('de', 'en-US'), ['de-CH', 'de']);
          assert.deepEqual(load(null, 'de', true), ['de-CH', 'de']);

          const steps = [];
          const select = { addEventListener: (_name, listener) => { select.change = listener; } };
          globalThis.document = { documentElement: { dataset: {} } };
          bindLanguageSelect(select, {
            storage: { setItem: (key, value) => steps.push([key, value]) }, page: { reload: () => steps.push('reload') },
          });
          assert.equal(select.value, 'en');
          select.value = 'de';
          select.change();
          assert.deepEqual(steps, [[UI_LANGUAGE_STORAGE_KEY, 'de'], 'reload']);
        """, head)

    def test_ai_explains_in_german_and_the_card_keeps_its_english_headings(self):
        self.run_node("""
          import assert from 'node:assert/strict';
          globalThis.document = { documentElement: { dataset: { uiLanguage: 'de' } } };
          const { buildSpeechMeaningPrompt, shownMeaning } = await import('./static/js/speech/meanings.js');
          const { buildSentenceNotesPrompt } = await import('./static/js/practice/notes.js');
          const { buildTagebuchPrompt } = await import('./static/js/tagebuch/journal.js');
          const prompt = buildSpeechMeaningPrompt({ word: 'Regen', context: 'Der Regen hört auf.' });
          for (const part of ['**Dictionary form:**', '## Meaning in this sentence', 'simple German']) assert.ok(prompt.includes(part), part);
          assert.ok(!/Sentence translation|English meaning|English translation/.test(prompt));
          assert.match(buildSentenceNotesPrompt('Es regnet.'), /simple German/);
          assert.match(buildTagebuchPrompt('Es regnet.'), /one line in simple German/);

          const meaning = ['**Dictionary form:** der Regen', '', '## Sentence translation', 'The rain stops.', '',
            '## Meaning in this sentence', 'Wasser vom Himmel.', '', '## Examples', '1. **Examples**'].join('\\n');
          const { localMeaningHeadings } = await import('./static/js/i18n/meaning.js');
          assert.equal(localMeaningHeadings('# Vocabulary card: der Regen\\n**German sentence:** Es regnet.'),
            '# Karte: der Regen\\n**Deutscher Satz:** Es regnet.');
          assert.equal(localMeaningHeadings('## Examples: ##\\n### Synonyms\\n# 1 #'), '## Beispiele: ##\\n### Ähnliche Wörter\\n# 1 #');
          const begun = performance.now();
          localMeaningHeadings(`## Meaning${' '.repeat(450)}x`);
          assert.ok(performance.now() - begun < 1000, 'A long gap in a heading must not stop the page.');
          const shown = shownMeaning(meaning);
          assert.ok(!/Dictionary|Sentence|The rain/.test(shown), shown);
          assert.match(shown, /1\\. \\*\\*Examples\\*\\*$/);
        """)

    def test_built_in_topics_are_shown_in_german_and_saved_as_they_were(self):
        original = self.run_node("console.log(JSON.stringify((await import('./static/js/tagebuch/topics.js')).TOPICS));")
        self.run_node("""
          import assert from 'node:assert/strict';
          import { readFileSync } from 'node:fs';
          const original = JSON.parse(readFileSync(0, 'utf8'));
          globalThis.document = { documentElement: { dataset: { uiLanguage: 'de' } } };
          const { localTopic, storedTopic, TOPICS } = await import('./static/js/tagebuch/topics.js');
          assert.deepEqual(TOPICS.map(storedTopic), original);
          assert.deepEqual(TOPICS.map(topic => storedTopic({ ...topic })), original);
          const names = topics => new Set(topics.flatMap(topic => [topic.title, ...topic.tags]));
          assert.equal(names(TOPICS).size, names(original).size);
          TOPICS.forEach((topic, index) => {
            assert.notEqual(topic.title, original[index].title);
            assert.ok(!topic.task.includes('ß'));
          });
          const own = { title: 'Ein nasser Tag', task: 'Erzähl vom Regen auf der Straße.', level: 'A2', tags: ['Travel', 'Wetter'], english: 'x' };
          const shown = localTopic(own);
          assert.deepEqual([shown.title, shown.task, shown.tags[1]], [own.title, own.task, 'Wetter']);
          assert.notEqual(shown.tags[0], 'Travel');
          assert.equal(storedTopic(shown), own);
          assert.deepEqual(storedTopic({ ...shown }), own);
        """, original)


if __name__ == "__main__":
    unittest.main()
