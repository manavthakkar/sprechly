import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = """
import assert from 'node:assert/strict';
import { createSpeechLayoutController } from './static/js/speech/layout.js';

const ratioKey = 'sprechly-youtube-control-column-ratio';
class Element {
  constructor() {
    this.hidden = false; this.attributes = {}; this.events = new Map();
    const classes = new Set();
    this.classList = {
      add: name => classes.add(name), remove: name => classes.delete(name),
      contains: name => classes.has(name),
      toggle(name, enabled) { if (enabled) classes.add(name); else classes.delete(name); },
    };
    this.properties = new Map();
    this.style = {
      setProperty: (name, value) => this.properties.set(name, value),
      removeProperty: name => this.properties.delete(name),
    };
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  addEventListener(name, callback) {
    const listeners = this.events.get(name) || []; listeners.push(callback); this.events.set(name, listeners);
  }
  emit(name, values = {}) {
    const event = { button: 0, pointerId: 1, clientX: 0, prevented: false,
      preventDefault() { this.prevented = true; }, ...values };
    for (const listener of this.events.get(name) || []) listener(event);
    return event;
  }
  focus() { this.focused = true; }
  setPointerCapture(id) { this.captured = id; }
  hasPointerCapture(id) { return this.captured === id; }
  releasePointerCapture() { this.captured = null; this.emit('lostpointercapture'); }
}
function setup({ ratio = null, swapped = false, storageFails = false, width = 1000, zoom = 1,
  defaultWidth = 360, visible = true, longText = false } = {}) {
  let item = { source_kind: 'youtube', youtube_video_id: 'c4nE091F970' };
  let speech = true, desktop = true, changes = 0;
  const storage = new Map([['sprechly-speech-columns-swapped', String(swapped)]]);
  if (ratio !== null) storage.set(ratioKey, String(ratio));
  const windowRef = new Element();
  windowRef.document = { body: new Element() };
  const timers = new Map();
  let nextTimer = 0;
  windowRef.setTimeout = (callback, delay) => {
    timers.set(++nextTimer, { callback, delay });
    return nextTimer;
  };
  windowRef.clearTimeout = id => timers.delete(id);
  windowRef.runTimers = (ms = Infinity) => {
    for (const [id, timer] of timers) {
      timer.delay -= ms;
      if (timer.delay > 0) continue;
      timers.delete(id);
      timer.callback();
    }
  };
  windowRef.localStorage = {
    getItem(key) { if (storageFails) throw Error('blocked'); return storage.get(key) ?? null; },
    setItem(key, value) { if (storageFails) throw Error('blocked'); storage.set(key, value); },
  };
  windowRef.matchMedia = () => ({ get matches() { return desktop; } });
  windowRef.getComputedStyle = () => ({ columnGap: '8px', getPropertyValue: () => `${defaultWidth}px` });
  globalThis.window = windowRef;
  const layout = new Element(), controls = new Element(), handle = new Element();
  const reading = new Element(), grip = new Element();
  layout.children = [reading, handle, controls];
  function controlWidth() {
    const ratio = Number.parseFloat(layout.properties.get('--youtube-controls-track'));
    return Number.isFinite(ratio) ? ratio * (width - 28) : Math.min(defaultWidth, (width - 28) / 2);
  }
  Object.defineProperty(layout, 'clientWidth', { get: () => visible ? width : 0 });
  layout.getBoundingClientRect = () => ({ left: 100, right: 100 + (visible ? width * zoom : 0),
    width: visible ? width * zoom : 0 });
  controls.getBoundingClientRect = () => {
    const controlsWidth = visible ? controlWidth() * zoom : 0;
    const left = layout.classList.contains('speech-columns-swapped') ? 100 : 100 + width * zoom - controlsWidth;
    return { left, width: controlsWidth };
  };
  reading.getBoundingClientRect = () => {
    const controlsWidth = controlWidth() * zoom, readingWidth = (width - 28) * zoom - controlsWidth;
    const left = layout.classList.contains('speech-columns-swapped') ? 100 + width * zoom - readingWidth : 100;
    return { left, right: left + readingWidth, width: readingWidth };
  };
  handle.getBoundingClientRect = () => {
    const firstWidth = layout.classList.contains('speech-columns-swapped') ? controlWidth() : width - 28 - controlWidth();
    return { left: 100 + (firstWidth + 8) * zoom, width: 12 * zoom };
  };
  const controller = createSpeechLayoutController({
    refs: { practiceLayout: layout, practiceControlsColumn: controls,
      youtubeColumnsResizeHandle: handle,
      practiceReadingColumn: reading, speechColumnsDragHandle: grip },
    callbacks: { currentItem: () => item, currentSessionIsSpeech: () => speech,
      textIsLong: () => longText,
      onLayoutChange: () => changes++ }, windowRef,
  });
  controller.bindEvents(); controller.render();
  return { controller, layout, controls, reading, handle, grip, windowRef, storage,
    setItem(value) { item = value; }, setSpeech(value) { speech = value; },
    setDesktop(value) { desktop = value; }, setWidth(value) { width = value; },
    setDefaultWidth(value) { defaultWidth = value; },
    setVisible(value) { visible = value; },
    startDrag(offset = 0, values = {}) {
      const rect = handle.getBoundingClientRect();
      return handle.emit('pointerdown', { clientX: rect.left + rect.width / 2 + offset, ...values });
    },
    get controlWidth() { return controlWidth(); }, get changes() { return changes; },
  };
}
const near = (actual, expected) => assert(Math.abs(actual - expected) < 0.001, `${actual} != ${expected}`);
"""


class FrontendSpeechLayoutTests(unittest.TestCase):
    def run_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise column resizing")
        with TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copytree(ROOT / "static" / "js", root / "static" / "js")
            (root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=root, text=True, capture_output=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_long_text_skips_header_measurement_and_animation_only_in_speech_practice(self):
        self.run_script(r"""
          import { readFileSync } from 'node:fs';
          import { runInNewContext } from 'node:vm';
          import { createHeaderAutoHideController } from './static/js/header-autohide.js';
          const app = readFileSync('./static/js/app.js', 'utf8');
          const wiring = app.slice(app.indexOf('function speechTextIsLong('), app.indexOf('function speechWordProgressValue('))
            + app.slice(app.indexOf('const speechLayoutController ='), app.indexOf('speechSpeakerNamesController = create'))
            + app.slice(app.indexOf('const headerAutoHideController ='), app.indexOf('createServerStatusController({'));
          globalThis.HTMLElement = globalThis.HTMLButtonElement = Element;
          globalThis.document = Object.assign(new Element(), { documentElement: new Element() });
          for (const [words, speech, visible, long] of [
            [1000, true, true, false], [1001, true, true, true],
            [1001, false, true, false], [1001, true, false, true],
          ]) {
            const { windowRef } = setup();
            const appShell = new Element(), appHeader = new Element(), panel = new Element();
            let measurements = 0, animations = 0, layouts = 0;
            windowRef.matchMedia = () => new Element();
            windowRef.cancelAnimationFrame = () => {};
            windowRef.requestAnimationFrame = callback => callback();
            appShell.querySelector = () => panel;
            panel.querySelectorAll = () => [];
            panel.getBoundingClientRect = () => ({ top: appShell.classList.contains('app-header-collapsed') ? 0 : 80 });
            panel.animate = () => ({ cancel() {} });
            appHeader.animate = () => { animations++; return { cancel() {} }; };
            appHeader.contains = () => false;
            appHeader.getBoundingClientRect = () => { measurements++; return { top: 0 }; };
            const [divider, header] = runInNewContext(wiring + '[speechLayoutController, headerAutoHideController]', {
              appShell, appHeader, createHeaderAutoHideController, appInfoHeaderAutoHideToggle: null,
              appHeaderCollapseButton: null, appHeaderExpandButton: null, scheduleAppLayoutUpdate: () => layouts++,
              createSpeechLayoutController: ({ callbacks }) => callbacks, sprechlyDomRefs: {},
              currentPracticeSourceItem() {}, schedulePracticeLayoutUpdate() {},
              currentSessionIsSpeech: () => speech, speechWordCount: () => words, practiceTabIsVisible: () => visible,
            });
            assert.equal(divider.textIsLong(), long);
            const slide = !(visible && long);
            for (const collapsed of [true, false]) {
              measurements = animations = layouts = 0;
              header.toggleCollapsed();
              assert.equal(appShell.classList.contains('app-header-collapsed'), collapsed);
              assert.equal(layouts, 1);
              assert.equal(measurements > 0, slide);
              assert.equal(animations > 0, slide);
            }
          }
        """)

    def test_long_text_keeps_its_columns_until_the_drag_ends(self):
        self.run_script("""
          for (const swapped of [false, true]) {
            const h = setup({ ratio: 0.4, swapped, zoom: 1.5, longText: true });
            const tracks = () => Number.parseFloat(h.layout.properties.get('--youtube-controls-track'));
            const moved = () => [h.controls, h.handle, h.reading].some(part => part.properties.size > 0);
            const start = h.handle.getBoundingClientRect(), x = start.left + start.width / 2;
            const toward = swapped ? 1 : -1;
            h.startDrag();
            h.windowRef.emit('pointermove', { clientX: x + toward * 72.9 });
            near(tracks(), 0.4); assert.equal(h.changes, 0);
            near(Number.parseFloat(h.controls.properties.get(swapped ? 'margin-right' : 'margin-left')), -48.6);
            near(Number.parseFloat(h.handle.properties.get('translate')), toward * 48.6);
            h.controller.render(); near(tracks(), 0.4);
            h.windowRef.emit('pointerup');
            near(tracks(), 0.45); assert.equal(moved(), false); assert.equal(h.changes, 1);
            near(Number(h.storage.get(ratioKey)), 0.45);
            h.startDrag(); h.windowRef.emit('pointerup');
            near(tracks(), 0.45); assert.equal(h.changes, 1);

            // Holding still wraps the text again, and the drag goes on from there.
            h.windowRef.runTimers(); assert.equal(h.changes, 1);
            const held = h.handle.getBoundingClientRect(), y = held.left + held.width / 2;
            h.startDrag();
            h.windowRef.emit('pointermove', { clientX: y - toward * 30 });
            h.windowRef.runTimers(150);
            h.windowRef.emit('pointermove', { clientX: y - toward * 72.9 });
            h.windowRef.runTimers(199);
            near(tracks(), 0.45); assert.equal(h.changes, 1);
            h.windowRef.runTimers(1);
            near(tracks(), 0.4); assert.equal(moved(), false); assert.equal(h.changes, 2);
            h.windowRef.emit('pointermove', { clientX: y - toward * 29.16 });
            near(Number.parseFloat(h.handle.properties.get('translate')), toward * 29.16);
            h.windowRef.emit('pointerup');
            near(tracks(), 0.43); assert.equal(moved(), false); assert.equal(h.changes, 3);
          }
        """)

    def test_keyboard_resize_ends_the_drag_preview(self):
        self.run_script("""
          const h = setup({ longText: true });
          h.startDrag();
          h.windowRef.emit('pointermove', { clientX: 650 });
          assert(h.layout.classList.contains('is-previewing-columns'));
          h.handle.emit('keydown', { key: 'End' });
          assert.equal(h.handle.captured, null);
          assert.equal(h.layout.classList.contains('is-previewing-columns'), false);
          assert.equal(h.controls.properties.size, 0);
          near(h.controlWidth, 486);
          h.windowRef.emit('pointermove', { clientX: 900 });
          h.windowRef.emit('pointerup'); h.windowRef.runTimers();
          near(h.controlWidth, 486); near(Number(h.storage.get(ratioKey)), 0.5);
        """)

    def test_panel_resize_preserves_end_spacing_with_autoscroll_off(self):
        self.run_script("""
          import { readFileSync } from 'node:fs';
          import vm from 'node:vm';
          const app = readFileSync('./static/js/app.js', 'utf8');
          const panel = new Element(), copy = new Element();
          panel.getBoundingClientRect = () => ({ top: 0 });
          panel.style.height = '700px';
          copy.style.paddingBottom = '467px';
          const context = {
            HTMLElement: Element, practiceEmptyState: null, practicePanel: panel, practiceLayout: new Element(),
            appShell: {}, window: { getComputedStyle: () => ({}) }, state: { speech: {} },
            practiceTabIsVisible: () => true, currentSessionIsSpeech: () => true,
            sentenceCard: { querySelector: () => copy }, speechAutoscrollEnabled: () => false,
            availableViewportHeightInAppShellPx: () => context.height,
            fitSentenceCardText() {}, syncSpeechFullscreenUi() {}, centerSpeechFocusWord() {},
          };
          vm.runInNewContext(app.slice(app.indexOf('function updatePracticePanelHeight('),
            app.indexOf('function schedulePracticeLayoutUpdate(')), context);
          for (const height of [150, 700]) {
            context.height = height;
            context.updatePracticePanelHeight();
            assert.equal(panel.style.height, `${height}px`);
            assert.equal(copy.style.paddingBottom, '467px');
          }
          context.speechAutoscrollEnabled = () => true;
          context.height = 750;
          context.updatePracticePanelHeight();
          assert.equal(copy.style.paddingBottom, '517px');
        """)

    def test_only_youtube_speech_imports_offer_resizing(self):
        self.run_script("""
          const h = setup({ ratio: 0.45 });
          assert.equal(h.handle.hidden, false); near(h.controlWidth, 972 * 0.45);
          for (const item of [null, { source_kind: 'easy_german_podcast' },
            { source_kind: 'easy_german_podcast', youtube_video_id: 'c4nE091F970' },
            { source_type: 'speech', source: 'https://youtube.com/watch?v=c4nE091F970' },
            { youtube_url: 'https://youtu.be/c4nE091F970' }]) {
            h.setItem(item); h.controller.render();
            assert.equal(h.handle.hidden, true);
            assert.equal(h.layout.classList.contains('youtube-columns-resizable'), false);
            assert.equal(h.layout.properties.has('--youtube-controls-track'), false);
          }
          for (const item of [{ source_kind: 'youtube', source: 'https://youtube.com/watch?v=c4nE091F970' },
            { youtube_video_id: 'c4nE091F970' }]) {
            h.setItem(item); h.controller.render();
            assert.equal(h.handle.hidden, false); near(h.controlWidth, 972 * 0.45);
          }
          h.setSpeech(false); h.controller.render();
          assert.equal(h.handle.hidden, true);
          h.setSpeech(true); h.setDesktop(false); h.controller.render();
          assert.equal(h.handle.hidden, true);
        """)

    def test_drag_grows_video_column_to_half_and_respects_minimum_and_pointer_capture(self):
        self.run_script("""
          const h = setup(); const center = h.handle.getBoundingClientRect().left + 6;
          assert.equal(h.startDrag(3).prevented, true);
          assert.equal(h.handle.captured, 1); assert.equal(h.handle.focused, true);
          h.windowRef.emit('pointermove', { clientX: center + 3 - 120, pointerId: 2 });
          near(h.controlWidth, 360);
          h.windowRef.emit('pointermove', { clientX: center + 3 - 120 });
          near(h.controlWidth, 480); assert.equal(h.storage.has(ratioKey), false);
          h.windowRef.emit('pointermove', { clientX: -1000 });
          near(h.controlWidth, 486); assert.equal(h.handle.attributes['aria-valuenow'], '50');
          h.windowRef.emit('pointermove', { clientX: 2000 }); near(h.controlWidth, 360);
          h.windowRef.emit('pointerup'); assert.equal(h.handle.captured, null);
          assert.equal(h.layout.classList.contains('is-resizing-columns'), false);
          assert.equal(h.windowRef.document.body.classList.contains('youtube-columns-is-resizing'), false);
          near(Number(h.storage.get(ratioKey)), 360 / 972);
          h.windowRef.emit('pointermove', { clientX: -1000 }); near(h.controlWidth, 360);
          assert.equal(h.startDrag(0, { button: 2 }).prevented, false);
          assert(h.changes > 0);
        """)

    def test_swapped_columns_reverse_drag_direction_without_moving_media_dom(self):
        self.run_script("""
          const h = setup(); const children = [...h.layout.children];
          h.grip.emit('click'); h.windowRef.runTimers(); assert.equal(h.layout.classList.contains('speech-columns-swapped'), true);
          const center = h.handle.getBoundingClientRect().left + 6;
          h.startDrag(); h.windowRef.emit('pointermove', { clientX: center + 120 });
          near(h.controlWidth, 480);
          h.windowRef.emit('pointermove', { clientX: 2000 }); near(h.controlWidth, 486);
          h.windowRef.emit('pointerup');
          assert.deepEqual(h.layout.children, children);
          h.grip.emit('click'); h.windowRef.runTimers(); near(h.controlWidth, 486);
          assert.equal(h.layout.classList.contains('speech-columns-swapped'), false);
          assert.deepEqual(h.layout.children, children);
        """)

    def test_grip_drag_past_the_middle_or_click_swaps_columns(self):
        self.run_script("""
          const h = setup(); const swapped = () => h.layout.classList.contains('speech-columns-swapped');
          assert(h.grip.attributes['aria-label'].includes('left'));
          const drag = (from, to) => {
            h.grip.emit('pointerdown', { clientX: from });
            h.grip.emit('pointermove', { clientX: to }); h.grip.emit('pointerup', { clientX: to });
            h.grip.emit('click'); h.windowRef.runTimers();
          };
          drag(900, 700); assert.equal(swapped(), false);
          assert.equal(h.layout.classList.contains('is-dragging-column'), false);
          drag(900, 300); assert.equal(swapped(), true);
          assert.equal(h.storage.get('sprechly-speech-columns-swapped'), 'true');
          assert(h.grip.attributes['aria-label'].includes('right'));
          h.grip.emit('pointerdown', { clientX: 300 }); h.grip.emit('pointerup', { clientX: 302 });
          h.grip.emit('click'); assert.equal(swapped(), false);
          // Repeat mode has the grip too and shares the side with Speech mode.
          h.setSpeech(false); h.controller.render(); drag(900, 300); assert.equal(swapped(), true);
          h.setSpeech(true); h.controller.render(); assert.equal(swapped(), true);
          h.setDesktop(false); h.grip.emit('click'); assert.equal(swapped(), true);
        """)

    def test_cancelled_grip_drag_never_swaps_even_if_released_over_the_grip(self):
        self.run_script("""
          const h = setup(); const swapped = () => h.layout.classList.contains('speech-columns-swapped');
          const escape = { key: 'Escape', preventDefault() {}, stopPropagation() {} };
          h.grip.emit('pointerdown', { clientX: 900 }); h.grip.emit('pointermove', { clientX: 300 });
          h.windowRef.emit('keydown', escape);
          h.grip.emit('pointerup', { clientX: 300 }); h.grip.emit('click'); h.windowRef.runTimers();
          assert.equal(swapped(), false);
          h.grip.emit('click'); assert.equal(swapped(), true);
          h.grip.emit('pointerdown', { clientX: 300 }); h.grip.emit('pointermove', { clientX: 900 });
          h.windowRef.emit('resize'); assert.equal(h.layout.classList.contains('is-dragging-column'), false);
          h.grip.emit('pointerup', { clientX: 900 }); h.grip.emit('click');
          assert.equal(swapped(), true);
          h.grip.emit('pointerdown', { clientX: 300 }); h.grip.emit('pointermove', { clientX: 900 });
          h.grip.emit('pointerup', { clientX: 900 });
          assert.equal(swapped(), false);
          h.grip.emit('keydown', { key: 'Enter' }); h.grip.emit('click'); assert.equal(swapped(), true);
        """)

    def test_keyboard_and_double_click_provide_equal_widths_and_physical_arrow_direction(self):
        self.run_script("""
          const h = setup();
          assert.equal(h.handle.emit('keydown', { key: 'End' }).prevented, true);
          near(h.controlWidth, 486); assert.equal(h.handle.attributes['aria-valuetext'], 'Control panel 50%, text 50%');
          h.handle.emit('keydown', { key: 'ArrowRight' }); near(h.controlWidth, 972 * 0.48);
          h.grip.emit('click'); h.windowRef.runTimers(); h.handle.emit('keydown', { key: 'ArrowLeft' }); near(h.controlWidth, 972 * 0.46);
          h.handle.emit('keydown', { key: 'Home' }); near(h.controlWidth, 360);
          h.handle.emit('dblclick'); near(h.controlWidth, 486);
          assert.equal(h.storage.get(ratioKey), '0.5');
          assert.equal(h.handle.emit('keydown', { key: 'Tab' }).prevented, false);
        """)

    def test_zoom_and_window_resizing_keep_ratios_and_restore_saved_preference(self):
        self.run_script("""
          const h = setup({ zoom: 2 }); const center = h.handle.getBoundingClientRect().left + 12;
          h.startDrag(); h.windowRef.emit('pointermove', { clientX: center - 240 });
          near(h.controlWidth, 480); h.windowRef.emit('pointerup');
          const saved = Number(h.storage.get(ratioKey));
          h.setWidth(660); h.windowRef.emit('resize'); near(h.controlWidth, 316);
          h.setWidth(500); h.windowRef.emit('resize'); near(h.controlWidth, 236);
          near(Number(h.storage.get(ratioKey)), saved);
          h.setWidth(1000); h.windowRef.emit('resize'); near(h.controlWidth, 480);
          const restored = setup({ ratio: saved }); near(restored.controlWidth, 480);
        """)

    def test_minimum_is_original_width_at_each_desktop_breakpoint(self):
        self.run_script("""
          const h = setup({ ratio: 0.3 }); near(h.controlWidth, 360);
          h.setDefaultWidth(400); h.windowRef.emit('resize'); near(h.controlWidth, 400);
          h.handle.emit('keydown', { key: 'End' }); near(h.controlWidth, 486);
          h.handle.emit('keydown', { key: 'Home' }); near(h.controlWidth, 400);
          h.handle.emit('keydown', { key: 'ArrowRight' }); near(h.controlWidth, 400);
          h.setWidth(700); h.windowRef.emit('resize'); near(h.controlWidth, 336);
          h.setWidth(1000); h.windowRef.emit('resize'); near(h.controlWidth, 400);
        """)

    def test_library_loading_restores_saved_ratio_after_practice_is_shown(self):
        self.run_script(r"""
          import { readFileSync } from 'node:fs';
          import vm from 'node:vm';
          import { createNavigationController } from './static/js/navigation.js';
          import { createSavedLibraryController } from './static/js/library/saved.js';

          // Use the app's real navigation wiring so removing the tab-change render fails this test.
          const app = readFileSync('./static/js/app.js', 'utf8');
          const start = app.indexOf('const navigationController = createNavigationController({');
          const end = app.indexOf('\nconst {', start);
          assert(start >= 0 && end > start);
          const wiring = app.slice(start, end);
          globalThis.HTMLElement = Element;

          for (const swapped of [false, true]) {
            for (const ratio of [0.5, 0.45, 0.2]) {
              const h = setup({ ratio, swapped, visible: false });
              const item = { slug: 'youtube-demo', source_kind: 'youtube', youtube_video_id: 'c4nE091F970',
                lines: [{ id: 1, german: 'Hallo.' }] };
              const state = { activeTab: 'setup', savedLibrary: { selectedSlug: item.slug },
                savedPreview: { item, loading: false } };
              h.windowRef.scrollTo = () => {};
              const context = { state, createNavigationController, window: h.windowRef,
                HTMLElement: Element, speechLayoutController: h.controller };
              for (const name of ['setup', 'practice', 'speaking', 'vocab', 'stats', 'tagebuch']) {
                context[`${name}TabButton`] = new Element();
                context[`${name}TabPanel`] = new Element();
              }
              const practice = context.practiceTabPanel;
              let hidden = true;
              Object.defineProperty(practice, 'hidden', {
                get: () => hidden,
                set(value) { hidden = value; h.setVisible(!value); },
              });
              context.practiceLayout = h.layout;
              context.practicePanel = new Element();
              context.practiceEmptyState = new Element();
              const expected = Math.max(360, 972 * ratio);
              let videoRenders = 0, heightUpdates = 0;
              context.vocabSourceController = { cancel() {} };
              context.youtubeVideoController = { render() { videoRenders++; } };
              context.speakingController = { enter() {}, leave() {} };
              for (const name of ['cancelCompareSourceAudioPlayback', 'currentLines', 'currentPracticeTitle',
                'currentSessionIsSpeech', 'hasActiveRepeatWindow', 'interruptCurrentLoop',
                'pauseSessionRecordingPlayback', 'pauseSpeechWordPlayback', 'speechPlaybackStarting', 'refreshStatsSummary',
                'refreshTagebuchEntries', 'refreshVocabDeckData', 'schedulePracticeLayoutUpdate',
                'scheduleSavedLibraryLayoutUpdate', 'scheduleSpeakingPanelLayoutUpdate', 'scheduleStatsPanelLayoutUpdate',
                'scheduleTagebuchPanelLayoutUpdate', 'scheduleVocabDeckLayoutUpdate', 'setPhase',
                'setSessionStatus', 'stopVocabReviewAudio', 'stopVoicePreview',
                'updateTransportControls', 'updateTransportMetadata']) context[name] = () => {};
              context.currentLines = () => state.currentItem?.lines || [];
              context.schedulePracticeLayoutUpdate = () => {
                assert.equal(practice.hidden, false);
                near(h.controlWidth, expected); heightUpdates++;
              };
              vm.runInNewContext(wiring + '\nglobalThis.navigation = navigationController;', context);
              context.navigation.syncTabUi();
              const library = createSavedLibraryController({ state, root: {}, viewport: {},
                callbacks: {
                  loadItemIntoPractice(loaded, options) {
                    assert.equal(loaded, item); assert.equal(options.sessionType, 'speech');
                    assert.equal(practice.hidden, true);
                    state.currentItem = loaded;
                    h.setItem(loaded); h.controller.render();
                    assert.equal(h.layout.properties.has('--youtube-controls-track'), false);
                    return true;
                  },
                  setActiveTab: context.navigation.setActiveTab,
                },
              });
              await library.loadPreviewedItemIntoSpeechPractice();
              assert.equal(state.activeTab, 'practice'); assert.equal(practice.hidden, false);
              assert.equal(context.practicePanel.hidden, false);
              assert.equal(context.practiceEmptyState.hidden, true);
              near(h.controlWidth, expected);
              assert.equal(h.layout.classList.contains('speech-columns-swapped'), swapped);
              assert.equal(h.handle.attributes['aria-valuenow'], String(Math.round(expected / 972 * 100)));
              assert.equal(h.storage.get(ratioKey), String(ratio));
              assert.equal(videoRenders, 1); assert.equal(heightUpdates, 1);
            }
          }
        """)

    def test_leaving_youtube_or_canceling_drag_clears_capture_and_cursor(self):
        self.run_script("""
          const h = setup(); h.startDrag();
          h.windowRef.emit('pointermove', { clientX: 600 }); near(h.controlWidth, 486);
          h.setItem({ source_type: 'speech' }); h.controller.render();
          assert.equal(h.handle.hidden, true); assert.equal(h.handle.captured, null);
          assert.equal(h.layout.properties.size, 0);
          assert.equal(h.windowRef.document.body.classList.contains('youtube-columns-is-resizing'), false);
          h.windowRef.emit('pointermove', { clientX: 0 }); assert.equal(h.layout.properties.size, 0);
          h.setItem({ youtube_video_id: 'c4nE091F970' }); h.controller.render(); h.startDrag();
          h.windowRef.emit('pointercancel'); assert.equal(h.handle.captured, null);
          h.startDrag(); h.setDesktop(false); h.windowRef.emit('resize');
          assert.equal(h.handle.hidden, true); assert.equal(h.handle.captured, null);
          assert.equal(h.layout.classList.contains('is-resizing-columns'), false);
        """)

    def test_invalid_or_blocked_storage_keeps_default_widths_and_session_resizing(self):
        self.run_script("""
          for (const ratio of ['bad', -1, 0, 0.75]) {
            const h = setup({ ratio }); near(h.controlWidth, 360);
            assert.equal(h.layout.properties.size, 0);
          }
          const h = setup({ storageFails: true }); h.handle.emit('keydown', { key: 'End' });
          near(h.controlWidth, 486); h.controller.render(); near(h.controlWidth, 486);
          h.startDrag(); h.windowRef.emit('blur'); assert.equal(h.handle.captured, null);
        """)


if __name__ == "__main__":
    unittest.main()
