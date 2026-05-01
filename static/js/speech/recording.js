export function normalizeSpeechRecordingMode(mode) {
  if (mode === "video") {
    return "video";
  }
  if (mode === "audio") {
    return "audio";
  }
  return "off";
}

export function speechRecordingModeLabel(mode) {
  if (mode === "video") {
    return "Video";
  }
  if (mode === "audio") {
    return "Audio";
  }
  return "Off";
}

export function nextSpeechRecordingMode(mode) {
  const normalizedMode = normalizeSpeechRecordingMode(mode);
  if (normalizedMode === "off") {
    return "audio";
  }
  if (normalizedMode === "audio") {
    return "video";
  }
  return "off";
}

export function speechRecordingStatusText(mode) {
  const normalizedMode = normalizeSpeechRecordingMode(mode);
  if (normalizedMode === "video") {
    return "Video recording enabled.";
  }
  if (normalizedMode === "audio") {
    return "Audio recording enabled.";
  }
  return "";
}

export function createSpeechRecordingController({
  state,
  refs = {},
  callbacks = {},
  recordingLineIndex = 0,
  windowRef = window,
} = {}) {
  const {
    speechRecordingToggleButton,
  } = refs;
  const {
    currentSessionIsSpeech = () => false,
    cycleSpeechRecordingMode = async () => {},
    speechTakeFinalizing = () => false,
    speechWordCount = () => 0,
  } = callbacks;
  const BlobClass = windowRef.Blob || globalThis.Blob;
  const HTMLButtonElementClass = windowRef.HTMLButtonElement || globalThis.HTMLButtonElement;

  function isBlob(value) {
    return typeof BlobClass === "function" && value instanceof BlobClass;
  }

  function isHTMLButtonElement(value) {
    return typeof HTMLButtonElementClass === "function" && value instanceof HTMLButtonElementClass;
  }

  function speechRecordingModeValue() {
    return normalizeSpeechRecordingMode(state.speech.recordingMode);
  }

  function speechRecordingEnabled() {
    return speechRecordingModeValue() !== "off";
  }

  function speechRecordingUsesVideo() {
    return speechRecordingModeValue() === "video";
  }

  function speechDraftUsesVideo() {
    return state.speech.draftKind === "video";
  }

  function speechRecordingActive() {
    return currentSessionIsSpeech()
      && state.recordingLineIndex === recordingLineIndex
      && Boolean(state.mediaRecorder);
  }

  function speechRecordingDraftAvailable(blobs = state.speech.recordingSegments) {
    if (speechDraftUsesVideo()) {
      return speechRecordingActive()
        || (Array.isArray(blobs) && blobs.some((blob) => isBlob(blob) && blob.size > 0));
    }

    return Array.isArray(blobs) && blobs.some((blob) => isBlob(blob) && blob.size > 0);
  }

  function speechRecordingReviewReady() {
    return Boolean(state.sessionRecordingUrl && state.sessionRecordingSegments.length);
  }

  function syncSpeechRecordingToggle() {
    if (!isHTMLButtonElement(speechRecordingToggleButton)) {
      return;
    }

    const available = currentSessionIsSpeech() && speechWordCount() > 0;
    const mode = speechRecordingModeValue();
    const nextMode = nextSpeechRecordingMode(mode);
    const modeLabel = speechRecordingModeLabel(mode);
    const nextLabel = speechRecordingModeLabel(nextMode);
    speechRecordingToggleButton.disabled = !available
      || state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing();
    speechRecordingToggleButton.textContent = modeLabel;
    speechRecordingToggleButton.title = `Speech recording mode: ${modeLabel}. Click to switch to ${nextLabel}.`;
    speechRecordingToggleButton.setAttribute("aria-label", `Speech recording mode ${modeLabel}. Click to switch to ${nextLabel}.`);
    speechRecordingToggleButton.removeAttribute("aria-pressed");
  }

  function bindEvents() {
    if (!isHTMLButtonElement(speechRecordingToggleButton)) {
      return;
    }

    speechRecordingToggleButton.addEventListener("click", async () => {
      await cycleSpeechRecordingMode();
    });
  }

  return {
    bindEvents,
    nextSpeechRecordingMode: (mode = speechRecordingModeValue()) =>
      nextSpeechRecordingMode(mode),
    normalizeSpeechRecordingMode,
    speechDraftUsesVideo,
    speechRecordingActive,
    speechRecordingDraftAvailable,
    speechRecordingEnabled,
    speechRecordingModeLabel: (mode = speechRecordingModeValue()) =>
      speechRecordingModeLabel(mode),
    speechRecordingModeValue,
    speechRecordingReviewReady,
    speechRecordingStatusText: (mode = speechRecordingModeValue()) =>
      speechRecordingStatusText(mode),
    speechRecordingUsesVideo,
    syncSpeechRecordingToggle,
  };
}

export function installSpeechRecordingBridge(target = window) {
  target.sprechlySpeechRecording = {
    createSpeechRecordingController,
    nextSpeechRecordingMode,
    normalizeSpeechRecordingMode,
    speechRecordingModeLabel,
    speechRecordingStatusText,
  };
}
