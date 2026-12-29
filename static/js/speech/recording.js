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
  media = {},
  refs = {},
  callbacks = {},
  recordingLineIndex = 0,
  windowRef = window,
} = {}) {
  const {
    speechRecordingPreviewCard,
    speechRecordingToggleButton,
    speechRecordingPreviewToggleButton,
    speechRecordingPreviewVideo,
  } = refs;
  const {
    audioBufferToWavBlob,
    mergeAudioBuffers,
    trimAudioBuffer = (buffer) => buffer,
  } = media;
  const {
    clearSavedSessionRecordingArtifacts = () => {},
    confirmDiscardRecording,
    currentSessionIsSpeech = () => false,
    currentPracticeRecordingLabel = () => "recording",
    ensureCaptureStream = async () => null,
    finalizeSessionRecording = async () => {},
    releaseMicStream = () => {},
    renderSpeechControls = () => {},
    setRecordingIndicator = () => {},
    setRecordingStatus = () => {},
    speechMeaningActive = () => false,
    speechPlaybackComplete = () => false,
    speechPlaybackStarting = () => false,
    speechTakeFinalizing = () => false,
    speechWordCount = () => 0,
    startTurnRecording = async () => false,
    stopTurnRecording = async () => ({ persisted: false, blob: null, lineIndex: null }),
  } = callbacks;
  const documentRef = windowRef.document || globalThis.document;
  const URLClass = windowRef.URL || globalThis.URL;
  const BlobClass = windowRef.Blob || globalThis.Blob;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  const HTMLButtonElementClass = windowRef.HTMLButtonElement || globalThis.HTMLButtonElement;
  const HTMLMediaElementClass = windowRef.HTMLMediaElement || globalThis.HTMLMediaElement;
  const HTMLVideoElementClass = windowRef.HTMLVideoElement || globalThis.HTMLVideoElement;

  function isBlob(value) {
    return typeof BlobClass === "function" && value instanceof BlobClass;
  }

  function isHTMLElement(value) {
    return typeof HTMLElementClass === "function" && value instanceof HTMLElementClass;
  }

  function isHTMLButtonElement(value) {
    return typeof HTMLButtonElementClass === "function" && value instanceof HTMLButtonElementClass;
  }

  function isHTMLMediaElement(value) {
    return typeof HTMLMediaElementClass === "function" && value instanceof HTMLMediaElementClass;
  }

  function isHTMLVideoElement(value) {
    return typeof HTMLVideoElementClass === "function" && value instanceof HTMLVideoElementClass;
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

  function syncSpeechRecordingPreview() {
    if (!isHTMLElement(speechRecordingPreviewCard) || !isHTMLVideoElement(speechRecordingPreviewVideo)) {
      return;
    }

    const showPreview = currentSessionIsSpeech()
      && !speechMeaningActive()
      && speechRecordingUsesVideo()
      && state.captureStreamMode === "video"
      && state.micStream?.active
      && !speechTakeFinalizing()
      && !speechPlaybackComplete()
      && !speechRecordingReviewReady();
    const showVideo = showPreview && !state.speech.previewMinimized;
    const freezePreview = showVideo
      && speechDraftUsesVideo()
      && !state.speech.playing
      && speechRecordingDraftAvailable();

    speechRecordingPreviewCard.hidden = !showPreview;
    if (isHTMLButtonElement(speechRecordingPreviewToggleButton)) {
      const actionLabel = state.speech.previewMinimized ? "Show" : "Minimize";
      speechRecordingPreviewToggleButton.textContent = state.speech.previewMinimized ? "+" : "\u2212";
      speechRecordingPreviewToggleButton.disabled = !showPreview;
      speechRecordingPreviewToggleButton.setAttribute("aria-label", `${actionLabel} video preview`);
      speechRecordingPreviewToggleButton.title = `${actionLabel} video preview`;
    }

    speechRecordingPreviewVideo.hidden = !showVideo;
    if (!showVideo) {
      speechRecordingPreviewVideo.pause();
      if (!showPreview) {
        speechRecordingPreviewVideo.srcObject = null;
      }
      return;
    }

    if (speechRecordingPreviewVideo.srcObject !== state.micStream) {
      speechRecordingPreviewVideo.srcObject = state.micStream;
    }

    if (freezePreview) {
      speechRecordingPreviewVideo.pause();
      return;
    }

    const previewPlayback = speechRecordingPreviewVideo.play();
    if (previewPlayback?.catch) {
      previewPlayback.catch(() => {});
    }
  }

  function toggleSpeechRecordingPreviewMinimized() {
    state.speech.previewMinimized = !state.speech.previewMinimized;
    syncSpeechRecordingPreview();
  }

  function clearSpeechRecordingDraft({ preserveReview = false } = {}) {
    state.speech.recordingSegments = [];
    state.speech.draftKind = "off";
    if (!preserveReview) {
      clearSavedSessionRecordingArtifacts();
    }
  }

  async function buildMergedAudioBlob(blobs) {
    if (!Array.isArray(blobs) || !blobs.length) {
      return null;
    }
    if (typeof mergeAudioBuffers !== "function" || typeof audioBufferToWavBlob !== "function") {
      throw new Error("This browser cannot prepare a session recording.");
    }

    const context = await audioContextInstance();
    const buffers = [];

    for (const blob of blobs) {
      if (!isBlob(blob) || !blob.size) {
        continue;
      }
      const audioData = await blob.arrayBuffer();
      const decoded = await context.decodeAudioData(audioData.slice(0));
      buffers.push(trimAudioBuffer(decoded));
    }

    if (!buffers.length) {
      return null;
    }

    const merged = mergeAudioBuffers(buffers);
    return {
      blob: audioBufferToWavBlob(merged),
      durationSeconds: merged.duration,
    };
  }

  async function audioContextInstance() {
    if (!state.audioContext) {
      const AudioContextClass = windowRef.AudioContext || windowRef.webkitAudioContext;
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

  function waitForMediaMetadata(mediaElement) {
    if (!isHTMLMediaElement(mediaElement)) {
      return Promise.reject(new Error("Could not prepare the session recording."));
    }

    if (mediaElement.readyState >= 1) {
      return Promise.resolve();
    }

    return new Promise((resolve, reject) => {
      const cleanup = () => {
        mediaElement.removeEventListener("loadedmetadata", onLoadedMetadata);
        mediaElement.removeEventListener("error", onError);
      };

      const onLoadedMetadata = () => {
        cleanup();
        resolve();
      };

      const onError = () => {
        cleanup();
        reject(new Error("Could not prepare the session recording."));
      };

      mediaElement.addEventListener("loadedmetadata", onLoadedMetadata, { once: true });
      mediaElement.addEventListener("error", onError, { once: true });
    });
  }

  async function mediaBlobDurationSeconds(blob, tagName = "audio") {
    if (!isBlob(blob) || !blob.size) {
      return 0;
    }
    if (!documentRef?.createElement || !URLClass?.createObjectURL) {
      throw new Error("Could not prepare the session recording.");
    }

    const mediaElement = documentRef.createElement(tagName);
    mediaElement.preload = "metadata";
    if (isHTMLVideoElement(mediaElement)) {
      mediaElement.playsInline = true;
      mediaElement.muted = true;
    }

    const objectUrl = URLClass.createObjectURL(blob);
    mediaElement.src = objectUrl;
    mediaElement.load();

    try {
      await waitForMediaMetadata(mediaElement);
      return Number.isFinite(mediaElement.duration) && mediaElement.duration > 0
        ? mediaElement.duration
        : 0;
    } finally {
      mediaElement.pause();
      mediaElement.removeAttribute("src");
      mediaElement.load();
      URLClass.revokeObjectURL(objectUrl);
    }
  }

  async function buildSpeechRecordingResult({
    blobs = state.speech.recordingSegments,
    kind = state.speech.draftKind,
  } = {}) {
    if (!speechRecordingDraftAvailable(blobs)) {
      return undefined;
    }

    if (kind === "video") {
      const [blob] = blobs.filter((entry) => isBlob(entry) && entry.size > 0);
      if (!blob) {
        return undefined;
      }

      const durationSeconds = await mediaBlobDurationSeconds(blob, "video");
      return {
        kind: "video",
        blob,
        durationSeconds,
        segments: [{
          lineIndex: recordingLineIndex,
          startSeconds: 0,
          endSeconds: durationSeconds,
        }],
      };
    }

    const merged = await buildMergedAudioBlob(blobs);
    if (!merged) {
      return undefined;
    }

    return {
      kind: "audio",
      ...merged,
      segments: [{
        lineIndex: recordingLineIndex,
        startSeconds: 0,
        endSeconds: merged.durationSeconds,
      }],
    };
  }

  async function finalizeSpeechDraftRecording({
    blobs = state.speech.recordingSegments,
    kind = state.speech.draftKind,
  } = {}) {
    const loopId = state.activeLoopId;
    try {
      const result = await buildSpeechRecordingResult({ blobs, kind });
      if (loopId !== state.activeLoopId) return false;
      if (!result) {
        clearSavedSessionRecordingArtifacts();
        return false;
      }

      state.recordedTurns = [{
        lineIndex: recordingLineIndex,
        blob: result.blob,
      }];

      await finalizeSessionRecording({ preparedResult: result });
      if (loopId === state.activeLoopId && (kind === "video" || state.captureStreamMode === "video")) {
        releaseMicStream();
      }
      return true;
    } catch (error) {
      if (loopId !== state.activeLoopId) return false;
      clearSavedSessionRecordingArtifacts();
      setRecordingStatus(error?.message || `Could not build the ${currentPracticeRecordingLabel()}.`);
      return false;
    }
  }

  function pauseSpeechVideoTurnRecording() {
    if (!speechDraftUsesVideo() || !speechRecordingActive()) {
      return Promise.resolve(false);
    }

    const recorder = state.mediaRecorder;
    if (!recorder || recorder.state !== "recording") {
      setRecordingIndicator(false);
      return Promise.resolve(recorder?.state === "paused");
    }

    return new Promise((resolve) => {
      const cleanup = () => {
        recorder.removeEventListener("pause", onPause);
        recorder.removeEventListener("error", onError);
      };

      const onPause = () => {
        cleanup();
        setRecordingIndicator(false);
        resolve(true);
      };

      const onError = () => {
        cleanup();
        setRecordingIndicator(false);
        resolve(false);
      };

      recorder.addEventListener("pause", onPause, { once: true });
      recorder.addEventListener("error", onError, { once: true });
      try {
        recorder.requestData?.();
      } catch (_error) {
        // Some browsers reject requestData() during recorder state transitions.
      }
      try {
        recorder.pause();
      } catch (_error) {
        cleanup();
        resolve(false);
      }
    });
  }

  function resumeSpeechVideoTurnRecording() {
    if (!speechDraftUsesVideo() || !speechRecordingActive()) {
      return Promise.resolve(false);
    }

    const recorder = state.mediaRecorder;
    if (!recorder) {
      return Promise.resolve(false);
    }

    if (recorder.state === "recording") {
      setRecordingIndicator(true);
      return Promise.resolve(true);
    }

    if (recorder.state !== "paused") {
      return Promise.resolve(false);
    }

    return new Promise((resolve) => {
      const cleanup = () => {
        recorder.removeEventListener("resume", onResume);
        recorder.removeEventListener("error", onError);
      };

      const onResume = () => {
        cleanup();
        setRecordingIndicator(true);
        resolve(true);
      };

      const onError = () => {
        cleanup();
        setRecordingIndicator(false);
        resolve(false);
      };

      recorder.addEventListener("resume", onResume, { once: true });
      recorder.addEventListener("error", onError, { once: true });
      try {
        recorder.resume();
      } catch (_error) {
        cleanup();
        resolve(false);
      }
    });
  }

  async function finalizeSpeechTake() {
    const loopId = state.activeLoopId;
    const draftKind = state.speech.draftKind;
    if (speechRecordingActive()) {
      await stopSpeechTurnRecording({ persist: true });
      if (loopId !== state.activeLoopId) return false;
    }

    const recordedBlobs = state.speech.recordingSegments.filter(
      (blob) => isBlob(blob) && blob.size > 0,
    );

    if (!recordedBlobs.length) {
      return false;
    }

    return finalizeSpeechDraftRecording({ blobs: recordedBlobs, kind: draftKind });
  }

  async function startSpeechTurnRecording({ restartTake = false, shouldStart = () => true } = {}) {
    if (!currentSessionIsSpeech() || !speechRecordingEnabled()) {
      return false;
    }

    const recordingMode = speechRecordingModeValue();

    if (recordingMode === "video" && speechDraftUsesVideo() && speechRecordingActive()) {
      const resumed = await resumeSpeechVideoTurnRecording();
      if (resumed) {
        setRecordingStatus("Recording your speech take…");
      }
      return resumed;
    }

    if (speechRecordingActive()) {
      return false;
    }

    const started = await startTurnRecording(recordingLineIndex, {
      enabled: true,
      video: recordingMode === "video",
      statusText: "Recording your speech take…",
      shouldStart,
    });
    if (!started) {
      return false;
    }

    if (restartTake || speechRecordingReviewReady()) {
      clearSpeechRecordingDraft();
    }

    state.speech.draftKind = recordingMode;
    setRecordingStatus("Recording your speech take…");
    return true;
  }

  // Blur and visibilitychange can both arrive before the recorder delivers its final audio.
  const speechStops = new WeakMap();
  function stopSpeechTurnRecording({ persist = true } = {}) {
    if (!speechRecordingActive()) {
      return Promise.resolve(false);
    }
    const recorder = state.mediaRecorder;
    if (!speechStops.has(recorder)) {
      speechStops.set(recorder, finishSpeechTurn(persist));
    }
    return speechStops.get(recorder);
  }

  async function finishSpeechTurn(persist) {
    const loopId = state.activeLoopId;
    const result = await stopTurnRecording({ persist: false, suppressStatus: true });
    if (loopId !== state.activeLoopId) return false;
    if (!persist || !result.blob?.size) {
      state.speech.draftKind = "off";
      return false;
    }

    if (speechDraftUsesVideo()) {
      state.speech.recordingSegments = [result.blob];
    } else {
      state.speech.recordingSegments.push(result.blob);
    }
    return true;
  }

  async function setSpeechRecordingMode(mode) {
    if (!currentSessionIsSpeech()) {
      return false;
    }

    if (speechTakeFinalizing()) {
      setRecordingStatus("Finishing your speech recording…");
      return false;
    }

    // A pending start is setting up capture for the current mode; switching
    // now would cancel that setup while playback still starts.
    if (speechPlaybackStarting()) {
      setRecordingStatus("Wait for playback to start before changing recording.");
      return false;
    }

    const nextMode = normalizeSpeechRecordingMode(mode);
    const previousMode = speechRecordingModeValue();
    if (nextMode === previousMode) {
      renderSpeechControls();
      syncSpeechRecordingPreview();
      return true;
    }

    const loopId = state.activeLoopId;
    const modeIsCurrent = mode => currentSessionIsSpeech() && loopId === state.activeLoopId
      && speechRecordingModeValue() === mode;
    const playing = () => state.speech.playing && !state.sessionRecordingMode && !state.compareSourceAudioPlaying;
    const wasPlaying = playing();
    const replacingDraft = speechRecordingDraftAvailable() || speechRecordingActive();
    const shouldRestartTake = replacingDraft
      || speechRecordingReviewReady()
      || speechPlaybackComplete()
      || state.speech.wordIndex < 0;

    await stopSpeechTurnRecording({ persist: false });
    if (!modeIsCurrent(previousMode)) return false;
    clearSpeechRecordingDraft({ preserveReview: true });

    if (nextMode === "off") {
      state.speech.recordingMode = "off";
      releaseMicStream();
      setRecordingStatus("Recording off.");
      renderSpeechControls();
      return true;
    }

    async function prepareMode(mode) {
      state.speech.recordingMode = mode;
      await ensureCaptureStream({ video: mode === "video" });
      // Playback can pause while the browser waits for microphone or camera permission.
      const shouldStart = () => modeIsCurrent(mode) && wasPlaying && playing();
      if (shouldStart()) {
        const started = await startSpeechTurnRecording({ restartTake: shouldRestartTake, shouldStart });
        if (!started && shouldStart()) throw new Error(`${speechRecordingModeLabel(mode)} recording failed.`);
      } else if (modeIsCurrent(mode)) {
        setRecordingStatus(speechRecordingStatusText(mode));
      }
    }

    try {
      await prepareMode(nextMode);
      if (!modeIsCurrent(nextMode)) return false;
      renderSpeechControls();
      syncSpeechRecordingPreview();
      return true;
    } catch (error) {
      if (!modeIsCurrent(nextMode)) return false;
      if (previousMode === "off") {
        state.speech.recordingMode = "off";
        releaseMicStream();
      } else {
        try {
          await prepareMode(previousMode);
          if (!modeIsCurrent(previousMode)) return false;
        } catch (_restoreError) {
          if (!modeIsCurrent(previousMode)) return false;
          state.speech.recordingMode = "off";
          releaseMicStream();
        }
      }
      renderSpeechControls();
      syncSpeechRecordingPreview();
      setRecordingStatus(error?.message || `${speechRecordingModeLabel(nextMode)} recording failed.`);
      return false;
    }
  }

  async function cycleSpeechRecordingMode() {
    const nextMode = nextSpeechRecordingMode(speechRecordingModeValue());
    const losesTake = speechRecordingReviewReady()
      ? state.speech.playing && nextMode !== "off"
      : speechRecordingActive() || speechRecordingDraftAvailable();
    if (losesTake && !await confirmDiscardRecording("Change recording mode?", speechRecordingToggleButton)) return false;
    return setSpeechRecordingMode(nextMode);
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
    speechRecordingToggleButton.dataset.recordingMode = mode;
    speechRecordingToggleButton.title = `Speech recording mode: ${modeLabel}. Click to switch to ${nextLabel}.`;
    speechRecordingToggleButton.setAttribute("aria-label", `Speech recording mode ${modeLabel}. Click to switch to ${nextLabel}.`);
    speechRecordingToggleButton.removeAttribute("aria-pressed");
  }

  function bindEvents() {
    if (isHTMLButtonElement(speechRecordingToggleButton)) {
      speechRecordingToggleButton.addEventListener("click", async () => {
        await cycleSpeechRecordingMode();
      });
    }
    if (isHTMLButtonElement(speechRecordingPreviewToggleButton)) {
      speechRecordingPreviewToggleButton.addEventListener("click", () => {
        toggleSpeechRecordingPreviewMinimized();
      });
    }
  }

  return {
    bindEvents,
    buildSpeechRecordingResult,
    clearSpeechRecordingDraft,
    cycleSpeechRecordingMode,
    finalizeSpeechDraftRecording,
    finalizeSpeechTake,
    nextSpeechRecordingMode: (mode = speechRecordingModeValue()) =>
      nextSpeechRecordingMode(mode),
    normalizeSpeechRecordingMode,
    pauseSpeechVideoTurnRecording,
    resumeSpeechVideoTurnRecording,
    setSpeechRecordingMode,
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
    startSpeechTurnRecording,
    stopSpeechTurnRecording,
    syncSpeechRecordingPreview,
    syncSpeechRecordingToggle,
    toggleSpeechRecordingPreviewMinimized,
  };
}
