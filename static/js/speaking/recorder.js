import { mediaRecorderOptions } from "../audio/media.js";

// Clear speech needs no more: four minutes are about one megabyte.
const BITS_PER_SECOND = 32000;
const METER_MS = 100;

// Records only while listening, so the other side's voice stays out and `seconds()` is the learner's own time.
export function createSpeakingRecorder(stream, { Recorder = MediaRecorder, now = () => performance.now() } = {}) {
  const recorder = new Recorder(stream, {
    ...mediaRecorderOptions({ mediaRecorderClass: Recorder }), audioBitsPerSecond: BITS_PER_SECOND,
  });
  const chunks = [];
  let started = false;
  let recorded = 0;
  let since = null;

  const seconds = () => (recorded + (since === null ? 0 : now() - since)) / 1000;
  const halt = () => {
    recorded = seconds() * 1000;
    since = null;
  };
  let resolve;
  const finished = new Promise((done) => {
    resolve = done;
  });
  const complete = () => {
    halt();
    resolve({ blob: new Blob(chunks, { type: recorder.mimeType }), seconds: seconds() });
  };
  recorder.addEventListener("dataavailable", ({ data }) => {
    if (data.size) chunks.push(data);
  });
  // The browser also stops on its own when the microphone is unplugged.
  recorder.addEventListener("stop", complete);

  return {
    finished,
    seconds,
    listen() {
      if (!started) recorder.start();
      else if (recorder.state === "paused") recorder.resume();
      else return;
      started = true;
      since = now();
    },
    pause() {
      if (recorder.state !== "recording") return;
      halt();
      recorder.pause();
    },
    stop() {
      if (!started) complete();
      else if (recorder.state !== "inactive") {
        halt();
        recorder.stop();
      }
      return finished;
    },
  };
}

// Reports how loud the microphone is, from 0 to 1.
export function createLevelMeter(stream, { onLevel, Context = AudioContext } = {}) {
  const context = new Context();
  void context.resume();
  const analyser = context.createAnalyser();
  const samples = new Float32Array(analyser.fftSize);
  context.createMediaStreamSource(stream).connect(analyser);
  const timer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    const level = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
    onLevel(Math.min(1, level * 8));
  }, METER_MS);

  return {
    stop() {
      clearInterval(timer);
      void context.close();
    },
  };
}
