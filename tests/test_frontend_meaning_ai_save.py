import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
HARNESS = r"""
import assert from 'node:assert/strict';
import { createAppState, emptyVocabMeaningState } from './static/js/state.js';
import { createSpeechMeaningHelpers, createSpeechMeaningsController } from './static/js/speech/meanings.js';

globalThis.Audio = class {};

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
async function flush() { for (let i = 0; i < 20; i++) await Promise.resolve(); }
const answer = { lemma: 'das Haus', meaning_markdown: '**Dictionary form:** das Haus\n\nHouse.' };

function harness({ speech = true } = {}) {
  const state = createAppState();
  const line = { id: 4, german: 'Das Haus ist alt.', speech_meanings: [] };
  state.currentItem = { slug: 'demo', title: 'Demo', lines: [line] };
  Object.assign(state.vocab, {
    mode: 'vocab', word: 'haus', surfaceWord: 'Haus', tokenIndex: '1',
    context: line.german, requestId: 1,
  });
  const ai = deferred(), save = deferred();
  const aiCalls = [], saves = [], timers = new Map(), views = [];
  let nextTimer = 0, focusCount = 0, cardCalls = 0, button;
  const document = { activeElement: null, querySelector: () => null };
  class HTMLElement {}
  class HTMLButtonElement extends HTMLElement {
    constructor() {
      super();
      this.disabled = false;
      this.classList = { add() {}, remove() {} };
    }
    addEventListener() {}
    focus() {
      assert.equal(this.disabled, false);
      focusCount++;
      document.activeElement = this;
    }
  }
  const panel = {
    querySelector(selector) {
      if (selector === "button[data-action='save-vocab']") return button;
      if (selector === "[data-role='speech-meaning-preview']") return { animate() { views.push('fade'); } };
      return null;
    },
  };
  const controller = createSpeechMeaningsController({
    state, helpers: createSpeechMeaningHelpers(),
    refs: { speechControlPanel: panel, controlPanel: panel },
    callbacks: {
      currentLine: () => line,
      currentPracticeSourceItem: () => state.currentItem,
      currentSessionIsSpeech: () => speech,
      emptyVocabMeaningState,
      getApi: () => ({
        getVocabMeaning(payload) { aiCalls.push(payload); return ai.promise; },
        saveLibrarySpeechMeaning(payload) { saves.push(payload); return save.promise; },
      }),
      applyUpdatedSavedItem(item) {
        line.speech_meanings = item.lines[0].speech_meanings;
        state.currentItem = { ...item, lines: [line] };
      },
      clearVocabSaveState() { state.vocab.saveState = ''; },
      saveCurrentVocabCard() { cardCalls++; },
      renderContextPanel() {
        const meaning = state.vocab.meaning;
        views.push(meaning.asking ? 'loading' : meaning.viewMode);
        document.activeElement = null;
        button = new HTMLButtonElement();
        button.disabled = state.vocab.meaning.asking
          || (!state.vocab.meaning.saving && !controller.speechMeaningReadyForFlashcard());
      },
    },
    windowRef: {
      document, HTMLElement, HTMLButtonElement,
      HTMLTextAreaElement: class extends HTMLElement {},
      setTimeout(callback) { const id = ++nextTimer; timers.set(id, callback); return id; },
      clearTimeout(id) { timers.delete(id); },
    },
  });
  return {
    state, line, controller, ai, save, aiCalls, saves, timers, document, views,
    get button() { return button; },
    get focusCount() { return focusCount; },
    get cardCalls() { return cardCalls; },
    finishSave() {
      save.resolve({ slug: 'demo', lines: [{ ...line, speech_meanings: [{ ...saves[0] }] }] });
    },
  };
}
"""


class FrontendMeaningAiSaveTests(unittest.TestCase):
    def run_script(self, script):
        if not shutil.which("node"):
            self.skipTest("Node is required to exercise automatic meaning saves")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT / "static/js", root / "static/js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_ai_meaning_is_saved_and_flashcard_focused_in_both_practice_modes(self):
        self.run_script(r"""
          for (const speech of [true, false]) {
            const h = harness({ speech });
            const asking = h.controller.askSpeechMeaningAi();
            assert.equal(h.state.vocab.meaning.asking, true);
            h.ai.resolve(answer); await flush();
            assert.equal(h.saves.length, 1);
            assert.equal(h.saves[0].meaning_markdown, answer.meaning_markdown);
            assert.equal(h.saves[0].word, 'haus');
            assert.equal(h.saves[0].context, h.line.german);
            assert.equal(h.saves[0].line_id, 4);
            assert.equal(h.state.vocab.meaning.saving, true);
            assert.deepEqual(h.views, ['loading']);
            h.finishSave(); await asking;
            assert.equal([...h.state.vocab.meaningDrafts.values()][0].dirty, false);
            assert.ok(!h.views.includes('edit'));
            assert.deepEqual(h.views.slice(-2), ['preview', 'fade']);
            assert.equal(h.state.vocab.meaning.asking, false);
            assert.equal(h.state.vocab.meaning.saving, false);
            assert.equal(h.state.vocab.meaning.viewMode, 'preview');
            assert.equal(h.state.vocab.meaning.status, '');
            assert.equal(h.controller.speechMeaningReadyForFlashcard(), true);
            assert.equal(h.document.activeElement, h.button);
            assert.ok(h.focusCount >= 1);
            assert.equal(h.cardCalls, 0, 'creating a flashcard remains an explicit action');
            assert.equal(h.timers.size, 0, 'a later status render must not steal focus');
          }
        """)

    def test_failed_save_keeps_generated_meaning_for_manual_retry(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.ai.resolve(answer); await flush();
          h.save.reject(new Error('Disk is full')); await asking;
          assert.equal([...h.state.vocab.meaningDrafts.values()][0].dirty, true);
          assert.equal(h.state.vocab.meaning.draftMarkdown, answer.meaning_markdown);
          assert.equal(h.state.vocab.meaning.error, true);
          assert.equal(h.state.vocab.meaning.status, 'Disk is full');
          assert.equal(h.state.vocab.meaning.saving, false);
          assert.ok(!h.views.includes('fade'));
          assert.equal(h.controller.speechMeaningReadyForFlashcard(), false);
          assert.equal(h.cardCalls, 0);
        """)

    def test_late_save_only_clears_the_matching_draft(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.ai.resolve(answer); await flush();
          h.state.vocab.meaning.draftMarkdown = 'Newer edit';
          h.controller.saveSpeechMeaningDraftForActiveWord();
          h.controller.clearActiveVocabHelp();
          h.finishSave(); await asking;
          const [draft] = h.state.vocab.meaningDrafts.values();
          assert.equal(draft.draftMarkdown, 'Newer edit');
          assert.equal(draft.dirty, true);
        """)

    def test_failed_or_empty_ai_response_does_not_save_or_clear_existing_meaning(self):
        self.run_script(r"""
          for (const empty of [true, false]) {
            const h = harness();
            h.state.vocab.meaning.draftMarkdown = 'Existing meaning';
            const asking = h.controller.askSpeechMeaningAi();
            if (empty) h.ai.resolve({ meaning_markdown: '  ' });
            else h.ai.reject(new Error('ChatGPT is unavailable'));
            await asking;
            assert.equal(h.saves.length, 0);
            assert.equal(h.state.vocab.meaning.draftMarkdown, 'Existing meaning');
            assert.equal(h.state.vocab.meaning.error, true);
            assert.equal(h.state.vocab.meaning.asking, false);
            assert.equal(h.focusCount, 0);
          }
        """)

    def test_leaving_word_does_not_save_or_steal_focus_and_returning_saves_cached_answer(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.state.vocab.requestId++;
          h.state.vocab.word = 'alt';
          h.state.vocab.surfaceWord = 'alt';
          h.state.vocab.tokenIndex = '3';
          h.state.vocab.meaning = emptyVocabMeaningState();
          h.ai.resolve(answer); await asking;
          assert.equal(h.saves.length, 0);
          assert.equal(h.focusCount, 0);
          assert.equal(h.state.vocab.meaning.draftMarkdown, '');
          await h.controller.activateSpeechMeaningWord('Haus', '1', 'haus', h.line.german);
          await flush();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 1);
          assert.equal(h.saves[0].word, 'haus');
          assert.equal(h.views.at(-1), 'preview', 'a cached answer should replace the previous word immediately');
          h.finishSave(); await flush();
          assert.equal(h.controller.speechMeaningReadyForFlashcard(), true);
          assert.equal(h.document.activeElement, h.button);
        """)

    def test_connect_message_without_chatgpt_settles_once_connected(self):
        self.run_script(r"""
          const h = harness();
          h.state.serverStatus = { ai_ready: false };
          await h.controller.askSpeechMeaningAi();
          assert.equal(h.aiCalls.length, 0);
          assert.match(h.state.vocab.meaning.status, /Connect ChatGPT/);
          assert.equal(h.state.vocab.meaning.error, true);
          h.state.serverStatus = { ai_ready: true };
          h.controller.syncSpeechMeaningAiReadiness();
          assert.equal(h.state.vocab.meaning.status, '');
          assert.equal(h.state.vocab.meaning.error, false);
        """)

    def test_answer_already_asked_for_is_applied_without_chatgpt(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.state.vocab.requestId++;
          h.state.vocab.word = 'alt';
          h.state.vocab.surfaceWord = 'alt';
          h.state.vocab.tokenIndex = '3';
          h.state.vocab.meaning = emptyVocabMeaningState();
          h.ai.resolve(answer); await asking;
          h.state.serverStatus = { ai_ready: false };
          h.state.vocab.requestId++;
          Object.assign(h.state.vocab, { word: 'haus', surfaceWord: 'Haus', tokenIndex: '1' });
          h.state.vocab.meaning = emptyVocabMeaningState();
          const resuming = h.controller.askSpeechMeaningAi();
          await flush();
          assert.equal(h.aiCalls.length, 1);
          assert.doesNotMatch(h.state.vocab.meaning.status, /Connect ChatGPT/);
          assert.equal(h.saves.length, 1);
          h.finishSave(); await resuming;
          assert.equal(h.controller.speechMeaningReadyForFlashcard(), true);
        """)

    def test_applied_ai_answer_is_not_resumed_when_the_word_is_reactivated(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.ai.resolve(answer); await flush();
          h.finishSave(); await asking;
          // The user deletes the saved meaning, then returns to the word.
          h.line.speech_meanings = [];
          assert.equal(h.controller.resumeSpeechMeaningRequestForActiveWord(), false);
          await flush();
          assert.equal(h.saves.length, 1, 'the old answer must not be written back');
        """)

    def test_asking_again_after_deleting_applied_answer_starts_a_new_request(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.ai.resolve(answer); await flush();
          h.finishSave(); await asking;
          // The user deletes the saved meaning, then asks AI again.
          h.line.speech_meanings = [];
          // (The harness answers every AI call with the same settled promise.)
          void h.controller.askSpeechMeaningAi();
          await flush();
          assert.equal(h.aiCalls.length, 2, 'the old answer must not be reused');
          assert.equal(h.saves.length, 2, 'the new answer goes through the save workflow');
        """)

    def test_reusing_saved_ai_answer_focuses_flashcard_without_another_write(self):
        self.run_script(r"""
          const h = harness();
          const asking = h.controller.askSpeechMeaningAi();
          h.ai.resolve(answer); await flush();
          h.finishSave(); await asking;
          const previousFocusCount = h.focusCount;
          await h.controller.askSpeechMeaningAi();
          assert.equal(h.aiCalls.length, 1);
          assert.equal(h.saves.length, 1);
          assert.equal(h.state.vocab.meaning.viewMode, 'preview');
          assert.equal(h.document.activeElement, h.button);
          assert.ok(h.focusCount > previousFocusCount);
        """)


if __name__ == "__main__":
    unittest.main()
