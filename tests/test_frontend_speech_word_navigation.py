import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { createSpeechPlaybackController } from './static/js/speech/playback.js';
import { createSpeechMeaningHelpers, createSpeechMeaningsController } from './static/js/speech/meanings.js';
import { createSpeechShortcutHandler } from './static/js/speech/shortcuts.js';
import { tokenizePracticeGerman } from './static/js/practice/text-context.js';

class Element {
  constructor() {
    this.dataset = {}; this.style = {}; this.classes = new Set();
    this.classList = {
      add: name => this.classes.add(name), remove: name => this.classes.delete(name),
      contains: name => this.classes.has(name),
      toggle: (name, on) => on ? this.classes.add(name) : this.classes.delete(name),
    };
    this.offsetTop = 0; this.offsetHeight = 20;
  }
  setAttribute() {}
}
const words = ['Eins', 'zwei', 'drei', 'vier'].map((surfaceWord, index) => {
  const word = new Element();
  word.dataset = { tokenIndex: String(index), surfaceWord, contextSentence: 'Eins zwei drei vier.' };
  word.textContent = surfaceWord; word.offsetTop = index * 100;
  return word;
});
const copy = new Element(); copy.querySelectorAll = () => words;
const card = new Element(); card.querySelector = () => copy;
card.clientHeight = 100; card.scrollHeight = 500; card.scrollTop = 0;
const intervals = new Map(); let nextTimer = 0;
const windowRef = {
  HTMLElement: Element, HTMLButtonElement: class extends Element {}, SVGElement: class {},
  HTMLTextAreaElement: class extends Element {}, document: {},
  location: { href: 'http://localhost/' }, performance: { now: () => 1000 },
  getComputedStyle: () => ({ lineHeight: '20px' }),
  setInterval(callback) { const id = ++nextTimer; intervals.set(id, callback); return id; },
  clearInterval(id) { intervals.delete(id); }, setTimeout: () => 0, clearTimeout() {},
};
const audioListeners = new Map();
const audio = {
  src: '/source.wav', currentTime: 14.5, duration: 20, readyState: 4,
  paused: false, seeking: false, plays: 0,
  getAttribute() { return this.src; },
  pause() { this.paused = true; },
  async play() { this.paused = false; this.plays++; }, load() {},
  addEventListener(name, callback) { audioListeners.set(name, callback); },
  removeEventListener(name) { audioListeners.delete(name); },
};
const line = { id: 1, german: 'Eins zwei drei vier.', audio_url: '/source.wav',
  audio_start: 10, audio_end: 18, word_timings: [
    { word_index: 0, start: 10, end: 12 }, { word_index: 1, start: 12, end: 14 },
    { word_index: 2, start: 14, end: 16 }, { word_index: 3, start: 16, end: 18 },
  ],
};
const state = {
  audio, currentItem: { slug: 'demo' }, savedPreview: { item: null }, savedLibrary: { items: [] },
  speech: { wordIndex: 2, playing: true, audioEnabled: true, speed: 1, audioRequestId: 0,
    autoscrollEnabled: false, pendingResumeWordIndex: null },
  vocab: { mode: 'transcript', requestId: 0, savingCard: false, meaningDrafts: new Map(),
    meaningRequests: new Map(), meaning: { saving: false, draftMarkdown: '' } },
};
let speech = true, visible = true, finalizing = false, unsaved = false, recordingGate = null;
let previous = 0, next = 0, forcedSeeks = 0, video;
const startOptions = [];
const savedProgress = [], marks = [], recordingStatuses = [];
let progress;
const currentSessionIsSpeech = () => speech;
const playback = createSpeechPlaybackController({ state, refs: { sentenceCard: card }, windowRef,
  callbacks: {
    currentLine: () => line, currentSessionIsSpeech, tokenizePracticeGerman,
    speechTakeFinalizing: () => finalizing,
    startSpeechTurnRecording(options) { startOptions.push(options); return recordingGate; },
    speechWordNavigationBlocked: () => unsaved || state.vocab.meaning.saving || state.vocab.savingCard,
    setRecordingStatus(text) { recordingStatuses.push(text); },
    clearActiveVocabHelp() { state.vocab.mode = 'transcript'; },
    clearAudioListeners() { state.audioCleanup?.(); },
    updateProgress() { progress?.scheduleTimedPlaybackProgressSave(); },
    persistSpeechPlaybackProgress(options) {
      if (progress) return progress.persistTimedPlaybackProgress(options);
      savedProgress.push(state.speech.wordIndex);
    },
    syncSpeechVideo(options) {
      video = playback.speechVideoPlaybackSnapshot();
      if (options?.forceSeek) forcedSeeks++;
    },
  },
});
const meanings = createSpeechMeaningsController({ state, windowRef,
  helpers: createSpeechMeaningHelpers(), refs: { sentenceCard: card },
  callbacks: {
    currentLine: () => line, currentSessionIsSpeech,
    speechWordElements: () => words,
    normalizeVocabWord: word => word.toLowerCase(),
    getApi: () => ({ async saveLibrarySpeechMark(payload) { marks.push(payload); return { slug: 'demo' }; } }),
    async pausePlaybackForVocabLookup() { if (state.speech.playing) await playback.pauseSpeechWordPlayback(); },
  },
});
const listeners = {};
const app = readFileSync('./static/js/app.js', 'utf8');
const keyboardSource = app.slice(app.indexOf('window.addEventListener("keydown", async (event) => {'),
  app.indexOf('window.addEventListener("beforeunload"'));
runInNewContext(keyboardSource, {
  window: { addEventListener(name, listener) { listeners[name] = listener; } }, state,
  practiceTabIsVisible: () => visible, currentSessionIsSpeech, currentLines: () => [line],
  letterShortcutBlocked: target => target === 'input',
  speechShortcutHandler: createSpeechShortcutHandler({ callbacks: {
    speechSessionActive: () => visible && speech, speechTextLoaded: () => true,
    currentWordIndex: () => state.speech.wordIndex, speechWordCount: () => words.length,
    toggleSpeechMark: () => meanings.toggleSpeechMark(),
  } }),
  shouldIgnoreSpeechWordNavigationShortcut: target => ['input', 'dialog'].includes(target),
  persistTimedPlaybackProgress() { savedProgress.push(state.speech.wordIndex); },
  shouldIgnoreTransportShortcuts: target => ['input', 'button'].includes(target),
  speechMeaningHasSavableChange: () => unsaved,
  speechPlaybackController: playback, speechMeaningsController: meanings,
  async handlePlayPauseAction() {
    if (state.speech.playing) await playback.pauseSpeechWordPlayback();
    else await playback.startSpeechWordPlayback();
  },
  async handlePreviousAction() { previous++; }, async handleNextAction() { next++; },
});
async function press(key, options = {}) {
  const event = { key, code: key === ' ' ? 'Space' : key, target: 'body',
    preventDefault() { this.defaultPrevented = true; }, ...options };
  await listeners.keydown(event);
  return event;
}
function release(key) {
  listeners.keyup({ key, target: 'body' });
}
"""


class FrontendSpeechWordNavigationTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise speech word navigation")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=temp_root, text=True, capture_output=True, check=False, timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_card_source_protects_notes_centers_once_and_waits_for_playback(self):
        self.run_node_script("""
          const { createVocabSourceController } = await import('./static/js/vocab/source.js');
          const item = { slug: 'demo', created_at: 'original', lines: [line], playback_progress: { word_index: 1 } };
          state.activeTab = 'vocab';
          state.savedLibrary.items = [item];
          state.vocabDeck = { detailDialog: { key: 'drei' }, review: {} };
          state.notes = { lineDrafts: new Map([[7, 'my draft']]) };
          state.speech.playing = false;
          windowRef.requestAnimationFrame = callback => callback();
          const api = {
            async loadLibraryItem() { return item; },
            async saveLibraryPlaybackProgress(slug, { wordIndex, createdAt }) {
              assert.equal(createdAt, 'original');
              savedProgress.push(wordIndex);
              return {ok:true};
            },
          };
          let warning;
          progress = {
            state, window: windowRef, document: {}, currentSessionIsSpeech,
            createVocabSourceController, getSprechlyApi: () => api,
            practiceModeSwitchBlockedByRecording: () => false, speechTakeFinalizing: () => false,
            vocabMeaningActive: () => false, confirmPracticeLoss({ text }) { warning = text; return false; },
            vocabDeckController: { closeVocabCardDialog() {} }, stopTurnRecording() {},
            loadItemIntoPractice(item, { initialWordIndex }) { state.speech.wordIndex = initialWordIndex; },
            activateTab(tab) { state.activeTab = tab; }, centerSpeechFocusWord: playback.centerSpeechFocusWord,
            currentPracticeSourceItem: () => item, practiceItemIsYouTubeSource: () => true,
            speechWordCount: () => 4, playbackProgressSaveTimer: null, lastPlaybackProgressKey: '',
            playbackProgressSync: Promise.resolve(), playbackProgressPositionVersion: 0,
            unsavedPlaybackPositions: new Map(),
            PLAYBACK_PROGRESS_SAVE_INTERVAL_MS: 10000,
          };
          const source = runInNewContext(
            app.slice(app.indexOf('function timedPlaybackProgressSnapshot'), app.indexOf('function practiceModeSwitchBlockedByRecording'))
            + app.slice(app.indexOf('function unsavedPracticeWork'), app.indexOf('function confirmPracticeLoss'))
            + app.slice(app.indexOf('const vocabSourceController ='), app.indexOf('const vocabDeckRenderer ='))
            + 'vocabSourceController', progress);
          const context = { source_slug: 'demo', context: line.german, surface_word: 'drei' };
          await source.open(context);
          assert.match(warning, /unsaved notes/);
          assert.equal(state.activeTab, 'vocab');
          state.notes.lineDrafts.clear();
          await source.open(context);
          assert.equal(state.activeTab, 'practice');
          assert.ok(card.scrollTop > 0);
          assert.equal(state.speech.autoscrollEnabled, false);
          await progress.persistTimedPlaybackProgress({ force: true, keepalive: true });
          const play = audio.play;
          audio.play = async () => { throw new Error('failed'); };
          await playback.startSpeechWordPlayback();
          await progress.playbackProgressSync;
          assert.deepEqual(savedProgress, []);
          assert.equal(item.playback_progress.word_index, 1);
          audio.play = play;
          await playback.startSpeechWordPlayback();
          await playback.pauseSpeechWordPlayback();
          await progress.playbackProgressSync;
          assert.deepEqual(savedProgress, [2]);
          const save = api.saveLibraryPlaybackProgress;
          api.saveLibraryPlaybackProgress = async () => { throw Error('disk full'); };
          Object.assign(progress, {
            appInfoDialog: {}, sprechlyApi: api, bindBackupSettings: (_, options) => options.prepare,
            tagebuchController: {flushAutosave: async () => true}, statsLogQueue: {flush: async () => true},
            speakingController: {unsaved: () => unsavedTalk},
          });
          let unsavedTalk = true;
          const prepare = runInNewContext(app.slice(app.indexOf('bindBackupSettings(appInfoDialog,'),
            app.indexOf('libraryCreateController.bindEvents();')), progress);
          state.speech.wordIndex = 3;
          await assert.rejects(prepare(), /recording/);
          unsavedTalk = false;
          await assert.rejects(prepare(), /playback position/);
          api.saveLibraryPlaybackProgress = save;
          await prepare();
          assert.deepEqual(savedProgress, [2,3]);
          for (const keepalive of [true, false]) {
            let finish;
            api.saveLibraryPlaybackProgress = () => new Promise(resolve => { finish = resolve; });
            void progress.persistTimedPlaybackProgress({force:true, keepalive});
            progress.practiceItemIsYouTubeSource = () => false;
            let done = false;
            const checking = prepare().finally(() => { done = true; });
            await new Promise(resolve => setImmediate(resolve));
            assert.equal(done, false);
            finish({ok:false});
            await assert.rejects(checking, /playback position/);
            api.saveLibraryPlaybackProgress = save;
            await prepare();
            assert.equal(progress.unsavedPlaybackPositions.size, 0);
            progress.practiceItemIsYouTubeSource = () => true;
          }
          assert.deepEqual(savedProgress, [2,3,3,3]);
          state.speech.keepSavedPlaybackProgress = true;
          state.speech.audioEnabled = false;
          await playback.startSpeechWordPlayback();
          assert.equal(state.speech.keepSavedPlaybackProgress, false);
        """)

    def test_autoscroll_toggle_preserves_paused_position_and_end_spacing(self):
        self.run_node_script("""
          state.speech.playing = false;
          state.speech.autoscrollEnabled = true;
          playback.syncSpeechScrollPadding();
          const spacer = copy.style.paddingBottom;
          assert.ok(parseFloat(spacer) > 0);
          card.scrollTop = 350;
          playback.setSpeechAutoscrollEnabled(false);
          assert.equal(copy.style.paddingBottom, spacer);
          assert.equal(card.scrollTop, 350);
          playback.setSpeechAutoscrollEnabled(true);
          assert.equal(card.scrollTop, 350);
        """)

    def test_autoscroll_rejoins_moving_audio_smoothly_and_stops_immediately(self):
        self.run_node_script("""
          let frame;
          windowRef.requestAnimationFrame = callback => { frame = callback; return 1; };
          windowRef.cancelAnimationFrame = () => { frame = null; };
          card.scrollTop = 100;
          playback.setSpeechAutoscrollEnabled(true);
          frame(1000);
          assert.equal(card.scrollTop, 100);
          frame(1060);
          assert.ok(card.scrollTop > 100 && card.scrollTop < 205);
          audio.currentTime = 15;
          frame(1250);
          assert.equal(card.scrollTop, 230);
          playback.setSpeechAutoscrollEnabled(false);
          assert.equal(frame, null);
          assert.equal(card.scrollTop, 230);
        """)

    def test_pause_navigate_mark_unmark_and_resume_keep_media_at_selected_word(self):
        self.run_node_script("""
          await press(' ');
          assert.equal(state.speech.playing, false); assert.equal(audio.paused, true);
          await press('ArrowLeft');
          assert.equal(state.speech.wordIndex, 1); assert.equal(audio.currentTime, 12);
          assert.equal(words[1].classList.contains('active'), true);
          assert.deepEqual(video, { timeSeconds: 12, playbackRate: 1, playing: false });
          await press('m'); await press('m');
          assert.deepEqual(marks.map(mark => [mark.token_index, mark.surface_word, mark.marked]),
            [['1', 'zwei', true], ['1', 'zwei', false]]);
          assert.equal(words[1].classList.contains('is-marked'), false);
          await press('ArrowRight', { target: 'button' });
          const savesBeforeRepeat = savedProgress.length;
          await press('ArrowRight', { repeat: true, target: 'button' });
          assert.equal(savedProgress.length, savesBeforeRepeat);
          release('ArrowRight');
          assert.equal(savedProgress.at(-1), 3);
          assert.equal(state.speech.wordIndex, 3); assert.equal(audio.currentTime, 16);
          assert.equal(state.speech.pendingResumeWordIndex, 3);
          assert.equal(audio.paused, true); assert.equal(audio.plays, 0);
          assert.ok(card.scrollTop > 0); assert.equal(forcedSeeks, 3);
          assert.equal(video.timeSeconds, 16); assert.equal(video.playing, false);
          await press(' ');
          assert.equal(state.speech.playing, true); assert.equal(audio.paused, false);
          assert.equal(audio.currentTime, 16); assert.equal(audio.plays, 1);
          assert.equal(state.speech.wordIndex, 3);
          assert.equal(state.speech.pendingResumeWordIndex, null);
          assert.ok(savedProgress.includes(1)); assert.ok(savedProgress.includes(3));
          playback.syncSpeechPlayPauseButtonState();
          assert.equal(video.timeSeconds, audio.currentTime); assert.equal(video.playing, true);
        """)

    def test_navigation_clamps_boundaries_and_works_without_source_audio(self):
        self.run_node_script("""
          state.speech.playing = false; state.speech.wordIndex = -1;
          state.speech.audioEnabled = false;
          let event = await press('ArrowLeft');
          assert.equal(state.speech.wordIndex, -1); assert.equal(event.defaultPrevented, true);
          await press('ArrowRight'); assert.equal(state.speech.wordIndex, 0);
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 0);
          state.speech.wordIndex = 4;
          await press('ArrowRight'); assert.equal(state.speech.wordIndex, 4);
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 3);
          await press('ArrowRight'); assert.equal(state.speech.wordIndex, 3);
          assert.equal(state.speech.pendingResumeWordIndex, 3);
          assert.deepEqual(video, { timeSeconds: 16, playbackRate: 1, playing: false });
          assert.equal(forcedSeeks, 2);
          assert.equal(previous + next, 0);
          line.german = '';
          assert.equal(playback.moveSpeechCursorByWord(1), false);
        """)

    def test_shortcuts_respect_typing_focus_playback_modes_and_unsaved_meanings(self):
        self.run_node_script("""
          state.speech.playing = false;
          for (const options of [{ target: 'input' }, { target: 'dialog' }, { ctrlKey: true }, { shiftKey: true },
            { altKey: true }, { metaKey: true }, { defaultPrevented: true }]) {
            await press('ArrowLeft', options);
            assert.equal(state.speech.wordIndex, 2);
          }
          visible = false; await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          visible = true; unsaved = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          unsaved = false; state.vocab.meaning.saving = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          state.vocab.meaning.saving = false; state.vocab.savingCard = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          state.vocab.savingCard = false; finalizing = true;
          const blocked = await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          assert.equal(blocked.defaultPrevented, true);
          assert.deepEqual(recordingStatuses, ['Finishing your speech recording…']);
          finalizing = false; state.speech.playing = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          state.speech.playing = false; state.sessionRecordingMode = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          state.sessionRecordingMode = false; state.compareSourceAudioPlaying = true;
          await press('ArrowLeft'); assert.equal(state.speech.wordIndex, 2);
          state.compareSourceAudioPlaying = false; speech = false;
          await press('ArrowRight'); assert.equal(state.speech.wordIndex, 2);
          assert.ok(previous > 0); assert.ok(next > 0);
          speech = true;
          await press('m', { target: 'input' }); await press('m', { repeat: true });
          assert.equal(marks.length, 0);
          await press('ArrowLeft'); await press('m');
          assert.equal(state.speech.wordIndex, 1); assert.equal(marks[0].token_index, '1');
        """)

    def test_resume_seeks_the_correct_source_after_crossing_source_lines(self):
        self.run_node_script("""
          await press(' ');
          line.speech_source_lines = [
            { german: 'Eins zwei', audio_url: '/first.wav', word_timings: [
              { word_index: 0, start: 0, end: 2 }, { word_index: 1, start: 2, end: 4 },
            ] },
            { german: 'drei vier.', audio_url: '/second.wav', word_timings: [
              { word_index: 0, start: 0, end: 3 }, { word_index: 1, start: 3, end: 6 },
            ] },
          ];
          await press('ArrowRight');
          assert.equal(state.speech.wordIndex, 3); assert.equal(audio.paused, true);
          assert.equal(state.speech.pendingResumeWordIndex, 3);
          await press(' ');
          assert.equal(audio.src, '/second.wav'); assert.equal(audio.currentTime, 3);
          assert.equal(state.speech.wordIndex, 3); assert.equal(audio.paused, false);
          assert.equal(video.timeSeconds, 3);
        """)

    def test_arrows_do_not_move_the_cursor_while_playback_is_starting(self):
        self.run_node_script("""
          state.speech.playing = false;
          let releaseRecording;
          recordingGate = new Promise(resolve => { releaseRecording = resolve; });
          const starting = playback.startSpeechWordPlayback();
          assert.equal(playback.moveSpeechCursorByWord(1), false);
          assert.equal(state.speech.wordIndex, 2);
          releaseRecording(); await starting;
          assert.equal(state.speech.playing, true);
        """)

    def test_reset_or_pause_cancels_a_pending_start(self):
        self.run_node_script("""
          state.speech.playing = false;
          let releaseRecording;
          recordingGate = new Promise(resolve => { releaseRecording = resolve; });
          const starting = playback.startSpeechWordPlayback();
          await playback.startSpeechWordPlayback();
          assert.equal(startOptions.length, 1); assert.equal(startOptions[0].shouldStart(), true);
          playback.resetSpeechPlaybackState();
          assert.equal(startOptions[0].shouldStart(), false);
          assert.equal(playback.moveSpeechCursorByWord(1), true);
          assert.equal(state.speech.wordIndex, 0);
          releaseRecording(); await starting;
          assert.equal(state.speech.playing, false); assert.equal(audio.plays, 0);

          recordingGate = new Promise(resolve => { releaseRecording = resolve; });
          const restarting = playback.startSpeechWordPlayback();
          await playback.pauseSpeechWordPlayback();
          assert.equal(startOptions.at(-1).shouldStart(), false);
          releaseRecording(); await restarting;
          assert.equal(state.speech.playing, false); assert.equal(audio.plays, 0);
          recordingGate = null;
          await playback.startSpeechWordPlayback();
          assert.equal(state.speech.playing, true); assert.equal(audio.plays, 1);
        """)

    def test_focus_guard_only_allows_page_text_and_speech_transport_targets(self):
        self.run_node_script("""
          const guardStart = app.indexOf('function shouldIgnoreSpeechWordNavigationShortcut(');
          const guardSource = app.slice(guardStart, app.indexOf('\\n}\\n', guardStart) + 3);
          class GuardElement {
            constructor(...within) { this.within = within; }
            closest(selector) {
              return selector.split(',').some(part => this.within.includes(part.trim())) ? this : null;
            }
          }
          const body = new GuardElement();
          let openDialog = null;
          const guard = runInNewContext(`${guardSource}; shouldIgnoreSpeechWordNavigationShortcut`, {
            Element: GuardElement, document: { body, documentElement: null, querySelector: () => openDialog },
            isTextEntryShortcutTarget: target => target?.within?.includes('input'),
          });
          assert.equal(guard(body), false);
          assert.equal(guard(null), false);
          assert.equal(guard(new GuardElement('.speech-control-actions')), false);
          assert.equal(guard(new GuardElement('#sentenceCard')), false);
          assert.equal(guard(new GuardElement('.speech-control-actions',
            "[data-speech-meaning-control='true']")), true);
          assert.equal(guard(new GuardElement('#themeToggleButton')), true);
          assert.equal(guard(new GuardElement("[role='separator']")), true);
          assert.equal(guard(new GuardElement('input')), true);
          openDialog = {};
          assert.equal(guard(body), true);
        """)


if __name__ == "__main__":
    unittest.main()
