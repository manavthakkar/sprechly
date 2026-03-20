const titleInput = document.querySelector("#titleInput");
const appShell = document.querySelector(".app-shell");
const setupTabButton = document.querySelector("#setupTabButton");
const practiceTabButton = document.querySelector("#practiceTabButton");
const setupTabPanel = document.querySelector("#setupTabPanel");
const practiceTabPanel = document.querySelector("#practiceTabPanel");
const practicePanel = document.querySelector(".practice-panel");
const voiceSelect = document.querySelector("#voiceSelect");
const promptInput = document.querySelector("#promptInput");
const textInput = document.querySelector("#textInput");
const saveTextButton = document.querySelector("#saveTextButton");
const savedSelect = document.querySelector("#savedSelect");
const rateInput = document.querySelector("#rateInput");
const rateValue = document.querySelector("#rateValue");
const pauseInput = document.querySelector("#pauseInput");
const pauseValue = document.querySelector("#pauseValue");
const repeatToggleButton = document.querySelector("#repeatToggleButton");
const highlightToggleButton = document.querySelector("#highlightToggleButton");
const recordingToggleButton = document.querySelector("#recordingToggleButton");
const autoplayToggleButton = document.querySelector("#autoplayToggleButton");
const previousButton = document.querySelector("#previousButton");
const restartButton = document.querySelector("#restartButton");
const playPauseButton = document.querySelector("#playPauseButton");
const nextButton = document.querySelector("#nextButton");
const endSessionButton = document.querySelector("#endSessionButton");
const sentenceCard = document.querySelector("#sentenceCard");
const turnProgress = document.querySelector("#turnProgress");
const turnProgressFill = document.querySelector("#turnProgressFill");
const translationCard = document.querySelector("#translationCard");
const recordingIndicator = document.querySelector("#recordingIndicator");
const progressPill = document.querySelector("#progressPill");
const sourceStatus = document.querySelector("#sourceStatus");
const practiceTitle = document.querySelector("#practiceTitle");
const transcriptList = document.querySelector("#transcriptList");
const controlPanel = document.querySelector(".control-panel");
const sessionRecordingPanel = document.querySelector("#sessionRecordingPanel");
const sessionRecordingSummary = document.querySelector("#sessionRecordingSummary");
const playSessionRecordingButton = document.querySelector("#playSessionRecordingButton");
const saveSessionRecordingButton = document.querySelector("#saveSessionRecordingButton");
const discardSessionRecordingButton = document.querySelector("#discardSessionRecordingButton");

const MIN_SENTENCE_FONT_SIZE_PX = 16;
const TEXT_FIT_TOLERANCE_PX = 1;

let practiceLayoutFrame = null;

const state = {
  activeTab: "setup",
  currentItem: null,
  currentIndex: 0,
  paused: false,
  sessionStatus: "idle",
  activeLoopId: 0,
  turnProgressFrame: null,
  statusPhase: "Idle",
  statusDetail: "",
  statusRecording: "",
  serverStatus: null,
  audio: new Audio(),
  previewAudio: new Audio(),
  repeatPlayback: false,
  highlightPlayback: true,
  recordingEnabled: false,
  autoplayEnabled: false,
  highlightTimer: null,
  sessionPlaybackTimer: null,
  repeatWindowTimer: null,
  repeatWindowResolve: null,
  micStream: null,
  mediaRecorder: null,
  currentRecordingChunks: [],
  recordedTurns: [],
  sessionRecordingBlob: null,
  sessionRecordingUrl: "",
  sessionRecordingSegments: [],
  sessionRecordingMode: false,
  recordingLineIndex: null,
  audioContext: null,
  isPlayingSessionRecording: false,
  audioCleanup: null,
  voicePreviewUrls: {},
  voicePreviewPromise: null,
  voicePreviewRequestId: 0,
  defaultVoicePrompt: promptInput.value.trim(),
};

function currentLines() {
  return state.currentItem?.lines || [];
}

function practiceTabIsEnabled() {
  return Boolean(state.currentItem);
}

function practiceTabIsVisible() {
  return state.activeTab === "practice" && !practiceTabPanel.hidden;
}

function activeTabButton() {
  return state.activeTab === "practice" ? practiceTabButton : setupTabButton;
}

function syncTabUi() {
  if (!practiceTabIsEnabled() && state.activeTab === "practice") {
    state.activeTab = "setup";
  }

  const tabs = [
    { name: "setup", button: setupTabButton, panel: setupTabPanel },
    { name: "practice", button: practiceTabButton, panel: practiceTabPanel },
  ];

  practiceTabButton.disabled = !practiceTabIsEnabled();

  for (const tab of tabs) {
    const active = state.activeTab === tab.name;
    tab.button.classList.toggle("active", active);
    tab.button.setAttribute("aria-selected", active ? "true" : "false");
    tab.button.tabIndex = active ? 0 : -1;
    tab.panel.hidden = !active;
  }
}

function sentenceCardTextFits() {
  return sentenceCard.scrollHeight <= sentenceCard.clientHeight + TEXT_FIT_TOLERANCE_PX
    && sentenceCard.scrollWidth <= sentenceCard.clientWidth + TEXT_FIT_TOLERANCE_PX;
}

function fitSentenceCardText() {
  sentenceCard.style.fontSize = "";

  const computedFontSize = Number.parseFloat(window.getComputedStyle(sentenceCard).fontSize);
  if (!Number.isFinite(computedFontSize) || computedFontSize <= 0) {
    return;
  }

  if (sentenceCardTextFits()) {
    return;
  }

  let low = Math.min(MIN_SENTENCE_FONT_SIZE_PX, computedFontSize);
  let high = computedFontSize;
  let best = low;

  while (high - low > 0.25) {
    const mid = (low + high) / 2;
    sentenceCard.style.fontSize = `${mid}px`;

    if (sentenceCardTextFits()) {
      best = mid;
      low = mid;
    } else {
      high = mid;
    }
  }

  sentenceCard.style.fontSize = `${best}px`;
}

function updatePracticePanelHeight() {
  if (!practiceTabIsVisible()) {
    return;
  }

  const appShellStyles = window.getComputedStyle(appShell);
  const bottomGap = Number.parseFloat(appShellStyles.paddingBottom) || 0;
  const panelTop = practicePanel.getBoundingClientRect().top;
  const availableHeight = Math.max(1, Math.floor(window.innerHeight - panelTop - bottomGap));

  practicePanel.style.height = `${availableHeight}px`;
  fitSentenceCardText();
}

function schedulePracticeLayoutUpdate() {
  if (!practiceTabIsVisible()) {
    return;
  }

  if (practiceLayoutFrame) {
    window.cancelAnimationFrame(practiceLayoutFrame);
  }

  practiceLayoutFrame = window.requestAnimationFrame(() => {
    practiceLayoutFrame = null;
    updatePracticePanelHeight();
  });
}

function setActiveTab(nextTab, { focus = false } = {}) {
  if (nextTab === "practice" && !practiceTabIsEnabled()) {
    return;
  }

  if (nextTab === "practice") {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });
  }

  state.activeTab = nextTab;
  syncTabUi();

  const button = activeTabButton();
  if (focus) {
    button.focus();
  }

  if (state.activeTab === "practice") {
    schedulePracticeLayoutUpdate();
  }
}

function handleTabNavigationKey(event) {
  const navigationKeys = ["ArrowLeft", "ArrowRight", "Home", "End"];
  if (!navigationKeys.includes(event.key)) {
    return;
  }

  event.preventDefault();
  const buttons = [setupTabButton, practiceTabButton].filter((button) => !button.disabled);
  const currentIndex = buttons.indexOf(event.currentTarget);
  if (currentIndex === -1) {
    return;
  }

  let nextIndex = currentIndex;
  if (event.key === "Home") {
    nextIndex = 0;
  } else if (event.key === "End") {
    nextIndex = buttons.length - 1;
  } else if (event.key === "ArrowRight") {
    nextIndex = (currentIndex + 1) % buttons.length;
  } else if (event.key === "ArrowLeft") {
    nextIndex = (currentIndex - 1 + buttons.length) % buttons.length;
  }

  const nextButton = buttons[nextIndex];
  void activateTab(nextButton === practiceTabButton ? "practice" : "setup", { focus: true });
}

function hasOngoingPracticeActivity() {
  return state.sessionStatus === "running"
    || hasActiveRepeatWindow()
    || state.sessionRecordingMode
    || state.isPlayingSessionRecording;
}

async function terminateActivePracticeSession() {
  if (!currentLines().length || !hasOngoingPracticeActivity()) {
    return false;
  }

  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  state.paused = true;
  setSessionStatus("ended");

  const detail = state.recordedTurns.length
    ? "Review your recording below or revisit a line with the transport controls."
    : "Use the transport controls to revisit a line or load another practice set.";
  setPhase("Session ended", detail);
  return true;
}

async function activateTab(nextTab, options = {}) {
  if (nextTab === state.activeTab) {
    return;
  }

  const terminatedSession = nextTab === "setup" && state.activeTab === "practice"
    ? await terminateActivePracticeSession()
    : false;

  setActiveTab(nextTab, options);

  if (terminatedSession) {
    await finalizeSessionRecording();
  }
}

function normalizeUiText(text) {
  if (!text) {
    return "";
  }

  return String(text)
    .trim()
    .replace(/\.{3,}$/u, "")
    .replace(/\.$/u, "");
}

function setSourceStatus(text) {
  sourceStatus.textContent = normalizeUiText(text);
}

function renderHeaderStatus() {
  const parts = [state.statusPhase, state.statusDetail, state.statusRecording].filter(Boolean);
  practiceTitle.textContent = parts.join(" • ");
}

function setRecordingStatus(text) {
  state.statusRecording = normalizeUiText(text);
  renderHeaderStatus();
}

function setRecordingIndicator(active) {
  recordingIndicator.classList.toggle("active", active);
  recordingIndicator.setAttribute("aria-hidden", active ? "false" : "true");
}

function formatDuration(seconds) {
  const totalSeconds = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(totalSeconds / 60);
  const remainder = totalSeconds % 60;
  return `${minutes}:${String(remainder).padStart(2, "0")}`;
}

function resetSessionRecordingPrompt() {
  sessionRecordingPanel.classList.add("hidden");
  sessionRecordingSummary.textContent = "";
  playSessionRecordingButton.disabled = true;
  saveSessionRecordingButton.disabled = true;
  discardSessionRecordingButton.disabled = true;
}

function revokeSessionRecordingUrl() {
  if (state.sessionRecordingUrl) {
    URL.revokeObjectURL(state.sessionRecordingUrl);
    state.sessionRecordingUrl = "";
  }
}

function clearAudioListeners() {
  if (!state.audioCleanup) {
    return;
  }

  const cleanup = state.audioCleanup;
  state.audioCleanup = null;
  cleanup();
}

function stopVoicePreview() {
  state.voicePreviewRequestId += 1;
  state.previewAudio.pause();
  state.previewAudio.currentTime = 0;
}

function clearSessionPlaybackTimer() {
  if (state.sessionPlaybackTimer) {
    window.clearInterval(state.sessionPlaybackTimer);
    state.sessionPlaybackTimer = null;
  }

  state.isPlayingSessionRecording = false;
}

function clearSessionRecordingState() {
  clearSessionPlaybackTimer();
  clearAudioListeners();
  state.audio.pause();
  state.audio.currentTime = 0;
  state.sessionRecordingMode = false;
  revokeSessionRecordingUrl();
  state.sessionRecordingBlob = null;
  state.sessionRecordingSegments = [];
  state.recordedTurns = [];
  state.recordingLineIndex = null;
  resetSessionRecordingPrompt();
  updateTransportMetadata();
  updateTransportControls();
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

function clearTurnProgress() {
  if (state.turnProgressFrame) {
    window.cancelAnimationFrame(state.turnProgressFrame);
    state.turnProgressFrame = null;
  }

  turnProgress.classList.remove("active");
  turnProgressFill.style.transition = "none";
  turnProgressFill.style.transform = "scaleX(0)";
}

function startTurnProgress(seconds, loopId) {
  clearTurnProgress();

  turnProgress.classList.add("active");
  turnProgressFill.style.transition = "none";
  turnProgressFill.style.transform = "scaleX(1)";
  void turnProgressFill.offsetWidth;

  state.turnProgressFrame = window.requestAnimationFrame(() => {
    state.turnProgressFrame = null;
    if (loopId !== state.activeLoopId) {
      clearTurnProgress();
      return;
    }

    turnProgressFill.style.transition = `transform ${seconds}s linear`;
    turnProgressFill.style.transform = "scaleX(0)";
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
  schedulePracticeLayoutUpdate();
}

function setPhase(text, detail = "") {
  state.statusPhase = text;
  state.statusDetail = normalizeUiText(detail);
  renderHeaderStatus();
}

function transportReadyStatus() {
  return currentLines().length ? "ready" : "idle";
}

function sessionRecordingSegmentIndexAtTime(seconds) {
  const segments = state.sessionRecordingSegments;
  if (!segments.length) {
    return -1;
  }

  const normalizedSeconds = Number.isFinite(seconds) ? Math.max(0, seconds) : 0;
  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (normalizedSeconds < segment.endSeconds || index === segments.length - 1) {
      return index;
    }
  }

  return segments.length - 1;
}

function currentSessionRecordingSegmentIndex() {
  return sessionRecordingSegmentIndexAtTime(state.audio.currentTime);
}

function updateTransportMetadata() {
  const recordingMode = state.sessionRecordingMode;
  const playMode = recordingMode
    ? (state.isPlayingSessionRecording ? "pause" : "play")
    : (state.sessionStatus === "running" ? "pause" : "play");
  const playLabel = recordingMode
    ? (state.isPlayingSessionRecording ? "Pause recording" : "Resume recording")
    : (state.sessionStatus === "running" ? "Pause session" : "Play session");
  const previousLabel = recordingMode ? "Previous recorded line" : "Previous line";
  const nextLabel = recordingMode ? "Next recorded line" : "Next line";
  const endLabel = recordingMode
    ? "End session unavailable during recording playback"
    : "End session";

  playPauseButton.dataset.mode = playMode;
  playPauseButton.setAttribute("aria-label", playLabel);
  playPauseButton.title = `${playLabel} (Space)`;
  previousButton.setAttribute("aria-label", previousLabel);
  previousButton.title = `${previousLabel} (Left Arrow)`;
  nextButton.setAttribute("aria-label", nextLabel);
  nextButton.title = `${nextLabel} (Right Arrow)`;
  restartButton.setAttribute("aria-label", "Restart session");
  restartButton.title = "Restart session";
  endSessionButton.setAttribute("aria-label", endLabel);
  endSessionButton.title = endLabel;
}

function setSessionStatus(status) {
  state.sessionStatus = status;
  controlPanel.classList.toggle("session-ended", status === "ended");
  updateTransportMetadata();
  updateTransportControls();
}

function clearRepeatWindowWait() {
  if (state.repeatWindowTimer) {
    window.clearTimeout(state.repeatWindowTimer);
    state.repeatWindowTimer = null;
  }

  if (state.repeatWindowResolve) {
    const resolve = state.repeatWindowResolve;
    state.repeatWindowResolve = null;
    resolve();
  }
}

function waitForRepeatWindow(seconds) {
  clearRepeatWindowWait();

  return new Promise((resolve) => {
    const finish = () => {
      if (!state.repeatWindowResolve) {
        return;
      }

      state.repeatWindowResolve = null;
      if (state.repeatWindowTimer) {
        window.clearTimeout(state.repeatWindowTimer);
        state.repeatWindowTimer = null;
      }
      resolve();
    };

    state.repeatWindowResolve = finish;
    state.repeatWindowTimer = window.setTimeout(finish, seconds * 1000);
  });
}

function hasActiveRepeatWindow() {
  return Boolean(state.mediaRecorder || state.repeatWindowResolve);
}

async function interruptCurrentLoop({ persistRecording = false } = {}) {
  state.activeLoopId += 1;
  clearTurnProgress();
  clearRepeatWindowWait();
  stopAudioPlayback();
  await stopTurnRecording({ persist: persistRecording });
}

function releaseMicStream() {
  if (!state.micStream) {
    return;
  }

  state.micStream.getTracks().forEach((track) => track.stop());
  state.micStream = null;
}

function stopAudioPlayback() {
  clearAudioListeners();
  clearWordHighlight();
  clearSessionPlaybackTimer();
  state.audio.pause();
  state.audio.currentTime = 0;
  state.sessionRecordingMode = false;
  updateTransportMetadata();
  updateTransportControls();
}

function stopEverything() {
  state.activeLoopId += 1;
  state.paused = true;
  clearTurnProgress();
  clearRepeatWindowWait();
  stopVoicePreview();
  stopAudioPlayback();
  stopTurnRecording({ persist: false });
}

function updateSliderLabels() {
  rateValue.textContent = `${Number(rateInput.value).toFixed(2)}x`;
  pauseValue.textContent = `${Number(pauseInput.value).toFixed(1)}x`;
  repeatToggleButton.textContent = state.repeatPlayback ? "On" : "Off";
  highlightToggleButton.textContent = state.highlightPlayback ? "On" : "Off";
  recordingToggleButton.textContent = state.recordingEnabled ? "On" : "Off";
  autoplayToggleButton.textContent = state.autoplayEnabled ? "On" : "Off";

  repeatToggleButton.title = "Play each sentence twice.";
  repeatToggleButton.setAttribute("aria-label", "Play Twice");
  repeatToggleButton.setAttribute("aria-pressed", state.repeatPlayback ? "true" : "false");

  highlightToggleButton.title = "Highlight words during playback.";
  highlightToggleButton.setAttribute("aria-label", "Word Highlight");
  highlightToggleButton.setAttribute("aria-pressed", state.highlightPlayback ? "true" : "false");

  recordingToggleButton.title = "Record your first repeat pass.";
  recordingToggleButton.setAttribute("aria-label", "Recording");
  recordingToggleButton.setAttribute("aria-pressed", state.recordingEnabled ? "true" : "false");

  autoplayToggleButton.title = "Advance to the next sentence automatically.";
  autoplayToggleButton.setAttribute("aria-label", "Autoplay");
  autoplayToggleButton.setAttribute("aria-pressed", state.autoplayEnabled ? "true" : "false");
}

function updateSliderInteractivity() {
  const slidersDisabled = state.sessionRecordingMode && state.isPlayingSessionRecording;
  rateInput.disabled = slidersDisabled;
  pauseInput.disabled = slidersDisabled;
}

function updateTransportControls() {
  const lines = currentLines();
  const hasLines = Boolean(lines.length);
  const recordingMode = state.sessionRecordingMode;
  const atStart = state.currentIndex <= 0;
  const atEnd = !hasLines || state.currentIndex >= lines.length - 1;
  const ended = state.sessionStatus === "ended";

  updateSliderInteractivity();

  if (recordingMode) {
    const hasSegments = Boolean(state.sessionRecordingSegments.length);
    const segmentIndex = currentSessionRecordingSegmentIndex();

    previousButton.disabled = !hasSegments || segmentIndex <= 0;
    restartButton.disabled = !hasLines;
    playPauseButton.disabled = !hasSegments;
    nextButton.disabled = !hasSegments || segmentIndex >= state.sessionRecordingSegments.length - 1;
    endSessionButton.disabled = true;
    return;
  }

  previousButton.disabled = !hasLines || atStart;
  restartButton.disabled = !hasLines;
  playPauseButton.disabled = !hasLines;
  nextButton.disabled = !hasLines || atEnd;
  endSessionButton.disabled = !hasLines || ended;
}

function renderTranscript() {
  transcriptList.innerHTML = "";
  const lines = currentLines();

  if (!lines.length) {
    const empty = document.createElement("p");
    empty.className = "transcript-empty";
    empty.textContent = "Open a saved text or create a new one";
    transcriptList.append(empty);
    return;
  }

  const targetHeight = transcriptList.clientHeight;
  if (targetHeight <= 0) {
    const fallbackVisibleCount = 3;
    let start = 0;
    if (lines.length > fallbackVisibleCount) {
      if (state.currentIndex === 0) {
        start = 0;
      } else if (state.currentIndex >= lines.length - 1) {
        start = lines.length - fallbackVisibleCount;
      } else {
        start = state.currentIndex - 1;
      }
    }

    start = Math.max(0, Math.min(start, Math.max(0, lines.length - fallbackVisibleCount)));
    renderTranscriptRange(lines, start, Math.min(lines.length, start + fallbackVisibleCount));
    window.requestAnimationFrame(() => {
      if (transcriptList.clientHeight > 0 && currentLines() === lines) {
        renderTranscript();
      }
    });
    return;
  }

  let start = state.currentIndex;
  let end = state.currentIndex + 1;
  renderTranscriptRange(lines, start, end);

  while (start > 0 || end < lines.length) {
    const canAddPrevious = start > 0;
    const canAddNext = end < lines.length;
    const preferredDirections = [];

    if (canAddPrevious && canAddNext) {
      preferredDirections.push("next", "previous");
    } else if (canAddPrevious) {
      preferredDirections.push("previous");
    } else if (canAddNext) {
      preferredDirections.push("next");
    }

    let expanded = false;

    for (const direction of preferredDirections) {
      const nextStart = direction === "previous" ? start - 1 : start;
      const nextEnd = direction === "next" ? end + 1 : end;
      renderTranscriptRange(lines, nextStart, nextEnd);

      if (transcriptContentHeight() <= targetHeight) {
        start = nextStart;
        end = nextEnd;
        expanded = true;
        break;
      }
    }

    if (!expanded) {
      renderTranscriptRange(lines, start, end);
      break;
    }
  }
}

function renderTranscriptRange(lines, start, end) {
  transcriptList.innerHTML = "";
  const fragment = document.createDocumentFragment();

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
    fragment.append(item);
  }

  transcriptList.append(fragment);
}

function transcriptContentHeight() {
  const lastLine = transcriptList.lastElementChild;
  if (!(lastLine instanceof HTMLElement)) {
    return 0;
  }

  const listRect = transcriptList.getBoundingClientRect();
  const lineRect = lastLine.getBoundingClientRect();
  return Math.max(0, lineRect.bottom - listRect.top);
}

function focusLine(index, { muted = false } = {}) {
  const line = currentLines()[index];
  if (!line) {
    return;
  }

  state.currentIndex = index;
  updateProgress();
  setSentenceCard(line.german, line.english, muted);
}

function updateProgress() {
  const lines = currentLines();
  if (!lines.length) {
    progressPill.textContent = "0 / 0";
    renderTranscript();
    updateTransportControls();
    return;
  }

  progressPill.textContent = `${Math.min(state.currentIndex + 1, lines.length)} / ${lines.length}`;
  renderTranscript();
  updateTransportControls();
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

async function loadVoicePreviews({ silent = false } = {}) {
  if (state.voicePreviewPromise) {
    return state.voicePreviewPromise;
  }

  state.voicePreviewPromise = fetchJson("/api/voice-previews")
    .then((payload) => {
      state.voicePreviewUrls = payload.preview_urls || {};
      return state.voicePreviewUrls;
    })
    .catch((error) => {
      state.voicePreviewPromise = null;
      if (!silent) {
        throw error;
      }
      return {};
    });

  return state.voicePreviewPromise;
}

async function playVoicePreview(voice) {
  const selectedVoice = String(voice || "").trim().toLowerCase();
  if (!selectedVoice) {
    return;
  }

  const requestId = ++state.voicePreviewRequestId;

  try {
    const previewUrls = Object.keys(state.voicePreviewUrls).length
      ? state.voicePreviewUrls
      : await loadVoicePreviews();
    if (requestId !== state.voicePreviewRequestId) {
      return;
    }

    const previewUrl = previewUrls[selectedVoice];
    if (!previewUrl) {
      return;
    }

    state.previewAudio.pause();
    state.previewAudio.currentTime = 0;
    state.previewAudio.src = previewUrl;
    state.previewAudio.load();
    state.previewAudio.defaultPlaybackRate = 1;
    state.previewAudio.playbackRate = 1;
    await state.previewAudio.play();
  } catch (error) {
    if (requestId !== state.voicePreviewRequestId) {
      return;
    }
    setSourceStatus(error?.message || String(error));
  }
}

async function ensureMicStream() {
  if (state.micStream?.active) {
    return state.micStream;
  }

  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("This browser does not support microphone recording.");
  }

  state.micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
  return state.micStream;
}

function mediaRecorderOptions() {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
  ];

  for (const mimeType of candidates) {
    if (window.MediaRecorder?.isTypeSupported?.(mimeType)) {
      return { mimeType };
    }
  }

  return {};
}

async function startTurnRecording(lineIndex) {
  if (!state.recordingEnabled) {
    setRecordingIndicator(false);
    return false;
  }

  if (!window.MediaRecorder) {
    setRecordingIndicator(false);
    setRecordingStatus("Recording unavailable in this browser.");
    return false;
  }

  try {
    const stream = await ensureMicStream();
    state.currentRecordingChunks = [];
    state.recordingLineIndex = lineIndex;
    state.mediaRecorder = new MediaRecorder(stream, mediaRecorderOptions());
    state.mediaRecorder.addEventListener("dataavailable", (event) => {
      if (event.data?.size) {
        state.currentRecordingChunks.push(event.data);
      }
    });
    state.mediaRecorder.start();
    setRecordingIndicator(true);
    setRecordingStatus(`Recording your turn for line ${lineIndex + 1}...`);
    return true;
  } catch (error) {
    setRecordingIndicator(false);
    setRecordingStatus(error?.message || "Microphone access failed.");
    return false;
  }
}

async function setRecordingEnabled(enabled) {
  if (enabled) {
    if (!window.MediaRecorder) {
      setRecordingStatus("Recording unavailable in this browser.");
      updateSliderLabels();
      return false;
    }

    try {
      await ensureMicStream();
      state.recordingEnabled = true;
      setRecordingStatus("Recording enabled.");
      updateSliderLabels();
      return true;
    } catch (error) {
      state.recordingEnabled = false;
      releaseMicStream();
      setRecordingStatus(error?.message || "Microphone access failed.");
      updateSliderLabels();
      return false;
    }
  }

  state.recordingEnabled = false;
  await stopTurnRecording({ persist: false });
  releaseMicStream();
  setRecordingStatus("Recording off.");
  updateSliderLabels();
  return true;
}

function stopTurnRecording({ persist = true } = {}) {
  const recorder = state.mediaRecorder;
  if (!recorder) {
    setRecordingIndicator(false);
    return Promise.resolve(false);
  }

  return new Promise((resolve) => {
    const lineIndex = state.recordingLineIndex;
    const finalize = () => {
      const blob = state.currentRecordingChunks.length
        ? new Blob(state.currentRecordingChunks, { type: recorder.mimeType || "audio/webm" })
        : null;

      state.mediaRecorder = null;
      state.currentRecordingChunks = [];
      state.recordingLineIndex = null;
      setRecordingIndicator(false);

      if (persist && blob?.size) {
        const nextTurn = {
          blob,
          lineIndex,
        };
        const existingIndex = state.recordedTurns.findIndex((turn) => turn.lineIndex === lineIndex);
        if (existingIndex === -1) {
          state.recordedTurns.push(nextTurn);
          setRecordingStatus(`Captured line ${lineIndex + 1}.`);
        } else {
          state.recordedTurns.splice(existingIndex, 1, nextTurn);
          setRecordingStatus(`Updated line ${lineIndex + 1}.`);
        }
        resolve(true);
        return;
      }

      setRecordingStatus(persist ? "" : "Recording stopped.");
      resolve(false);
    };

    if (recorder.state === "inactive") {
      finalize();
      return;
    }

    recorder.addEventListener("stop", finalize, { once: true });
    recorder.stop();
  });
}

async function audioContextInstance() {
  if (!state.audioContext) {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) {
      throw new Error("This browser cannot prepare a session recording.");
    }
    state.audioContext = new AudioContextClass();
  }
  if (state.audioContext.state === "suspended") {
    await state.audioContext.resume();
  }
  return state.audioContext;
}

function trimAudioBuffer(buffer, threshold = 0.01) {
  const channels = Array.from({ length: buffer.numberOfChannels }, (_, index) =>
    buffer.getChannelData(index),
  );
  let start = 0;
  let end = buffer.length - 1;

  while (start < buffer.length) {
    if (channels.some((channel) => Math.abs(channel[start]) > threshold)) {
      break;
    }
    start += 1;
  }

  while (end > start) {
    if (channels.some((channel) => Math.abs(channel[end]) > threshold)) {
      break;
    }
    end -= 1;
  }

  const frameCount = Math.max(1, end - start + 1);
  const trimmed = new AudioBuffer({
    numberOfChannels: buffer.numberOfChannels,
    length: frameCount,
    sampleRate: buffer.sampleRate,
  });

  for (let channelIndex = 0; channelIndex < buffer.numberOfChannels; channelIndex += 1) {
    trimmed.copyToChannel(channels[channelIndex].subarray(start, end + 1), channelIndex, 0);
  }

  return trimmed;
}

function mergeAudioBuffers(buffers) {
  const sampleRate = buffers[0].sampleRate;
  const numberOfChannels = Math.max(...buffers.map((buffer) => buffer.numberOfChannels));
  const totalLength = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
  const merged = new AudioBuffer({
    numberOfChannels,
    length: totalLength,
    sampleRate,
  });

  let offset = 0;
  for (const buffer of buffers) {
    for (let channelIndex = 0; channelIndex < numberOfChannels; channelIndex += 1) {
      const target = merged.getChannelData(channelIndex);
      const source = buffer.getChannelData(
        Math.min(channelIndex, buffer.numberOfChannels - 1),
      );
      target.set(source, offset);
    }
    offset += buffer.length;
  }

  return merged;
}

function audioBufferToWavBlob(buffer) {
  const channelCount = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const sampleCount = buffer.length;
  const bytesPerSample = 2;
  const blockAlign = channelCount * bytesPerSample;
  const dataSize = sampleCount * blockAlign;
  const bytes = new ArrayBuffer(44 + dataSize);
  const view = new DataView(bytes);
  let offset = 0;

  const writeString = (value) => {
    for (let index = 0; index < value.length; index += 1) {
      view.setUint8(offset, value.charCodeAt(index));
      offset += 1;
    }
  };

  writeString("RIFF");
  view.setUint32(offset, 36 + dataSize, true);
  offset += 4;
  writeString("WAVE");
  writeString("fmt ");
  view.setUint32(offset, 16, true);
  offset += 4;
  view.setUint16(offset, 1, true);
  offset += 2;
  view.setUint16(offset, channelCount, true);
  offset += 2;
  view.setUint32(offset, sampleRate, true);
  offset += 4;
  view.setUint32(offset, sampleRate * blockAlign, true);
  offset += 4;
  view.setUint16(offset, blockAlign, true);
  offset += 2;
  view.setUint16(offset, 16, true);
  offset += 2;
  writeString("data");
  view.setUint32(offset, dataSize, true);
  offset += 4;

  const channels = Array.from(
    { length: channelCount },
    (_, index) => buffer.getChannelData(index),
  );

  for (let frameIndex = 0; frameIndex < sampleCount; frameIndex += 1) {
    for (let channelIndex = 0; channelIndex < channelCount; channelIndex += 1) {
      const sample = Math.max(-1, Math.min(1, channels[channelIndex][frameIndex]));
      view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
      offset += 2;
    }
  }

  return new Blob([bytes], { type: "audio/wav" });
}

function recordedLineSegments(buffers, turnsInLineOrder) {
  const segments = [];
  let offsetSeconds = 0;

  for (let index = 0; index < buffers.length; index += 1) {
    const buffer = buffers[index];
    const turn = turnsInLineOrder[index];
    const startSeconds = offsetSeconds;
    offsetSeconds += buffer.duration;
    segments.push({
      lineIndex: turn.lineIndex,
      startSeconds,
      endSeconds: offsetSeconds,
    });
  }

  return segments;
}

async function buildSessionRecording() {
  if (!state.recordedTurns.length) {
    return null;
  }

  const context = await audioContextInstance();
  const buffers = [];
  const turnsInLineOrder = [...state.recordedTurns].sort((left, right) => left.lineIndex - right.lineIndex);

  for (const turn of turnsInLineOrder) {
    const audioData = await turn.blob.arrayBuffer();
    const decoded = await context.decodeAudioData(audioData.slice(0));
    buffers.push(trimAudioBuffer(decoded));
  }

  if (!buffers.length) {
    return null;
  }

  const segments = recordedLineSegments(buffers, turnsInLineOrder);
  const merged = mergeAudioBuffers(buffers);
  return {
    blob: audioBufferToWavBlob(merged),
    durationSeconds: merged.duration,
    segments,
  };
}

async function finalizeSessionRecording() {
  if (!state.recordedTurns.length) {
    resetSessionRecordingPrompt();
    setRecordingStatus("");
    return;
  }

  setRecordingStatus("Preparing your full session recording...");

  try {
    revokeSessionRecordingUrl();
    const result = await buildSessionRecording();
    if (!result) {
      resetSessionRecordingPrompt();
      setRecordingStatus("");
      return;
    }

    state.sessionRecordingBlob = result.blob;
    state.sessionRecordingUrl = URL.createObjectURL(state.sessionRecordingBlob);
    state.sessionRecordingSegments = result.segments;
    sessionRecordingSummary.textContent =
      `Recorded ${state.recordedTurns.length} lines • Session length: ${formatDuration(result.durationSeconds)}\nSave it or discard it`;
    playSessionRecordingButton.disabled = false;
    saveSessionRecordingButton.disabled = false;
    discardSessionRecordingButton.disabled = false;
    sessionRecordingPanel.classList.remove("hidden");
    setRecordingStatus("Session recording is ready.");
  } catch (error) {
    resetSessionRecordingPrompt();
    state.sessionRecordingSegments = [];
    setRecordingStatus(error?.message || "Could not build the session recording.");
  }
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

  savedSelect.disabled = !payload.items.length;
}

function loadItemIntoPractice(item) {
  stopEverything();
  clearSessionRecordingState();
  setRecordingStatus("");
  state.currentItem = item;
  state.currentIndex = 0;
  state.paused = false;
  syncTabUi();

  if (item.lines?.length) {
    setSentenceCard(item.lines[0].german, item.lines[0].english);
    setPhase("Ready", "Press play when you want.");
    setSessionStatus("ready");
  } else {
    setSentenceCard("No lines available", "", true);
    setPhase("Idle");
    setSessionStatus("idle");
  }

  updateProgress();
}

async function playLineLoopAt(index) {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  if (state.sessionStatus === "ended") {
    clearSessionRecordingState();
    setRecordingStatus("");
  }

  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  await runLineLoop(index);
}

async function restartSessionFromBeginning() {
  if (!currentLines().length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  await interruptCurrentLoop({ persistRecording: false });
  clearSessionRecordingState();
  setRecordingStatus("");
  await runLineLoop(0);
}

async function pauseCurrentSession() {
  if (state.sessionStatus !== "running") {
    return;
  }

  const hasPartialTake = hasActiveRepeatWindow();
  await interruptCurrentLoop({ persistRecording: hasPartialTake });
  state.paused = true;
  setSessionStatus("paused");
  setPhase("Paused", "Press play to run this line again.");
}

async function endCurrentSession() {
  if (!currentLines().length || state.sessionStatus === "ended") {
    return;
  }

  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  state.paused = true;
  setSessionStatus("ended");

  const detail = state.recordedTurns.length
    ? "Review your recording below or revisit a line with the transport controls."
    : "Use the transport controls to revisit a line or load another practice set.";
  setPhase("Session ended", detail);
  await finalizeSessionRecording();
}

function repeatSecondsForLine(line) {
  const words = line.german.split(/\s+/).filter(Boolean).length;
  const playbackRate = Number(rateInput.value) || 1;
  const allowance = Number(pauseInput.value);
  const baseline = Math.max(2, Math.ceil((words * 0.85) / playbackRate));
  return Math.max(2, Math.min(14, Math.round(baseline * allowance)));
}

async function runRepeatWindowForLine(index, line, loopId, phaseText, { recordTurn = true } = {}) {
  const pauseSeconds = repeatSecondsForLine(line);
  setPhase(phaseText);
  if (recordTurn) {
    await startTurnRecording(index);
  }
  startTurnProgress(pauseSeconds, loopId);
  await waitForRepeatWindow(pauseSeconds);
  clearTurnProgress();
  if (recordTurn) {
    await stopTurnRecording();
  }
  return loopId === state.activeLoopId && !state.paused;
}

function playLineAudio(line) {
  stopVoicePreview();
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
      if (state.audioCleanup === cleanup) {
        state.audioCleanup = null;
      }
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
    state.audioCleanup = cleanup;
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

function sessionRecordingSegmentAtTime(seconds) {
  const segments = state.sessionRecordingSegments;
  if (!segments.length) {
    return null;
  }

  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (seconds < segment.endSeconds || index === segments.length - 1) {
      return segment;
    }
  }

  return segments[segments.length - 1];
}

function syncSessionPlaybackHighlight() {
  const segment = sessionRecordingSegmentAtTime(state.audio.currentTime);
  if (!segment) {
    return;
  }

  const currentLine = currentLines()[segment.lineIndex];
  if (!currentLine) {
    return;
  }

  if (state.currentIndex !== segment.lineIndex || sentenceCard.classList.contains("muted")) {
    focusLine(segment.lineIndex);
  }
}

function setSessionRecordingPlaybackState(playing) {
  state.isPlayingSessionRecording = playing;
  updateTransportMetadata();
  updateTransportControls();
}

function pauseSessionRecordingPlayback() {
  if (!state.sessionRecordingMode || !state.isPlayingSessionRecording) {
    return;
  }

  clearSessionPlaybackTimer();
  state.audio.pause();
  setPhase("Recording paused", "Press play to resume your stitched session audio.");
  setSessionRecordingPlaybackState(false);
}

async function resumeSessionRecordingPlayback() {
  if (!state.sessionRecordingMode) {
    return;
  }

  if (
    Number.isFinite(state.audio.duration)
    && state.audio.duration > 0
    && state.audio.currentTime >= state.audio.duration - 0.05
  ) {
    state.audio.currentTime = 0;
  }

  state.audio.defaultPlaybackRate = 1;
  state.audio.playbackRate = 1;
  await state.audio.play();
  syncSessionPlaybackHighlight();
  clearSessionPlaybackTimer();
  state.sessionPlaybackTimer = window.setInterval(syncSessionPlaybackHighlight, 80);
  setPhase("Playing your recording", "The highlight follows your stitched session audio.");
  setSessionRecordingPlaybackState(true);
}

function seekSessionRecordingSegment(index) {
  const segment = state.sessionRecordingSegments[index];
  if (!segment) {
    return;
  }

  state.audio.currentTime = segment.startSeconds;
  syncSessionPlaybackHighlight();
  updateTransportControls();
}

async function playSessionRecording() {
  if (!state.sessionRecordingUrl || !state.sessionRecordingSegments.length) {
    return;
  }

  stopVoicePreview();
  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  focusLine(state.sessionRecordingSegments[0].lineIndex);

  try {
    stopAudioPlayback();
    state.sessionRecordingMode = true;
    state.audio.src = state.sessionRecordingUrl;
    state.audio.load();
    state.audio.defaultPlaybackRate = 1;
    state.audio.playbackRate = 1;

    const cleanup = () => {
      state.audio.removeEventListener("ended", onEnded);
      state.audio.removeEventListener("error", onError);
      if (state.audioCleanup === cleanup) {
        state.audioCleanup = null;
      }
    };

    const onEnded = () => {
      cleanup();
      clearSessionPlaybackTimer();
      const lastSegment = state.sessionRecordingSegments[state.sessionRecordingSegments.length - 1];
      if (lastSegment) {
        focusLine(lastSegment.lineIndex);
      }
      setPhase("Session recording complete", "Use play to hear it again.");
      setRecordingStatus("Session recording is ready.");
      updateTransportMetadata();
      updateTransportControls();
    };

    const onError = () => {
      cleanup();
      clearSessionPlaybackTimer();
      state.sessionRecordingMode = false;
      updateTransportMetadata();
      updateTransportControls();
      setRecordingStatus("Could not play the session recording.");
    };

    state.audio.addEventListener("ended", onEnded, { once: true });
    state.audio.addEventListener("error", onError, { once: true });
    state.audioCleanup = cleanup;
    updateTransportMetadata();
    updateTransportControls();
    await resumeSessionRecordingPlayback();
  } catch (error) {
    clearSessionPlaybackTimer();
    clearAudioListeners();
    state.sessionRecordingMode = false;
    updateTransportMetadata();
    updateTransportControls();
    setRecordingStatus(error?.message || "Could not play the session recording.");
  }
}

async function completeSession() {
  await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
  state.paused = true;
  setSessionStatus("ended");
  const completionDetail = state.recordedTurns.length
    ? "Review your recording below or use previous/play to revisit a line."
    : "Use previous/play to revisit a line or load another practice set.";
  setPhase("Session complete", completionDetail);
  setSentenceCard("All sentences completed", "", true);
  await finalizeSessionRecording();
}

async function runLineLoop(index) {
  const lines = currentLines();
  if (!lines.length || index >= lines.length) {
    await completeSession();
    return;
  }

  state.paused = false;
  state.currentIndex = index;
  updateProgress();
  const loopId = ++state.activeLoopId;
  const currentLine = lines[index];
  setSessionStatus("running");

  setSentenceCard(currentLine.german, currentLine.english);

  try {
    setPhase("Listen");
    await playLineAudio(currentLine);
    if (loopId !== state.activeLoopId || state.paused) {
      return;
    }

    if (!await runRepeatWindowForLine(index, currentLine, loopId, "Repeat aloud")) {
      return;
    }

    if (state.repeatPlayback) {
      setPhase("Listen again");
      await playLineAudio(currentLine);
      if (loopId !== state.activeLoopId || state.paused) {
        return;
      }

      if (!await runRepeatWindowForLine(index, currentLine, loopId, "Repeat aloud again", { recordTurn: false })) {
        return;
      }
    }

    if (index === lines.length - 1) {
      await completeSession();
      return;
    }

    if (state.autoplayEnabled) {
      await runLineLoop(index + 1);
      return;
    }

    setSessionStatus("ready");
    setPhase("Ready for next line", "Use next or play again.");
  } catch (error) {
    setSessionStatus(transportReadyStatus());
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
      prompt: promptInput.value.trim(),
    }, "POST");
    await refreshLibrary();
    savedSelect.value = item.slug;
    loadItemIntoPractice(item);
    setSourceStatus(`Saved "${item.title}" • Future practice will use the saved copy`);
    setActiveTab("practice");
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  } finally {
    saveTextButton.disabled = false;
  }
}

async function openSavedItem() {
  const slug = savedSelect.value;
  if (!slug) {
    return;
  }

  savedSelect.disabled = true;
  setSourceStatus("Loading saved practice...");

  try {
    const item = await fetchJson("/api/library/load", { slug }, "POST");
    loadItemIntoPractice(item);
    titleInput.value = item.title;
    textInput.value = item.content || "";
    voiceSelect.value = item.voice || "alloy";
    promptInput.value = item.prompt || state.defaultVoicePrompt;
    setSourceStatus(`Loaded "${item.title}".`);
    setActiveTab("practice");
  } catch (error) {
    setSourceStatus(error?.message || String(error));
  } finally {
    savedSelect.disabled = false;
  }
}

async function loadServerStatus() {
  try {
    const payload = await fetchJson("/api/status");
    state.serverStatus = payload;
    const previousDefaultPrompt = state.defaultVoicePrompt;
    state.defaultVoicePrompt = payload.default_voice_prompt || state.defaultVoicePrompt;
    if (!promptInput.value.trim() || promptInput.value.trim() === previousDefaultPrompt) {
      promptInput.value = state.defaultVoicePrompt;
    }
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
    savedSelect.disabled = true;
  }
}

function shouldIgnoreTransportShortcuts(target) {
  if (!(target instanceof Element)) {
    return false;
  }

  if (target.isContentEditable) {
    return true;
  }

  return Boolean(target.closest("input, textarea, select, button, [contenteditable='true']"));
}

async function handlePreviousAction() {
  if (state.sessionRecordingMode) {
    const segmentIndex = currentSessionRecordingSegmentIndex();
    if (segmentIndex <= 0) {
      return;
    }

    seekSessionRecordingSegment(segmentIndex - 1);
    return;
  }

  const previousIndex = state.currentIndex - 1;
  if (previousIndex < 0) {
    return;
  }

  await playLineLoopAt(previousIndex);
}

async function handlePlayPauseAction() {
  if (state.sessionRecordingMode) {
    if (state.isPlayingSessionRecording) {
      pauseSessionRecordingPlayback();
      return;
    }

    try {
      await resumeSessionRecordingPlayback();
    } catch (error) {
      clearSessionPlaybackTimer();
      clearAudioListeners();
      state.sessionRecordingMode = false;
      updateTransportMetadata();
      updateTransportControls();
      setRecordingStatus(error?.message || "Could not play the session recording.");
    }
    return;
  }

  if (state.sessionStatus === "running") {
    await pauseCurrentSession();
    return;
  }

  await playLineLoopAt(state.currentIndex);
}

async function handleNextAction() {
  if (state.sessionRecordingMode) {
    const segmentIndex = currentSessionRecordingSegmentIndex();
    if (segmentIndex === -1 || segmentIndex >= state.sessionRecordingSegments.length - 1) {
      return;
    }

    seekSessionRecordingSegment(segmentIndex + 1);
    return;
  }

  const lines = currentLines();
  if (!lines.length) {
    setSourceStatus("Open or create a practice set first.");
    return;
  }

  const nextIndex = state.currentIndex + 1;
  if (nextIndex >= lines.length) {
    return;
  }

  await playLineLoopAt(nextIndex);
}

setupTabButton.addEventListener("click", async () => {
  await activateTab("setup", { focus: true });
});

practiceTabButton.addEventListener("click", async () => {
  await activateTab("practice", { focus: true });
});

setupTabButton.addEventListener("keydown", handleTabNavigationKey);
practiceTabButton.addEventListener("keydown", handleTabNavigationKey);

saveTextButton.addEventListener("click", createFromText);
savedSelect.addEventListener("change", openSavedItem);
voiceSelect.addEventListener("change", async () => {
  await playVoicePreview(voiceSelect.value);
});

previousButton.addEventListener("click", handlePreviousAction);

restartButton.addEventListener("click", async () => {
  await restartSessionFromBeginning();
});

playPauseButton.addEventListener("click", handlePlayPauseAction);

nextButton.addEventListener("click", handleNextAction);

endSessionButton.addEventListener("click", async () => {
  await endCurrentSession();
});

playSessionRecordingButton.addEventListener("click", async () => {
  await playSessionRecording();
});

saveSessionRecordingButton.addEventListener("click", () => {
  if (!state.sessionRecordingBlob || !state.sessionRecordingUrl) {
    return;
  }

  const baseName = (state.currentItem?.title || "sprechly-session")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "sprechly-session";
  const link = document.createElement("a");
  link.href = state.sessionRecordingUrl;
  link.download = `${baseName}-session.wav`;
  document.body.append(link);
  link.click();
  link.remove();
  setRecordingStatus("Session recording downloaded.");
});

discardSessionRecordingButton.addEventListener("click", () => {
  clearSessionRecordingState();
  setRecordingStatus("Session recording discarded.");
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
recordingToggleButton.addEventListener("click", async () => {
  await setRecordingEnabled(!state.recordingEnabled);
});
autoplayToggleButton.addEventListener("click", () => {
  state.autoplayEnabled = !state.autoplayEnabled;
  updateSliderLabels();
});

window.addEventListener("resize", () => {
  schedulePracticeLayoutUpdate();
});

window.addEventListener("keydown", async (event) => {
  if (event.defaultPrevented || event.repeat) {
    return;
  }

  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
    return;
  }

  if (shouldIgnoreTransportShortcuts(event.target)) {
    return;
  }

  if (event.code === "Space") {
    event.preventDefault();
    await handlePlayPauseAction();
    return;
  }

  if (event.key === "ArrowLeft") {
    event.preventDefault();
    await handlePreviousAction();
    return;
  }

  if (event.key === "ArrowRight") {
    event.preventDefault();
    await handleNextAction();
  }
});

window.addEventListener("beforeunload", () => {
  if (practiceLayoutFrame) {
    window.cancelAnimationFrame(practiceLayoutFrame);
    practiceLayoutFrame = null;
  }
  stopEverything();
  stopVoicePreview();
  revokeSessionRecordingUrl();
  releaseMicStream();
});

async function init() {
  updateSliderLabels();
  resetSessionRecordingPrompt();
  clearTurnProgress();
  setRecordingIndicator(false);
  setRecordingStatus("");
  syncTabUi();
  promptInput.value = state.defaultVoicePrompt;
  setSentenceCard("Open a saved title or create a new one", "English translation will appear here", true);
  setSessionStatus("idle");
  setPhase("Idle");
  renderTranscript();
  await loadServerStatus();
  if (state.serverStatus?.api_key_present) {
    void loadVoicePreviews({ silent: true });
  }
  await refreshLibrary();
  saveTextButton.disabled = !state.serverStatus?.api_key_present;
}

init();
