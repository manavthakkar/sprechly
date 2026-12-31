import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]

HARNESS = r"""
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { createPracticePlaybackController } from './static/js/practice/playback.js';

globalThis.HTMLVideoElement = class {};
class Audio extends EventTarget {
  currentTime = 0;
  duration = 4;
  pause() {}
  load() {}
  async play() {}
}
const audio = new Audio();
const state = {
  audio, currentIndex: 1, sessionStatus: 'paused', activeLoopId: 0, compareSourceAudioRequestId: 0,
  sessionRecordingSegments: [{ lineIndex: 0, startSeconds: 0, endSeconds: 2 },
                             { lineIndex: 3, startSeconds: 2, endSeconds: 4 }],
};
const windowRef = {
  performance, setTimeout: setImmediate, clearTimeout: clearImmediate,
  setInterval: () => 1, clearInterval() {},
};
const callbacks = {
  currentLines: () => [0, 1, 2, 3].map(i => ({ audio_url: i + '.wav' })),
  focusLine: index => state.currentIndex = index,
  setSessionStatus: status => state.sessionStatus = status,
  setPhase: phase => state.phase = phase,
  clearWordHighlight: () => state.highlightTimer = null,
};
const word = { classList: { add() {}, remove() {} } };
const sentenceCard = { classList: { contains: () => false }, querySelectorAll: () => [word] };
const app = readFileSync('./static/js/app.js', 'utf8');
const helpers = [
  'clearAudioListeners', 'clearSessionPlaybackTimer', 'attachSessionRecordingAudioListeners',
  'sessionRecordingPlaybackElement', 'sessionRecordingUsesVideo', 'sessionRecordingSegmentAtTime',
  'syncSessionPlaybackHighlight', 'setSessionRecordingPlaybackState',
  'resumeSessionRecordingPlayback', 'seekSessionRecordingSegment',
].map(name => {
  const start = app.search(new RegExp(`^(async )?function ${name}\\(`, 'm'));
  return app.slice(start, app.indexOf('\n}\n', start) + 3);
});
const recording = runInNewContext(helpers.join('\n') + `
  ({ clearAudioListeners, attachSessionRecordingAudioListeners, resumeSessionRecordingPlayback,
     seekSessionRecordingSegment });
`, {
  ...callbacks, state, window: windowRef, HTMLMediaElement: Audio, sentenceCard,
  currentSessionIsSpeech: () => false, currentPracticeRecordingLabel: () => 'Session recording',
  updateTransportControls() {}, updateTransportMetadata() {}, setRecordingStatus() {},
  stopVoicePreview() {}, scrollActiveTranscriptLine() {},
});
const player = createPracticePlaybackController({
  state, windowRef, callbacks: { ...callbacks, ...recording },
  refs: { rateInput: { value: '1' }, pauseInput: { value: '0' }, sentenceCard },
});
const settle = () => new Promise(resolve => setImmediate(resolve));
"""


class FrontendTranscriptJumpTests(unittest.TestCase):
    def run_node(self, script):
        if shutil.which("node") is None:
            self.skipTest("Node is required to exercise the playback controller")
        with TemporaryDirectory() as temp_dir:
            shutil.copytree(ROOT / "static" / "js", Path(temp_dir) / "static" / "js")
            (Path(temp_dir) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            completed = subprocess.run(
                ["node", "--input-type=module", "-e", HARNESS + script],
                cwd=temp_dir, text=True, capture_output=True, check=False, timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_idle_jump_only_moves_the_position(self):
        self.run_node("""
          for (const status of ['paused', 'ready', 'ended']) {
            state.sessionStatus = status;
            state.currentIndex = 1;
            await player.jumpToLine(3);
            assert.equal(state.currentIndex, 3);
            assert.equal(state.sessionStatus, status);
          }
          state.sessionStatus = 'running';
          await player.jumpToLine(3);
          await player.jumpToLine(9);
          state.compareSourceAudioPlaying = true;
          await player.jumpToLine(0);
          assert.equal(state.currentIndex, 3);
          assert.equal(audio.src, undefined);
        """)

    def test_late_play_failure_does_not_interrupt_the_new_line(self):
        self.run_node("""
          state.sessionStatus = 'running';
          state.highlightPlayback = true;
          let rejectFirst;
          audio.play = () => audio.src === '0.wav'
            ? new Promise((resolve, reject) => rejectFirst = reject) : Promise.resolve();
          const first = player.jumpToLine(0);
          await settle();
          const second = player.jumpToLine(2);
          await settle();
          rejectFirst(new DOMException('Playback interrupted', 'AbortError'));
          await first;
          assert.equal(audio.src, '2.wav');
          assert.equal(state.currentIndex, 2);
          assert.equal(state.highlightTimer, 1);
          assert.equal(state.sessionStatus, 'running');
          assert.equal(state.phase, 'Listen');
          audio.dispatchEvent(new Event('ended'));
          await second;
          assert.equal(state.phase, 'Ready for next line');
          assert.equal(state.sessionStatus, 'ready');
        """)

    def test_interrupt_stops_the_repeat_recorder_only_once(self):
        self.run_node("""
          const stops = [];
          const repeat = createPracticePlaybackController({
            state, windowRef, refs: { rateInput: { value: '1' }, pauseInput: { value: '0' } },
            callbacks: { stopTurnRecording: options => stops.push(options) },
          });
          const turn = repeat.runRepeatWindowForLine(0, {}, state.activeLoopId, 'Repeat');
          await Promise.resolve();
          await repeat.interruptCurrentLoop({ persistRecording: true });
          assert.equal(await turn, false);
          assert.deepEqual(stops, [{ persist: true }]);
        """)

    def test_autoplay_waits_when_words_were_not_understood(self):
        self.run_node("""
          let understood = true;
          const heard = [];
          const repeat = createPracticePlaybackController({
            state, windowRef, refs: { rateInput: { value: '1' }, pauseInput: { value: '0' }, sentenceCard },
            callbacks: {
              ...callbacks, stopTurnRecording: async () => ({ lineIndex: state.currentIndex }),
              checkWords: async (turn, line) => { heard.push([turn.lineIndex, line.audio_url]); return understood; },
            },
          });
          state.autoplayEnabled = true;
          audio.play = () => { setImmediate(() => audio.dispatchEvent(new Event('ended'))); return Promise.resolve(); };
          const until = async test => { for (let i = 0; i < 200 && !test(); i += 1) await new Promise(setImmediate); };
          const session = repeat.playLineLoopAt(0);
          await until(() => heard.length === 1);
          understood = false;
          await session;
          assert.deepEqual(heard, [[0, '0.wav'], [1, '1.wav']]);
          assert.deepEqual([state.currentIndex, state.sessionStatus, state.phase], [1, 'ready', 'Ready for next line']);
        """)

    def test_a_checked_line_leaves_more_time_to_speak(self):
        self.run_node("""
          let checks = false;
          const repeat = createPracticePlaybackController({
            state, windowRef, refs: { rateInput: { value: '1' }, pauseInput: { value: '1' } },
            callbacks: { checksWords: () => checks },
          });
          assert.equal(repeat.repeatSecondsForLine({}), 5);
          checks = true;
          assert.equal(repeat.repeatSecondsForLine({}), 7);
        """)

    def test_recording_can_finish_again_after_seeking(self):
        self.run_node("""
          state.sessionRecordingMode = true;
          recording.attachSessionRecordingAudioListeners();
          for (let pass = 0; pass < 2; pass++) {
            await player.handlePlayPauseAction();
            assert.equal(state.isPlayingSessionRecording, true);
            await player.jumpToLine(2); // No recording for this line.
            assert.equal(audio.currentTime, 0);
            await player.jumpToLine(3);
            assert.equal(audio.currentTime, 2);
            audio.currentTime = audio.duration;
            audio.dispatchEvent(new Event('ended'));
            assert.equal(state.isPlayingSessionRecording, false);
            assert.equal(state.sessionPlaybackTimer, null);
            assert.equal(state.sessionRecordingPlaybackComplete, true);
            await player.jumpToLine(0);
            assert.equal(audio.currentTime, 0);
            assert.equal(state.sessionRecordingPlaybackComplete, false);
            assert.equal(state.phase, 'Recording paused');
          }
        """)


if __name__ == "__main__":
    unittest.main()
