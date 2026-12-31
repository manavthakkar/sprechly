import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = r"""
import assert from 'node:assert/strict';
import { createSettingsTabs } from './settings-tabs.mjs';

class Element {
  constructor(id, attrs = {}) {
    this.id = id; this.attrs = { ...attrs }; this.dataset = {}; this.hidden = false; this.tabIndex = 0;
    this.listeners = new Map(); this.focused = false;
  }
  getAttribute(name) { return this.attrs[name] ?? null; }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  addEventListener(name, callback) { this.listeners.set(name, callback); }
  emit(name, event = {}) { this.listeners.get(name)?.({ currentTarget: this, preventDefault() {}, ...event }); }
  focus() { this.focused = true; }
}
const general = new Element('tabGeneral', { 'aria-controls': 'panelGeneral', 'aria-selected': 'true' });
general.dataset.settingsTab = 'general';
const ai = new Element('tabAi', { 'aria-controls': 'panelAi', 'aria-selected': 'false' });
ai.dataset.settingsTab = 'ai';
const opener = new Element('summary');
opener.dataset.settingsOpen = 'ai';
const panels = { panelGeneral: new Element('panelGeneral'), panelAi: new Element('panelAi') };
panels.panelAi.hidden = true;
const root = {
  ownerDocument: { getElementById: id => panels[id] || null },
  querySelectorAll: selector => (selector.includes('role="tab"') ? [general, ai] : [opener]),
};

const tabs = createSettingsTabs({ root });
tabs.bindEvents();

ai.emit('click');
assert.equal(ai.getAttribute('aria-selected'), 'true');
assert.equal(general.getAttribute('aria-selected'), 'false');
assert.equal(panels.panelAi.hidden, false);
assert.equal(panels.panelGeneral.hidden, true);
assert.equal(ai.tabIndex, 0);
assert.equal(general.tabIndex, -1);

ai.emit('keydown', { key: 'ArrowDown' });
assert.equal(general.getAttribute('aria-selected'), 'true');
assert.equal(general.focused, true);
general.emit('keydown', { key: 'End' });
assert.equal(ai.getAttribute('aria-selected'), 'true');
general.emit('keydown', { key: 'x' });
assert.equal(ai.getAttribute('aria-selected'), 'true', 'other keys do nothing');

tabs.select('general');
opener.emit('click');
assert.equal(ai.getAttribute('aria-selected'), 'true');
assert.equal(panels.panelGeneral.hidden, true);
"""


class FrontendSettingsTabsTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is required for backup settings")
    def test_backup_confirmation_and_playback_protection(self):
        script = r"""
          import assert from "node:assert/strict";
          import { bindBackupSettings } from "./js/backup.js";
          const controls = {};
          const find = key => controls[key] ||= {
            addEventListener(name, fn) { this[name] = fn; },
            focus() {}, scrollIntoView() {}, classList: { remove() {} },
          };
          const dialog = { querySelector: find, showModal() { this.open = true; },
            addEventListener(name, fn) { this["on" + name] = fn; },
            close() { this.open = false; this.onclose(); } };
          const root = { querySelector: find, ownerDocument: { getElementById: () => dialog } };
          const speech = { keepSavedPlaybackProgress: false };
          const file = { name: "saved.zip" };
          let result, sends = 0, reloads = 0, resumes = 0, ready = false, restored = false;
          globalThis.window = { location: { reload() { reloads++; } } };
          bindBackupSettings(root, {
            speech,
            onRestored() { restored = true; },
            async prepare({ restoring }) {
              assert.equal(restoring, true);
              if (!ready) throw Error("Unsaved writing");
              return () => resumes++;
            },
            api: { async restoreBackup(zip) {
              sends++;
              assert.equal(zip, file);
              assert.equal(speech.keepSavedPlaybackProgress, true);
              if (result instanceof Error) throw result;
              return result;
            } },
          });
          const input = find("[data-backup-file]"), confirm = find("[data-restore-confirm]");
          const status = find("[data-backup-status]");
          input.files = [file];
          input.change();
          assert.equal(dialog.open, true);
          find("[data-restore-cancel]").click();
          assert.equal(dialog.open, false);
          input.change();
          await confirm.click();
          assert.equal(sends, 0);
          assert.equal(status.textContent, "Unsaved writing");
          assert.equal(speech.keepSavedPlaybackProgress, false);
          ready = true;
          const failed = status => Object.assign(Error("Failed"), { status });
          for (result of [failed(409), failed(503), failed(500), {}, Object.assign(Error(), { network: true })]) {
            const unchanged = [409, 503].includes(result.status);
            speech.keepSavedPlaybackProgress = false;
            resumes = 0;
            input.change();
            await confirm.click();
            assert.equal(speech.keepSavedPlaybackProgress, !unchanged);
            assert.equal(resumes, unchanged ? 1 : 0);
            assert.equal(restored, false);
            assert.match(status.textContent, result.status ? /Failed/ : /Reload/);
          }
          result = { ok: true, recovery_path: "previous.zip", manual_recovery_path: "broken.manual.zip" };
          input.change();
          await confirm.click();
          assert.match(find("[data-restore-status]").textContent, /previous.zip/);
          assert.match(find("[data-restore-status]").textContent, /broken.manual.zip/);
          assert.equal(reloads, 0);
          assert.equal(restored, true);
          await confirm.click();
          assert.equal(reloads, 1);
          assert.equal(sends, 6);
          assert.equal(resumes, 0);
        """
        with tempfile.TemporaryDirectory() as directory:
            shutil.copytree(ROOT / "static/js", Path(directory) / "js")
            (Path(directory) / "package.json").write_text('{"type":"module"}')
            subprocess.run(["node", "--input-type=module", "-e", script], cwd=directory, check=True)

    @unittest.skipUnless(shutil.which("node"), "Node is required for sound effects")
    def test_sound_preferences_and_recording_guard(self):
        script = r"""
          import assert from "node:assert/strict";
          import { createSoundEffects } from "./js/audio/effects.js";
          const values = new Map(), controls = {};
          globalThis.window = { localStorage: {
            getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value),
          }};
          globalThis.document = { getElementById: id => controls[id] = {
            setAttribute() {}, addEventListener(event, fn) { this[event] = fn; },
          }};
          let recording = false, calls = 0;
          const effects = createSoundEffects(() => { calls++; throw Error("No sound device"); }, () => recording);
          assert.equal(controls.soundEffectsToggle.textContent, "On");
          assert.equal(controls.soundEffectsLevel.value, "100%");
          controls.soundEffectsToggle.click();
          await effects.play("save");
          assert.equal(calls, 0);
          controls.soundEffectsToggle.click();
          assert.equal(calls, 1);
          assert.equal(values.get("sprechly-sound-effects"), "true");
          controls.turnCueToggle.click();
          await effects.play("turn");
          assert.equal(calls, 1);
          recording = true;
          await effects.play("goal");
          assert.equal(calls, 1);
          recording = false;
          controls.soundEffectsVolume.value = "0";
          controls.soundEffectsVolume.change();
          await effects.play("good");
          assert.equal(calls, 1);
          assert.equal(values.get("sprechly-effects-volume"), "0");
          controls.soundEffectsToggle.click();
          createSoundEffects(() => {}, () => false);
          assert.equal(controls.soundEffectsToggle.textContent, "Off");
          assert.equal(controls.soundEffectsLevel.value, "0%");
        """
        with tempfile.TemporaryDirectory() as directory:
            shutil.copytree(ROOT / "static/js", Path(directory) / "js")
            (Path(directory) / "package.json").write_text('{"type":"module"}')
            subprocess.run(["node", "--input-type=module", "-e", script], cwd=directory, check=True)

    def test_dictionary_retry_and_independent_practice_colours(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the dictionary controls")
        script = r"""
          import assert from 'node:assert/strict';
          import { createPracticeGrammarController } from './grammar.mjs';
          globalThis.HTMLElement = globalThis.HTMLButtonElement = class {
            classList = { toggle() {} };
            addEventListener(name, fn) { this[name] = fn; }
            setAttribute(name, value) { this[name] = value; }
            focus() { this.focused = true; }
          };
          globalThis.HTMLDialogElement = class extends HTMLElement {
            showModal() { this.open = true; }
            close() { this.open = false; }
          };
          const refs = { grammarLegendDialog: new HTMLDialogElement() };
          for (const id of ['grammarMainToggleButton', 'grammarTranscriptToggleButton', 'speechGrammarToggleButton',
            'sentenceCard', 'transcriptList', 'grammarLineShapesToggle', 'appInfoNounLineShapesToggle', 'grammarLegendButton', 'practiceNounKeyButton', 'grammarCloseButton',
            'grammarDownloadButton', 'grammarReinstallButton', 'grammarDictionaryPanel', 'grammarDictionaryMeta',
            'grammarLegendDialogText', 'appInfoDictionaryDescription']) refs[id] = new HTMLElement();
          const state = {
            grammarDictionary: { requestId: 0 }, grammarHintCache: new Map(), grammarHintPendingKeys: new Set(),
            showGrammarHintsMain: true, showGrammarHintsTranscript: true, nounLineShapes: true,
          };
          let poll, fail, api, statusCalls = 0, paused = false;
          const saved = {};
          const controller = createPracticeGrammarController({
            state, refs, root: { contains: () => true },
            viewport: { setTimeout(fn) { poll = fn; }, clearTimeout() {} },
            api: api = {
              // Active while downloading; idle and not installed once the failure is reloaded.
              getGrammarStatus: async () => (++statusCalls === 1 ? { operation: { active: true } } : { installed: false }),
              downloadGrammarDictionary: () => new Promise((_, reject) => { fail = reject; }),
            },
            preferences: { persistBooleanPreference(key, value) { saved[key] = value; } },
            callbacks: {
              currentLines: () => [{ german: 'Das Haus.' }],
              pausePlaybackForGrammarDialog() { paused = true; },
            },
          });
          controller.bindEvents();
          const pending = refs.grammarDownloadButton.click();
          await poll();
          fail(new Error('Offline'));
          await pending;
          await new Promise((resolve) => setImmediate(resolve));
          assert.equal(statusCalls, 2);
          assert.equal(refs.grammarDownloadButton.disabled, false);
          assert.equal(state.grammarDictionary.status, 'Offline');

          state.grammarDictionary.metadata = { installed: true };
          state.grammarHintCache.set('Das Haus.', { highlights: [{}] });
          controller.renderGrammarLegendDialog();
          assert.equal(refs.grammarLegendButton.textContent, 'Manage');
          await refs.practiceNounKeyButton.click();
          assert.ok(paused && refs.grammarLegendDialog.open);
          assert.ok(state.showGrammarHintsMain && state.showGrammarHintsTranscript);
          refs.grammarCloseButton.click();
          assert.ok(refs.practiceNounKeyButton.focused);
          await refs.speechGrammarToggleButton.click();
          assert.equal(refs.grammarMainToggleButton['aria-pressed'], 'false');
          assert.equal(refs.grammarTranscriptToggleButton['aria-pressed'], 'true');
          await refs.grammarTranscriptToggleButton.click();
          await refs.grammarMainToggleButton.click();
          assert.equal(refs.speechGrammarToggleButton['aria-pressed'], 'true');
          assert.equal(refs.grammarTranscriptToggleButton['aria-pressed'], 'false');

          // The line shape switches in the dialog and in Settings are one preference.
          const plain = {};
          for (const id of ['sentenceCard', 'transcriptList', 'grammarLegendDialog']) {
            refs[id].classList.toggle = (name, on) => { if (name === 'noun-lines-plain') plain[id] = on; };
          }
          const shapes = [refs.grammarLineShapesToggle, refs.appInfoNounLineShapesToggle];
          for (const [button, on] of [[shapes[0], false], [shapes[1], true]]) {
            button.click();
            assert.deepEqual(shapes.map(shape => shape['aria-pressed']), [String(on), String(on)]);
            assert.deepEqual(plain, { sentenceCard: !on, transcriptList: !on, grammarLegendDialog: !on });
            assert.equal(saved['sprechly-noun-line-shapes'], on);
          }

          // Unknown status (startup fetch failed): a click asks the server before offering a download.
          state.grammarDictionary.metadata = null;
          api.getGrammarStatus = async () => ({ installed: true });
          await refs.grammarTranscriptToggleButton.click();
          assert.equal(refs.grammarTranscriptToggleButton['aria-pressed'], 'true');

          // Retrying before the status reload after a failure answers must not leave Reinstall disabled.
          state.grammarDictionary.metadata = { installed: false };
          let answerReload;
          api.getGrammarStatus = () => new Promise((resolve) => { answerReload = resolve; });
          api.downloadGrammarDictionary = async () => { throw new Error('Offline'); };
          await refs.grammarDownloadButton.click();
          assert.ok(answerReload);
          assert.equal(refs.grammarDownloadButton.disabled, false);
          api.downloadGrammarDictionary = async () => ({ installed: true });
          await refs.grammarDownloadButton.click();
          answerReload({ installed: false });
          await new Promise((resolve) => setImmediate(resolve));
          assert.equal(state.grammarDictionary.metadata.installed, true);
          assert.equal(refs.grammarReinstallButton.hidden, false);
          assert.equal(refs.grammarReinstallButton.disabled, false);
        """
        with tempfile.TemporaryDirectory() as directory:
            shutil.copy(ROOT / "static/js/practice/grammar.js", Path(directory) / "grammar.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=directory,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_settings_name_what_pays_and_follow_the_claude_models_on_offer(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the API key controls")
        script = r"""
          import assert from 'node:assert/strict';
          import { aiOptions, createClaudeModelSetting } from './openai-key.mjs';
          assert.equal(aiOptions({}).inUse, '');
          assert.deepEqual(aiOptions({ chatgpt_connected: true, api_key_present: true, anthropic_key_rejected: true }).states,
            { chatgpt: 'Needs attention', openai: 'Key saved', anthropic: 'Key rejected' });
          for (const [provider, name] of [['chatgpt', 'chatgpt'], ['api_key', 'openai'], ['anthropic_key', 'anthropic']]) {
            const options = aiOptions({ ai_ready: true, ai_provider: provider });
            assert.equal(options.inUse, name);
            assert.equal(options.states[name], 'In use');
          }
          globalThis.Option = class { constructor(text, value) { Object.assign(this, { text, value }); } };
          globalThis.HTMLSelectElement = class {
            options = [];
            replaceChildren(...options) { this.options = options; }
            addEventListener(name, fn) { this[name] = fn; }
          };
          const select = new HTMLSelectElement(), description = {}, chosen = [];
          let offer = { models: [{ id: 'claude-sonnet-6', name: 'Claude Sonnet 6' }], model: '', active_model: 'claude-sonnet-6' };
          const api = { getClaudeModels: async () => offer, setClaudeModel: async model => { chosen.push(model); } };
          const flush = () => new Promise(resolve => setImmediate(resolve));
          let errors = 0;
          const setting = createClaudeModelSetting({ select, description, api, onError: () => errors++ });
          setting.render({});
          assert.ok(select.disabled);
          const status = { anthropic_key_present: true, local_app_request: true };
          setting.render(status);
          await flush();
          assert.equal(select.options[0].text, 'Automatic (Sonnet 6)');
          assert.equal(select.disabled, false);
          select.value = 'claude-sonnet-6';
          select.change();
          await flush();
          assert.deepEqual(chosen, ['claude-sonnet-6']);
          offer = { ...offer, model: 'claude-sonnet-5-6' };
          setting.render(status, { reload: true });
          await flush();
          assert.equal(select.value, 'claude-sonnet-6');
          assert.match(description.textContent, /claude-sonnet-5-6 is no longer available, so Sprechly uses Claude Sonnet 6/);
          offer = { models: [], model: 'claude-opus-5-6', active_model: 'claude-opus-5-6' };
          setting.render(status, { reload: true });
          await flush();
          assert.equal(select.value, 'claude-opus-5-6');
          assert.match(description.textContent, /Using claude-opus-5-6/);
          assert.deepEqual(select.options.map(o => o.value), ['', 'claude-opus-5-6']);
          offer = { models: [], model: '', active_model: 'claude-sonnet-5-6' };
          select.value = '';
          select.change();
          await flush();
          assert.equal(chosen.at(-1), '');
          assert.equal(select.value, '');
          assert.match(select.options[0].text, /sonnet/);
          api.getClaudeModels = async () => { throw Error('Invalid key'); };
          setting.render(status, { reload: true });
          await flush();
          assert.equal(errors, 1);
          assert.equal(select.disabled, true);
          assert.equal(description.textContent, 'Invalid key');
        """
        with tempfile.TemporaryDirectory() as directory:
            shutil.copy(ROOT / "static/js/openai-key.js", Path(directory) / "openai-key.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=directory,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_saved_key_status_is_replaced_when_openai_rejects_it(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the OpenAI key controls")
        script = r"""
          import assert from 'node:assert/strict';
          import { createOpenAiKeyController } from './openai-key.mjs';
          globalThis.HTMLElement = class {
            classList = { toggle() {} };
            setAttribute(name, value) { this[name] = value; }
            addEventListener(name, fn) { this[name] = fn; }
          };
          globalThis.HTMLInputElement = class extends HTMLElement {};
          globalThis.HTMLButtonElement = class extends HTMLElement {};
          globalThis.HTMLDetailsElement = class extends HTMLElement {};
          const refs = { status: new HTMLElement(), message: new HTMLElement(), textToggle: new HTMLButtonElement(),
            form: new HTMLElement(), input: new HTMLInputElement() };
          const saved = { api_key_source: 'saved', api_key_present: true };
          const api = {
            async saveOpenAiKey() { return saved; },
            async getOpenAiKeyStatus() { return { ...saved, api_key_rejected: true }; },
          };
          let changes = 0;
          const controller = createOpenAiKeyController({ refs, api, onChange: () => changes++ });
          controller.bindEvents();
          controller.render({ local_app_request: true });
          assert.ok(refs.textToggle.disabled);
          refs.input.value = 'test';
          refs.form.submit({ preventDefault() {} });
          await new Promise(resolve => setImmediate(resolve));
          assert.match(refs.status.textContent, /Key saved/);
          assert.equal(changes, 1);
          await controller.refresh();
          assert.equal(changes, 2);
          assert.match(refs.status.textContent, /rejected/);
          assert.ok(refs.message.hidden);
          assert.equal(refs.form.hidden, false);
          await controller.refresh();
          assert.equal(changes, 2);
          api.getOpenAiKeyStatus = async () => ({ ...saved, api_key_rejected: false });
          await controller.refresh();
          assert.equal(changes, 3, "a replacement in another tab restores readiness");
          assert.match(refs.status.textContent, /Key saved/);
          const toggle = refs.textToggle;
          assert.equal(toggle.disabled, false);
          assert.equal(toggle["aria-pressed"], "false");
          const calls = [];
          api.setOpenAiKeyTextEnabled = async enabled => {
            calls.push(enabled);
            return { ...saved, api_key_text_enabled: enabled };
          };
          toggle.click();
          assert.ok(toggle.disabled);
          await new Promise(resolve => setImmediate(resolve));
          assert.equal(toggle["aria-pressed"], "true");
          assert.equal(changes, 4);
          toggle.click();
          await new Promise(resolve => setImmediate(resolve));
          assert.deepEqual(calls, [true, false]);
          assert.equal(toggle["aria-pressed"], "false");
          assert.equal(changes, 5);
          api.getOpenAiKeyStatus = async () => ({ ...saved, api_key_text_enabled: true });
          await controller.refresh();
          assert.equal(changes, 6);
          assert.equal(toggle["aria-pressed"], "true");
          api.getOpenAiKeyStatus = async () => ({ ...saved, api_key_text_enabled: true, anthropic_key_rejected: true });
          await controller.refresh();
          assert.equal(changes, 7, "an Anthropic-only change refreshes the whole app");
          await controller.refresh();
          assert.equal(changes, 7);
          let finish;
          api.getOpenAiKeyStatus = () => new Promise(resolve => { finish = resolve; });
          const pending = controller.refresh();
          controller.render({ ...saved, local_app_request: true });
          finish({ ...saved, api_key_rejected: true });
          await pending;
          assert.equal(changes, 7, "an older read cannot overwrite a newer app status");
          assert.match(refs.status.textContent, /Key saved/);
          controller.render({ ...saved, local_app_request: false });
          assert.ok(toggle.disabled);
          controller.render({ ...saved, api_key_source: "environment", local_app_request: true });
          assert.equal(toggle.disabled, false);
          api.setOpenAiKeyTextEnabled = async () => { throw new Error("Could not save"); };
          toggle.click();
          await new Promise(resolve => setImmediate(resolve));
          assert.equal(toggle["aria-pressed"], "false");
          assert.equal(refs.message.textContent, "Could not save");
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copy(ROOT / "static/js/openai-key.js", path / "openai-key.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=path,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_background_and_ambient_motion_are_independent_browser_preferences(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the background controls")
        script = r"""
          import assert from 'node:assert/strict';
          import { readFileSync } from 'node:fs';
          import { runInNewContext } from 'node:vm';
          import { bindBackgroundSettings } from './backgrounds.js';

          const html = readFileSync('index.html', 'utf8');
          const stored = new Map();
          globalThis.window = { localStorage: {
            getItem: key => stored.get(key) ?? null,
            setItem: (key, value) => stored.set(key, value),
          } };
          function load() {
            const style = { vars: {}, setProperty(name, value) { this.vars[name] = value; },
              removeProperty(name) { delete this.vars[name]; } };
            const attributes = new Set();
            const root = { dataset: { background: 'aurora' }, style,
              hasAttribute: name => attributes.has(name), setAttribute: name => attributes.add(name),
              toggleAttribute: (name, on) => on ? attributes.add(name) : attributes.delete(name) };
            const document = { documentElement: root };
            runInNewContext(html.match(/<script>([^]*?)<\/script>/)[1], { window, document });
            const listeners = { addEventListener(type, fn) { this[type] = fn; } };
            const choices = Array.from(html.matchAll(/name="background" value="(\w+)"( checked)?/g),
              ([, value, checked]) => ({ ...listeners, value, defaultChecked: Boolean(checked) }));
            const toggle = { ...listeners, setAttribute(name, value) { this[name] = value; } };
            const opacity = { ...listeners, value: '100', style: { setProperty() {} } };
            const opacityValue = {};
            const shadows = { ...listeners, setAttribute(name, value) { this[name] = value; } };
            const shadowsBeforePaint = attributes.has('data-card-shadows');
            const varsBeforePaint = { ...style.vars };
            const controls = { '#cardShadowsToggle': shadows, '#ambientMotionToggle': toggle, '#windowOpacityInput': opacity,
              '#windowOpacityValue': opacityValue };
            bindBackgroundSettings({
              ownerDocument: document, querySelectorAll: () => choices, querySelector: id => controls[id],
            });
            assert.equal(choices.find(choice => choice.checked).value, root.dataset.background);
            return { data: root.dataset, choices, toggle, opacity, opacityValue, vars: style.vars,
              root, shadows, shadowsBeforePaint, varsBeforePaint };
          }
          const { data, choices, toggle } = load();
          assert.equal(data.background, 'aurora');
          assert.equal(data.ambientMotion, 'true');
          toggle.click();
          assert.equal(load().data.ambientMotion, 'false');
          assert.deepEqual(choices.map(choice => choice.value),
            ['forest', 'hamburg', 'tokyo', 'vice', 'landscape', 'berlin', 'aurora', 'midnight', 'minimal']);
          toggle.click();
          for (const choice of choices) {
            choice.change();
            assert.equal(data.background, choice.value);
            assert.equal(data.ambientMotion, 'true');
            const restored = load();
            assert.equal(restored.data.background, choice.value);
            assert.equal(restored.toggle['aria-pressed'], 'true');
          }
          toggle.click();
          assert.equal(load().data.ambientMotion, 'false');
          // Window opacity: 55% by default, applied before first paint; 100% is solid.
          const first = load();
          assert.equal(first.opacityValue.textContent, '55%');
          assert.equal(first.varsBeforePaint['--window-opacity'], '55%');
          assert.equal(first.data.windowGlass, '');
          first.opacity.value = '72';
          first.opacity.input();
          assert.equal(stored.get('sprechly-window-opacity'), '70');
          assert.equal(first.vars['--window-opacity'], '70%');
          assert.equal(first.data.windowGlass, '');
          const reloaded = load();
          assert.equal(reloaded.opacity.value, '70');
          assert.equal(reloaded.vars['--window-opacity'], '70%');
          reloaded.opacity.value = '100';
          reloaded.opacity.input();
          assert.equal('windowGlass' in reloaded.data, false);
          assert.equal(reloaded.vars['--window-opacity'], undefined);
          // Card shadows: on by default, remembered and applied before first paint.
          assert.equal(first.shadowsBeforePaint, true);
          assert.equal(first.shadows['aria-pressed'], 'true');
          first.shadows.click();
          assert.equal(first.root.hasAttribute('data-card-shadows'), false);
          const plain = load();
          assert.equal(plain.shadowsBeforePaint, false);
          assert.equal(plain.shadows['aria-pressed'], 'false');
          plain.shadows.click();
          assert.equal(load().root.hasAttribute('data-card-shadows'), true);
          stored.set('sprechly-background', 'waves');
          assert.equal(load().data.background, 'aurora');
          stored.set('sprechly-background', 'unknown');
          assert.equal(load().data.background, 'aurora');
        """
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for name in ("preferences.js", "backgrounds.js"):
                shutil.copy(ROOT / "static/js" / name, path)
            shutil.copy(ROOT / "index.html", path)
            (path / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=path,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tabs_switch_panels_by_click_keyboard_and_opener(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the settings tabs")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            shutil.copy(ROOT / "static/js/settings-tabs.js", path / "settings-tabs.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], cwd=path,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
