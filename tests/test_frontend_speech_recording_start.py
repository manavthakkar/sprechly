import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

# Wires the real playback controller, the real recording controller, and the
# real capture/recorder helpers from app.js; only getUserMedia and
# MediaRecorder are faked.
HARNESS = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { createSoundEffects } from './static/js/audio/effects.js';
import { createSpeechPlaybackController } from './static/js/speech/playback.js';
import { createSpeechRecordingController } from './static/js/speech/recording.js';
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
const words = ['Eins', 'zwei'].map((surfaceWord, index) => {
  const word = new Element();
  word.dataset = { tokenIndex: String(index), surfaceWord };
  word.textContent = surfaceWord;
  return word;
});
const copy = new Element(); copy.querySelectorAll = () => words;
const card = new Element(); card.querySelector = () => copy;
card.clientHeight = 100; card.scrollHeight = 100; card.scrollTop = 0;
const windowRef = {
  HTMLElement: Element, HTMLButtonElement: class extends Element {}, SVGElement: class {},
  document: {}, URL: globalThis.URL, location: { href: 'http://localhost/' },
  performance: { now: () => 1000 }, getComputedStyle: () => ({ lineHeight: '20px' }),
  setInterval: () => 1, clearInterval() {}, setTimeout: () => 1, clearTimeout() {},
};
const line = { id: 1, german: 'Eins zwei.' };
const state = {
  micStream: null, mediaRecorder: null, recordingLineIndex: null, currentRecordingChunks: [],
  recordedTurns: [], captureStreamMode: 'off',
  speech: { wordIndex: -1, playing: false, audioEnabled: false, speed: 1, audioRequestId: 0,
    recordingMode: 'audio', recordingSegments: [], draftKind: 'off' },
  vocab: { mode: 'transcript' },
};
let speech = true;
const currentSessionIsSpeech = () => speech;
const statuses = [];
const setRecordingStatus = text => statuses.push(text);

let gumCalls = 0, releaseGum, rejectGum;
const streams = [];
function fakeStream() {
  const track = { readyState: 'live', stop() { this.readyState = 'ended'; } };
  const stream = { getTracks: () => [track], get active() { return track.readyState === 'live'; } };
  streams.push(stream);
  return stream;
}
const recorders = [];
const events = [];
class FakeMediaRecorder {
  constructor(stream) { this.stream = stream; this.state = 'inactive'; recorders.push(this); }
  addEventListener() {}
  start() { events.push('record'); this.state = 'recording'; }
}
const app = readFileSync('./static/js/app.js', 'utf8');
const fn = name => {
  const start = app.search(new RegExp(`^(async )?function ${name}\\\\(`, 'm'));
  return app.slice(start, app.indexOf('\\n}\\n', start) + 3);
};
let stopEffects = () => {};
const capture = runInNewContext(`
  let captureStreamRequest = null; let captureStreamRequestId = 0;
  ${fn('ensureCaptureStream')} ${fn('releaseMicStream')} ${fn('startTurnRecording')}
  ({ ensureCaptureStream, releaseMicStream, startTurnRecording });
`, {
  state, MediaStream: class {}, HTMLVideoElement: class {}, speechRecordingPreviewVideo: null,
  window: { MediaRecorder: FakeMediaRecorder }, MediaRecorder: FakeMediaRecorder,
  navigator: { mediaDevices: { getUserMedia() {
    gumCalls++;
    return new Promise((resolve, reject) => {
      releaseGum = () => resolve(fakeStream());
      rejectGum = reject;
    });
  } } },
  mediaRecorderOptions: () => ({}), streamHasVideoTrack: () => false,
  syncSpeechRecordingPreview() {}, setRecordingIndicator() {}, setRecordingStatus, stopEffects: () => stopEffects(),
});
const recording = createSpeechRecordingController({ state, windowRef,
  callbacks: { currentSessionIsSpeech, setRecordingStatus, ...capture,
    speechPlaybackStarting: () => playback.speechPlaybackStarting() },
});
const playback = createSpeechPlaybackController({ state, refs: { sentenceCard: card }, windowRef,
  callbacks: {
    currentLine: () => line, currentSessionIsSpeech, tokenizePracticeGerman, setRecordingStatus,
    startSpeechTurnRecording: options => recording.startSpeechTurnRecording(options),
    stopSpeechTurnRecording: options => recording.stopSpeechTurnRecording(options),
    speechRecordingEnabled: () => recording.speechRecordingEnabled(),
    speechRecordingActive: () => recording.speechRecordingActive(),
  },
});
const settle = () => new Promise(resolve => setImmediate(resolve));
"""


class FrontendSpeechRecordingStartTests(unittest.TestCase):
    def run_node_script(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise speech recording startup")

        with TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            shutil.copytree(ROOT / "static" / "js", temp_root / "static" / "js")
            (temp_root / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=temp_root, text=True, capture_output=True, check=False, timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_paused_playback_allows_effects_and_capture_disconnects_them_first(self):
        self.run_node_script("""
          globalThis.window = { localStorage: { getItem: key => key === 'sprechly-sound-effects' ? 'true' : null } };
          globalThis.document = { getElementById: () => ({ setAttribute() {}, addEventListener() {} }) };
          const audio = {
            currentTime: 0, destination: {},
            createGain: () => ({
              gain: { setValueAtTime() {}, linearRampToValueAtTime() {}, exponentialRampToValueAtTime() {} },
              connect() {}, disconnect() { events.push('disconnect'); },
            }),
            createOscillator: () => ({
              frequency: { exponentialRampToValueAtTime() {} },
              connect: node => node,
              start(at) { events.push(this.frequency.value); this.startTime = at; },
              stop(at) { if (at > this.startTime) events.push('stop'); },
            }),
          };
          const wiring = app.slice(app.indexOf('const { play: playEffect'), app.indexOf('function celebrate('));
          const effects = runInNewContext(fn('sessionRecordingPlaybackActive') + wiring + '({ playEffect, stopEffects })',
            { state, createSoundEffects, audioContextInstance: () => audio });
          stopEffects = effects.stopEffects;
          state.sessionRecordingMode = true;
          state.isPlayingSessionRecording = true;
          await effects.playEffect('save');
          assert.deepEqual(events, []);
          state.isPlayingSessionRecording = false;
          await effects.playEffect('save');
          await effects.playEffect('good');
          assert.deepEqual(events, [920, 'stop', 540, 'stop', 494, 'stop']);
          state.sessionRecordingMode = false;
          const starting = capture.startTurnRecording(0, { enabled: true });
          releaseGum(); await starting;
          await effects.playEffect('goal');
          assert.deepEqual(events.slice(6), ['disconnect', 'record']);

          // Play twice records only the first pass, leaving the Recording switch on.
          const turn = runInNewContext(fn('startTurnProgress') + 'startTurnProgress', {
            state, playEffect: effects.playEffect, window: { requestAnimationFrame() {} },
            turnProgress: new Element(), turnProgressFill: new Element(),
            clearTurnProgress() {}, scheduleDailyGoalHeaderProgressFrame() {},
          });
          state.recordingEnabled = true;
          turn(2, 1);
          await settle();
          assert.equal(events.at(-1), 'record');
          state.mediaRecorder = null;
          turn(2, 1);
          await settle();
          assert.deepEqual(events.slice(8), [660, 'stop']);
        """)

    def test_overlapping_background_pauses_keep_the_audio_once(self):
        self.run_node_script("""
          state.mediaRecorder = {};
          state.recordingLineIndex = 0;
          state.speech.draftKind = 'audio';
          const blob = new Blob(['take']);
          let stops = 0;
          const controller = createSpeechRecordingController({ state, windowRef,
            callbacks: { currentSessionIsSpeech, async stopTurnRecording() {
              stops++;
              return { blob };
            } },
          });
          await Promise.all([controller.stopSpeechTurnRecording(), controller.stopSpeechTurnRecording()]);
          assert.equal(stops, 1);
          assert.deepEqual(state.speech.recordingSegments, [blob]);
        """)

    def test_late_audio_decode_cannot_replace_or_clear_a_new_sessions_take(self):
        self.run_node_script("""
          for (const fail of [false, true]) {
            let finish;
            state.activeLoopId = 1;
            state.speech.draftKind = 'audio';
            state.speech.recordingSegments = [new Blob(['audio'])];
            state.audioContext = { decodeAudioData: () => new Promise((resolve, reject) => {
              finish = () => fail ? reject(Error('bad audio')) : resolve({ duration: 1 });
            }) };
            const calls = [];
            const controller = createSpeechRecordingController({ state, windowRef,
              media: { mergeAudioBuffers: buffers => buffers[0], audioBufferToWavBlob: () => new Blob(['wav']) },
              callbacks: {
                finalizeSessionRecording: () => calls.push('replace'),
                clearSavedSessionRecordingArtifacts: () => calls.push('clear'),
                setRecordingStatus: text => calls.push(text),
              },
            });
            const finishing = controller.finalizeSpeechTake();
            await settle();
            state.activeLoopId++;
            state.recordedTurns = ['new take'];
            finish();
            await finishing;
            assert.deepEqual(calls, []);
            assert.deepEqual(state.recordedTurns, ['new take']);
          }
        """)

    def test_reset_then_restart_during_capture_setup_creates_one_tracked_recorder(self):
        self.run_node_script("""
          const first = playback.startSpeechWordPlayback(); await settle();
          await playback.resetSpeechWordPlayback();
          const second = playback.startSpeechWordPlayback(); await settle();
          assert.equal(gumCalls, 1);
          releaseGum(); await first; await second;
          assert.equal(recorders.length, 1);
          assert.equal(state.mediaRecorder, recorders[0]);
          assert.equal(recorders[0].state, 'recording');
          assert.equal(state.micStream, streams[0]); assert.equal(streams[0].active, true);
          assert.equal(state.speech.playing, true);
        """)

    def test_leaving_speech_mode_during_capture_setup_creates_no_recorder(self):
        self.run_node_script("""
          const starting = playback.startSpeechWordPlayback(); await settle();
          speech = false; capture.releaseMicStream();
          releaseGum(); await starting;
          assert.equal(recorders.length, 0); assert.equal(state.mediaRecorder, null);
          assert.equal(streams[0].active, false); assert.equal(state.micStream, null);
          assert.equal(state.speech.playing, false);
          assert.ok(!statuses.some(text => /cancelled|failed|Recording your speech take/.test(text)));

          // A mode switch that keeps the capture stream still must not start recording.
          speech = true;
          const keptStream = playback.startSpeechWordPlayback(); await settle();
          speech = false;
          releaseGum(); await keptStream;
          assert.equal(recorders.length, 0); assert.equal(state.mediaRecorder, null);
          assert.equal(state.micStream, streams[1]); assert.equal(state.speech.playing, false);
        """)

    def test_pause_during_capture_setup_keeps_the_stream_but_creates_no_recorder(self):
        self.run_node_script("""
          const starting = playback.startSpeechWordPlayback(); await settle();
          await playback.pauseSpeechWordPlayback();
          releaseGum(); await starting;
          assert.equal(recorders.length, 0); assert.equal(state.speech.playing, false);
          assert.equal(state.micStream, streams[0]); assert.equal(streams[0].active, true);
          await playback.startSpeechWordPlayback();
          assert.equal(gumCalls, 1); assert.equal(recorders.length, 1);
          assert.equal(state.mediaRecorder.state, 'recording'); assert.equal(state.speech.playing, true);
        """)

    def test_leaving_practice_during_playback_start_cancels_capture(self):
        self.run_node_script("""
          const { createNavigationController } = await import('./static/js/navigation.js');
          const navigation = createNavigationController({ state, viewport: windowRef, callbacks: {
            currentLines: () => [line], currentSessionIsSpeech, hasActiveRepeatWindow: () => false,
            speechPlaybackStarting: playback.speechPlaybackStarting,
            pauseSpeechWordPlayback: playback.pauseSpeechWordPlayback,
          } });
          for (const leave of [playback.pauseSpeechPlaybackForBackground, navigation.terminateActivePracticeSession]) {
            const starting = playback.startSpeechWordPlayback();
            await settle();
            assert.equal(playback.speechPlaybackStarting(), true);
            await leave();
            releaseGum(); await starting;
            assert.equal(recorders.length, 0);
            assert.equal(state.speech.playing, false);
            capture.releaseMicStream();
          }
        """)

    def test_background_pause_cancels_mid_play_recording_start_and_camera_fallback(self):
        self.run_node_script("""
          state.speech.recordingMode = 'off';
          await playback.startSpeechWordPlayback();
          const enabling = recording.cycleSpeechRecordingMode();
          await settle();
          playback.pauseSpeechPlaybackForBackground();
          releaseGum();
          assert.equal(await enabling, true);
          assert.equal(recorders.length, 0);
          assert.equal(state.speech.recordingMode, 'audio');

          state.speech.playing = true;
          const switching = recording.cycleSpeechRecordingMode();
          await settle();
          rejectGum(Error('Camera denied'));
          await settle();
          assert.equal(gumCalls, 3);
          playback.pauseSpeechPlaybackForBackground();
          releaseGum();
          assert.equal(await switching, false);
          assert.equal(recorders.length, 0);
          assert.equal(state.speech.recordingMode, 'audio');
          await playback.startSpeechWordPlayback();
          assert.equal(recorders.length, 1);
        """)

    def test_recording_mode_cannot_change_while_capture_setup_is_pending(self):
        self.run_node_script("""
          const starting = playback.startSpeechWordPlayback(); await settle();
          assert.equal(await recording.setSpeechRecordingMode('video'), false);
          assert.equal(state.speech.recordingMode, 'audio');
          assert.equal(statuses.at(-1), 'Wait for playback to start before changing recording.');
          assert.equal(gumCalls, 1);
          releaseGum(); await starting;
          assert.equal(recorders.length, 1); assert.equal(state.mediaRecorder.state, 'recording');
          assert.equal(state.speech.playing, true);
          assert.equal(await recording.setSpeechRecordingMode('off'), true);
          assert.equal(state.speech.recordingMode, 'off');
        """)


if __name__ == "__main__":
    unittest.main()
