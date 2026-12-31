import { createLevelMeter, createSpeakingRecorder } from "./recorder.js";

const CLOSING_QUESTION = "Fass zusammen: Bist du dafür oder dagegen?";
// With less time than this, the next question is the closing one.
const CLOSING_SECONDS = 45;
const LAST_MINUTE = 60;
// A microphone that gives no sound this long from the start is muted or the wrong one.
const SILENT_SECONDS = 5;
const SILENT_LEVEL = 0.04;
// The server takes half an hour at most.
const LONGEST_SECONDS = 30 * 60 - 5;
const CLOCK_MS = 200;
const SPEAK_NOW = "The app is recording. Speak now.";
const SILENT = "The app hears nothing. Check your microphone.";

export function clockText(seconds) {
  const whole = Math.floor(Math.abs(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

export function nextTurn(prompts, index, secondsLeft) {
  const last = prompts.length - 1;
  if (index >= last) return -1;
  return secondsLeft <= CLOSING_SECONDS ? last : index + 1;
}

export function microphoneMessage(error) {
  if (error?.name === "NotAllowedError") return "The browser blocks the microphone. Allow it next to the address, then press Start.";
  if (error?.name === "NotFoundError") return "No microphone found. Connect one, then press Start.";
  return error?.message || "The microphone could not be started.";
}

// One talk or discussion from the first word to the finished recording.
export function createSpeakingSession({
  root, api, callbacks, now = () => performance.now(), createRecorder = createSpeakingRecorder, createMeter = createLevelMeter,
}) {
  const { ensureMicrophone, onFinished, releaseMicrophone, setScreenAwake } = callbacks;
  const element = (id) => root.getElementById(id);
  const title = element("speakingSessionTitle");
  const back = element("speakingSessionBack");
  const clock = element("speakingClock");
  const clockNote = element("speakingClockNote");
  const pointList = element("speakingPointList");
  const pointsToggle = element("speakingPointsToggle");
  const prompt = element("speakingPrompt");
  const promptRole = element("speakingPromptRole");
  const promptText = element("speakingPromptText");
  const hint = element("speakingHint");
  const note = element("speakingNote");
  const voiceNote = element("speakingVoiceNote");
  const level = element("speakingLevel");
  const startButton = element("speakingStart");
  const nextButton = element("speakingNext");
  const finishButton = element("speakingFinish");
  const discardButton = element("speakingDiscard");

  let topic = null;
  let prompts = [];
  let voices = new Map();
  let run = null;
  let starting = false;
  let pointsHidden = false;
  let stopVoice = () => {};

  const discussion = () => topic?.mode === "discussion";
  const secondsLeft = () => topic.minutes * 60 - (run ? (now() - run.startedAt) / 1000 : 0);

  function renderClock() {
    const left = secondsLeft();
    // Full seconds up, so the clock starts at 4:00 and reaches 0:00 only when time is up.
    clock.textContent = left > 0 ? clockText(Math.ceil(left)) : `+${clockText(left)}`;
    clock.classList.toggle("last-minute", Boolean(run) && left <= LAST_MINUTE && left > 0);
    clock.classList.toggle("over", left <= 0);
    clockNote.textContent = left > 0 ? "minutes left" : "Time is up. Finish your last sentence.";
    if (!run) return;
    if (run.recorder.seconds() >= LONGEST_SECONDS) void finish();
    const next = discussion() ? nextTurn(prompts, run.turn, left) : -1;
    nextButton.hidden = next < 0;
    nextButton.textContent = next === prompts.length - 1 ? "Closing question" : "Next argument";
  }

  function render() {
    const recording = Boolean(run);
    // The moving background rests, so a slow computer has all its power for the recording.
    element("speakingSession").toggleAttribute("data-working", recording);
    title.textContent = topic.title;
    back.hidden = recording;
    startButton.hidden = recording;
    startButton.disabled = starting;
    finishButton.hidden = !recording;
    discardButton.hidden = !recording;
    level.hidden = !recording;
    nextButton.hidden = true;
    pointList.replaceChildren(...(discussion() ? [] : topic.points).map((point) => {
      const item = root.createElement("li");
      item.textContent = point;
      return item;
    }));
    pointList.hidden = pointsHidden || discussion() || !topic.points.length;
    pointsToggle.hidden = discussion() || !topic.points.length;
    pointsToggle.setAttribute("aria-pressed", String(pointsHidden));
    pointsToggle.textContent = pointsHidden ? "Show points" : "Hide points";
    prompt.hidden = !recording || !discussion();
    hint.hidden = recording;
    hint.textContent = discussion()
      ? "The app asks your question and then speaks for the other side. Answer each time, then press Next argument."
      : "Speak freely. Your points are only a reminder.";
    renderClock();
  }

  function loadVoice(text) {
    if (!voices.has(text)) {
      const voice = api.saySpeakingPrompt(text);
      voice.catch(() => {});
      voices.set(text, voice);
    }
    return voices.get(text);
  }

  // One after the other, so the voice for the next argument is ready without straining the computer.
  async function prepareVoices(current) {
    for (const text of prompts) {
      if (voices !== current) return;
      try {
        await loadVoice(text);
      } catch {
        if (voices === current) voiceNote.hidden = false;
        return;
      }
    }
  }

  async function speak(text) {
    let blob;
    try {
      blob = await loadVoice(text);
    } catch {
      voiceNote.hidden = false;
      return;
    }
    if (!run) return;
    const url = URL.createObjectURL(blob);
    const audio = new Audio(url);
    await new Promise((resolve) => {
      stopVoice = resolve;
      audio.addEventListener("ended", resolve);
      audio.addEventListener("error", resolve);
      audio.play().catch(resolve);
    });
    audio.pause();
    URL.revokeObjectURL(url);
    stopVoice = () => {};
  }

  async function ask(turn) {
    const current = run;
    const text = prompts[turn];
    const focused = root.activeElement === nextButton;
    current.recorder.pause();
    current.turn = turn;
    current.silent = false;
    nextButton.disabled = true;
    promptRole.textContent = turn === 0 ? "The question" : turn === prompts.length - 1 ? "Closing question" : "The other side says";
    promptText.textContent = text;
    note.textContent = "Listen.";
    renderClock();
    await speak(text);
    if (run !== current || current.ending) return;
    current.turns.push({ prompt: text, start: Math.round(current.recorder.seconds() * 100) / 100 });
    current.recorder.listen();
    note.textContent = SPEAK_NOW;
    nextButton.disabled = false;
    if (focused) nextButton.focus();
  }

  function onLevel(current, value) {
    level.style.setProperty("--level", value.toFixed(2));
    if (current.heard) return;
    if (value > SILENT_LEVEL) {
      current.heard = true;
      if (current.silent) note.textContent = SPEAK_NOW;
    } else if (!current.silent && current.recorder.seconds() > SILENT_SECONDS) {
      current.silent = true;
      note.textContent = SILENT;
    }
  }

  async function start() {
    if (run || starting) return;
    const wanted = topic;
    starting = true;
    note.textContent = "";
    render();
    let stream;
    let recorder;
    try {
      stream = await ensureMicrophone();
      if (topic === wanted) recorder = createRecorder(stream);
    } catch (error) {
      starting = false;
      if (topic === wanted) {
        note.textContent = microphoneMessage(error);
        render();
      }
      return;
    }
    starting = false;
    if (topic !== wanted) {
      releaseMicrophone();
      return;
    }
    const current = { recorder, startedAt: now(), turn: -1, turns: [], heard: false, silent: false, ending: false, discarded: false };
    run = current;
    current.meter = createMeter(stream, { onLevel: (value) => onLevel(current, value) });
    current.timer = setInterval(renderClock, CLOCK_MS);
    setScreenAwake(true);
    void recorder.finished.then((recording) => end(current, recording));
    render();
    if (discussion()) await ask(0);
    else {
      recorder.listen();
      note.textContent = SPEAK_NOW;
    }
  }

  function end(current, { blob, seconds }) {
    clearInterval(current.timer);
    current.meter.stop();
    run = null;
    stopVoice();
    releaseMicrophone();
    setScreenAwake(false);
    note.textContent = "";
    render();
    if (!current.discarded) onFinished({ topic, blob, seconds, turns: current.turns });
  }

  // Resolves when the recording is complete and handed over.
  async function finish() {
    const current = run;
    if (!current) return;
    current.ending = true;
    // Stopped during the first question: there is no recording to keep.
    if (!current.recorder.seconds()) current.discarded = true;
    stopVoice();
    await current.recorder.stop();
  }

  async function discard() {
    if (run) run.discarded = true;
    await finish();
  }

  function open(nextTopic) {
    topic = nextTopic;
    prompts = discussion() ? [topic.title, ...topic.points, CLOSING_QUESTION] : [];
    voices = new Map();
    note.textContent = "";
    voiceNote.hidden = true;
    render();
    void prepareVoices(voices);
  }

  function close() {
    topic = null;
    voices = new Map();
  }

  startButton.addEventListener("click", start);
  finishButton.addEventListener("click", finish);
  nextButton.addEventListener("click", () => {
    const turn = nextTurn(prompts, run.turn, secondsLeft());
    if (turn >= 0) void ask(turn);
  });
  pointsToggle.addEventListener("click", () => {
    pointsHidden = !pointsHidden;
    render();
  });

  return { close, discard, finish, open, running: () => Boolean(run) };
}
