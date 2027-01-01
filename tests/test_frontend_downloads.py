import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import assert from 'node:assert/strict';
import { createDownloadsController } from './downloads.mjs';

function element() {
  const found = {};
  return {
    textContent: '', hidden: false, disabled: false, style: {}, classList: { toggle() {} },
    setAttribute() {}, removeAttribute() {},
    addEventListener(name, fn) { this[name] = fn; },
    querySelector(selector) { return found[selector] ||= element(); },
  };
}
const ids = ['supertonic-3', 'translation', 'nouns', 'parakeet-v3'];
const tick = () => new Promise(resolve => setImmediate(resolve));
const settle = async () => { for (let i = 0; i < 30; i += 1) await tick(); };

function setup(overrides = {}, options = {}) {
  const root = element();
  const note = root.querySelector('[data-downloads-note]');
  note.textContent = 'Start';
  const server = {
    voice: false, translation: false, nouns: false, operation: {}, calls: [], finished: [],
    recognition: { installed: [], model: '' }, 'supertonic-3': false,
  };
  const api = {
    getLocalProviderStatus: async () => ({
      default_voice: server['supertonic-3'] ? 'supertonic-woman' : 'thorsten-high',
      voices: [
        { voice: 'supertonic-woman', installed: server['supertonic-3'] },
        { voice: 'thorsten-medium', installed: true },
      ],
      downloads: {
        voice: server.voice, translation: server.translation, 'supertonic-3': server['supertonic-3'],
      },
      operation: server.operation, recognition: server.recognition,
    }),
    getGrammarStatus: async () => ({ installed: server.nouns }),
    installLocalProviderVoice: async (voice, { part }) => {
      if (part in server) {
        server.calls.push(`${part}:${voice}`);
        server[part] = true;
        return;
      }
      server.calls.push(part);
      server.recognition = { installed: [...new Set([...server.recognition.installed, part])], model: part };
    },
    downloadGrammarDictionary: async () => { server.calls.push('nouns'); server.nouns = true; },
    ...overrides,
  };
  const timers = [];
  const downloads = createDownloadsController({
    root, api, viewport: { setTimeout(fn) { timers.push(fn); return timers.length; } },
    onFinished: id => server.finished.push(id), ...options,
  });
  const part = (id, name) => root.querySelector(`[data-download="${id}"]`).querySelector(`[data-download-${name}]`);
  return { root, note, server, api, timers, downloads, part, all: root.querySelector('[data-downloads-all]') };
}

// Download all: one after another, then everything is marked as installed.
{
  const t = setup();
  await t.downloads.refresh();
  assert.equal(t.part('voice', 'button').disabled, false);
  t.all.click();
  assert.equal(t.part('nouns', 'button').textContent, 'Waiting…');
  t.all.click();
  await settle();
  // A second click queues nothing twice.
  const calls = ['supertonic-3:thorsten-medium', 'translation:thorsten-medium', 'nouns', 'parakeet-v3'];
  assert.deepEqual(t.server.calls, calls);
  assert.deepEqual(t.server.finished, ids);
  assert.ok(ids.every(id => !t.part(id, 'installed').hidden && t.part(id, 'button').hidden));
  assert.ok(t.all.hidden && t.note.textContent.startsWith('Everything is ready'));
  // The small recognition and Thorsten are offers, not part of "all". An installed quality is kept.
  assert.equal(t.part('german-small', 'button').textContent, 'Download');
  assert.equal(t.part('voice', 'button').textContent, 'Download');
  t.part('voice', 'button').click();
  await settle();
  assert.deepEqual(t.server.calls, [...calls, 'voice:thorsten-medium']);
  assert.ok(!t.part('voice', 'installed').hidden && t.all.hidden);
  // The same note is not written again, also when it stands there in German.
  t.note.textContent = 'Alles ist bereit.';
  await t.downloads.refresh();
  assert.equal(t.note.textContent, 'Alles ist bereit.');
}

// In German nobody needs the translation, so "all" leaves it out.
{
  const t = setup({}, { translationNeeded: false });
  await t.downloads.refresh();
  t.all.click();
  await settle();
  assert.deepEqual(t.server.calls, ['supertonic-3:thorsten-medium', 'nouns', 'parakeet-v3']);
  assert.ok(t.all.hidden && t.note.textContent.startsWith('Everything is ready'));
  assert.equal(t.part('translation', 'button').textContent, 'Download');
}

// The noun list was installed in Practice while this page was downloading the voice.
{
  const t = setup();
  await t.downloads.refresh();
  const done = t.all.click();
  t.server.nouns = true;
  await done;
  assert.deepEqual(t.server.calls, ['supertonic-3:thorsten-medium', 'translation:thorsten-medium', 'parakeet-v3']);
  assert.ok(t.all.hidden && !t.part('nouns', 'installed').hidden);
  assert.ok(t.server.finished.includes('nouns'));
}

// A failure stays on its own row, the others continue, and it can be retried.
{
  const t = setup();
  const install = t.api.installLocalProviderVoice;
  t.api.installLocalProviderVoice = async (voice, options) => {
    if (options.part === 'supertonic-3') throw new Error('No internet');
    return install(voice, options);
  };
  await t.downloads.refresh();
  t.all.click();
  await settle();
  assert.equal(t.part('supertonic-3', 'error').textContent, 'No internet');
  assert.equal(t.part('supertonic-3', 'button').textContent, 'Try again');
  assert.equal(t.part('translation', 'error').hidden, true);
  assert.ok(t.server.translation && t.server.nouns);
  assert.ok(t.server.finished.includes('supertonic-3'));
  t.api.installLocalProviderVoice = install;
  t.part('supertonic-3', 'button').click();
  await settle();
  assert.ok(t.part('supertonic-3', 'error').hidden && !t.part('supertonic-3', 'installed').hidden);
}

// The reply is lost while the server keeps downloading: follow it to the end.
{
  const t = setup();
  t.api.installLocalProviderVoice = async () => {
    t.server.operation = { active: true, part: 'voice', phase: 'downloading_model', percent: 43 };
    throw new Error('Could not reach Sprechly.');
  };
  await t.downloads.refresh();
  t.part('voice', 'button').click();
  await settle();
  assert.equal(t.part('voice', 'button').textContent, '43%');
  assert.equal(t.part('voice', 'progress').hidden, false);
  assert.equal(t.part('voice', 'error').hidden, true);
  Object.assign(t.server, { voice: true, operation: {} });
  t.timers.splice(0).forEach(fn => fn());
  await settle();
  assert.equal(t.part('voice', 'installed').hidden, false);
  assert.equal(t.part('voice', 'error').hidden, true);
}

// The queue waits while the status is unknown and another part may still be running.
{
  const t = setup();
  const status = t.api.getLocalProviderStatus;
  let lost = true;
  t.api.installLocalProviderVoice = async (voice, { part }) => {
    t.server.operation = { active: true, part, phase: 'downloading_model', percent: 1 };
    t.api.getLocalProviderStatus = async () => { if (lost) throw new Error('Offline'); return status(); };
    throw new Error('Offline');
  };
  await t.downloads.refresh();
  t.part('translation', 'button').click();
  t.part('nouns', 'button').click();
  await settle();
  assert.deepEqual(t.server.calls, []);
  lost = false;
  t.timers.splice(0).forEach(fn => fn());
  await settle();
  assert.deepEqual(t.server.calls, []);
  t.server.operation = { active: false, part: 'translation', phase: 'error', error: 'Disk full' };
  t.timers.splice(0).forEach(fn => fn());
  await settle();
  assert.deepEqual(t.server.calls, ['nouns']);
  assert.deepEqual(t.server.finished, ['translation', 'nouns']);
  assert.equal(t.part('translation', 'error').textContent, 'Disk full');
  // Installed from another screen: the old error goes away.
  t.server.translation = true;
  await t.downloads.refresh();
  assert.ok(t.part('translation', 'error').hidden && !t.part('translation', 'installed').hidden);
}

// The first queued download waits for setup on another screen, even if that setup fails.
{
  const t = setup();
  t.server.operation = { active: true, part: 'voice', phase: 'starting' };
  await t.downloads.refresh();
  t.part('nouns', 'button').click();
  await settle();
  assert.deepEqual(t.server.calls, []);
  assert.equal(t.part('nouns', 'button').textContent, 'Waiting…');
  t.server.operation = { active: false, part: 'voice', phase: 'error', error: 'No' };
  t.timers.splice(0).forEach(fn => fn());
  await settle();
  assert.deepEqual(t.server.calls, ['nouns']);
  assert.deepEqual(t.server.finished, ['voice', 'nouns']);
}

// One recognition model is in use at a time, and the other one can be chosen again.
{
  const t = setup();
  Object.assign(t.server, { 'supertonic-3': true, translation: true, nouns: true });
  await t.downloads.refresh();
  assert.equal(t.all.hidden, false);
  t.part('german-small', 'button').click();
  await settle();
  assert.ok(t.all.hidden && !t.part('german-small', 'installed').hidden);
  t.part('parakeet-v3', 'button').click();
  await settle();
  assert.ok(!t.part('parakeet-v3', 'installed').hidden && t.part('german-small', 'installed').hidden);
  assert.equal(t.part('german-small', 'button').textContent, 'Use this one');
  t.part('german-small', 'button').click();
  await settle();
  assert.deepEqual(t.server.calls, ['german-small', 'parakeet-v3', 'german-small']);
  assert.ok(!t.part('german-small', 'installed').hidden && t.all.hidden);
}

// Someone who already has Thorsten gets the Supertonic voices with "Download all".
{
  const t = setup();
  const recognition = { installed: ['parakeet-v3'], model: 'parakeet-v3' };
  Object.assign(t.server, { voice: true, translation: true, nouns: true, recognition });
  await t.downloads.refresh();
  assert.ok(!t.all.hidden && t.note.textContent === 'Start');
  t.all.click();
  await settle();
  assert.deepEqual(t.server.calls, ['supertonic-3:thorsten-medium']);
  assert.ok(t.note.textContent.startsWith('Everything is ready'));
}

// Nothing can be started while the status is unknown.
{
  for (const previouslyLoaded of [false, true]) {
    const t = setup();
    if (previouslyLoaded) await t.downloads.refresh();
    t.api.getGrammarStatus = async () => { throw new Error('Offline'); };
    await t.downloads.refresh();
    assert.equal(t.note.textContent, 'Offline');
    assert.ok(t.all.disabled && t.part('voice', 'button').disabled);
  }
}
"""


class FrontendDownloadsTests(unittest.TestCase):
    def test_supertonic_comes_first_and_the_guide_names_the_size_of_all(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        rows = re.findall(r'data-download="([^"]+)".*?About (\d+) MB', index, re.S)
        self.assertEqual([row for row, _size in rows],
                         ["supertonic-3", "voice", "translation", "nouns", "parakeet-v3", "german-small"])
        needed = sum(int(size) for row, size in rows if row not in ("voice", "german-small"))
        self.assertIn(f"It takes about {needed / 1000:.1f} GB, once.", index)

    def test_downloads_run_in_turn_and_recover(self):
        if not shutil.which("node"):
            self.skipTest("Node is required for the Downloads controls")
        with tempfile.TemporaryDirectory() as directory:
            shutil.copy(ROOT / "static/js/downloads.js", Path(directory) / "downloads.mjs")
            result = subprocess.run(["node", "--input-type=module", "-e", SCRIPT], cwd=directory,
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
