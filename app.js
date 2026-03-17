const titleInput = document.querySelector("#titleInput");
const voiceSelect = document.querySelector("#voiceSelect");
const textInput = document.querySelector("#textInput");
const saveTextButton = document.querySelector("#saveTextButton");
const savedSelect = document.querySelector("#savedSelect");
const openSavedButton = document.querySelector("#openSavedButton");
const rateInput = document.querySelector("#rateInput");
const rateValue = document.querySelector("#rateValue");
const pauseInput = document.querySelector("#pauseInput");
const pauseValue = document.querySelector("#pauseValue");
const repeatToggleButton = document.querySelector("#repeatToggleButton");
const highlightToggleButton = document.querySelector("#highlightToggleButton");
const startButton = document.querySelector("#startButton");
const stopButton = document.querySelector("#stopButton");
const restartButton = document.querySelector("#restartButton");
const replayButton = document.querySelector("#replayButton");
const repeatLoopButton = document.querySelector("#repeatLoopButton");
const nextButton = document.querySelector("#nextButton");
const sentenceCard = document.querySelector("#sentenceCard");
const translationCard = document.querySelector("#translationCard");
const phaseText = document.querySelector("#phaseText");
const countdownText = document.querySelector("#countdownText");
const progressPill = document.querySelector("#progressPill");
const sourceStatus = document.querySelector("#sourceStatus");
const practiceTitle = document.querySelector("#practiceTitle");
const transcriptList = document.querySelector("#transcriptList");

const state = {
  currentItem: null,
  currentIndex: 0,
  paused: false,
  activeLoopId: 0,
  countdownTimer: null,
  serverStatus: null,
  audio: new Audio(),
  repeatPlayback: true,
  highlightPlayback: true,
  highlightTimer: null,
};

function currentLines() {
  return state.currentItem?.lines || [];
}

function setSourceStatus(text) {
  sourceStatus.textContent = text;
}

function clearWordHighlight() {
  if (state.highlightTimer) {
    window.clearInterval(state.highlightTimer);
    state.highlightTimer = null;
  }

  sentenceCard.querySelectorAll(".sentence-word").forEach((word) => {
    word.classList.remove("active", "spoken");
  });
}

function renderSentenceWords(german) {
  sentenceCard.innerHTML = "";
  const tokens = german.split(/(\s+)/);

  for (const token of tokens) {
    if (!token) {
      continue;
    }

    if (/^\s+$/.test(token)) {
      sentenceCard.append(document.createTextNode(token));
      continue;
    }

    const span = document.createElement("span");
    span.className = "sentence-word";
    span.textContent = token;
    sentenceCard.append(span);
  }
}

function setSentenceCard(german, english, muted = false) {
  clearWordHighlight();
  if (state.highlightPlayback) {
    renderSentenceWords(german);
  } else {
    sentenceCard.textContent = german;
  }
  translationCard.textContent = english;
  sentenceCard.classList.toggle("muted", muted);
  translationCard.classList.toggle("muted", muted);
}

function setPhase(text, detail = "") {
  phaseText.textContent = text;
  countdownText.textContent = detail;
}

function clearCountdown() {
  if (state.countdownTimer) {
    window.clearInterval(state.countdownTimer);
    state.countdownTimer = null;
  }
}

function stopAudioPlayback() {
  clearWordHighlight();
  state.audio.pause();
  state.audio.currentTime = 0;
}

function stopEverything() {
  state.activeLoopId += 1;
  state.paused = true;
  clearCountdown();
  stopAudioPlayback();
  setPhase("Stopped");
}

function updateSliderLabels() {
  rateValue.textContent = `${Number(rateInput.value).toFixed(2)}x`;
  pauseValue.textContent = `${Number(pauseInput.value).toFixed(1)}x`;
  repeatToggleButton.textContent = state.repeatPlayback ? "On" : "Off";
  highlightToggleButton.textContent = state.highlightPlayback ? "On" : "Off";
}

function setPracticeControlsEnabled(enabled) {
  startButton.disabled = !enabled;
  stopButton.disabled = !enabled;
  restartButton.disabled = !enabled;
  replayButton.disabled = !enabled;
  repeatLoopButton.disabled = !enabled;
  nextButton.disabled = !enabled;
}

function renderTranscript() {
  transcriptList.innerHTML = "";
  const lines = currentLines();

  if (!lines.length) {
    const empty = document.createElement("p");
    empty.className = "transcript-empty";
    empty.textContent = "Open a saved practice or create a new one.";
    transcriptList.append(empty);
    return;
  }

  const start = Math.max(0, state.currentIndex - 2);
  const end = Math.min(lines.length, state.currentIndex + 3);

  for (let index = start; index < end; index += 1) {
    const line = lines[index];
    const item = document.createElement("div");
    item.className = "transcript-line";

    if (index === state.currentIndex) {
      item.classList.add("active");
    } else if (index < state.currentIndex) {
      item.classList.add("past");
    }

    const meta = document.createElement("span");
    meta.className = "transcript-index";
    meta.textContent = `${index + 1}`;

    const content = document.createElement("div");
    content.className = "transcript-copy";

    const german = document.createElement("p");
    german.className = "transcript-text";
    german.textContent = line.german;

    const english = document.createElement("p");
    english.className = "transcript-translation";
    english.textContent = line.english;

    content.append(german, english);
    item.append(meta, content);
    transcriptList.append(item);
  }
}

function updateProgress() {
  const lines = currentLines();
  if (!lines.length) {
    progressPill.textContent = "0 / 0";
    renderTranscript();
    return;
  }

  progressPill.textContent = `${Math.min(state.currentIndex + 1, lines.length)} / ${lines.length}`;
  renderTranscript();
}

async function fetchJson(path, payload = null, method = "GET") {
  const options = { method };
  if (payload) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }

  const response = await fetch(path, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.error || "Request failed.");
  }
  return body;
}

async function refreshLibrary() {
  const payload = await fetchJson("/api/library/list");
  savedSelect.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = payload.items.length ? "Choose a saved title" : "No saved practice yet";
  savedSelect.append(placeholder);

  for (const item of payload.items) {
    const option = document.createElement("option");
    option.value = item.slug;
    option.textContent = `${item.title} · ${item.line_count} lines`;
    savedSelect.append(option);
  }

  openSavedButton.disabled = !payload.items.length;
}

function loadItemIntoPractice(item) {
  state.currentItem = item;
  state.currentIndex = 0;
  state.paused = false;

  practiceTitle.textContent = item.title;
  if (item.lines?.length) {
    setSentenceCard(item.lines[0].german, item.lines[0].english);
    setPhase("Ready", "Start the first loop when you want.");
    setPracticeControlsEnabled(true);
  } else {
    setSentenceCard("No lines available.", "", true);
    setPhase("Idle");
    setPracticeControlsEnabled(false);
  }

  updateProgress();
}

function repeatSecondsForLine(line) {
  const words = line.german.split(/\s+/).filter(Boolean).length;
  const playbackRate = Number(rateInput.value) || 1;
  const allowance = Number(pauseInput.value);
  const baseline = Math.max(2, Math.ceil((words * 0.85) / playbackRate));
  return Math.max(2, Math.min(14, Math.round(baseline * allowance)));
}

function startCountdown(seconds, loopId) {
  let remaining = seconds;
  countdownText.textContent = `Your turn: ${remaining}s`;

  clearCountdown();
  state.countdownTimer = window.setInterval(() => {
    remaining -= 1;

    if (loopId !== state.activeLoopId) {
      clearCountdown();
      return;
    }

    if (remaining <= 0) {
      countdownText.textContent = "";
      clearCountdown();
      return;
    }

    countdownText.textContent = `Your turn: ${remaining}s`;
  }, 1000);
}

function playLineAudio(line) {
  stopAudioPlayback();
  const playbackRate = Number(rateInput.value) || 1;
  const wordSpans = state.highlightPlayback
    ? Array.from(sentenceCard.querySelectorAll(".sentence-word"))
    : [];
  state.audio.src = line.audio_url;
  state.audio.load();
  state.audio.defaultPlaybackRate = playbackRate;
  state.audio.playbackRate = playbackRate;

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      state.audio.removeEventListener("ended", onEnded);
      state.audio.removeEventListener("error", onError);
    };

    const onEnded = () => {
      wordSpans.forEach((word) => word.classList.add("spoken"));
      if (wordSpans.length) {
        wordSpans[wordSpans.length - 1].classList.remove("active");
      }
      cleanup();
      clearWordHighlight();
      resolve();
    };

    const onError = () => {
      cleanup();
      clearWordHighlight();
      reject(new Error("Audio playback failed."));
    };

    state.audio.addEventListener("ended", onEnded, { once: true });
    state.audio.addEventListener("error", onError, { once: true });
    state.audio.defaultPlaybackRate = playbackRate;
    state.audio.playbackRate = playbackRate;
    state.audio.play().catch((error) => {
      cleanup();
      clearWordHighlight();
      reject(error);
    });

    if (wordSpans.length) {
      state.highlightTimer = window.setInterval(() => {
        const duration = state.audio.duration;
        if (!Number.isFinite(duration) || duration <= 0) {
          return;
        }

        const progress = Math.max(0, Math.min(1, state.audio.currentTime / duration));
        const activeIndex = Math.min(
          wordSpans.length - 1,
          Math.floor(progress * wordSpans.length),
        );

        wordSpans.forEach((word, index) => {
          word.classList.toggle("active", index === activeIndex);
          word.classList.toggle("spoken", index < activeIndex);
        });
      }, 40);
    }
  });
}

async function runLineLoop(index) {
  const lines = currentLines();
  if (!lines.length || index >= lines.length) {
    setPhase("Session complete", "Open another title or restart.");
    setSentenceCard("All sentences completed.", "", true);
    return;
  }

  state.paused = false;
  state.currentIndex = index;
  updateProgress();
  const loopId = ++state.activeLoopId;
  const currentLine = lines[index];

  setSentenceCard(currentLine.german, currentLine.english);

  try {
    setPhase("Listen");
    await playLineAudio(currentLine);
    if (loopId !== state.activeLoopId || state.paused) {
      return;
    }

    const pauseSeconds = repeatSecondsForLine(currentLine);
    setPhase("Repeat aloud", `Estimated from sentence length: ${pauseSeconds}s`);
    startCountdown(pauseSeconds, loopId);
    await new Promise((resolve) => window.setTimeout(resolve, pauseSeconds * 1000));
    if (loopId !== state.activeLoopId || state.paused) {
      return;
    }

    if (state.repeatPlayback) {
      setPhase("Listen again");
      await playLineAudio(currentLine);
      if (loopId !== state.activeLoopId || state.paused) {
        return;
      }
    }

    setPhase("Ready for next line", "Use Next line or run this loop again.");
  } catch (error) {
    setPhase("Playback failed", error?.message || String(error));
  }
}

async function createFromText() {
  const text = textInput.value.trim();
  if (!text) {
    setSourceStatus("Paste German text first.");
    return;
  }
  if (!state.serverStatus?.api_key_present) {
    setSourceStatus("OPENAI_API_KEY is required to create new practice.");
    return;
  }

  saveTextButton.disabled = true;
  setSourceStatus("Saving text, translating it, and generating audio...");

  try {
    const item = await fetchJson("/api/library/from-text", {
      title: titleInput.value.trim(),
      text,
      voice: voiceSelect.value,
    }, "POST");
    await refreshLibrary();
    savedSelect.value = item.slug;
    loadItemIntoPractice(item);
    setSourceStatus(`Saved "${item.title}". Future practice will use the saved copy.`);
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  } finally {
    saveTextButton.disabled = false;
  }
}

async function openSavedItem() {
  const slug = savedSelect.value;
  if (!slug) {
    setSourceStatus("Choose a saved title first.");
    return;
  }

  openSavedButton.disabled = true;
  setSourceStatus("Loading saved practice...");

  try {
    const item = await fetchJson("/api/library/load", { slug }, "POST");
    loadItemIntoPractice(item);
    titleInput.value = item.title;
    textInput.value = item.content || "";
    voiceSelect.value = item.voice || "alloy";
    setSourceStatus(`Loaded "${item.title}".`);
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  } finally {
    openSavedButton.disabled = false;
  }
}

async function loadServerStatus() {
  try {
    const payload = await fetchJson("/api/status");
    state.serverStatus = payload;
    if (Array.isArray(payload.voice_options) && payload.voice_options.length) {
      voiceSelect.innerHTML = "";
      for (const voice of payload.voice_options) {
        const option = document.createElement("option");
        option.value = voice;
        option.textContent = voice.charAt(0).toUpperCase() + voice.slice(1);
        if (voice === payload.default_voice) {
          option.selected = true;
        }
        voiceSelect.append(option);
      }
    }
    if (payload.warning) {
      setSourceStatus(payload.warning);
    } else {
      setSourceStatus("");
    }
  } catch (_error) {
    state.serverStatus = { api_key_present: false };
    setSourceStatus("Could not reach the local server.");
    saveTextButton.disabled = true;
    openSavedButton.disabled = true;
  }
}

saveTextButton.addEventListener("click", createFromText);
openSavedButton.addEventListener("click", openSavedItem);

startButton.addEventListener("click", () => {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }
  runLineLoop(state.currentIndex);
});

stopButton.addEventListener("click", stopEverything);

restartButton.addEventListener("click", () => {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }
  runLineLoop(0);
});

replayButton.addEventListener("click", async () => {
  const line = currentLines()[state.currentIndex];
  if (!line) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  try {
    setPhase("Listen");
    await playLineAudio(line);
    setPhase("Ready for next line", "Use Next line or run this loop again.");
  } catch (error) {
    setPhase("Playback failed", error?.message || String(error));
  }
});

repeatLoopButton.addEventListener("click", () => {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }
  runLineLoop(state.currentIndex);
});

nextButton.addEventListener("click", () => {
  const lines = currentLines();
  if (!lines.length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  const nextIndex = state.currentIndex + 1;
  if (nextIndex >= lines.length) {
    stopEverything();
    setPhase("Session complete", "Restart to practice again.");
    setSentenceCard("All sentences completed.", "", true);
    return;
  }

  runLineLoop(nextIndex);
});

rateInput.addEventListener("input", updateSliderLabels);
pauseInput.addEventListener("input", updateSliderLabels);
repeatToggleButton.addEventListener("click", () => {
  state.repeatPlayback = !state.repeatPlayback;
  updateSliderLabels();
});
highlightToggleButton.addEventListener("click", () => {
  state.highlightPlayback = !state.highlightPlayback;
  const currentLine = currentLines()[state.currentIndex];
  if (currentLine) {
    setSentenceCard(currentLine.german, currentLine.english);
  }
  updateSliderLabels();
});

window.addEventListener("beforeunload", stopEverything);

async function init() {
  updateSliderLabels();
  setSentenceCard("Open a saved title or create a new one.", "English translation will appear here.", true);
  setPracticeControlsEnabled(false);
  practiceTitle.textContent = "No practice loaded";
  renderTranscript();
  await loadServerStatus();
  await refreshLibrary();
  saveTextButton.disabled = !state.serverStatus?.api_key_present;
}

init();
