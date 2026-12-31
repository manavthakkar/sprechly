import re
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
IDS = re.findall(r'id="(speaking\w+)"', (ROOT / "index.html").read_text(encoding="utf-8"))

HARNESS = r"""
import assert from 'node:assert/strict';
import { createLevelMeter, createSpeakingRecorder } from './static/js/speaking/recorder.js';
import { clockText, createSpeakingSession, microphoneMessage, nextTurn } from './static/js/speaking/session.js';
import { createSpeakingResults } from './static/js/speaking/results.js';
import { createSpeakingController } from './static/js/speaking/speaking.js';

class Node {
  constructor(tag = 'div') {
    this.tag = tag; this.children = []; this.attributes = {}; this.dataset = {}; this.listeners = {};
    this.hidden = false; this.disabled = false; this.value = ''; this.own = ''; this.classes = new Set();
    this.style = { setProperty: (name, value) => { this.style[name] = value; } };
    this.classList = {
      toggle: (name, on) => { if (on) this.classes.add(name); else this.classes.delete(name); },
      contains: name => this.classes.has(name),
    };
  }
  set textContent(value) { this.own = String(value); this.children = []; }
  get textContent() {
    return this.own + this.children.map(child => typeof child === 'string' ? child : child.textContent).join('');
  }
  append(...nodes) { for (const node of nodes) { if (node instanceof Node) node.parentNode = this; this.children.push(node); } }
  replaceChildren(...nodes) { this.own = ''; this.children = []; this.append(...nodes); }
  addEventListener(name, listener) { (this.listeners[name] ||= []).push(listener); }
  async fire(name, event = {}) {
    await Promise.all((this.listeners[name] || []).map(listener => listener({ preventDefault() {}, ...event })));
  }
  click() { return this.fire('click'); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this[name]; }
  toggleAttribute(name, on) { this.attributes[name] = on; }
  all(test) { return this.children.filter(child => child instanceof Node).flatMap(child => [...(test(child) ? [child] : []), ...child.all(test)]); }
  querySelector(tag) { return this.all(node => node.tag === tag)[0] || null; }
  querySelectorAll(selector) { return selector === 'details[open]' ? this.all(node => node.tag === 'details' && node.open) : []; }
  focus() { root.activeElement = this; }
  showModal() { this.open = true; }
  close() { this.open = false; }
  pause() { this.paused = true; }
  async play() { this.paused = false; }
}
const nodes = Object.fromEntries(IDS.map(id => [id, new Node()]));
const newButtons = ['talk', 'discussion'].map(mode => { const node = new Node('button'); node.dataset.speakingNew = mode; return node; });
const backButtons = [new Node('button'), nodes.speakingSessionBack];
const downloadButtons = [new Node('button')];
const root = {
  activeElement: null,
  createElement: tag => new Node(tag),
  getElementById: id => { assert(nodes[id], `no element ${id}`); return nodes[id]; },
  querySelector: () => new Node(),
  querySelectorAll: selector => ({
    '[data-speaking-new]': newButtons, '[data-speaking-back]': backButtons, '[data-speaking-downloads]': downloadButtons,
  })[selector],
};
const settle = async () => { for (let index = 0; index < 20; index += 1) await null; };

let time = 0;
class FakeRecorder {
  static isTypeSupported = type => type === 'audio/webm;codecs=opus';
  constructor(stream, options) {
    Object.assign(this, { stream, options, state: 'inactive', mimeType: options.mimeType, listeners: {}, calls: [] });
    FakeRecorder.last = this;
  }
  addEventListener(name, listener) { this.listeners[name] = listener; }
  start() { this.state = 'recording'; this.calls.push('start'); }
  pause() { this.state = 'paused'; this.calls.push('pause'); }
  resume() { this.state = 'recording'; this.calls.push('resume'); }
  stop() {
    this.state = 'inactive'; this.calls.push('stop');
    queueMicrotask(() => { this.listeners.dataavailable({ data: new Blob(['sound']) }); this.listeners.stop(); });
  }
}
const newRecorder = stream => createSpeakingRecorder(stream, { Recorder: FakeRecorder, now: () => time });
const talk = { id: 't1', mode: 'talk', title: 'Brot selber backen', points: ['Hefe', 'Zeit'], minutes: 4, recordings: [] };
const discussion = { id: 'd1', mode: 'discussion', title: 'Soll man früh aufstehen?', points: ['Schlaf ist gesund.', 'Abends ist man wach.'],
  minutes: 5, recordings: [] };
"""

SESSION = r"""
let tick = null;
globalThis.setInterval = callback => { tick = callback; return 1; };
globalThis.clearInterval = () => {};
let ready = null;
let fail = null;
const said = [];
const played = [];
globalThis.URL.createObjectURL = blob => blob;
globalThis.URL.revokeObjectURL = () => {};
globalThis.Audio = class {
  constructor(text) { this.text = text; this.listeners = {}; played.push(this); }
  addEventListener(name, listener) { this.listeners[name] = listener; }
  async play() {}
  pause() { this.paused = true; }
};
const log = [];
let meter = null;
const session = createSpeakingSession({
  root, now: () => time, createRecorder: newRecorder,
  createMeter: (stream, options) => { meter = options; return { stop: () => log.push('meter off') }; },
  api: { saySpeakingPrompt: async text => { said.push(text); if (fail) throw fail; return text; } },
  callbacks: {
    ensureMicrophone: async () => { if (ready) throw ready; log.push('microphone on'); return 'stream'; },
    releaseMicrophone: () => log.push('microphone off'),
    setScreenAwake: awake => log.push(awake ? 'awake' : 'asleep'),
    onFinished: recording => log.push(recording),
  },
});
const seen = ids => ids.filter(id => !nodes[id].hidden);
const CONTROLS = ['speakingStart', 'speakingNext', 'speakingFinish', 'speakingDiscard'];
"""


@unittest.skipUnless(shutil.which("node"), "Node is required for the Speaking tab")
class FrontendSpeakingTests(unittest.TestCase):
    def run_node(self, script):
        harness = f"const IDS = {IDS!r};\n{HARNESS}"
        with TemporaryDirectory() as directory:
            shutil.copytree(ROOT / "static" / "js", Path(directory) / "static" / "js")
            (Path(directory) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            (Path(directory) / "test.mjs").write_text(harness + script, encoding="utf-8")
            result = subprocess.run(["node", "test.mjs"], cwd=directory, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_recorder_counts_only_the_time_it_listens(self):
        self.run_node("""
          const recorder = newRecorder('stream');
          assert.deepEqual(FakeRecorder.last.options, { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 32000 });
          recorder.pause();
          recorder.listen(); time = 4000; recorder.pause();
          time = 9000; assert.equal(recorder.seconds(), 4);
          recorder.listen(); time = 10500; recorder.listen();
          const { blob, seconds } = await recorder.stop();
          assert.deepEqual([seconds, blob.size, blob.type], [5.5, 5, 'audio/webm;codecs=opus']);
          assert.deepEqual(FakeRecorder.last.calls, ['start', 'pause', 'resume', 'stop']);
          recorder.listen();
          assert.equal(FakeRecorder.last.calls.length, 4);

          // Never started: there is nothing to wait for.
          assert.deepEqual((await newRecorder('stream').stop()).seconds, 0);
          // The browser stops by itself when the microphone is unplugged.
          const unplugged = newRecorder('stream');
          unplugged.listen(); time += 2000;
          FakeRecorder.last.stop();
          assert.equal((await unplugged.finished).seconds, 2);
        """)

    def test_clock_and_turns(self):
        self.run_node("""
          assert.deepEqual([240, 59.9, 0, -75].map(clockText), ['4:00', '0:59', '0:00', '1:15']);
          const prompts = ['question', 'first', 'second', 'closing'];
          assert.equal(nextTurn(prompts, 0, 200), 1);
          assert.equal(nextTurn(prompts, 0, 40), 3);
          assert.equal(nextTurn(prompts, 2, 200), 3);
          assert.equal(nextTurn(prompts, 3, 200), -1);
          assert.match(microphoneMessage({ name: 'NotAllowedError' }), /blocks the microphone/);
          assert.match(microphoneMessage({ name: 'NotFoundError' }), /No microphone/);
          assert.equal(microphoneMessage(new Error('x')), 'x');
        """)

    def test_the_meter_reports_the_loudness(self):
        self.run_node("""
          let tick; const levels = []; let closed = false;
          globalThis.setInterval = callback => { tick = callback; return 7; };
          globalThis.clearInterval = id => assert.equal(id, 7);
          let sound = 0;
          class Context {
            resume() {}
            close() { closed = true; }
            createAnalyser() { return { fftSize: 4, getFloatTimeDomainData: samples => samples.fill(sound) }; }
            createMediaStreamSource() { return { connect() {} }; }
          }
          const meter = createLevelMeter('stream', { onLevel: level => levels.push(level), Context });
          tick(); sound = 0.05; tick(); sound = 1; tick();
          assert.deepEqual(levels.map(level => Math.round(level * 10) / 10), [0, 0.4, 1]);
          meter.stop();
          assert.equal(closed, true);
        """)

    def test_a_talk_runs_against_the_clock(self):
        self.run_node(SESSION + """
          session.open(talk);
          assert.deepEqual(seen(CONTROLS), ['speakingStart']);
          assert.equal(nodes.speakingClock.textContent, '4:00');
          assert.deepEqual(nodes.speakingPointList.children.map(item => item.textContent), ['Hefe', 'Zeit']);
          await nodes.speakingPointsToggle.click();
          assert.deepEqual([nodes.speakingPointList.hidden, nodes.speakingPointsToggle.textContent], [true, 'Show points']);
          await nodes.speakingPointsToggle.click();
          assert.equal(nodes.speakingPointList.hidden, false);

          await nodes.speakingStart.click();
          assert.equal(session.running(), true);
          assert.deepEqual(seen(CONTROLS), ['speakingFinish', 'speakingDiscard']);
          assert.equal(nodes.speakingSessionBack.hidden, true);
          assert.deepEqual(log, ['microphone on', 'awake']);
          assert.equal(nodes.speakingSession.attributes['data-working'], true);

          // The clock goes on after the planned time.
          time = 200000; tick();
          assert.deepEqual([nodes.speakingClock.textContent, nodes.speakingClock.classList.contains('last-minute')], ['0:40', true]);
          time = 251000; tick();
          assert.deepEqual([nodes.speakingClock.textContent, nodes.speakingClock.classList.contains('over')], ['+0:11', true]);
          assert.match(nodes.speakingClockNote.textContent, /Time is up/);

          await nodes.speakingFinish.click();
          const recording = log.at(-1);
          assert.deepEqual([recording.topic, recording.seconds, recording.turns], [talk, 251, []]);
          assert.deepEqual(log.slice(2, -1), ['meter off', 'microphone off', 'asleep']);
          assert.equal(session.running(), false);
          assert.equal(said.length, 0);

          // Longer than the server takes: the recording ends by itself and is kept.
          await nodes.speakingStart.click();
          time += 29 * 60000; tick(); await settle();
          assert.equal(session.running(), true);
          time += 60000; tick(); await settle();
          assert.deepEqual([session.running(), log.at(-1).seconds], [false, 1800]);
        """)

    def test_a_silent_microphone_is_noticed_from_the_start_only(self):
        self.run_node(SESSION + """
          session.open(talk);
          await nodes.speakingStart.click();
          time = 4000; meter.onLevel(0);
          assert.match(nodes.speakingNote.textContent, /Speak now/);
          time = 6000; meter.onLevel(0.01);
          assert.match(nodes.speakingNote.textContent, /hears nothing/);
          meter.onLevel(0.5);
          assert.match(nodes.speakingNote.textContent, /Speak now/);
          // A long pause to think is no problem.
          time = 60000; meter.onLevel(0);
          assert.match(nodes.speakingNote.textContent, /Speak now/);
        """)

    def test_a_blocked_microphone_and_a_discarded_recording(self):
        self.run_node(SESSION + """
          session.open(talk);
          ready = Object.assign(new Error('no'), { name: 'NotAllowedError' });
          await nodes.speakingStart.click();
          assert.match(nodes.speakingNote.textContent, /blocks the microphone/);
          assert.deepEqual([session.running(), nodes.speakingStart.disabled, log.length], [false, false, 0]);

          ready = null;
          await nodes.speakingStart.click();
          time = 3000;
          await session.discard();
          assert.deepEqual(log.at(-1), 'asleep');
          assert.deepEqual(seen(CONTROLS), ['speakingStart']);
        """)

    def test_a_discussion_waits_for_each_answer_and_ends_with_the_closing_question(self):
        self.run_node(SESSION + """
          const CLOSING = 'Fass zusammen: Bist du dafür oder dagegen?';
          session.open(discussion);
          await settle();
          assert.deepEqual(said, [discussion.title, ...discussion.points, CLOSING]);
          // The arguments stay a surprise.
          assert.deepEqual([nodes.speakingPointList.children.length, nodes.speakingPrompt.hidden], [0, true]);

          void nodes.speakingStart.click();
          await settle();
          const recorder = FakeRecorder.last;
          assert.equal(nodes.speakingPromptText.textContent, discussion.title);
          assert.deepEqual([recorder.calls, nodes.speakingNext.disabled], [[], true]);
          time = 3000; played.at(-1).listeners.ended(); await settle();
          assert.deepEqual([recorder.calls, nodes.speakingNext.disabled], [['start'], false]);
          assert.equal(nodes.speakingNext.textContent, 'Next argument');

          time = 23000; nodes.speakingNext.focus(); void nodes.speakingNext.click(); await settle();
          assert.equal(nodes.speakingPromptText.textContent, 'Schlaf ist gesund.');
          assert.equal(recorder.state, 'paused');
          time = 25000; played.at(-1).listeners.ended(); await settle();
          assert.equal(recorder.state, 'recording');
          assert.equal(root.activeElement, nodes.speakingNext);

          // With little time left the closing question comes next, not the second argument.
          time = 270000; void nodes.speakingNext.click(); await settle();
          assert.equal(nodes.speakingPromptText.textContent, CLOSING);
          assert.equal(nodes.speakingNext.hidden, true);
          time = 272000; played.at(-1).listeners.ended(); await settle();
          time = 280000; await nodes.speakingFinish.click();
          const { seconds, turns } = log.at(-1);
          assert.equal(seconds, 20 + 245 + 8);
          assert.deepEqual(turns, [
            { prompt: discussion.title, start: 0 }, { prompt: 'Schlaf ist gesund.', start: 20 }, { prompt: CLOSING, start: 265 },
          ]);
          assert.equal(said.length, 4);
        """)

    def test_finishing_while_the_other_side_speaks(self):
        self.run_node(SESSION + """
          session.open(discussion);
          await settle();
          void nodes.speakingStart.click(); await settle();
          await nodes.speakingFinish.click();
          // Nothing was said yet, so nothing is kept.
          assert.equal(log.at(-1), 'asleep');
          assert.equal(played.at(-1).paused, true);

          void nodes.speakingStart.click(); await settle();
          played.at(-1).listeners.ended(); await settle();
          time += 9000; void nodes.speakingNext.click(); await settle();
          await nodes.speakingFinish.click(); await settle();
          assert.deepEqual([log.at(-1).seconds, log.at(-1).turns.length], [9, 1]);
          assert.deepEqual(FakeRecorder.last.calls, ['start', 'pause', 'stop']);
        """)

    def test_without_a_voice_the_arguments_are_shown_to_read(self):
        self.run_node(SESSION + """
          fail = new Error('Set up the voice first.');
          session.open(discussion);
          await settle();
          assert.deepEqual([nodes.speakingVoiceNote.hidden, said.length], [false, 1]);
          await nodes.speakingStart.click(); await settle();
          assert.deepEqual([nodes.speakingPromptText.textContent, FakeRecorder.last.calls], [discussion.title, ['start']]);
          assert.equal(played.length, 0);
        """)

    def test_the_result_shows_text_checks_and_the_ai_request(self):
        self.run_node("""
          const recording = { id: 'r1', topic_id: 't1', file: 'r1.webm', title: talk.title, minutes: 4, feedback: '',
            created_at: '2026-12-31T10:00:00+00:00' };
          const evaluation = {
            duration_seconds: 200, word_count: 300, words_per_minute: 90, repeated: [{ word: 'also', count: 7 }],
            structure: [{ part: 'introduction', found: true, phrase: 'In meinem Vortrag', start: 1 },
              { part: 'conclusion', found: false, example: 'Zusammenfassend …' }],
            points: [{ text: 'Hefe', found: true, words: ['Hefe'], start: 65 }, { text: 'Zeit', found: false, words: [], start: null }],
            topic: { checked: true, hits: [1, 60], gaps: [{ start: 70, end: 130, text: 'Ich war in den Bergen.' }] },
            answers: [], sentences: [{ text: 'Guten Tag.', start: 0, end: 2 }, { text: 'Es geht um Brot.', start: 2, end: 5 }],
          };
          let reply = { recording, evaluation: null, prompt: '' };
          let installed = false; let ai = false; const calls = [];
          const results = createSpeakingResults({
            root, toWav: async blob => `wav of ${blob}`,
            api: {
              getSpeakingRecording: async () => structuredClone(reply),
              fetchSpeakingAudio: async ({ file }) => file,
              evaluateSpeakingRecording: async (target, wav) => {
                calls.push([target.id, wav]);
                if (wav.includes('broken')) throw new Error('Try again.');
                return structuredClone({ recording, evaluation, prompt: 'Mein Auftrag' });
              },
              getSpeakingFeedback: async target => { calls.push(['ai', target.id]); return { feedback: '### Grammatik' }; },
            },
            callbacks: {
              aiReady: () => ai, copyText: async text => calls.push(['copy', text]), onEvaluated: () => calls.push('evaluated'),
              recognitionReady: () => installed, renderMarkdown: (node, text) => { node.textContent = text; },
            },
          });
          // Without the download the recording is there to hear, and nothing is sent.
          await results.open('t1', 'r1', { blob: 'sound' });
          assert.equal(nodes.speakingAudio.src, '/speaking/t1/r1.webm');
          assert.deepEqual([nodes.speakingDownloadNote.hidden, nodes.speakingEvaluate.hidden, nodes.speakingEvaluation.hidden],
            [false, true, true]);
          installed = true; results.refresh();
          assert.deepEqual([nodes.speakingDownloadNote.hidden, nodes.speakingEvaluate.hidden, calls.length], [true, false, 0]);

          // The player can't jump in a recording without a length, so it gets a WAV.
          const player = nodes.speakingAudio;
          URL.createObjectURL = wav => `address of ${wav}`;
          player.duration = 12;
          await player.fire('loadedmetadata'); await settle();
          assert.equal(player.src, '/speaking/t1/r1.webm');
          player.duration = Infinity;
          await player.fire('loadedmetadata'); await settle();
          assert.equal(player.src, 'address of wav of r1.webm');
          // Whoever already listens goes on at the same place. A new address stops a real player.
          Object.defineProperty(player, 'src', {
            get() { return this.address; },
            set(address) { Object.assign(this, { address, currentTime: 0, paused: true }); },
          });
          Object.assign(player, { currentTime: 3, paused: false });
          await player.fire('loadedmetadata'); await settle();
          assert.deepEqual([player.src, player.currentTime, player.paused], ['address of wav of r1.webm', 3, false]);
          // Another recording was opened before the WAV was there.
          const late = player.fire('loadedmetadata');
          reply = { ...reply, recording: { ...recording, id: 'r2', file: 'r2.webm' } };
          await results.open('t1', 'r2'); await late; await settle();
          assert.equal(player.src, '/speaking/t1/r2.webm');
          reply = { ...reply, recording };
          await results.open('t1', 'r1');

          const checking = nodes.speakingEvaluate.click();
          assert.equal(nodes.speakingResult.attributes['data-working'], true);
          await checking;
          assert.equal(nodes.speakingResult.attributes['data-working'], false);
          assert.deepEqual(calls, [['r1', 'wav of r1.webm'], 'evaluated']);
          assert.deepEqual([nodes.speakingEvaluation.hidden, nodes.speakingEvaluate.hidden], [false, true]);
          assert.deepEqual([nodes.speakingDuration.textContent, nodes.speakingPace.textContent], ['3:20', '90']);
          assert.match(nodes.speakingGaps.textContent, /From 1:10 to 2:10 no word from your topic came up/);
          assert.match(nodes.speakingGaps.textContent, /Ich war in den Bergen/);
          assert.match(nodes.speakingPointResults.children[0].textContent, /Hefe1:05/);
          assert.match(nodes.speakingPointResults.children[1].textContent, /Zeitnot found/);
          assert.match(nodes.speakingStructure.children[0].textContent, /Introduction«In meinem Vortrag»0:01/);
          assert.match(nodes.speakingStructure.children[1].textContent, /ConclusionFor example:«Zusammenfassend …»/);
          assert.equal(nodes.speakingRepeated.children[0].textContent, 'also 7×');
          assert.equal(nodes.speakingCourse.children.length, 3);

          // A click on a sentence plays it, and the playing sentence is marked.
          const [, second] = nodes.speakingText.all(node => node.className === 'speaking-sentence');
          await second.click();
          assert.deepEqual([nodes.speakingAudio.currentTime, nodes.speakingAudio.paused], [2, false]);
          await nodes.speakingAudio.fire('timeupdate');
          assert.equal(second.classList.contains('is-playing'), true);

          assert.equal(nodes.speakingAskAi.hidden, true);
          await nodes.speakingCopyPrompt.click();
          assert.deepEqual(calls.at(-1), ['copy', 'Mein Auftrag']);
          ai = true; results.refresh();
          assert.deepEqual([nodes.speakingAskAi.hidden, nodes.speakingFeedback.hidden], [false, true]);
          await nodes.speakingAskAi.click();
          assert.deepEqual([calls.at(-1), nodes.speakingFeedback.textContent], [['ai', 'r1'], '### Grammatik']);
          assert.equal(nodes.speakingAskAi.textContent, 'Ask AI again');

          // A fresh recording is checked at once. When that fails, it can be tried again.
          await results.open('t1', 'r1', { blob: 'broken' }); await settle();
          assert.match(nodes.speakingResultStatus.textContent, /Try again/);
          assert.deepEqual([nodes.speakingEvaluate.hidden, nodes.speakingEvaluation.hidden], [false, true]);
        """)

    def test_a_result_without_gaps_topic_words_or_answers(self):
        self.run_node("""
          const base = { duration_seconds: 20, word_count: 12, words_per_minute: 36, repeated: [], structure: [], points: [],
            topic: { checked: true, hits: [1], gaps: [] }, answers: [], sentences: [] };
          let evaluation = base;
          const recording = { id: 'r1', topic_id: 'd1', file: 'r1.webm', title: 'x', minutes: 5, feedback: '',
            created_at: '2026-12-31T10:00:00+00:00' };
          const results = createSpeakingResults({
            root, toWav: null, api: { getSpeakingRecording: async () => ({ recording, evaluation, prompt: '' }) },
            callbacks: { aiReady: () => true, recognitionReady: () => true, renderMarkdown() {} },
          });
          await results.open('d1', 'r1');
          assert.match(nodes.speakingGaps.textContent, /all the way through/);
          assert.deepEqual([nodes.speakingPointSection.hidden, nodes.speakingRepeatedNone.hidden], [true, false]);
          assert.equal(nodes.speakingAskAi.hidden, true);

          evaluation = { ...base, topic: { checked: false, hits: [], gaps: [] }, answers: [
            { prompt: 'Schlaf ist gesund.', start: 0, words: 3, short: true, sentences: [{ text: 'Ja, das stimmt.', start: 1, end: 2 }] },
            { prompt: 'Und jetzt?', start: 5, words: 0, short: true, sentences: [] },
          ] };
          await results.open('d1', 'r1');
          assert.match(nodes.speakingGaps.textContent, /Add a few points/);
          assert.equal(nodes.speakingCourse.hidden, true);
          assert.equal(nodes.speakingText.textContent, 'Schlaf ist gesund.Ja, das stimmt. Short answerUnd jetzt?No answer');

          evaluation = { ...base, word_count: 0 };
          await results.open('d1', 'r1');
          assert.deepEqual([nodes.speakingNoWords.hidden, nodes.speakingChecks.hidden], [false, true]);
        """)

    def test_a_long_list_can_be_searched(self):
        self.run_node("""
          const topic = (id, title, points = []) => ({ id, mode: 'talk', title, points, minutes: 4, recordings: [] });
          let topics = Array.from({ length: 8 }, (_, index) => topic(`t${index}`, `Ausflug ${index}`, ['Picknick']));
          const controller = createSpeakingController({
            root, toWav: null, api: { listSpeakingTopics: async () => ({ topics }) }, callbacks: {},
          });
          controller.bindEvents();
          const titles = () => nodes.speakingTopics.all(node => node.tag === 'h3').map(node => node.textContent);
          await controller.enter();
          assert.deepEqual([nodes.speakingSearchField.hidden, titles().length], [true, 8]);

          topics = [...topics, topic('t8', 'Mein Frühstück', ['Brot', 'Käse'])];
          await controller.enter();
          assert.deepEqual([nodes.speakingSearchField.hidden, titles().length], [false, 9]);
          const find = async text => { nodes.speakingSearch.value = text; await nodes.speakingSearch.fire('input'); return titles(); };
          assert.deepEqual(await find('fruhst'), ['Mein Frühstück']);
          assert.deepEqual(await find('kaese'), ['Mein Frühstück']);
          assert.equal(nodes.speakingNoMatch.textContent, '');
          assert.deepEqual(await find('Regen'), []);
          assert.match(nodes.speakingNoMatch.textContent, /No topics match “Regen”/);
          assert.equal(nodes.speakingEmpty.hidden, true);

          // The field stays while it holds a search, also when topics were deleted.
          topics = topics.slice(1);
          await controller.enter();
          assert.equal(nodes.speakingSearchField.hidden, false);
          assert.equal((await find('')).length, 8);
          assert.deepEqual([nodes.speakingSearchField.hidden, nodes.speakingNoMatch.textContent], [true, '']);
        """)

    def test_a_sound_that_is_fetched_late_never_belongs_to_another_recording(self):
        self.run_node("""
          const waiting = {};
          const results = createSpeakingResults({
            root, toWav: null,
            api: { getSpeakingRecording: async (_topic, id) => ({
              recording: { id, topic_id: 't1', file: `${id}.webm`, title: 'x', minutes: 4, feedback: '', created_at: '2026-12-31T10:00:00+00:00' },
              evaluation: null, prompt: '',
            }) },
            callbacks: {
              audioUrl: url => new Promise(resolve => { waiting[url] = () => resolve(`blob:${url}`); }),
              aiReady: () => false, recognitionReady: () => true, renderMarkdown() {},
            },
          });
          await results.open('t1', 'r1');
          assert.equal(nodes.speakingAudio.src, undefined);
          await results.open('t1', 'r2');
          waiting['/speaking/t1/r2.webm']();
          await settle();
          waiting['/speaking/t1/r1.webm']();
          await settle();
          assert.equal(nodes.speakingAudio.src, 'blob:/speaking/t1/r2.webm');
        """)

    def test_topics_are_written_practised_and_deleted(self):
        self.run_node("""
          globalThis.setInterval = () => 1; globalThis.clearInterval = () => {};
          globalThis.MediaRecorder = FakeRecorder;
          globalThis.AudioContext = class {
            resume() {} close() {} createAnalyser() { return { fftSize: 1 }; } createMediaStreamSource() { return { connect() {} }; }
          };
          let topics = []; let online = true; const calls = [];
          const recording = { id: 'r1', topic_id: 't1', file: 'r1.webm', title: talk.title, minutes: 4, feedback: '',
            created_at: '2026-12-31T10:00:00+00:00', duration_seconds: 200, words_per_minute: 90 };
          const controller = createSpeakingController({
            root, toWav: async () => 'wav',
            api: {
              listSpeakingTopics: async () => ({ topics }),
              saveSpeakingTopic: async topic => { calls.push(topic); topics = [talk]; return { topic: talk }; },
              deleteSpeakingTopic: async id => { calls.push(['delete', id]); topics = []; },
              saveSpeakingRecording: async (id, { seconds }) => {
                if (!online) throw new Error('Sprechly does not answer.');
                calls.push(['save', id, seconds]); topics = [{ ...talk, recordings: [recording] }]; return { recording };
              },
              getSpeakingRecording: async () => ({ recording, evaluation: null, prompt: '' }),
              deleteSpeakingRecording: async ({ id }) => { calls.push(['delete recording', id]); topics = [talk]; },
            },
            callbacks: {
              aiReady: () => false, recognitionReady: () => false, ensureMicrophone: async () => 'stream', releaseMicrophone() {},
              setScreenAwake() {}, logSpeakingTime: seconds => calls.push(['time', seconds]),
              openDownloads: node => calls.push(['downloads', node === downloadButtons[0]]),
            },
          });
          controller.bindEvents();
          const visible = () => ['speakingLibrary', 'speakingEditor', 'speakingSession', 'speakingResult'].filter(id => !nodes[id].hidden);
          await controller.enter();
          assert.deepEqual([nodes.speakingEmpty.hidden, nodes.speakingNoMatch.textContent], [false, '']);

          await newButtons[1].click();
          assert.deepEqual([visible(), nodes.speakingTitleLabel.textContent, nodes.speakingMinutes.value], [['speakingEditor'], 'Question', 5]);
          await newButtons[0].click();
          assert.deepEqual([nodes.speakingEditorHeading.textContent, nodes.speakingMinutes.value], ['New talk', 4]);
          nodes.speakingTitle.value = talk.title; nodes.speakingPoints.value = 'Hefe\\nZeit'; nodes.speakingMinutes.value = '4';
          await nodes.speakingEditor.fire('submit');
          assert.deepEqual(calls.pop(), { mode: 'talk', id: undefined, title: talk.title, points: ['Hefe', 'Zeit'], minutes: 4 });
          assert.deepEqual(visible(), ['speakingSession']);

          // Without the server the recording waits in the page and can be saved later.
          await nodes.speakingStart.click();
          assert.deepEqual([controller.running(), controller.unsaved()], [true, true]);
          FakeRecorder.last.stop = FakeRecorder.prototype.stop;
          await new Promise(resolve => setTimeout(resolve, 20));
          online = false;
          await controller.leave(); await settle();
          assert.deepEqual([controller.running(), controller.unsaved(), nodes.speakingUnsaved.hidden], [false, true, false]);
          assert.match(nodes.speakingError.textContent, /does not answer/);
          assert.equal(calls.length, 0);
          online = true;
          await nodes.speakingRetry.click(); await settle();
          assert.deepEqual([controller.unsaved(), nodes.speakingUnsaved.hidden, visible()], [false, true, ['speakingResult']]);
          assert.equal(calls[0][0], 'save'); assert(calls[0][2] > 0);
          assert.deepEqual(calls[1], ['time', calls[0][2]]);

          const press = async (label) => nodes.speakingTopics.all(node => node.tag === 'button' && node.textContent === label)[0].click();
          await nodes.speakingDeleteRecording.click();
          assert.deepEqual([nodes.speakingDialog.open, nodes.speakingDialogTitle.textContent], [true, 'Delete this recording?']);
          await nodes.speakingDialogConfirm.click();
          assert.deepEqual([calls.at(-1), visible()], [['delete recording', 'r1'], ['speakingLibrary']]);

          await press('Edit');
          assert.deepEqual([nodes.speakingEditorHeading.textContent, nodes.speakingPoints.value], ['Edit talk', 'Hefe\\nZeit']);
          await backButtons[0].click();
          await press('Delete');
          await nodes.speakingDialogConfirm.click(); await settle();
          assert.deepEqual([calls.at(-1), nodes.speakingEmpty.hidden], [['delete', 't1'], false]);
          await downloadButtons[0].click();
          assert.deepEqual(calls.at(-1), ['downloads', true]);
        """)


if __name__ == "__main__":
    unittest.main()
