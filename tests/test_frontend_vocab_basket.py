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

    def test_save_for_later_sends_words_without_a_meaning_and_closes(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabSaveLaterButton: new FakeButton(), addVocabSaveLaterHint: new FakeElement('p'),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const saved = [], statuses = [];
          let failNext = false;
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {},
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus(text) { statuses.push(text); }, render() {} },
            saveToBasket: async (words, sentence, options) => {
              if (failNext) throw new Error('Disk full.');
              saved.push({ words, sentence, options });
              return words.length;
            },
          });

          controller.openAddVocabDialog();
          assert.equal(refs.addVocabSaveLaterButton.hidden, false);
          await controller.saveAddVocabForLater();
          assert.equal(refs.addVocabDialogStatus.textContent, 'Enter at least one German word.');

          // A typed meaning greys out Save for later; clearing it brings it back.
          refs.addVocabWordInput.value = 'priorisieren';
          refs.addVocabMeaningInput.value = 'to prioritise';
          await controller.saveAddVocabForLater();
          assert.match(refs.addVocabDialogStatus.textContent, /clear the meaning/);
          assert.equal(saved.length, 0);
          assert.equal(refs.addVocabSaveLaterButton.disabled, true);
          assert.match(refs.addVocabSaveLaterHint.textContent, /press Create/);
          assert.equal(refs.addVocabSaveLaterHint.hidden, false);

          refs.addVocabMeaningInput.value = '';
          refs.addVocabSentenceInput.value = '  das müssen wir   priorisieren ';
          failNext = true;
          await controller.saveAddVocabForLater();
          assert.equal(refs.addVocabDialogStatus.textContent, 'Disk full.');
          assert.equal(state.vocabDeck.addDialog.open, true);
          assert.equal(refs.addVocabSaveLaterButton.disabled, false);
          assert.equal(refs.addVocabSaveLaterHint.hidden, true);

          failNext = false;
          await controller.saveAddVocabForLater();
          assert.deepEqual(saved, [{ words: ['priorisieren'], sentence: 'das müssen wir priorisieren',
            options: { replaceIds: [], sentences: null } }]);
          assert.equal(state.vocabDeck.addDialog.open, false);
          assert.deepEqual(statuses.at(-1), 'Saved "priorisieren" to the basket.');

          // Several words drop the sentence, like Create does.
          controller.openAddVocabDialog();
          refs.addVocabWordInput.value = 'Feierabend, Besprechung';
          refs.addVocabSentenceInput.value = 'ignored';
          await controller.saveAddVocabForLater();
          assert.deepEqual(saved.at(-1).words, ['Feierabend', 'Besprechung']);
          assert.equal(saved.at(-1).sentence, '');
          assert.equal(statuses.at(-1), 'Saved 2 words to the basket.');

          // Without a basket hook the button is hidden.
          const plainRefs = { ...refs, addVocabSaveLaterButton: new FakeButton() };
          const plain = createVocabDeckController({ state: { vocabDeck: { ...state.vocabDeck, addDialog: null } },
            refs: plainRefs, root: {}, windowRef, api: {}, helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} } });
          plain.openAddVocabDialog();
          assert.equal(plainRefs.addVocabSaveLaterButton.hidden, true);
        """)

    def test_card_created_from_a_basket_item_removes_it(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabSaveLaterButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const carded = [], savedCards = [], basketSaves = [];
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) { savedCards.push(payload); return { card: { key: 'k1', word: payload.word } }; },
              async getVocabDeck() { return { cards: [], summary: {} }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} },
            saveToBasket: async (words, sentence, options) => { basketSaves.push(options); return 0; },
            onBasketItemsCarded: ids => { carded.push(...ids); },
          });

          const termin = { id: 'b1', word: 'Termin', sentence: 'Der Termin ist morgen.' };
          controller.openAddVocabDialog({ basketItems: [termin] });
          assert.equal(refs.addVocabWordInput.value, 'Termin');
          assert.equal(refs.addVocabSentenceInput.value, 'Der Termin ist morgen.');
          assert.equal(refs.addVocabMeaningInput.focusCount, 1);

          // Saving for later again keeps track of the item it came from.
          await controller.saveAddVocabForLater();
          assert.deepEqual(basketSaves, [{ replaceIds: ['b1'], sentences: null }]);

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
            addVocabSaveLaterButton: new FakeButton(), addVocabCopyPromptButton: new FakeButton(),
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
            saveToBasket: async () => 0,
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
            async addVocabBasketItems(words, sentence, replaceIds) {
              calls.push(['add', words, sentence, replaceIds]);
              stored = [...words.map((word, index) => ({ id: `n${index}`, word, sentence })),
                ...stored.filter(item => !replaceIds.includes(item.id))];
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
            callbacks: { openAddCards: cardItems => opened.push(cardItems) } });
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
          assert.equal(refs.vocabBasketAddSelectedButton.textContent, 'Add 2 as cards');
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

          // The server replaces edited items in the same write; no extra delete runs.
          assert.equal(await basket.add(['Termine'], 'Zwei Termine.', { replaceIds: ['b1'] }), 1);
          assert.deepEqual(calls.at(-1), ['add', ['Termine'], 'Zwei Termine.', ['b1']]);
          assert.deepEqual(basket.items().map(item => item.word), ['Termine']);
          assert.equal(calls.filter(call => call[0] === 'delete').length, 1);

          stored = [];
          await basket.load();
          assert.equal(refs.vocabBasketCount.hidden, true);
          assert.match(refs.vocabBasketList.children[0].textContent, /Save for later/);
          assert.equal(vocabBasketButtonLabel(1), 'Basket: 1 word saved for later');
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

    def test_save_for_later_keeps_each_words_sentence_through_a_typo_fix(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabSaveLaterButton: new FakeButton(), addVocabCopyPromptButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const saves = [], copied = [];
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef, api: {},
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus() {}, render() {} },
            writeClipboardText: async text => copied.push(text),
            saveToBasket: async (words, sentence, options) => { saves.push([words, options]); return 0; },
          });
          const items = [
            { id: 'b1', word: 'Feierabnd', sentence: 'Schönen Feierabend!' },
            { id: 'b2', word: 'Haus', sentence: 'Das Haus ist alt.' },
          ];

          controller.openAddVocabDialog({ basketItems: items });
          refs.addVocabWordInput.value = 'Feierabend, Haus';
          await controller.copyAddVocabPrompt();
          assert.match(copied[0], /"Feierabend" \(sentence: "Schönen Feierabend!"\)/);
          await controller.saveAddVocabForLater();
          assert.deepEqual(saves[0], [['Feierabend', 'Haus'],
            { replaceIds: ['b1', 'b2'], sentences: ['Schönen Feierabend!', 'Das Haus ist alt.'] }]);

          // A changed word count, or the item's own word still present, gives no sentence.
          controller.openAddVocabDialog({ basketItems: items });
          refs.addVocabWordInput.value = 'Feierabend, Haus, Baum';
          await controller.saveAddVocabForLater();
          assert.deepEqual(saves[1][1].sentences, ['', 'Das Haus ist alt.', '']);
          controller.openAddVocabDialog({ basketItems: items });
          refs.addVocabWordInput.value = 'Baum, Feierabnd';
          await controller.saveAddVocabForLater();
          assert.deepEqual(saves[2][1].sentences, ['', 'Schönen Feierabend!']);
        """)

    def test_cards_from_a_typo_fixed_word_keep_its_sentence_and_leave_the_basket(self):
        self.run_script("""
          const { createVocabDeckController, createVocabDeckHelpers } = await import('./static/js/vocab/deck.js');
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
            addVocabSaveLaterButton: new FakeButton(), addVocabCopyPromptButton: new FakeButton(),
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
            saveToBasket: async () => 0,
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
          const refs = {
            addVocabWordInput: new FakeElement('input'), addVocabSentenceInput: new FakeElement('textarea'),
            addVocabMeaningInput: new FakeElement('textarea'), addVocabDialogStatus: new FakeElement('p'),
            cancelAddVocabButton: new FakeButton(), confirmAddVocabButton: new FakeButton(),
          };
          const state = { vocabDeck: { summary: {}, cards: [], review: { cards: [], active: false },
            deleteDialog: {}, detailDialog: {} } };
          const statuses = [];
          const controller = createVocabDeckController({
            state, refs, root: {}, windowRef,
            api: {
              async saveVocabCard(payload) { return { card: { key: 'k1', word: payload.word } }; },
              async getVocabDeck() { return { cards: [], summary: {} }; },
            },
            helpers: createVocabDeckHelpers({ root: {} }),
            renderer: { setStatus(text, tone) { statuses.push([text, tone]); }, render() {} },
            onBasketItemsCarded: async () => false,
          });
          controller.openAddVocabDialog({ basketItems: [{ id: 'b1', word: 'Termin' }] });
          refs.addVocabMeaningInput.value = '**appointment**';
          await controller.submitAddVocabCard();
          await new Promise(resolve => setImmediate(resolve));
          assert.deepEqual(statuses.at(-1)[1], 'error');
          assert.match(statuses.at(-1)[0], /could not be removed from the basket/);
        """)

    def test_basket_stays_open_when_the_card_dialog_cannot_open(self):
        self.run_script("""
          const { createVocabBasketController } = await import('./static/js/vocab/basket.js');
          const status = new FakeElement('p');
          const basket = createVocabBasketController({
            api: { async getVocabBasket() { return { items: [{ id: 'b1', word: 'Termin' }] }; } },
            refs: { vocabBasketDialogStatus: status }, windowRef,
            callbacks: { openAddCards: () => false },
          });
          await basket.load();
          basket.openCards(basket.items());
          assert.match(status.textContent, /cannot be created right now/);
          assert.equal(status.hidden, false);
        """)

    def test_pasted_lines_become_separate_words(self):
        self.run_script("""
          const { pastedVocabWordsInsertion } = await import('./static/js/vocab/deck.js');
          assert.equal(pastedVocabWordsInsertion('', 'Baum\\nTisch\\r\\n\\n Stuhl ', ''), 'Baum, Tisch, Stuhl');
          assert.equal(pastedVocabWordsInsertion('Haus', 'Baum\\nTisch', ''), ', Baum, Tisch');
          assert.equal(pastedVocabWordsInsertion('Haus, ', 'Baum\\nTisch', ''), 'Baum, Tisch');
          assert.equal(pastedVocabWordsInsertion('', 'Baum\\nTisch', 'Haus'), 'Baum, Tisch, ');
          assert.equal(pastedVocabWordsInsertion('Haus', '\\n\\n', ''), '');
        """)

    def test_saved_messages_report_duplicates(self):
        self.run_script("""
          const { vocabBasketSavedMessage } = await import('./static/js/vocab/deck.js');
          assert.equal(vocabBasketSavedMessage(['Termin'], 0), '"Termin" is already in the basket.');
          assert.equal(vocabBasketSavedMessage(['a', 'b', 'c'], 1),
            'Saved 1 of 3 words to the basket; 2 were already there.');
          assert.equal(vocabBasketSavedMessage(['a', 'b'], 0), 'Those words are already in the basket.');
        """)


if __name__ == "__main__":
    unittest.main()
