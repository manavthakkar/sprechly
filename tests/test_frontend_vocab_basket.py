import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';

globalThis.HTMLElement = class HTMLElement {};
globalThis.HTMLButtonElement = class HTMLButtonElement extends HTMLElement {};
globalThis.HTMLInputElement = class HTMLInputElement extends HTMLElement {};
globalThis.Element = HTMLElement;

class FakeElement extends HTMLElement {
  constructor(tag = 'div') {
    super();
    this.tagName = tag; this.value = ''; this.hidden = false; this.disabled = false;
    this.textContent = ''; this.title = ''; this.attributes = {}; this.dataset = {}; this.children = [];
    this.classList = { toggle() {} }; this.focusCount = 0; this.events = new Map(); this.parent = null;
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  focus() { this.focusCount += 1; }
  append(...children) { for (const child of children) { child.parent = this; this.children.push(child); } }
  replaceChildren(...children) { this.children = []; this.append(...children); }
  addEventListener(name, callback) { this.events.set(name, callback); }
  closest(selector) {
    const attribute = selector.match(/^\\[data-([a-z-]+)\\]$/)?.[1];
    const key = attribute?.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
    for (let node = this; node; node = node.parent) {
      if (key && node.dataset[key] !== undefined) return node;
    }
    return null;
  }
}
class FakeButton extends HTMLButtonElement {
  constructor() {
    super();
    this.hidden = false; this.disabled = false; this.textContent = ''; this.title = '';
    this.attributes = {}; this.classList = { toggle() {} };
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
}
const windowRef = {
  HTMLElement, Element: HTMLElement,
  document: { createElement: tag => new FakeElement(tag) },
  requestAnimationFrame: callback => callback(),
};
"""


class FrontendVocabBasketTests(unittest.TestCase):
    def run_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the vocabulary basket")
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copytree(ROOT / "static" / "js", root / "static" / "js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_basket_form_saves_words_and_clears_for_the_next(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          let stored = [];
          const saved = [];
          let failNext = false;
          const api = {
            async getVocabBasket() { return { items: stored }; },
            async addVocabBasketItems(words, sentence) {
              if (failNext) throw new Error('Disk full.');
              saved.push({ words, sentence });
              const fresh = words.filter(word => !stored.some(item => item.word === word));
              // Like the server: a sentence given for a word already there replaces its own.
              stored = stored.map(item => (sentence && words.includes(item.word) ? { ...item, sentence } : item));
              stored = [...fresh.map(word => ({ id: `n-${word}`, word, sentence })), ...stored];
              return { items: stored, added: fresh.length };
            },
            async deleteVocabBasketItems() { throw new Error('Offline.'); },
          };
          const refs = {
            vocabBasketList: new FakeElement('ul'), vocabBasketDialogStatus: new FakeElement('p'),
            vocabBasketAddForm: new FakeElement('form'), vocabBasketWordInput: new FakeElement('input'),
            vocabBasketSentenceInput: new FakeElement('input'), vocabBasketAddButton: new FakeElement('button'),
          };
          const timers = new Map();
          let lastTimer = 0;
          const timedWindow = {
            ...windowRef,
            setTimeout(run, ms) { timers.set(++lastTimer, { run, ms }); return lastTimer; },
            clearTimeout(id) { timers.delete(id); },
          };
          const basket = createVocabBasketController({ api, refs, windowRef: timedWindow });
          basket.bindEvents();
          await basket.load();
          let prevented = 0;
          const submit = async () => {
            refs.vocabBasketAddForm.events.get('submit')({ preventDefault() { prevented += 1; } });
            await new Promise(resolve => setImmediate(resolve));
          };

          await submit();
          assert.equal(prevented, 1);
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Enter at least one German word.');
          assert.equal(saved.length, 0);

          // A failure keeps what was typed.
          refs.vocabBasketWordInput.value = 'priorisieren';
          refs.vocabBasketSentenceInput.value = '  das müssen wir   priorisieren ';
          failNext = true;
          await submit();
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Disk full.');
          assert.equal(timers.size, 0);
          assert.equal(refs.vocabBasketWordInput.value, 'priorisieren');
          assert.equal(refs.vocabBasketAddButton.disabled, false);

          failNext = false;
          await submit();
          assert.deepEqual(saved, [{ words: ['priorisieren'], sentence: 'das müssen wir priorisieren' }]);
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Saved "priorisieren" to the basket.');
          assert.equal(refs.vocabBasketWordInput.value, '');
          assert.equal(refs.vocabBasketSentenceInput.value, '');
          assert.deepEqual(basket.items().map(item => item.word), ['priorisieren']);

          // Typing clears the message; several words grey out and drop the sentence.
          refs.vocabBasketWordInput.value = 'Feierabend, priorisieren';
          refs.vocabBasketWordInput.events.get('input')();
          assert.equal(refs.vocabBasketDialogStatus.hidden, true);
          assert.equal(refs.vocabBasketSentenceInput.disabled, true);
          refs.vocabBasketSentenceInput.value = 'ignored';
          await submit();
          assert.deepEqual(saved.at(-1), { words: ['Feierabend', 'priorisieren'], sentence: '' });
          // The greyed-out sentence was not sent, and the message says so.
          assert.equal(refs.vocabBasketDialogStatus.textContent,
            'Saved 1 of 2 words to the basket; 1 were already there. '
            + 'The sentence was left out: it only goes with a single word.');
          // It is the only sign of the dropped sentence, so it does not time out.
          assert.equal(timers.size, 0);
          assert.equal(refs.vocabBasketSentenceInput.disabled, false);
          assert.equal(refs.vocabBasketSentenceInput.value, '');

          // A new sentence for a word already there is reported as an update.
          const type = value => {
            refs.vocabBasketWordInput.value = value;
            refs.vocabBasketWordInput.events.get('input')();
          };
          type('Feierabend');
          refs.vocabBasketSentenceInput.value = 'Schönen Feierabend!';
          await submit();
          assert.equal(refs.vocabBasketDialogStatus.textContent,
            '"Feierabend" was already in the basket; updated its sentence.');
          type('Feierabend');
          refs.vocabBasketSentenceInput.value = 'Schönen Feierabend!';
          await submit();
          assert.equal(refs.vocabBasketDialogStatus.textContent, '"Feierabend" is already in the basket.');
          // Only the latest saved message has a timer, and it goes away by itself.
          assert.deepEqual([...timers.values()].map(timer => timer.ms), [2000]);
          [...timers.values()][0].run();
          assert.equal(refs.vocabBasketDialogStatus.hidden, true);

          // The sentence follows edits to its word, but not a switch to another word
          // made while it was greyed out.
          type('Haus');
          refs.vocabBasketSentenceInput.value = 'Das Haus ist alt.';
          type('Hause');
          assert.equal(refs.vocabBasketSentenceInput.value, 'Das Haus ist alt.');
          type('Hause, Baum');
          type('Hause');
          assert.equal(refs.vocabBasketSentenceInput.value, 'Das Haus ist alt.');
          type('Hause, Baum');
          type('Baum');
          assert.equal(refs.vocabBasketSentenceInput.value, '');

          // Text typed while a save runs is kept.
          type('Tisch');
          const saving = submit();
          type('Tisch, Stuhl');
          await saving;
          assert.equal(refs.vocabBasketWordInput.value, 'Tisch, Stuhl');
          type('Baum');

          // Typing clears only the form's own messages, not other errors.
          assert.equal(await basket.remove('n-Feierabend'), false);
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Offline.');
          type('Baume');
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Offline.');
          assert.equal(refs.vocabBasketDialogStatus.hidden, false);
        """)

    def test_a_save_waits_for_the_opening_load_before_comparing_sentences(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          let releaseLoad;
          const api = {
            getVocabBasket: () => new Promise(resolve => {
              releaseLoad = () => resolve({ items: [{ id: 'b1', word: 'Termin', sentence: 'Alt.' }] });
            }),
            async addVocabBasketItems(words, sentence) {
              return { items: [{ id: 'b1', word: 'Termin', sentence }], added: 0 };
            },
          };
          const refs = {
            vocabBasketDialogStatus: new FakeElement('p'), vocabBasketAddForm: new FakeElement('form'),
            vocabBasketWordInput: new FakeElement('input'), vocabBasketSentenceInput: new FakeElement('input'),
          };
          const basket = createVocabBasketController({ api, refs, windowRef });
          basket.bindEvents();
          void basket.load();
          refs.vocabBasketWordInput.value = 'Termin';
          refs.vocabBasketSentenceInput.value = 'Neu.';
          const saved = basket.submitAddForm();
          await new Promise(resolve => setImmediate(resolve));
          releaseLoad();
          await saved;
          assert.equal(refs.vocabBasketDialogStatus.textContent,
            '"Termin" was already in the basket; updated its sentence.');
        """)

    def test_card_created_from_a_basket_item_removes_it(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const carded = [], savedCards = [];
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) { savedCards.push(payload); return { card: { key: 'k1', word: payload.word } }; },
              async getVocabDeck() { return { cards: [], summary: {} }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} },
            onBasketItemsCarded: ids => { carded.push(...ids); },
          });

          const termin = { id: 'b1', word: 'Termin', sentence: 'Der Termin ist morgen.' };
          controller.openAddVocabDialog({ basketItems: [termin] });
          assert.equal(refs.addVocabWordInput.value, 'Termin');
          assert.equal(refs.addVocabSentenceInput.value, 'Der Termin ist morgen.');
          assert.equal(refs.addVocabMeaningInput.focusCount, 1);

          assert.equal(controller.openAddVocabDialog({ basketItems: [termin] }), true);
          refs.addVocabMeaningInput.value = '**appointment**';
          await controller.submitAddVocabCard();
          assert.equal(savedCards[0].context, 'Der Termin ist morgen.');
          assert.deepEqual(carded, ['b1']);

          // A word changed to something else leaves its basket item alone.
          controller.openAddVocabDialog({ basketItems: [{ id: 'b9', word: 'Haus', sentence: '' }] });
          refs.addVocabWordInput.value = 'Baum';
          refs.addVocabMeaningInput.value = '**tree**';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1']);

          // A card made from the + button alone touches no basket item.
          controller.openAddVocabDialog();
          refs.addVocabWordInput.value = 'Haus';
          refs.addVocabMeaningInput.value = '**house**';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1']);
        """)

    def test_several_basket_words_become_cards_together_with_their_own_sentences(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers, buildManualVocabPrompt } =
            await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabCopyPromptButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const carded = [], savedCards = [], copied = [];
          let failOn = '';
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) {
                if (payload.word === failOn) throw new Error('Disk full.');
                savedCards.push(payload);
                return { card: { key: payload.word, word: payload.word } };
              },
              async getVocabDeck() { return { cards: [], summary: {} }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} },
            writeClipboardText: async text => copied.push(text),
            onBasketItemsCarded: ids => { carded.push(...ids); },
          });

          controller.openAddVocabDialog({ basketItems: [
            { id: 'b1', word: 'Termin', sentence: 'Der Termin ist morgen.' },
            { id: 'b2', word: 'Feierabend', sentence: '' },
            { id: 'b3', word: 'priorisieren', sentence: 'Das müssen wir priorisieren.' },
          ] });
          assert.equal(refs.addVocabWordInput.value, 'Termin, Feierabend, priorisieren');
          assert.equal(refs.addVocabSentenceInput.value, '');

          await controller.copyAddVocabPrompt();
          assert.match(copied[0], /Create exactly 3 vocabulary card/);
          assert.match(copied[0], /use exactly that sentence/);
          assert.match(copied[0], /1\\. "Termin" \\(sentence: "Der Termin ist morgen\\."\\)/);
          assert.match(copied[0], /\\n2\\. "Feierabend"\\n/);
          assert.match(copied[0], /3\\. "priorisieren" \\(sentence: "Das müssen wir priorisieren\\."\\)/);
          assert.doesNotMatch(buildManualVocabPrompt('a, b'), /use exactly that sentence/);

          const section = (word, example, meaning) =>
            [`# Vocabulary card: ${word}`, '## Example sentence', example, '## Meaning', meaning].join('\\n');
          refs.addVocabMeaningInput.value = [
            section('Termin', 'Ich habe einen Termin.', 'appointment'),
            section('Feierabend', 'Schönen Feierabend!', 'end of the working day'),
            section('priorisieren', 'Wir priorisieren das.', 'to prioritise'),
          ].join('\\n\\n');

          // The second card fails: the first item leaves the basket, the rest stay in the dialog.
          failOn = 'Feierabend';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1']);
          assert.equal(savedCards[0].context, 'Der Termin ist morgen.');
          assert.equal(refs.addVocabWordInput.value, 'Feierabend, priorisieren');
          assert.match(refs.addVocabDialogStatus.textContent, /Saved 1 of 3/);

          // Down to one word: its saved sentence comes back into the sentence field.
          failOn = 'priorisieren';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1', 'b2']);
          assert.equal(refs.addVocabWordInput.value, 'priorisieren');
          assert.equal(refs.addVocabSentenceInput.value, 'Das müssen wir priorisieren.');

          failOn = '';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1', 'b2', 'b3']);
          // A word without a saved sentence keeps the AI example; one with a sentence keeps its own.
          assert.deepEqual(savedCards.map(card => card.context),
            ['Der Termin ist morgen.', 'Schönen Feierabend!', 'Das müssen wir priorisieren.']);
          assert.equal(state.vocabDeck.addDialog.open, false);
        """)

    def test_basket_lists_counts_removes_and_opens_items_as_cards(self):
        self.run_script("""
          const { createVocabBasketController, vocabBasketButtonLabel } = await import('./static/js/vocab/basket.js');
          let stored = [
            { id: 'b2', word: 'Feierabend', sentence: '', created_at: '' },
            { id: 'b1', word: 'Termin', sentence: 'Der Termin ist morgen.', created_at: '' },
            { id: '', word: 'invalid' },
          ];
          const calls = [];
          const api = {
            async getVocabBasket() { return { items: stored }; },
            async addVocabBasketItems(words, sentence, ...rest) {
              calls.push(['add', words, sentence, ...rest]);
              stored = [...words.map((word, index) => ({ id: `n${index}`, word, sentence })), ...stored];
              return { items: stored, added: words.length };
            },
            async deleteVocabBasketItems(ids) {
              calls.push(['delete', ids]);
              stored = stored.filter(item => !ids.includes(item.id));
              return { items: stored, deleted: ids.length };
            },
          };
          const refs = {
            vocabBasketButton: new FakeElement('button'), vocabBasketCount: new FakeElement('span'),
            vocabBasketList: new FakeElement('ul'), vocabBasketDialogStatus: new FakeElement('p'),
            vocabBasketSelectAll: new FakeElement('input'), vocabBasketAddSelectedButton: new FakeElement('button'),
          };
          const opened = [];
          const basket = createVocabBasketController({ api, refs, windowRef,
            callbacks: { openAddCards: cardItems => { opened.push(cardItems); return { opened: true }; } } });
          basket.bindEvents();

          await basket.load();
          assert.equal(refs.vocabBasketCount.textContent, '2');
          assert.equal(refs.vocabBasketCount.hidden, false);
          assert.equal(refs.vocabBasketButton.title, 'Basket: 2 words saved for later');
          const rows = () => refs.vocabBasketList.children;
          assert.deepEqual(rows().map(row => row.children[1].children.map(part => part.textContent)),
            [['Feierabend'], ['Termin', 'Der Termin ist morgen.']]);
          const click = target => refs.vocabBasketList.events.get('click')({ target });
          const checkbox = index => rows()[index].children[0];
          const action = (index, which) => rows()[index].children[2].children[which];

          // One word at a time.
          click(action(1, 0));
          assert.deepEqual(opened.at(-1).map(item => item.id), ['b1']);

          // Several together: nothing selected disables the batch action.
          assert.equal(refs.vocabBasketAddSelectedButton.disabled, true);
          checkbox(0).checked = true; click(checkbox(0));
          checkbox(1).checked = true; click(checkbox(1));
          assert.equal(refs.vocabBasketAddSelectedButton.textContent, 'Create 2 cards');
          assert.equal(refs.vocabBasketSelectAll.checked, true);
          refs.vocabBasketAddSelectedButton.events.get('click')();
          assert.deepEqual(opened.at(-1).map(item => item.word), ['Feierabend', 'Termin']);
          refs.vocabBasketSelectAll.events.get('change')();
          assert.deepEqual(basket.selectedIds(), []);
          refs.vocabBasketSelectAll.events.get('change')();
          assert.deepEqual(basket.selectedIds(), ['b2', 'b1']);

          click(action(0, 1));
          await new Promise(resolve => setImmediate(resolve));
          assert.deepEqual(calls.at(-1), ['delete', ['b2']]);
          assert.equal(refs.vocabBasketCount.textContent, '1');
          // A removed item leaves the selection too.
          assert.deepEqual(basket.selectedIds(), ['b1']);

          // Saves send only the words and the sentence.
          assert.equal(await basket.add(['Termine'], 'Zwei Termine.'), 1);
          assert.deepEqual(calls.at(-1), ['add', ['Termine'], 'Zwei Termine.']);
          assert.deepEqual(basket.items().map(item => item.word), ['Termine', 'Termin']);

          stored = [];
          await basket.load();
          assert.equal(refs.vocabBasketCount.hidden, true);
          assert.match(refs.vocabBasketList.children[0].textContent, /Add a word above/);
          assert.equal(vocabBasketButtonLabel(1), 'Basket: 1 word saved for later');
        """)

    def test_a_removed_word_can_be_put_back_with_its_sentence(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          let stored = [
            { id: 'b2', word: 'Feierabend', sentence: '', created_at: '' },
            { id: 'b1', word: 'Termin', sentence: 'Der Termin ist morgen.', created_at: '' },
          ];
          const calls = [];
          const api = {
            async getVocabBasket() { return { items: stored }; },
            async addVocabBasketItems(words, sentence) {
              calls.push(['add', words, sentence]);
              stored = [{ id: 'n1', word: words[0], sentence }, ...stored];
              return { items: stored, added: 1 };
            },
            async deleteVocabBasketItems(ids) {
              calls.push(['delete', ids]);
              stored = stored.filter(item => !ids.includes(item.id));
              return { items: stored, deleted: ids.length };
            },
          };
          const refs = {
            vocabBasketButton: new FakeElement('button'), vocabBasketCount: new FakeElement('span'),
            vocabBasketList: new FakeElement('ul'), vocabBasketDialogStatus: new FakeElement('p'),
            vocabBasketUndo: new FakeElement('p'), vocabBasketDialog: { open: true },
          };
          const list = refs.vocabBasketList;
          let finish, cancel;
          FakeElement.prototype.offsetHeight = 32;
          FakeElement.prototype.animate = () => ({
            finished: new Promise((resolve, reject) => { finish = resolve; cancel = reject; }),
          });
          list.insertBefore = (row, next) => {
            list.children.splice(next ? list.children.indexOf(next) : list.children.length, 0, row);
            row.remove = () => { list.children = list.children.filter(child => child !== row); };
          };
          const basket = createVocabBasketController({ api, refs, windowRef, callbacks: {} });
          basket.bindEvents();
          await basket.load();
          const flush = () => new Promise(resolve => setImmediate(resolve));
          const removeButton = index => refs.vocabBasketList.children[index].children[2].children[1];
          assert.equal(refs.vocabBasketUndo.hidden, true);

          refs.vocabBasketList.events.get('click')({ target: removeButton(1) });
          await flush();
          assert.equal(list.children[1].inert, true);
          finish();
          await flush();
          assert.deepEqual(list.children.map(row => row.dataset.basketId), ['b2']);
          assert.equal(refs.vocabBasketUndo.hidden, false);
          assert.equal(refs.vocabBasketUndo.textContent, 'Removed “Termin”.');

          // A later failed removal keeps the earlier Undo on offer.
          const deleteItems = api.deleteVocabBasketItems;
          api.deleteVocabBasketItems = async () => { throw new Error('Offline.'); };
          await basket.remove('b2', { undoable: true });
          api.deleteVocabBasketItems = deleteItems;
          assert.equal(refs.vocabBasketDialogStatus.textContent, 'Offline.');
          assert.equal(refs.vocabBasketUndo.hidden, false);

          const undoButton = refs.vocabBasketUndo.children.find(child => child.dataset?.basketUndo);
          refs.vocabBasketUndo.events.get('click')({ target: undoButton });
          await flush();
          assert.deepEqual(calls.at(-1), ['add', ['Termin'], 'Der Termin ist morgen.']);
          assert.equal(refs.vocabBasketUndo.hidden, true);
          assert.deepEqual(basket.items().map(item => item.word), ['Termin', 'Feierabend']);

          await basket.remove('n1', { undoable: true });
          assert.equal(list.children[0].inert, true);
          cancel();
          await flush();
          assert.deepEqual(list.children.map(row => row.dataset.basketId), ['b2']);

          // Removals that are not a single trash click offer no Undo.
          await basket.remove(['n1', 'b2']);
          assert.equal(refs.vocabBasketUndo.hidden, true);
        """)

    def test_removes_run_in_order_and_the_last_reply_wins(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          let stored = ['a', 'b', 'c'].map(id => ({ id, word: id.toUpperCase() }));
          const started = [], replies = [];
          const api = {
            async getVocabBasket() { return { items: stored }; },
            // Each delete answers only when released, in any order the test likes.
            deleteVocabBasketItems([id]) {
              started.push(id);
              stored = stored.filter(item => item.id !== id);
              const snapshot = stored.slice();
              return new Promise(resolve => replies.push(() => resolve({ items: snapshot, deleted: 1 })));
            },
          };
          const basket = createVocabBasketController({ api, refs: {}, windowRef });
          await basket.load();
          const done = ['a', 'b', 'c'].map(id => basket.remove(id));
          await new Promise(resolve => setImmediate(resolve));
          // Only the first delete is in flight; the next waits for its reply.
          assert.deepEqual(started, ['a']);
          for (let index = 0; index < 3; index += 1) {
            replies[index]();
            await new Promise(resolve => setImmediate(resolve));
          }
          assert.deepEqual(await Promise.all(done), [true, true, true]);
          assert.deepEqual(started, ['a', 'b', 'c']);
          assert.deepEqual(basket.items(), []);
        """)

    def test_a_save_waits_for_running_deletes_and_its_reply_wins(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          let stored = [{ id: 'a', word: 'A' }, { id: 'b', word: 'B' }];
          const started = [], replies = [];
          const later = (name, update) => {
            started.push(name);
            stored = update(stored);
            const snapshot = stored.slice();
            return new Promise(resolve => replies.push(() => resolve({ items: snapshot, deleted: 1, added: 1 })));
          };
          const api = {
            async getVocabBasket() { return { items: stored }; },
            deleteVocabBasketItems: ids => later('delete', items => items.filter(item => !ids.includes(item.id))),
            addVocabBasketItems: words => later('add', items => [{ id: 'n', word: words[0] }, ...items]),
          };
          const basket = createVocabBasketController({ api, refs: {}, windowRef });
          await basket.load();
          // Several carded items go in one request.
          const removed = basket.remove(['a', 'b']);
          const added = basket.add(['Neu']);
          await new Promise(resolve => setImmediate(resolve));
          assert.deepEqual(started, ['delete']);
          replies[0]();
          await new Promise(resolve => setImmediate(resolve));
          assert.deepEqual(started, ['delete', 'add']);
          replies[1]();
          assert.deepEqual([await removed, await added], [true, 1]);
          assert.deepEqual(basket.items().map(item => item.word), ['Neu']);

          // A failed save rejects for the dialog and does not block later writes.
          api.addVocabBasketItems = async () => { throw new Error('Disk full.'); };
          await assert.rejects(basket.add(['X']), /Disk full/);
          api.deleteVocabBasketItems = async () => { throw new Error('Offline.'); };
          assert.equal(await basket.remove('n'), false);
        """)

    def test_cards_from_a_typo_fixed_word_keep_its_sentence_and_leave_the_basket(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabCopyPromptButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const carded = [], savedCards = [], copied = [];
          let failOn = '';
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) {
                if (payload.word === failOn) throw new Error('Disk full.');
                savedCards.push(payload);
                return { card: { key: payload.word, word: payload.word } };
              },
              async getVocabDeck() { return { cards: [], summary: {} }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} },
            writeClipboardText: async text => copied.push(text),
            onBasketItemsCarded: ids => { carded.push(...ids); },
          });

          controller.openAddVocabDialog({ basketItems: [
            { id: 'b1', word: 'Feierabnd', sentence: 'Schönen Feierabend!' },
            { id: 'b2', word: 'Haus', sentence: 'Das Haus ist alt.' },
          ] });
          refs.addVocabWordInput.value = 'Feierabend, Haus';
          await controller.copyAddVocabPrompt();
          assert.match(copied[0], /"Feierabend" \\(sentence: "Schönen Feierabend!"\\)/);

          const section = (word, example, meaning) =>
            [`# Vocabulary card: ${word}`, '## Example sentence', example, '## Meaning', meaning].join('\\n');
          refs.addVocabMeaningInput.value = [
            section('Feierabend', 'Endlich Feierabend.', 'end of the working day'),
            section('Haus', 'Ein Haus.', 'house'),
          ].join('\\n\\n');
          await controller.submitAddVocabCard();

          // The card uses the sentence the prompt used, and the typo item leaves the basket too.
          assert.deepEqual(savedCards.map(card => card.context), ['Schönen Feierabend!', 'Das Haus ist alt.']);
          assert.deepEqual(carded, ['b1', 'b2']);

          // A partial failure leaves the fixed word alone in the dialog; its retry still finds the item.
          controller.openAddVocabDialog({ basketItems: [
            { id: 'b3', word: 'Tisch', sentence: 'Der Tisch ist rund.' },
            { id: 'b4', word: 'Stuhll', sentence: 'Der Stuhl wackelt.' },
          ] });
          refs.addVocabWordInput.value = 'Tisch, Stuhl';
          refs.addVocabMeaningInput.value = [
            section('Tisch', 'Ein Tisch.', 'table'),
            section('Stuhl', 'Ein Stuhl.', 'chair'),
          ].join('\\n\\n');
          failOn = 'Stuhl';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1', 'b2', 'b3']);
          assert.equal(refs.addVocabWordInput.value, 'Stuhl');
          failOn = '';
          await controller.submitAddVocabCard();
          assert.deepEqual(carded, ['b1', 'b2', 'b3', 'b4']);
          assert.equal(savedCards.at(-1).context, 'Der Stuhl wackelt.');
        """)

    def test_a_failed_basket_removal_shows_in_the_deck_status(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
          };
          const state = { vocabDeck: { requestId: 0, summary: {}, cards: [], review: { requestId: 0, cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const statuses = [];
          let finishReload;
          const card = { key: 'k1', word: 'Termin' };
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) { return { card: { key: 'k1', word: payload.word } }; },
              async getVocabDeck() {
                if (!finishReload) await new Promise(resolve => { finishReload = resolve; });
                return { cards: [card], summary: { due: 1 } };
              },
              async getVocabReview() { return { cards: [card], summary: { due: 1 } }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus(text, tone) { statuses.push([text, tone]); }, render() {}, currentReviewCard: () => card },
            onBasketItemsCarded: ids => basket.remove(ids),
          });
          const termin = { id: 'b1', word: 'Termin' };
          const other = { id: 'b2', word: 'Haus' };
          let items = [termin, other];
          let failRemoval = true;
          const basket = createVocabBasketController({
            refs: {}, windowRef,
            callbacks: { onItemIdsChanged: controller.syncBasketWarning },
            api: {
              async getVocabBasket() { return { items }; },
              async deleteVocabBasketItems(ids) {
                if (failRemoval) throw new Error('offline');
                items = items.filter(item => !ids.includes(item.id));
                return { items };
              },
            },
          });
          await basket.load();
          controller.openAddVocabDialog({ basketItems: [termin] });
          refs.addVocabMeaningInput.value = '**appointment**';
          await controller.submitAddVocabCard();
          await new Promise(resolve => setImmediate(resolve));
          assert.match(statuses.at(-1)[0], /could not be removed from the basket/);
          state.vocabDeck.review.active = true;
          await controller.loadReviewQueue();
          finishReload();
          await new Promise(resolve => setImmediate(resolve));
          assert.equal(state.vocabDeck.cards[0].word, 'Termin');
          assert.deepEqual(statuses.at(-1)[1], 'error');
          assert.match(statuses.at(-1)[0], /could not be removed from the basket/);
          assert.equal(await basket.remove('b1'), false);
          failRemoval = false;
          await basket.remove('b2');
          assert.match(statuses.at(-1)[0], /could not be removed from the basket/);
          await basket.remove('b1');
          assert.equal(statuses.at(-1)[0], '');
          assert.equal(state.vocabDeck.review.active, true);

          // A fresh load can also confirm removal elsewhere. Keep a newer error intact.
          for (const newerMessage of ['', 'Cannot play audio.']) {
            items = [termin, other];
            await basket.load();
            failRemoval = true;
            controller.openAddVocabDialog({ basketItems: [termin] });
            refs.addVocabMeaningInput.value = '**appointment**';
            await controller.submitAddVocabCard();
            await new Promise(resolve => setImmediate(resolve));
            assert.match(statuses.at(-1)[0], /could not be removed from the basket/);
            if (newerMessage) controller.setStatus(newerMessage, 'error');
            items = [other];
            await basket.load();
            assert.equal(statuses.at(-1)[0], newerMessage);
          }
        """)

    def test_basket_stays_open_when_the_card_dialog_cannot_open(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          const status = new FakeElement('p');
          const basket = createVocabBasketController({
            api: { async getVocabBasket() { return { items: [{ id: 'b1', word: 'Termin' }] }; } },
            refs: { vocabBasketDialogStatus: status }, windowRef,
            callbacks: { openAddCards: () => ({ opened: false }) },
          });
          await basket.load();
          basket.openCards(basket.items());
          assert.match(status.textContent, /cannot be created right now/);
          assert.equal(status.hidden, false);
          let reason = 'An unsaved card draft is waiting.';
          const explained = createVocabBasketController({
            api: { async getVocabBasket() { return { items: [{ id: 'b1', word: 'Termin' }] }; } },
            refs: { vocabBasketDialogStatus: status }, windowRef,
            callbacks: { openAddCards: () => ({ opened: false, reason }) },
          });
          await explained.load();
          explained.openCards(explained.items());
          assert.equal(status.textContent, reason);
        """)

    def test_pasted_lines_become_separate_words(self):
        self.run_script("""
          const { pastedVocabWordsInsertion, normalizeVocabSentence } = await import('./static/js/vocab/word-list.js');
          assert.equal(normalizeVocabSentence('  Das  ist\\n gut. '), 'Das ist gut.');
          assert.equal(pastedVocabWordsInsertion('', 'Baum\\nTisch\\r\\n\\n Stuhl ', ''), 'Baum, Tisch, Stuhl');
          assert.equal(pastedVocabWordsInsertion('Haus', 'Baum\\nTisch', ''), ', Baum, Tisch');
          assert.equal(pastedVocabWordsInsertion('Haus, ', 'Baum\\nTisch', ''), 'Baum, Tisch');
          assert.equal(pastedVocabWordsInsertion('', 'Baum\\nTisch', 'Haus'), 'Baum, Tisch, ');
          assert.equal(pastedVocabWordsInsertion('Haus', '\\n\\n', ''), '');
        """)

    def test_saved_messages_report_duplicates(self):
        self.run_script("""
          const { vocabBasketSavedMessage } = await import('./static/js/vocab/basket.js');
          assert.equal(vocabBasketSavedMessage(['Termin'], 0), '"Termin" is already in the basket.');
          assert.equal(vocabBasketSavedMessage(['Termin'], 0, { sentenceUpdated: true }),
            '"Termin" was already in the basket; updated its sentence.');
          assert.equal(vocabBasketSavedMessage(['a', 'b', 'c'], 1),
            'Saved 1 of 3 words to the basket; 2 were already there.');
          assert.equal(vocabBasketSavedMessage(['a', 'b'], 0), 'Those words are already in the basket.');
        """)


if __name__ == "__main__":
    unittest.main()
