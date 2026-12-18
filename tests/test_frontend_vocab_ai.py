import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
import assert from 'node:assert/strict';
import { createAppState } from './static/js/state.js';
import { buildManualVocabPrompt, createVocabDeckController, dictionaryFormFromMeaning, germanCardsFromEnglishAnswer, germanSentenceFromMeaning, isEnglishSentence, vocabCardSeenAsWord } from './static/js/vocab/deck.js';

globalThis.Audio = class {};
class Element {
  constructor() {
    this.value = '';
    this.hidden = false;
    this.disabled = false;
    this.textContent = '';
    this.listeners = {};
    this.classList = { toggle() {} };
    this.focusCount = 0;
  }
  setAttribute() {}
  addEventListener(event, callback) { this.listeners[event] = callback; }
  focus() { this.focusCount++; }
}
globalThis.HTMLElement = Element;
globalThis.HTMLButtonElement = class extends Element {};
class Dialog extends Element {
  showModal() { this.open = true; }
  close() { this.open = false; }
}

const answer = '**Dictionary form:** das Haus\n\nHouse.';
const exampleAnswer = '## Example sentence\nDas Haus ist alt.\n\n' + answer;

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

function harness() {
  const state = createAppState();
  state.serverStatus = { ai_ready: true };
  const refs = {};
  for (const name of ['addVocabForm', 'addVocabWordInput', 'addVocabSentenceField',
    'addVocabSentenceInput', 'addVocabMeaningInput', 'addVocabMeaningPreview', 'addVocabDialogStatus', 'addVocabAnnouncer',
    'addVocabGeneratePane', 'addVocabGenerateHint', 'addVocabAskAiLabel', 'addVocabWordLabel',
    'vocabSearchInput']) {
    refs[name] = new Element();
  }
  for (const name of ['vocabAddButton', 'confirmAddVocabButton', 'cancelAddVocabButton',
    'addVocabAskAiButton', 'addVocabCopyPromptButton', 'addVocabPreviewButton', 'addVocabLanguageButton',
    'closeAddVocabButton',
    'addVocabModeAiButton', 'addVocabModeWriteButton', 'addVocabWriteButton', 'addVocabRegenerateButton',
    'vocabStartReviewButton', 'vocabRevealButton', 'vocabEndReviewButton']) {
    refs[name] = new HTMLButtonElement();
  }
  refs.addVocabDialog = new Dialog();
  refs.vocabRatingButtonList = [];
  refs.vocabFilterButtons = [];
  const aiCalls = [], saves = [], removed = [], statuses = [], copied = [], timers = new Map();
  const root = { contains: () => true, activeElement: null };
  const api = {
    async getVocabMeaning(payload) { aiCalls.push(payload); return { meaning_markdown: exampleAnswer }; },
    async saveVocabCard(payload) {
      saves.push(payload);
      return { card: { key: payload.word, word: payload.word }, summary: {} };
    },
    async getVocabDeck() { return { cards: [], summary: {} }; },
  };
  const controller = createVocabDeckController({
    state, api, refs,
    renderer: { render() {}, setStatus(text, tone) { statuses.push({ text, tone }); } },
    renderMarkdownPreview() {},
    onBasketItemsCarded(ids) { removed.push(...ids); return true; },
    root,
    writeClipboardText: async text => { await h.copy?.(text); copied.push(text); },
    windowRef: {
      HTMLDialogElement: Dialog, requestAnimationFrame: callback => callback(),
      setTimeout: callback => { timers.set(timers.size + 1, callback); return timers.size; },
      clearTimeout: id => { timers.set(id, () => {}); },
    },
  });
  const runTimers = () => { for (const callback of [...timers.values()]) callback(); };
  const type = (name, value) => { refs[name].value = value; refs[name].listeners.input(); };
  const escape = () => refs.addVocabDialog.listeners.cancel({ preventDefault() {} });
  const h = { state, refs, api, controller, aiCalls, saves, removed, statuses, copied, root, timers, runTimers, type, escape };
  controller.bindEvents();
  controller.openAddVocabDialog();
  return h;
}
"""


class FrontendVocabAiTests(unittest.TestCase):
    def run_script(self, script):
        if not shutil.which("node"):
            self.skipTest("Node is required to exercise AI vocabulary creation")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / "static/js", root / "static/js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_requires_words_and_connected_chatgpt_but_manual_creation_still_works(self):
        self.run_script(r"""
          const h = harness();
          assert.equal(h.refs.addVocabAskAiButton.disabled, true);
          await h.controller.askAddVocabAi();
          assert.match(h.refs.addVocabDialogStatus.textContent, /Enter at least one/);
          h.refs.addVocabWordInput.value = 'Haus';
          h.refs.addVocabWordInput.listeners.input();
          assert.equal(h.refs.addVocabAskAiButton.disabled, false);
          h.state.serverStatus = { ai_ready: false, api_key_present: true };
          h.controller.renderAddVocabDialog();
          // Still clickable, so pressing it explains how to connect ChatGPT.
          assert.equal(h.refs.addVocabAskAiButton.disabled, false);
          assert.match(h.refs.addVocabAskAiButton.title, /Connect ChatGPT/);
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 0);
          // The hint says it once; the footer status does not repeat it.
          assert.doesNotMatch(h.refs.addVocabDialogStatus.textContent, /Connect ChatGPT/);
          assert.match(h.refs.addVocabGenerateHint.textContent, /Connect ChatGPT/);
          h.state.serverStatus = { ai_ready: true, ai_provider: "api_key" };
          h.controller.renderAddVocabDialog();
          assert.match(h.refs.addVocabAskAiButton.title, /OpenAI bills/);
          assert.match(h.refs.addVocabRegenerateButton.title, /OpenAI bills/);
          assert.match(h.refs.addVocabGenerateHint.textContent, /OpenAI bills/);
          // Connecting settles the message.
          h.state.serverStatus = { ai_ready: true, ai_provider: "chatgpt", api_key_present: true };
          h.controller.renderAddVocabDialog();
          assert.match(h.refs.addVocabAskAiButton.title, /ChatGPT plan/);
          assert.doesNotMatch(h.refs.addVocabGenerateHint.textContent, /Connect ChatGPT/);
          assert.doesNotMatch(h.refs.addVocabDialogStatus.textContent, /Connect ChatGPT/);
          h.state.serverStatus = { ai_ready: false, api_key_present: true };
          assert.equal(h.refs.confirmAddVocabButton.textContent, 'Save card');
          assert.equal(h.refs.confirmAddVocabButton.disabled, true);
          h.refs.addVocabModeWriteButton.listeners.click();
          h.refs.addVocabMeaningInput.value = answer;
          h.refs.addVocabMeaningInput.listeners.input();
          assert.equal(h.refs.confirmAddVocabButton.disabled, false);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
        """)

    def test_button_generates_a_meaning_to_review_before_saving(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          h.refs.addVocabWordInput.listeners.input();
          h.refs.addVocabAskAiButton.listeners.click();
          for (let i = 0; i < 20; i++) await Promise.resolve();
          assert.deepEqual(h.aiCalls, [{
            word: 'Haus', surface_word: 'Haus', context: 'Haus',
            prompt: buildManualVocabPrompt('Haus'),
          }]);
          assert.equal(h.saves.length, 0);
          assert.equal(h.refs.addVocabDialog.open, true);
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          assert.equal(h.refs.addVocabMeaningPreview.hidden, false);
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
          assert.equal(h.refs.addVocabRegenerateButton.textContent, 'Regenerate');
          assert.equal(h.refs.confirmAddVocabButton.disabled, false);
          assert.equal(h.refs.confirmAddVocabButton.focusCount, 1);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].context, 'Das Haus ist alt.');
          assert.equal(h.saves[0].context_hidden, false);
          assert.equal(h.saves[0].meaning_markdown, answer);
          assert.equal(h.refs.addVocabDialog.open, false);
        """)

    def test_supplied_sentence_is_used_in_prompt_and_saved_card(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [
            { id: 'house', word: 'Haus', sentence: 'Unser Haus ist klein.' },
          ] });
          h.api.getVocabMeaning = async payload => {
            h.aiCalls.push(payload);
            return { meaning_markdown: answer };
          };
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls[0].context, 'Unser Haus ist klein.');
          assert.equal(h.aiCalls[0].prompt, buildManualVocabPrompt('Haus', { context: 'Unser Haus ist klein.' }));
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves[0].context, 'Unser Haus ist klein.');
          assert.deepEqual(h.removed, ['house']);
        """)

    def test_pending_request_prevents_duplicate_ai_and_manual_submissions(self):
        self.run_script(r"""
          const h = harness();
          let resolve;
          h.api.getVocabMeaning = payload => {
            h.aiCalls.push(payload);
            return new Promise(done => { resolve = done; });
          };
          h.refs.addVocabWordInput.value = 'Haus';
          const asking = h.controller.askAddVocabAi();
          assert.equal(h.refs.addVocabAskAiLabel.textContent, 'Generating');
          for (const name of ['addVocabAskAiButton', 'confirmAddVocabButton',
            'addVocabWordInput', 'addVocabSentenceInput', 'addVocabMeaningInput',
            'addVocabModeAiButton', 'addVocabModeWriteButton']) {
            assert.equal(h.refs[name].disabled, true, name);
          }
          await h.controller.askAddVocabAi();
          await h.controller.submitAddVocabCard();
          assert.equal(h.refs.cancelAddVocabButton.disabled, false);
          assert.equal(h.refs.cancelAddVocabButton.textContent, 'Close');
          h.controller.closeAddVocabDialog();
          assert.equal(h.refs.addVocabDialog.open, false);
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 0);
          resolve({ meaning_markdown: exampleAnswer });
          await asking;
          assert.equal(h.saves.length, 0);
          assert.equal(h.state.vocabDeck.addDialog.pending, false);
          assert.equal(h.refs.addVocabAskAiLabel.textContent, 'Generate meaning');
        """)

    def test_close_escape_and_backdrop_preserve_background_job_without_stealing_focus(self):
        self.run_script(r"""
          for (const closeWith of ['button', 'escape', 'backdrop']) {
            const h = harness();
            const ai = deferred();
            h.api.getVocabMeaning = payload => { h.aiCalls.push(payload); return ai.promise; };
            h.controller.openAddVocabDialog({ basketItems: [
              { id: 'house', word: 'Haus', sentence: 'Unser Haus ist klein.' },
            ] });
            const asking = h.controller.askAddVocabAi();
            const close = () => {
              if (closeWith === 'button') h.refs.cancelAddVocabButton.listeners.click();
              if (closeWith === 'escape') h.refs.addVocabDialog.listeners.cancel({ preventDefault() {} });
              if (closeWith === 'backdrop') h.refs.addVocabDialog.listeners.click({ target: h.refs.addVocabDialog });
            };
            close();
            assert.equal(h.refs.addVocabDialog.open, false, closeWith);
            assert.equal(h.state.vocabDeck.addDialog.pending, true);
            assert.match(h.statuses.at(-1).text, /background/);
            assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), false);
            assert.equal(h.controller.openAddVocabDialog(), true);
            assert.equal(h.refs.addVocabDialog.open, true);
            assert.equal(h.refs.addVocabWordInput.value, 'Haus');
            assert.equal(h.refs.addVocabSentenceInput.value, 'Unser Haus ist klein.');
            await h.controller.askAddVocabAi();
            assert.equal(h.aiCalls.length, 1);
            close();
            const focusCounts = Object.values(h.refs).map(ref => ref.focusCount);
            // Continuing to use the app must not end an unrelated review session.
            h.state.vocabDeck.review.active = true;
            ai.resolve({ meaning_markdown: answer });
            await asking;
            assert.equal(h.saves.length, 0);
            assert.deepEqual(h.removed, []);
            // The progress message gives way to the dot on the add button.
            assert.equal(h.statuses.at(-1).text, '');
            assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');
            assert.equal(h.refs.addVocabDialog.open, false);
            assert.equal(h.state.vocabDeck.review.active, true);
            assert.deepEqual(Object.values(h.refs).map(ref => ref.focusCount), focusCounts);
            assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), false);
            h.controller.openAddVocabDialog();
            assert.equal(h.refs.addVocabMeaningInput.value, answer);
            await h.controller.submitAddVocabCard();
            assert.equal(h.saves.length, 1);
            assert.equal(h.saves[0].word, 'Haus');
            assert.equal(h.saves[0].context, 'Unser Haus ist klein.');
            assert.deepEqual(h.removed, ['house']);
            h.controller.openAddVocabDialog();
            assert.equal(h.refs.addVocabWordInput.value, '');
            assert.equal(h.refs.addVocabMeaningInput.value, '');
          }
        """)

    def test_closed_ai_failure_is_reported_and_restored_for_retry(self):
        self.run_script(r"""
          const h = harness();
          const ai = deferred();
          h.api.getVocabMeaning = () => ai.promise;
          h.refs.addVocabWordInput.value = 'Haus';
          h.refs.addVocabMeaningInput.value = 'Existing draft';
          await h.controller.askAddVocabAi();
          assert.match(h.refs.addVocabDialogStatus.textContent, /replace the meaning you entered/);
          const asking = h.controller.askAddVocabAi();
          h.refs.cancelAddVocabButton.listeners.click();
          ai.reject(new Error('ChatGPT unavailable.'));
          await asking;
          assert.equal(h.refs.addVocabDialog.open, false);
          assert.equal(h.saves.length, 0);
          assert.match(h.statuses.at(-1).text, /ChatGPT unavailable.*Reopen/);
          assert.equal(h.statuses.at(-1).tone, 'error');
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus');
          assert.equal(h.refs.addVocabMeaningInput.value, 'Existing draft');
          assert.match(h.refs.addVocabDialogStatus.textContent, /ChatGPT unavailable/);
          h.api.getVocabMeaning = async () => ({ meaning_markdown: exampleAnswer });
          await h.controller.askAddVocabAi();
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.refs.addVocabDialog.open, false);
        """)

    def test_dialog_can_close_during_saving_and_restore_failed_generated_draft(self):
        self.run_script(r"""
          const h = harness();
          const saving = deferred();
          const save = h.api.saveVocabCard;
          h.api.saveVocabCard = () => saving.promise;
          h.refs.addVocabWordInput.value = 'Haus';
          await h.controller.askAddVocabAi();
          const asking = h.controller.submitAddVocabCard();
          assert.equal(h.refs.confirmAddVocabButton.textContent, 'Saving');
          assert.equal(h.refs.cancelAddVocabButton.disabled, false);
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.refs.addVocabDialog.open, false);
          saving.reject(new Error('Disk write failed.'));
          await asking;
          assert.match(h.statuses.at(-1).text, /Disk write failed.*Reopen/);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus');
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          h.api.saveVocabCard = save;
          await h.controller.submitAddVocabCard();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 1);
        """)

    def test_ai_failures_keep_existing_draft_and_allow_retry(self):
        self.run_script(r"""
          for (const failure of ['network', 'empty']) {
            const h = harness();
            h.refs.addVocabWordInput.value = 'Haus';
            h.refs.addVocabMeaningInput.value = 'Existing draft';
            h.api.getVocabMeaning = async () => {
              if (failure === 'network') throw new Error('ChatGPT unavailable.');
              return { meaning_markdown: '  ' };
            };
            await h.controller.askAddVocabAi();
            assert.match(h.refs.addVocabDialogStatus.textContent, /replace the meaning you entered/);
            await h.controller.askAddVocabAi();
            assert.equal(h.saves.length, 0);
            assert.equal(h.refs.addVocabMeaningInput.value, 'Existing draft');
            assert.equal(h.refs.addVocabDialog.open, true);
            assert.equal(h.refs.addVocabAskAiButton.disabled, false);
            assert.match(h.refs.addVocabDialogStatus.textContent, /ChatGPT unavailable|empty meaning/);
            h.api.getVocabMeaning = async () => ({ meaning_markdown: exampleAnswer });
            await h.controller.askAddVocabAi();
            assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          }
        """)

    def test_batch_partial_save_retains_remaining_draft_and_basket_items_for_manual_retry(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [
            { id: 'house', word: 'Haus', sentence: 'Unser Haus ist klein.' },
            { id: 'tree', word: 'Baum', sentence: 'Der Baum ist alt.' },
          ] });
          const batch = '# Vocabulary card: Haus\n' + answer
            + '\n\n# Vocabulary card: Baum\n**Dictionary form:** der Baum\n\nTree.';
          h.api.getVocabMeaning = async payload => { h.aiCalls.push(payload); return { meaning_markdown: batch }; };
          let fail = true;
          const save = h.api.saveVocabCard;
          h.api.saveVocabCard = async payload => {
            if (payload.word === 'Baum' && fail) { fail = false; throw new Error('Disk write failed.'); }
            return save(payload);
          };
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.confirmAddVocabButton.textContent, 'Save 2 cards');
          const asking = h.controller.submitAddVocabCard();
          h.controller.closeAddVocabDialog();
          await asking;
          assert.equal(h.aiCalls[0].prompt, buildManualVocabPrompt('Haus, Baum', {
            contexts: ['Unser Haus ist klein.', 'Der Baum ist alt.'],
          }));
          assert.equal(h.saves.length, 1);
          assert.deepEqual(h.removed, ['house']);
          assert.equal(h.refs.addVocabWordInput.value, 'Baum');
          assert.match(h.refs.addVocabMeaningInput.value, /Tree/);
          assert.match(h.refs.addVocabDialogStatus.textContent, /Saved 1 of 2 entries/);
          assert.equal(h.refs.addVocabDialog.open, false);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabDialog.open, true);
          await h.controller.submitAddVocabCard();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 2);
          assert.deepEqual(h.removed, ['house', 'tree']);
          assert.deepEqual(h.saves.map(card => card.context), ['Unser Haus ist klein.', 'Der Baum ist alt.']);
          assert.equal(h.refs.addVocabDialog.open, false);
        """)

    def test_incomplete_ai_batch_is_retained_without_saving_wrong_cards(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus, Baum';
          await h.controller.askAddVocabAi();
          assert.equal(h.saves.length, 0);
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          assert.match(h.refs.addVocabDialogStatus.textContent, /AI answer is missing a complete card/);
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
          assert.equal(h.refs.addVocabDialog.open, true);
        """)

    def test_background_validation_failure_keeps_focus_and_draft_until_explicit_cancel(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus, Baum';
          const asking = h.controller.askAddVocabAi();
          h.controller.closeAddVocabDialog();
          const focusCounts = Object.values(h.refs).map(ref => ref.focusCount);
          await asking;
          assert.equal(h.saves.length, 0);
          assert.equal(h.refs.addVocabDialog.open, false);
          assert.deepEqual(Object.values(h.refs).map(ref => ref.focusCount), focusCounts);
          assert.match(h.statuses.at(-1).text, /AI answer is missing a complete card.*Reopen/);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          assert.equal(h.refs.addVocabWordInput.value, 'Haus, Baum');
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.statuses.at(-1).text, '');
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabMeaningInput.value, '');
          assert.equal(h.refs.addVocabWordInput.value, '');
        """)

    def test_ask_ai_confirms_before_replacing_a_written_meaning(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          h.refs.addVocabMeaningInput.value = 'My own notes';
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 0);
          assert.equal(h.refs.addVocabMeaningInput.value, 'My own notes');
          assert.match(h.refs.addVocabDialogStatus.textContent, /Generate again to replace/);
          h.refs.addVocabMeaningInput.value = 'My edited notes';
          h.refs.addVocabMeaningInput.listeners.input();
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 0);
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
        """)

    def test_ai_example_sentence_differing_from_supplied_sentence_still_saves(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [
            { id: 'house', word: 'Haus', sentence: 'Das Haus ist sehr alt.' },
          ] });
          await h.controller.askAddVocabAi();
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].context, 'Das Haus ist sehr alt.');
          assert.doesNotMatch(h.statuses.map(s => s.text).join(' '), /different example sentence/);
        """)

    def test_failed_background_job_reports_once_and_explains_basket_block(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus, Baum';
          const asking = h.controller.askAddVocabAi();
          h.controller.closeAddVocabDialog();
          await asking;
          const reported = h.statuses.length;
          h.controller.setStatus('Card rated.');
          h.controller.render();
          h.controller.render();
          assert.equal(h.statuses.length, reported + 1);
          assert.equal(h.statuses.at(-1).text, 'Card rated.');
          assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), false);
          assert.match(h.controller.addVocabBusyMessage(), /unsaved card draft/);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.cancelAddVocabButton.focusCount, 0);
          assert.equal(h.refs.confirmAddVocabButton.focusCount, 1);
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.controller.addVocabBusyMessage(), '');
          assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), true);
        """)

    def test_closed_partial_batch_failure_shows_a_single_retry_hint(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus, Baum';
          const batch = '# Vocabulary card: Haus\n' + answer
            + '\n\n# Vocabulary card: Baum\n**Dictionary form:** der Baum\n\nTree.';
          h.api.getVocabMeaning = async () => ({ meaning_markdown: batch });
          const save = h.api.saveVocabCard;
          h.api.saveVocabCard = async payload => {
            if (payload.word === 'Baum') throw new Error('Disk write failed.');
            return save(payload);
          };
          await h.controller.askAddVocabAi();
          const asking = h.controller.submitAddVocabCard();
          h.controller.closeAddVocabDialog();
          await asking;
          const text = h.statuses.at(-1).text;
          assert.match(text, /Saved 1 of 2 entries\. Disk write failed\. Reopen Add vocabulary card to retry\.$/);
          assert.doesNotMatch(text, /Retry to create/);
          assert.match(h.refs.addVocabDialogStatus.textContent, /Retry to create the remaining 1\./);
        """)

    def test_escape_or_backdrop_keeps_a_failed_background_draft(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          h.api.saveVocabCard = async () => { throw new Error('Disk write failed.'); };
          await h.controller.askAddVocabAi();
          const asking = h.controller.submitAddVocabCard();
          h.controller.closeAddVocabDialog();
          await asking;
          assert.match(h.statuses.at(-1).text, /Disk write failed\. Reopen Add vocabulary card to retry\.$/);
          const draft = h.refs.addVocabMeaningInput.value;
          assert.ok(draft);
          h.controller.openAddVocabDialog();
          h.refs.addVocabDialog.listeners.cancel({ preventDefault() {} });
          assert.equal(h.refs.addVocabMeaningInput.value, draft);
          h.controller.openAddVocabDialog();
          h.refs.addVocabDialog.listeners.click({ target: h.refs.addVocabDialog });
          assert.equal(h.refs.addVocabMeaningInput.value, draft);
          assert.match(h.controller.addVocabBusyMessage(), /unsaved card draft/);
          h.controller.openAddVocabDialog();
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.refs.addVocabMeaningInput.value, '');
          assert.equal(h.controller.addVocabBusyMessage(), '');
        """)

    def test_discarding_a_job_clears_only_its_own_deck_message(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          h.api.saveVocabCard = async () => { throw new Error('Disk write failed.'); };
          await h.controller.askAddVocabAi();
          const asking = h.controller.submitAddVocabCard();
          h.controller.closeAddVocabDialog();
          await asking;
          h.controller.setStatus('Card deleted.');
          h.controller.openAddVocabDialog();
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.statuses.at(-1).text, 'Card deleted.');

          const again = harness();
          again.refs.addVocabWordInput.value = 'Haus';
          again.api.saveVocabCard = async () => { throw new Error('Disk write failed.'); };
          await again.controller.askAddVocabAi();
          const second = again.controller.submitAddVocabCard();
          again.controller.closeAddVocabDialog();
          await second;
          again.controller.openAddVocabDialog();
          again.refs.cancelAddVocabButton.listeners.click();
          assert.equal(again.statuses.at(-1).text, '');
        """)

    def test_incomplete_ai_answer_is_not_described_as_pasted(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus, Baum';
          h.api.getVocabMeaning = async () => ({ meaning_markdown: '# Vocabulary card: Haus\n' + answer });
          await h.controller.askAddVocabAi();
          assert.equal(h.saves.length, 0);
          const status = h.refs.addVocabDialogStatus.textContent;
          assert.match(status, /AI answer is missing a complete card/);
          assert.doesNotMatch(status, /Paste/);
        """)

    def test_switching_modes_keeps_the_meaning_and_hides_generate_once_there_is_one(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          h.refs.addVocabWordInput.listeners.input();
          assert.equal(h.refs.addVocabGeneratePane.hidden, false);
          assert.equal(h.refs.addVocabMeaningInput.hidden, true);
          assert.equal(h.refs.addVocabPreviewButton.disabled, true);
          h.refs.addVocabModeWriteButton.listeners.click();
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
          assert.equal(h.refs.addVocabMeaningInput.focusCount, 1);
          assert.equal(h.refs.addVocabRegenerateButton.hidden, true);
          h.refs.addVocabMeaningInput.value = 'My notes';
          h.refs.addVocabMeaningInput.listeners.input();
          h.refs.addVocabModeAiButton.listeners.click();
          assert.equal(h.refs.addVocabMeaningInput.value, 'My notes');
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
          assert.equal(h.refs.addVocabRegenerateButton.hidden, false);
          assert.equal(h.refs.addVocabRegenerateButton.textContent, 'Generate');

          // Emptying a generated meaning by hand does not take the editor away.
          h.refs.addVocabMeaningInput.value = '';
          await h.controller.askAddVocabAi();
          h.refs.addVocabWriteButton.listeners.click();
          h.refs.addVocabMeaningInput.value = '';
          h.refs.addVocabMeaningInput.listeners.input();
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
          assert.equal(h.refs.confirmAddVocabButton.disabled, true);
        """)

    def test_opens_in_write_mode_without_chatgpt(self):
        self.run_script(r"""
          const h = harness();
          h.controller.closeAddVocabDialog();
          h.state.serverStatus = { ai_ready: false };
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
        """)

    def test_saving_asks_once_when_the_word_or_sentence_changed_after_generating(self):
        self.run_script(r"""
          for (const change of ['word', 'sentence']) {
            const h = harness();
            h.refs.addVocabWordInput.value = 'Haus';
            await h.controller.askAddVocabAi();
            const input = change === 'word' ? h.refs.addVocabWordInput : h.refs.addVocabSentenceInput;
            input.value = change === 'word' ? 'Baum' : 'Das Haus brennt.';
            input.listeners.input();
            await h.controller.submitAddVocabCard();
            assert.equal(h.saves.length, 0, change);
            assert.match(h.refs.addVocabDialogStatus.textContent, /changed after this meaning was generated/);
            await h.controller.submitAddVocabCard();
            assert.equal(h.saves.length, 1, change);
          }
        """)

    def test_closing_a_reviewed_draft_keeps_it_without_reporting_an_error(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabWordInput.value = 'Haus';
          await h.controller.askAddVocabAi();
          h.state.vocabDeck.addDialog.status = 'Prompt copied';
          h.refs.addVocabDialog.listeners.cancel({ preventDefault() {} });
          assert.ok(h.statuses.every(status => status.tone !== 'error'));
          assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
        """)

    def test_editing_the_answer_does_not_turn_off_the_changed_word_question(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          await h.controller.askAddVocabAi();
          h.type('addVocabMeaningInput', exampleAnswer + ' Edited.');
          h.type('addVocabWordInput', 'Baum');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 0);
          assert.match(h.refs.addVocabDialogStatus.textContent, /changed after this meaning was generated/);
          h.type('addVocabWordInput', 'Haus');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);

          const batch = harness();
          batch.type('addVocabWordInput', 'Haus, Baum');
          batch.api.getVocabMeaning = async () => ({ meaning_markdown: '# Vocabulary card: Haus\n' + answer
            + '\n\n# Vocabulary card: Baum\n**Dictionary form:** der Baum\n\nTree.' });
          await batch.controller.askAddVocabAi();
          batch.type('addVocabMeaningInput', batch.refs.addVocabMeaningInput.value + ' Edited.');
          batch.type('addVocabWordInput', 'Haus');
          await batch.controller.submitAddVocabCard();
          assert.equal(batch.saves.length, 0);
        """)

    def test_close_pressed_as_a_job_ends_never_discards_its_result(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.cancelAddVocabButton.textContent, 'Close');
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.refs.addVocabDialog.open, false);
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.cancelAddVocabButton.textContent, 'Cancel');
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.refs.addVocabMeaningInput.value, '');

          const later = harness();
          later.type('addVocabWordInput', 'Haus');
          await later.controller.askAddVocabAi();
          later.runTimers();
          assert.equal(later.refs.cancelAddVocabButton.textContent, 'Cancel');
          later.refs.cancelAddVocabButton.listeners.click();
          assert.equal(later.refs.addVocabMeaningInput.value, '');

          // A failed save is kept the same way.
          const failed = harness();
          failed.type('addVocabWordInput', 'Haus');
          failed.type('addVocabMeaningInput', answer);
          failed.api.saveVocabCard = async () => { throw new Error('Disk full.'); };
          await failed.controller.submitAddVocabCard();
          failed.refs.cancelAddVocabButton.listeners.click();
          assert.equal(failed.refs.addVocabMeaningInput.value, answer);
        """)

    def test_focus_stays_on_close_when_an_answer_arrives(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          h.root.activeElement = h.refs.cancelAddVocabButton;
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.confirmAddVocabButton.focusCount, 0);
          h.root.activeElement = null;
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.confirmAddVocabButton.focusCount, 1);
        """)

    def test_clearing_an_entered_meaning_in_ask_ai_mode_keeps_the_editor(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          h.refs.addVocabModeWriteButton.listeners.click();
          h.type('addVocabMeaningInput', 'notes');
          h.refs.addVocabModeAiButton.listeners.click();
          h.type('addVocabMeaningInput', '');
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
        """)

    def test_editing_an_answer_does_not_raise_a_false_sentence_conflict(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [
            { id: 'house', word: 'Haus', sentence: 'Das Haus ist sehr alt.' },
          ] });
          await h.controller.askAddVocabAi();
          h.type('addVocabMeaningInput', exampleAnswer + ' Edited.');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].context, 'Das Haus ist sehr alt.');
        """)

    def test_only_cancel_discards_a_failed_job(self):
        self.run_script(r"""
          const failed = async () => {
            const h = harness();
            h.type('addVocabWordInput', 'Haus, Baum');
            h.api.getVocabMeaning = async () => { throw new Error('Offline.'); };
            await h.controller.askAddVocabAi();
            h.runTimers();
            return h;
          };
          // The job outlasts its message, in the first session and after reopening.
          const h = await failed();
          h.escape();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus, Baum');
          h.controller.openAddVocabDialog();
          h.state.serverStatus = { ai_ready: false };
          await h.controller.askAddVocabAi();
          assert.match(h.refs.addVocabGenerateHint.textContent, /Connect ChatGPT/);
          h.escape();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus, Baum');
          assert.match(h.controller.addVocabBusyMessage(), /waiting for its meaning.*retry/);
          assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');
          h.controller.openAddVocabDialog();
          h.type('addVocabWordInput', 'Haus, Bäume');
          h.escape();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus, Bäume');
          h.controller.openAddVocabDialog();
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.refs.addVocabWordInput.value, '');
          // Nothing of the cancelled job carries over.
          h.controller.openAddVocabDialog();
          h.type('addVocabWordInput', 'Hund');
          h.escape();
          assert.match(h.controller.addVocabBusyMessage(), /unfinished card/);
          assert.doesNotMatch(h.controller.addVocabBusyMessage(), /retry/);

          // An emptied dialog holds nothing to keep.
          const emptied = await failed();
          emptied.type('addVocabWordInput', '');
          emptied.escape();
          assert.equal(emptied.controller.addVocabBusyMessage(), '');

          // A failed save of a handwritten meaning is kept, too.
          const own = harness();
          own.refs.addVocabModeWriteButton.listeners.click();
          own.type('addVocabWordInput', 'Haus');
          own.type('addVocabMeaningInput', answer);
          own.api.saveVocabCard = async () => { throw new Error('Disk full.'); };
          await own.controller.submitAddVocabCard();
          own.runTimers();
          own.escape();
          assert.equal(own.refs.addVocabMeaningInput.value, answer);
        """)

    def test_a_replaced_ai_answer_is_the_learners_own_text(self):
        self.run_script(r"""
          const conflicting = '## Example sentence\nEin anderes Haus brennt.\n\n' + answer;
          const generated = async () => {
            const h = harness();
            h.type('addVocabWordInput', 'Haus');
            h.type('addVocabSentenceInput', 'Das Haus ist alt.');
            await h.controller.askAddVocabAi();
            return h;
          };
          const edit = (h, value, inputType, start, end) => {
            const input = h.refs.addVocabMeaningInput;
            Object.assign(input, { selectionStart: start, selectionEnd: end });
            input.listeners.beforeinput({ inputType });
            h.type('addVocabMeaningInput', value);
          };

          const pasted = await generated();
          edit(pasted, conflicting, 'insertFromPaste', 0, exampleAnswer.length);
          await pasted.controller.submitAddVocabCard();
          assert.equal(pasted.saves.length, 0);
          assert.match(pasted.refs.addVocabDialogStatus.textContent, /different example sentence/);

          const cleared = await generated();
          edit(cleared, '', 'deleteContentBackward', 0, exampleAnswer.length);
          cleared.type('addVocabWordInput', 'Baum');
          cleared.type('addVocabSentenceInput', '');
          edit(cleared, answer, 'insertText', 0, 0);
          await cleared.controller.submitAddVocabCard();
          assert.equal(cleared.saves.length, 1);

          // A part of the answer replaced is still the AI's, and so is an undone replacement.
          for (const undo of [false, true]) {
            const h = await generated();
            const edited = exampleAnswer + ' Edited.';
            edit(h, edited, 'insertText', exampleAnswer.length, exampleAnswer.length);
            if (undo) {
              edit(h, 'x', 'insertText', 0, edited.length);
              edit(h, edited, 'historyUndo', 1, 1);
            }
            h.type('addVocabWordInput', 'Baum');
            await h.controller.submitAddVocabCard();
            assert.equal(h.saves.length, 0);
            assert.match(h.refs.addVocabDialogStatus.textContent, /changed after this meaning was generated/);
          }
        """)

    def test_the_words_case_counts_as_a_change(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'essen');
          await h.controller.askAddVocabAi();
          h.type('addVocabWordInput', 'Essen');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 0);
          assert.match(h.refs.addVocabDialogStatus.textContent, /changed after this meaning was generated/);
        """)

    def test_write_opens_the_editor_from_the_generate_pane(self):
        self.run_script(r"""
          const h = harness();
          assert.equal(h.refs.addVocabGeneratePane.hidden, false);
          h.refs.addVocabWriteButton.listeners.click();
          assert.equal(h.refs.addVocabGeneratePane.hidden, true);
          assert.equal(h.refs.addVocabMeaningInput.hidden, false);
          assert.equal(h.refs.addVocabMeaningInput.focusCount, 1);
          assert.equal(h.refs.addVocabRegenerateButton.textContent, 'Generate');
          h.refs.addVocabModeAiButton.listeners.click();
          assert.equal(h.refs.addVocabGeneratePane.hidden, false);
        """)

    def test_a_copied_prompt_shows_a_tick_for_a_moment(self):
        self.run_script(r"""
          const h = harness();
          const button = h.refs.addVocabCopyPromptButton;
          const classes = {};
          button.classList = { toggle(name, on) { classes[name] = on; } };
          // Basket words copy the prompt with ChatGPT connected, too.
          h.controller.openAddVocabDialog({ basketItems: [{ id: 'house', word: 'Haus', sentence: '' }] });
          await h.controller.copyAddVocabPrompt();
          assert.equal(h.copied.length, 1);
          assert.equal(classes['is-copied'], true);
          // Read out, though not shown as text.
          const heard = [];
          for (const callback of [...h.timers.values()]) {
            callback();
            heard.push(h.refs.addVocabAnnouncer.textContent);
          }
          assert.deepEqual(heard, ['Prompt copied', '']);
          await h.controller.copyAddVocabPrompt();
          assert.equal(button.title, 'Prompt copied');
          assert.equal(h.refs.addVocabDialogStatus.textContent, '');
          h.runTimers();
          assert.equal(classes['is-copied'], false);
          assert.equal(button.title, 'Copy meaning prompt');

          // Neither a failed copy nor a reopened dialog shows an earlier tick.
          await h.controller.copyAddVocabPrompt();
          h.copy = async () => { throw new Error('Clipboard blocked.'); };
          await h.controller.copyAddVocabPrompt();
          assert.equal(classes['is-copied'], false);
          assert.equal(h.refs.addVocabDialogStatus.textContent, 'Clipboard blocked.');
          h.copy = null;
          await h.controller.copyAddVocabPrompt();
          assert.equal(h.refs.addVocabDialogStatus.textContent, '');
          assert.equal(classes['is-copied'], true);
          h.escape();
          h.controller.openAddVocabDialog();
          assert.equal(classes['is-copied'], false);
        """)

    def test_a_failed_prompt_copy_is_not_a_failed_job(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          await h.controller.askAddVocabAi();
          h.copy = async () => { throw new Error('Clipboard blocked.'); };
          await h.controller.copyAddVocabPrompt();
          assert.equal(h.refs.addVocabDialogStatus.textContent, 'Clipboard blocked.');
          h.escape();
          assert.ok(h.statuses.every(status => status.tone !== 'error'));
          assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');

          // A slow copy must not report into a job that started meanwhile.
          const slow = harness();
          const copy = deferred(), ai = deferred();
          slow.type('addVocabWordInput', 'Haus');
          slow.copy = () => copy.promise;
          slow.api.getVocabMeaning = () => ai.promise;
          const copying = slow.controller.copyAddVocabPrompt();
          const asking = slow.controller.askAddVocabAi();
          copy.reject(new Error('Clipboard blocked.'));
          await copying;
          assert.equal(slow.refs.addVocabDialogStatus.textContent, '');
          ai.resolve({ meaning_markdown: exampleAnswer });
          await asking;
          assert.equal(slow.refs.addVocabDialogStatus.textContent, '');
          assert.equal(slow.refs.confirmAddVocabButton.focusCount, 1);
        """)

    def test_reopening_a_draft_asks_its_questions_again(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          await h.controller.askAddVocabAi();
          h.type('addVocabWordInput', 'Baum');
          await h.controller.submitAddVocabCard();
          h.escape();
          h.controller.openAddVocabDialog();
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 0);
          assert.match(h.refs.addVocabDialogStatus.textContent, /changed after this meaning/);

          const replace = harness();
          replace.type('addVocabWordInput', 'Haus');
          await replace.controller.askAddVocabAi();
          replace.type('addVocabMeaningInput', 'My version');
          await replace.controller.askAddVocabAi();
          replace.escape();
          replace.controller.openAddVocabDialog();
          await replace.controller.askAddVocabAi();
          assert.equal(replace.aiCalls.length, 1);
          assert.equal(replace.refs.addVocabMeaningInput.value, 'My version');
        """)

    def test_no_draft_is_reported_without_a_meaning(self):
        self.run_script(r"""
          const h = harness();
          const ai = deferred();
          h.api.getVocabMeaning = () => ai.promise;
          h.type('addVocabWordInput', 'Haus');
          const asking = h.controller.askAddVocabAi();
          h.controller.closeAddVocabDialog();
          ai.reject(new Error('ChatGPT unavailable.'));
          await asking;
          assert.match(h.controller.addVocabBusyMessage(), /waiting for its meaning/);
          h.controller.openAddVocabDialog();
          h.type('addVocabWordInput', 'Hauses');
          h.escape();
          // The failed job waits for a retry until it is cancelled.
          assert.doesNotMatch(h.statuses.at(-1).text, /draft/);
          assert.match(h.controller.addVocabBusyMessage(), /waiting for its meaning/);
          h.controller.openAddVocabDialog();
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.controller.addVocabBusyMessage(), '');
          assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), true);

          // An answer the learner emptied leaves only the word they typed.
          const emptied = harness();
          emptied.type('addVocabWordInput', 'Haus');
          await emptied.controller.askAddVocabAi();
          emptied.type('addVocabMeaningInput', '');
          emptied.escape();
          assert.match(emptied.controller.addVocabBusyMessage(), /unfinished card/);
          emptied.controller.openAddVocabDialog();
          emptied.type('addVocabWordInput', '');
          emptied.type('addVocabSentenceInput', '');
          emptied.escape();
          assert.equal(emptied.controller.addVocabBusyMessage(), '');
        """)

    def test_closing_keeps_what_was_typed_until_cancel(self):
        self.run_script(r"""
          const closeWays = {
            button: h => h.refs.closeAddVocabButton.listeners.click(),
            escape: h => h.escape(),
            backdrop: h => h.refs.addVocabDialog.listeners.click({ target: h.refs.addVocabDialog }),
          };
          for (const [way, close] of Object.entries(closeWays)) {
            const h = harness();
            h.refs.addVocabModeWriteButton.listeners.click();
            h.type('addVocabWordInput', 'Haus');
            h.type('addVocabSentenceInput', 'Das Haus ist alt.');
            h.type('addVocabMeaningInput', 'house, written by hand');
            close(h);
            assert.equal(h.refs.addVocabDialog.open, false, way);
            // A dot on the add button says so, without a line of text.
            assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');
            assert.equal(h.statuses.length, 0);
            assert.match(h.controller.addVocabBusyMessage(), /unsaved card draft/);
            assert.equal(h.controller.openAddVocabDialog({ basketItems: [{ id: 'tree', word: 'Baum' }] }), false);
            h.controller.openAddVocabDialog();
            assert.equal(h.refs.addVocabWordInput.value, 'Haus');
            assert.equal(h.refs.addVocabSentenceInput.value, 'Das Haus ist alt.');
            assert.equal(h.refs.addVocabMeaningInput.value, 'house, written by hand');
            assert.equal(h.state.vocabDeck.addDialog.mode, 'write');
            h.refs.cancelAddVocabButton.listeners.click();
            assert.equal(h.refs.addVocabWordInput.value, '');
            assert.equal(h.refs.addVocabMeaningInput.value, '');
            assert.equal(h.controller.addVocabBusyMessage(), '');
            assert.equal(h.refs.vocabAddButton.title, 'Add vocabulary card');
          }
        """)

    def test_closing_an_unfinished_card_keeps_it_and_resumes_at_the_missing_field(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabModeWriteButton.listeners.click();
          h.type('addVocabWordInput', 'Haus');
          h.escape();
          assert.equal(h.refs.vocabAddButton.title, 'Continue your unfinished card');
          assert.match(h.controller.addVocabBusyMessage(), /unfinished card/);
          const focused = h.refs.addVocabMeaningInput.focusCount;
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabWordInput.value, 'Haus');
          assert.equal(h.refs.addVocabMeaningInput.focusCount, focused + 1);
        """)

    def test_closing_without_typing_keeps_nothing(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', '   ');
          h.escape();
          assert.equal(h.controller.addVocabBusyMessage(), '');
          // Words the basket filled in are still in the basket.
          for (const basketItems of [
            [{ id: 'house', word: 'Haus', sentence: 'Das Haus ist alt.' }],
            [{ id: 'house', word: 'Haus', sentence: 'Das Haus ist alt.' }, { id: 'tree', word: 'Baum', sentence: '' }],
          ]) {
            h.controller.openAddVocabDialog({ basketItems });
            h.escape();
            assert.equal(h.controller.addVocabBusyMessage(), '');
            assert.equal(h.refs.addVocabWordInput.value, '');
          }
          h.controller.openAddVocabDialog({ basketItems: [{ id: 'house', word: 'Haus', sentence: '' }] });
          h.type('addVocabSentenceInput', 'Mein Haus ist klein.');
          h.escape();
          assert.match(h.controller.addVocabBusyMessage(), /unfinished card/);
          h.controller.openAddVocabDialog();
          assert.equal(h.refs.addVocabSentenceInput.value, 'Mein Haus ist klein.');
          assert.equal(h.state.vocabDeck.addDialog.basketItems[0].id, 'house');
        """)

    def test_enter_in_the_word_field_does_the_next_step(self):
        self.run_script(r"""
          const enter = (h, extra = {}) => h.refs.addVocabWordInput.listeners.keydown(
            { key: 'Enter', preventDefault() {}, ...extra });
          const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
          const h = harness();
          enter(h);
          await settle();
          assert.match(h.refs.addVocabDialogStatus.textContent, /Enter at least one/);
          h.type('addVocabWordInput', 'Haus');
          enter(h, { isComposing: true });
          enter(h, { repeat: true });
          await settle();
          assert.equal(h.aiCalls.length, 0);
          enter(h);
          await settle();
          assert.equal(h.aiCalls.length, 1);
          enter(h);
          await settle();
          assert.equal(h.saves.length, 1);

          const write = harness();
          write.refs.addVocabModeWriteButton.listeners.click();
          write.type('addVocabWordInput', 'Haus');
          enter(write);
          await settle();
          assert.match(write.refs.addVocabDialogStatus.textContent, /Add a meaning/);
        """)

    def test_a_failed_regenerate_focuses_regenerate(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          await h.controller.askAddVocabAi();
          h.api.getVocabMeaning = async () => { throw new Error('ChatGPT unavailable.'); };
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.addVocabRegenerateButton.focusCount, 1);
          assert.equal(h.refs.addVocabMeaningInput.focusCount, 0);
          assert.equal(h.refs.addVocabMeaningInput.value, exampleAnswer);
        """)

    def test_english_word_lets_ai_choose_the_german_word_to_save(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabModeWriteButton.listeners.click();
          assert.equal(h.refs.addVocabLanguageButton.textContent, 'DE');
          h.refs.addVocabLanguageButton.listeners.click();
          // EN always asks the AI: there is no German word to write a meaning for.
          assert.equal(h.refs.addVocabLanguageButton.textContent, 'EN');
          assert.equal(h.refs.addVocabWordLabel.textContent, 'English word(s)');
          assert.equal(h.refs.addVocabModeWriteButton.disabled, true);
          h.refs.addVocabModeWriteButton.listeners.click();
          assert.equal(h.state.vocabDeck.addDialog.mode, 'ai');
          h.type('addVocabWordInput', 'to sing');
          h.type('addVocabSentenceInput', 'I love to sing in the shower.');
          assert.match(h.refs.addVocabGenerateHint.textContent, /find the German word/);
          h.api.getVocabMeaning = async payload => {
            h.aiCalls.push(payload);
            return { meaning_markdown: '## Example sentence\nIch singe gern unter der Dusche.\n\n**Dictionary form:** singen\n\nTo sing.' };
          };
          await h.controller.askAddVocabAi();
          assert.match(h.aiCalls[0].prompt, /English input rules/);
          assert.match(h.aiCalls[0].prompt, /I love to sing in the shower/);
          assert.match(h.aiCalls[0].prompt, /## Example sentence/);
          // The German word fills the field, back in DE, for the learner to check.
          assert.equal(h.refs.addVocabWordInput.value, 'singen');
          assert.equal(h.refs.addVocabLanguageButton.textContent, 'DE');
          assert.equal(h.refs.addVocabSentenceInput.value, 'Ich singe gern unter der Dusche.');
          assert.match(h.refs.addVocabDialogStatus.textContent, /German word "singen"/);
          assert.equal(h.saves.length, 0);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].word, 'singen');
          assert.equal(h.saves[0].context, 'Ich singe gern unter der Dusche.');
          assert.match(h.saves[0].meaning_markdown, /Dictionary form:\*\* singen/);
        """)

    def test_english_words_make_one_german_card_each_or_fail_without_one(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabLanguageButton.listeners.click();
          h.type('addVocabWordInput', 'to sing, to dance');
          h.api.getVocabMeaning = async payload => {
            h.aiCalls.push(payload);
            return { meaning_markdown: '# Vocabulary card: to sing\n\n**Dictionary form:** singen\n\nTo sing.' };
          };
          await h.controller.askAddVocabAi();
          assert.match(h.refs.addVocabDialogStatus.textContent, /missing a German word/);
          assert.equal(h.refs.addVocabWordInput.value, 'to sing, to dance');
          assert.equal(h.refs.addVocabLanguageButton.textContent, 'EN');
          h.api.getVocabMeaning = async () => ({ meaning_markdown: [
            '# Vocabulary card: to sing', '## Example sentence', 'Wir singen.', '', '**Dictionary form:** singen', '', 'To sing.',
            '', '# Vocabulary card: to dance', '## Example sentence', 'Sie tanzt.', '', '**Dictionary form:** tanzen', '', 'To dance.',
          ].join('\n') });
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.addVocabWordInput.value, 'singen, tanzen');
          assert.match(h.refs.addVocabDialogStatus.textContent, /"singen", "tanzen"/);
          await h.controller.submitAddVocabCard();
          assert.deepEqual(h.saves.map(save => [save.word, save.context]), [['singen', 'Wir singen.'], ['tanzen', 'Sie tanzt.']]);
          const prompt = buildManualVocabPrompt('to sing, to dance', { english: true });
          assert.match(prompt, /Keep each card heading as the English target word/);
          // Entries that chose the same German word keep the first card.
          assert.deepEqual(germanCardsFromEnglishAnswer([
            '# Vocabulary card: to speak', '**Dictionary form:** sprechen', 'To speak.',
            '# Vocabulary card: to talk', '**Dictionary form:** sprechen', 'To talk.',
          ].join('\n'), 'to speak, to talk').map(card => card.word), ['sprechen']);
        """)

    def test_pasted_answer_in_english_mode_fills_the_german_word_before_saving(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabLanguageButton.listeners.click();
          h.type('addVocabWordInput', 'the tree');
          await h.controller.copyAddVocabPrompt();
          assert.match(h.copied[0], /English input rules/);
          h.refs.addVocabWriteButton.listeners.click();
          h.type('addVocabMeaningInput', '**Dictionary form:** der Baum\n\nTree.');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 0);
          assert.equal(h.refs.addVocabWordInput.value, 'der Baum');
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves[0].word, 'der Baum');
        """)


    def test_dictionary_form_of_an_english_entry_is_a_clean_german_word(self):
        self.run_script(r"""
          for (const [line, word] of [
            ['**Dictionary form:** singen', 'singen'],
            ['**Dictionary form:** **wissen**', 'wissen'],
            ['Dictionary form: wissen (weiß, wusste, hat gewusst)', 'wissen'],
            ['**Dictionary form:** der Baum, -e', 'der Baum'],
            ['**Dictionary form:** der Baum (pl. die Bäume)', 'der Baum'],
            ['**Dictionary form:** wissen / kennen', 'wissen'],
            ['**Dictionary form:** "sich erinnern"', 'sich erinnern'],
          ]) {
            assert.equal(dictionaryFormFromMeaning(line + '\n\nMeaning.'), word);
          }
          assert.equal(dictionaryFormFromMeaning('No line here.'), '');
        """)

    def test_english_basket_word_is_removed_and_own_sentence_kept_when_carded(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [{ id: 'sing', word: 'to sing', sentence: '' }] });
          h.refs.addVocabLanguageButton.listeners.click();
          h.api.getVocabMeaning = async () => ({ meaning_markdown: '## Example sentence\nWir singen.\n\n**Dictionary form:** singen\n\nTo sing.' });
          await h.controller.askAddVocabAi();
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves[0].word, 'singen');
          assert.deepEqual(h.removed, ['sing']);

          // A pasted answer without an example keeps the learner's sentence.
          const p = harness();
          p.refs.addVocabLanguageButton.listeners.click();
          p.type('addVocabWordInput', 'the tree');
          p.type('addVocabSentenceInput', 'Der Baum im Garten ist alt.');
          p.refs.addVocabWriteButton.listeners.click();
          p.type('addVocabMeaningInput', '**Dictionary form:** der Baum\n\nTree.');
          await p.controller.submitAddVocabCard();
          assert.equal(p.refs.addVocabSentenceInput.value, 'Der Baum im Garten ist alt.');
          await p.controller.submitAddVocabCard();
          assert.equal(p.saves[0].word, 'der Baum');
          assert.equal(p.saves[0].context, 'Der Baum im Garten ist alt.');
        """)

    def test_english_sentence_for_an_english_word_is_saved_in_german(self):
        self.run_script(r"""
          const h = harness();
          h.refs.addVocabLanguageButton.listeners.click();
          h.type('addVocabWordInput', 'to look suspicious');
          h.type('addVocabSentenceInput', 'The person who entered the institute looked suspicious');
          const card = example => [
            '## Example sentence', example, '', '**Dictionary form:** verdächtig aussehen', '',
            '## Sentence translation', 'The person who entered the institute looked suspicious.', '', '## Meaning in this sentence', 'To look suspicious.',
          ].join('\n');
          // An "example" that is its own English translation is English.
          h.api.getVocabMeaning = async payload => {
            h.aiCalls.push(payload);
            return { meaning_markdown: card('The person who entered the institute looked suspicious.') };
          };
          await h.controller.askAddVocabAi();
          assert.match(h.aiCalls[0].prompt, /translate it into natural German using the chosen word/);
          assert.match(h.refs.addVocabDialogStatus.textContent, /no German example sentence/);
          assert.equal(h.refs.addVocabWordInput.value, 'to look suspicious');

          h.api.getVocabMeaning = async () => ({
            meaning_markdown: card('Die Person, die das Institut betrat, sah verdächtig aus.'),
          });
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.addVocabSentenceInput.value, 'Die Person, die das Institut betrat, sah verdächtig aus.');
          assert.match(h.refs.addVocabDialogStatus.textContent, /replaced with a German one/);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves[0].word, 'verdächtig aussehen');
          assert.equal(h.saves[0].surface_word, 'verdächtig aussehen');
          assert.equal(h.saves[0].context, 'Die Person, die das Institut betrat, sah verdächtig aus.');
        """)

    def test_english_sentence_for_a_german_word_is_translated_before_saving(self):
        self.run_script(r"""
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          h.type('addVocabSentenceInput', 'Our house is small.');
          h.api.getVocabMeaning = async payload => {
            h.aiCalls.push(payload);
            return { meaning_markdown: '**German sentence:** Unser Haus ist klein.\n\n' + answer };
          };
          await h.controller.askAddVocabAi();
          assert.match(h.aiCalls[0].prompt, /Sentence language rules/);
          assert.equal(h.refs.addVocabSentenceInput.value, 'Unser Haus ist klein.');
          assert.equal(h.refs.addVocabMeaningInput.value, answer);
          assert.match(h.refs.addVocabDialogStatus.textContent, /translated into German/);
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].context, 'Unser Haus ist klein.');
          assert.equal(h.saves[0].meaning_markdown, answer);

          // A pasted answer fills the German sentence in for review first.
          const p = harness();
          p.refs.addVocabModeWriteButton.listeners.click();
          p.type('addVocabWordInput', 'Haus');
          p.type('addVocabSentenceInput', 'Our house is small.');
          p.type('addVocabMeaningInput', '**German sentence:** Unser Haus ist klein.\n\n' + answer);
          await p.controller.submitAddVocabCard();
          assert.equal(p.saves.length, 0);
          assert.equal(p.refs.addVocabSentenceInput.value, 'Unser Haus ist klein.');
          await p.controller.submitAddVocabCard();
          assert.equal(p.saves[0].context, 'Unser Haus ist klein.');

          assert.deepEqual(germanSentenceFromMeaning(answer), { sentence: '', markdown: answer });
        """)

    def test_seen_as_names_only_forms_seen_in_a_text(self):
        self.run_script(r"""
          const context = (surface_word, source_title) => ({ context: 'x', surface_word, source_title });
          assert.equal(vocabCardSeenAsWord({ word: 'das Haus', surface_word: 'Häusern',
            contexts: [context('Häusern', 'Mein Text')] }), 'Häusern');
          // Add vocabulary card has no source text, whatever was entered.
          assert.equal(vocabCardSeenAsWord({ word: 'verdächtig aussehen', surface_word: 'to look suspicious',
            contexts: [context('to look suspicious', '')] }), '');
          assert.equal(vocabCardSeenAsWord({ word: 'das Haus', surface_word: 'das Haus',
            contexts: [context('das Haus', 'Mein Text')] }), '');
        """)

    def test_an_english_sentence_is_never_saved(self):
        self.run_script(r"""
          for (const [sentence, english] of [
            ['He looked suspicious', true], ['Our house is small.', true],
            ['Die Person sah verdächtig aus.', false], ['Unser Haus ist klein.', false], ['Wir singen.', false],
          ]) {
            assert.equal(isEnglishSentence(sentence), english, sentence);
          }
          assert.equal(isEnglishSentence('Sehr gut.', 'Sehr gut'), true);

          // EN: no example and a reworded translation still refuse the English sentence.
          const h = harness();
          h.refs.addVocabLanguageButton.listeners.click();
          h.type('addVocabWordInput', 'to look suspicious');
          h.type('addVocabSentenceInput', 'He looked suspicious');
          const reworded = '**Dictionary form:** verdächtig aussehen\n\n## Sentence translation\nHe looked rather suspicious.\n\nTo look suspicious.';
          h.api.getVocabMeaning = async () => ({ meaning_markdown: reworded });
          await h.controller.askAddVocabAi();
          assert.match(h.refs.addVocabDialogStatus.textContent, /no German example sentence/);
          assert.equal(h.refs.addVocabSentenceInput.value, 'He looked suspicious');

          // EN paste: the same answer is refused and the sentence stays.
          h.refs.addVocabWriteButton.listeners.click();
          h.type('addVocabMeaningInput', reworded);
          await h.controller.submitAddVocabCard();
          assert.match(h.refs.addVocabDialogStatus.textContent, /no German example sentence/);
          assert.equal(h.refs.addVocabSentenceInput.value, 'He looked suspicious');
          assert.equal(h.refs.addVocabWordInput.value, 'to look suspicious');
          assert.equal(h.saves.length, 0);

          // DE: an answer that ignores the translation rule is refused.
          const d = harness();
          d.type('addVocabWordInput', 'Haus');
          d.type('addVocabSentenceInput', 'Our house is small.');
          d.api.getVocabMeaning = async () => ({ meaning_markdown: answer });
          await d.controller.askAddVocabAi();
          assert.match(d.refs.addVocabDialogStatus.textContent, /no German sentence/);
          assert.equal(d.refs.addVocabSentenceInput.value, 'Our house is small.');

          // DE, written meaning: an English sentence is refused.
          const w = harness();
          w.refs.addVocabModeWriteButton.listeners.click();
          w.type('addVocabWordInput', 'Haus');
          w.type('addVocabSentenceInput', 'Our house is small.');
          w.type('addVocabMeaningInput', 'house');
          await w.controller.submitAddVocabCard();
          assert.match(w.refs.addVocabDialogStatus.textContent, /Write the sentence in German/);
          assert.equal(w.saves.length, 0);
        """)

    def test_german_sentence_line_is_handled_only_when_it_translates_a_complete_answer(self):
        self.run_script(r"""
          // The sentence may sit on the line after the label.
          assert.deepEqual(germanSentenceFromMeaning('**German sentence:**\nUnser Haus ist klein.\n\n' + answer),
            { sentence: 'Unser Haus ist klein.', markdown: answer });

          // An incomplete answer keeps the learner's sentence and the line.
          const h = harness();
          h.type('addVocabWordInput', 'Haus');
          h.type('addVocabSentenceInput', 'Our house is small.');
          const broken = '**German sentence:** Unser Haus ist klein.';
          h.api.getVocabMeaning = async () => ({ meaning_markdown: broken });
          await h.controller.askAddVocabAi();
          assert.equal(h.refs.addVocabSentenceInput.value, 'Our house is small.');
          assert.equal(h.refs.addVocabMeaningInput.value, broken);

          // A line repeating a German sentence is dropped without a note.
          const g = harness();
          g.type('addVocabWordInput', 'Haus');
          g.type('addVocabSentenceInput', 'Unser Haus ist klein');
          g.api.getVocabMeaning = async () => ({ meaning_markdown: '**German sentence:** Unser Haus ist klein.\n\n' + answer });
          await g.controller.askAddVocabAi();
          assert.equal(g.refs.addVocabDialogStatus.textContent, '');
          assert.equal(g.refs.addVocabMeaningInput.value, answer);
          await g.controller.submitAddVocabCard();
          assert.equal(g.saves[0].context, 'Unser Haus ist klein');

          const p = harness();
          p.refs.addVocabModeWriteButton.listeners.click();
          p.type('addVocabWordInput', 'Haus');
          p.type('addVocabSentenceInput', 'Unser Haus ist klein');
          p.type('addVocabMeaningInput', '**German sentence:** Unser Haus ist klein.\n\n' + answer);
          await p.controller.submitAddVocabCard();
          assert.equal(p.saves.length, 1);
          assert.equal(p.saves[0].meaning_markdown, answer);
        """)

if __name__ == "__main__":
    unittest.main()
