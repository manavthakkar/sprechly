import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
import assert from 'node:assert/strict';
import { createAppState } from './static/js/state.js';
import { buildManualVocabPrompt, createVocabDeckController } from './static/js/vocab/deck.js';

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
    'addVocabSentenceInput', 'addVocabMeaningInput', 'addVocabMeaningPreview', 'addVocabDialogStatus',
    'vocabSearchInput']) {
    refs[name] = new Element();
  }
  for (const name of ['vocabAddButton', 'confirmAddVocabButton', 'cancelAddVocabButton',
    'addVocabAskAiButton', 'addVocabCopyPromptButton', 'addVocabPreviewButton',
    'vocabStartReviewButton', 'vocabExportButton', 'vocabRevealButton', 'vocabEndReviewButton']) {
    refs[name] = new HTMLButtonElement();
  }
  refs.addVocabDialog = new Dialog();
  refs.vocabRatingButtonList = [];
  refs.vocabFilterButtons = [];
  const aiCalls = [], saves = [], removed = [], statuses = [];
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
    root: { contains: () => true },
    windowRef: { HTMLDialogElement: Dialog, requestAnimationFrame: callback => callback() },
  });
  controller.bindEvents();
  controller.openAddVocabDialog();
  return { state, refs, api, controller, aiCalls, saves, removed, statuses };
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
          assert.match(h.refs.addVocabDialogStatus.textContent, /Connect ChatGPT/);
          assert.equal(h.refs.confirmAddVocabButton.textContent, 'Create Manually');
          assert.equal(h.refs.confirmAddVocabButton.disabled, false);
          h.refs.addVocabMeaningInput.value = answer;
          await h.controller.submitAddVocabCard();
          assert.equal(h.saves.length, 1);
        """)

    def test_button_generates_and_creates_card_with_example_sentence(self):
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
          assert.equal(h.refs.addVocabAskAiButton.textContent, 'Asking AI');
          for (const name of ['addVocabAskAiButton', 'confirmAddVocabButton',
            'addVocabWordInput', 'addVocabSentenceInput', 'addVocabMeaningInput']) {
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
          assert.equal(h.saves.length, 1);
          assert.equal(h.state.vocabDeck.addDialog.pending, false);
          assert.equal(h.refs.addVocabAskAiButton.textContent, 'Ask AI');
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
            assert.equal(h.saves.length, 1);
            assert.equal(h.saves[0].word, 'Haus');
            assert.equal(h.saves[0].context, 'Unser Haus ist klein.');
            assert.deepEqual(h.removed, ['house']);
            assert.equal(h.refs.addVocabDialog.open, false);
            assert.equal(h.state.vocabDeck.review.active, true);
            assert.deepEqual(Object.values(h.refs).map(ref => ref.focusCount), focusCounts);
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
          const asking = h.controller.askAddVocabAi();
          for (let i = 0; i < 10; i++) await Promise.resolve();
          assert.equal(h.refs.confirmAddVocabButton.textContent, 'Creating');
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
            assert.equal(h.saves.length, 1);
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
          const asking = h.controller.askAddVocabAi();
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
          assert.match(h.refs.addVocabDialogStatus.textContent, /Press Ask AI again/);
          h.refs.addVocabMeaningInput.value = 'My edited notes';
          h.refs.addVocabMeaningInput.listeners.input();
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 0);
          await h.controller.askAddVocabAi();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 1);
        """)

    def test_ai_example_sentence_differing_from_supplied_sentence_still_saves(self):
        self.run_script(r"""
          const h = harness();
          h.controller.openAddVocabDialog({ basketItems: [
            { id: 'house', word: 'Haus', sentence: 'Das Haus ist sehr alt.' },
          ] });
          await h.controller.askAddVocabAi();
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].context, 'Das Haus ist sehr alt.');
          assert.doesNotMatch(h.statuses.map(s => s.text).join(' '), /pasted meaning/);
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
          const asking = h.controller.askAddVocabAi();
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
          const asking = h.controller.askAddVocabAi();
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
          const asking = h.controller.askAddVocabAi();
          h.controller.closeAddVocabDialog();
          await asking;
          h.controller.setStatus('Card deleted.');
          h.controller.openAddVocabDialog();
          h.refs.cancelAddVocabButton.listeners.click();
          assert.equal(h.statuses.at(-1).text, 'Card deleted.');

          const again = harness();
          again.refs.addVocabWordInput.value = 'Haus';
          again.api.saveVocabCard = async () => { throw new Error('Disk write failed.'); };
          const second = again.controller.askAddVocabAi();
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


if __name__ == "__main__":
    unittest.main()
