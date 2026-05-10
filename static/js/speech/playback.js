export const SPEECH_SPEED_MIN = 0.6;
export const SPEECH_SPEED_MAX = 2.0;
export const SPEECH_SPEED_STEP = 0.1;
export const SPEECH_HIGHLIGHT_BASE_INTERVAL_MS = 380;
export const SPEECH_HIGHLIGHT_MIN_INTERVAL_MS = 120;
export const SPEECH_HIGHLIGHT_UI_TO_INTERNAL_SPEED_FACTOR = 0.8;
export const SPEECH_COMMA_PAUSE_MULTIPLIER = 1.45;
export const SPEECH_CLAUSE_PAUSE_MULTIPLIER = 1.65;
export const SPEECH_SENTENCE_PAUSE_MULTIPLIER = 2.2;

const SPEECH_COMMA_PAUSE_RE = /[,،，、]/u;
const SPEECH_CLAUSE_PAUSE_RE = /[;:\-–—―]/u;
const SPEECH_SENTENCE_PAUSE_RE = /[.!?。！？…]/u;

export function speechWordCount(line, tokenizePracticeGerman) {
  if (typeof tokenizePracticeGerman !== "function") {
    return String(line?.german || "").split(/\s+/).filter(Boolean).length;
  }

  return tokenizePracticeGerman(line?.german || "").segments
    .filter((segment) => segment.kind === "word")
    .length;
}

export function speechWordProgressValue(wordIndex, totalWords) {
  if (!totalWords) {
    return 0;
  }
  if (wordIndex >= totalWords) {
    return totalWords;
  }
  return wordIndex >= 0
    ? Math.min(totalWords, wordIndex + 1)
    : 0;
}

export function speechHighlightIntervalMs(speed) {
  const normalizedSpeed = Number.isFinite(speed) && speed > 0
    ? speed
    : 1;
  const internalSpeed = normalizedSpeed * SPEECH_HIGHLIGHT_UI_TO_INTERNAL_SPEED_FACTOR;
  return Math.max(
    SPEECH_HIGHLIGHT_MIN_INTERVAL_MS,
    Math.round(SPEECH_HIGHLIGHT_BASE_INTERVAL_MS / internalSpeed),
  );
}

export function speechPauseMultiplierForPunctuation(punctuation) {
  const value = String(punctuation || "");
  if (SPEECH_SENTENCE_PAUSE_RE.test(value)) {
    return SPEECH_SENTENCE_PAUSE_MULTIPLIER;
  }
  if (SPEECH_CLAUSE_PAUSE_RE.test(value)) {
    return SPEECH_CLAUSE_PAUSE_MULTIPLIER;
  }
  if (SPEECH_COMMA_PAUSE_RE.test(value)) {
    return SPEECH_COMMA_PAUSE_MULTIPLIER;
  }
  return 1;
}

export function speechPauseMultipliersForLine(line, tokenizePracticeGerman) {
  if (typeof tokenizePracticeGerman !== "function") {
    return [];
  }

  const segments = tokenizePracticeGerman(line?.german || "").segments || [];
  const multipliers = [];

  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (segment.kind !== "word" || !Number.isInteger(segment.wordIndex)) {
      continue;
    }

    let multiplier = 1;
    for (let nextIndex = index + 1; nextIndex < segments.length; nextIndex += 1) {
      const nextSegment = segments[nextIndex];
      if (nextSegment.kind === "word") {
        break;
      }
      if (nextSegment.kind !== "punctuation") {
        continue;
      }
      multiplier = Math.max(
        multiplier,
        speechPauseMultiplierForPunctuation(nextSegment.text),
      );
    }
    multipliers[segment.wordIndex] = multiplier;
  }

  return multipliers;
}

export function speechHighlightDelayMs(speed, pauseMultiplier = 1) {
  const intervalMs = speechHighlightIntervalMs(speed);
  const normalizedMultiplier = Number.isFinite(pauseMultiplier) && pauseMultiplier > 0
    ? pauseMultiplier
    : 1;
  return Math.max(
    SPEECH_HIGHLIGHT_MIN_INTERVAL_MS,
    Math.round(intervalMs * normalizedMultiplier),
  );
}

export function speechPlaybackComplete(wordIndex, totalWords) {
  return totalWords > 0 && wordIndex >= totalWords;
}

export function clampSpeechSpeed(value) {
  const numericValue = Number(value);
  if (!Number.isFinite(numericValue) || numericValue <= 0) {
    return 1;
  }

  const steppedValue = Math.round(numericValue / SPEECH_SPEED_STEP) * SPEECH_SPEED_STEP;
  return Math.max(SPEECH_SPEED_MIN, Math.min(SPEECH_SPEED_MAX, steppedValue));
}

export function createSpeechPlaybackController({
  state,
  refs = {},
  callbacks = {},
  windowRef = window,
} = {}) {
  const {
    sentenceCard,
    endSpeechButton,
    exitSpeechButton,
    speechAutoscrollButton,
    speechPlayPauseButton,
    speechPunctuationToggleButton,
    speechSpeedDecreaseButton,
    speechSpeedIncreaseButton,
    speechSpeedValue,
  } = refs;
  const {
    clearSpeechRecordingDraft = () => {},
    currentLine = () => null,
    currentPracticeRecordingLabel = () => "recording",
    currentSessionIsSpeech = () => false,
    endSpeechPractice = async () => {},
    exitSpeechPractice = async () => {},
    finalizeSpeechTake = async () => false,
    flushSpeechStatsTime = () => {},
    handleSpeechPlayPauseAction = async () => {},
    pauseSpeechVideoTurnRecording = async () => false,
    renderPracticeSidebar = () => {},
    renderSpeechControls = () => {},
    sessionRecordingPlaybackComplete = () => false,
    setBrandLogoSpeaking = () => {},
    setPhase = () => {},
    setRecordingStatus = () => {},
    setSessionStatus = () => {},
    speechDraftUsesVideo = () => false,
    speechRecordingActive = () => false,
    speechRecordingDraftAvailable = () => false,
    speechRecordingEnabled = () => false,
    speechRecordingReviewReady = () => false,
    speechRecordingStatusText = () => "",
    speechTakeFinalizing = () => false,
    startSpeechStatsTimer = () => {},
    startSpeechTurnRecording = async () => {},
    stopSpeechTurnRecording = async () => false,
    syncSpeechRecordingPreview = () => {},
    tokenizePracticeGerman,
    updateProgress = () => {},
  } = callbacks;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  const HTMLButtonElementClass = windowRef.HTMLButtonElement || globalThis.HTMLButtonElement;
  const SVGElementClass = windowRef.SVGElement || globalThis.SVGElement;

  function isHTMLElement(value) {
    return typeof HTMLElementClass === "function" && value instanceof HTMLElementClass;
  }

  function isHTMLButtonElement(value) {
    return typeof HTMLButtonElementClass === "function" && value instanceof HTMLButtonElementClass;
  }

  function isSVGElement(value) {
    return typeof SVGElementClass === "function" && value instanceof SVGElementClass;
  }

  function currentTimestamp() {
    return typeof windowRef.performance?.now === "function"
      ? windowRef.performance.now()
      : Date.now();
  }

  function speechWordCountForCurrent(line = currentLine()) {
    return speechWordCount(line, tokenizePracticeGerman);
  }

  function speechWordProgressValueForCurrent(totalWords = speechWordCountForCurrent()) {
    return speechWordProgressValue(state.speech.wordIndex, totalWords);
  }

  function speechHighlightIntervalMsForCurrent() {
    return speechHighlightIntervalMs(state.speech.speed);
  }

  function speechPauseMultiplierForCurrentWord() {
    if (state.speech.punctuationPausesEnabled === false) {
      return 1;
    }

    const wordIndex = state.speech.wordIndex;
    if (!Number.isInteger(wordIndex) || wordIndex < 0) {
      return 1;
    }

    const multipliers = speechPauseMultipliersForLine(currentLine(), tokenizePracticeGerman);
    return multipliers[wordIndex] || 1;
  }

  function speechHighlightDelayMsForCurrentWord() {
    return speechHighlightDelayMs(state.speech.speed, speechPauseMultiplierForCurrentWord());
  }

  function speechCurrentTickDurationMs() {
    return state.speechTickDurationMs || speechHighlightDelayMsForCurrentWord();
  }

  function preserveActiveSpeechTickProgress(nextIntervalMs) {
    const now = currentTimestamp();
    const previousIntervalMs = speechCurrentTickDurationMs();
    const inFlightProgress = state.speechTickStartedAt && currentSessionIsSpeech() && state.speech.playing
      ? Math.max(0, Math.min((now - state.speechTickStartedAt) / previousIntervalMs, 1))
      : 0;

    state.speechTickDurationMs = nextIntervalMs;
    state.speechTickStartedAt = now - (inFlightProgress * nextIntervalMs);
  }

  function speechPlaybackCompleteForCurrent(totalWords = speechWordCountForCurrent()) {
    return speechPlaybackComplete(state.speech.wordIndex, totalWords);
  }

  function speechWordElements() {
    if (!isHTMLElement(sentenceCard)) {
      return [];
    }
    return Array.from(sentenceCard.querySelectorAll(".sentence-word"));
  }

  function speechAutoscrollEnabled() {
    return currentSessionIsSpeech() && state.speech.autoscrollEnabled;
  }

  function speechScrollContainer() {
    return isHTMLElement(sentenceCard) ? sentenceCard : null;
  }

  function speechTextContainer() {
    if (!isHTMLElement(sentenceCard)) {
      return null;
    }
    const copy = sentenceCard.querySelector(".sentence-card-copy");
    return isHTMLElement(copy) ? copy : null;
  }

  function speechScrollMetrics(container) {
    const copy = speechTextContainer();
    const containerStyles = windowRef.getComputedStyle(container);
    const copyStyles = isHTMLElement(copy) ? windowRef.getComputedStyle(copy) : null;
    const paddingTop = Number.parseFloat(containerStyles.paddingTop) || 0;
    const paddingBottom = Number.parseFloat(containerStyles.paddingBottom) || 0;
    const visibleContentHeight = Math.max(0, container.clientHeight - paddingTop - paddingBottom);
    const lineHeight = Number.parseFloat(copyStyles?.lineHeight || "")
      || Number.parseFloat(containerStyles.lineHeight)
      || 0;
    const targetOffset = Math.max(
      0,
      Math.min(visibleContentHeight, lineHeight > 0 ? (lineHeight * 1.5) : (visibleContentHeight / 2)),
    );

    return {
      copy,
      paddingTop,
      paddingBottom,
      visibleContentHeight,
      targetOffset,
    };
  }

  function cancelSpeechScrollAnimation() {
    if (state.speechScrollFrame) {
      windowRef.cancelAnimationFrame(state.speechScrollFrame);
      state.speechScrollFrame = null;
    }
  }

  function speechFocusWordElement() {
    const words = speechWordElements();
    if (!words.length) {
      return null;
    }
    if (state.speech.wordIndex < 0) {
      return words[0];
    }
    if (state.speech.wordIndex >= words.length) {
      return words[words.length - 1];
    }
    return words[state.speech.wordIndex];
  }

  function speechWordElementAt(index) {
    const words = speechWordElements();
    if (!words.length) {
      return null;
    }

    const normalizedIndex = Math.max(0, Math.min(words.length - 1, index));
    return words[normalizedIndex];
  }

  function syncSpeechScrollPadding() {
    const container = speechScrollContainer();
    if (isHTMLElement(sentenceCard)) {
      sentenceCard.classList.toggle("speech-autoscroll", speechAutoscrollEnabled());
    }
    const metrics = isHTMLElement(container) ? speechScrollMetrics(container) : null;
    const copy = metrics?.copy || null;

    if (!isHTMLElement(container) || !isHTMLElement(copy) || !speechAutoscrollEnabled()) {
      if (isHTMLElement(copy)) {
        copy.style.paddingTop = "";
        copy.style.paddingBottom = "";
      }
      return;
    }

    const anchorWord = speechFocusWordElement() || speechWordElements()[0] || null;
    const fallbackLineHeight = Number.parseFloat(windowRef.getComputedStyle(container).lineHeight) || 0;
    const anchorHeight = isHTMLElement(anchorWord)
      ? anchorWord.offsetHeight
      : fallbackLineHeight;
    const bottomSpacer = Math.max(
      0,
      Math.round(metrics.visibleContentHeight - metrics.targetOffset - (anchorHeight / 2)),
    );

    copy.style.paddingTop = "0px";
    copy.style.paddingBottom = `${bottomSpacer}px`;
  }

  function speechTargetScrollTop(container, word) {
    const metrics = speechScrollMetrics(container);
    const copy = speechTextContainer();
    if (!isHTMLElement(copy) || !isHTMLElement(word)) {
      return container.scrollTop;
    }

    const wordTop = copy.offsetTop + word.offsetTop;
    const wordHeight = word.offsetHeight;
    const rawTargetScrollTop = wordTop
      + (wordHeight / 2)
      - metrics.targetOffset;
    const maxScrollTop = Math.max(0, container.scrollHeight - container.clientHeight);
    return Math.max(0, Math.min(rawTargetScrollTop, maxScrollTop));
  }

  function syncSpeechContinuousScroll() {
    cancelSpeechScrollAnimation();

    if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
      return;
    }

    const step = (timestamp) => {
      if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
        state.speechScrollFrame = null;
        return;
      }

      const container = speechScrollContainer();
      const currentWord = speechFocusWordElement();
      if (!isHTMLElement(container) || !isHTMLElement(currentWord)) {
        state.speechScrollFrame = null;
        return;
      }

      const currentTarget = speechTargetScrollTop(container, currentWord);
      let nextTarget = currentTarget;
      const totalWords = speechWordCountForCurrent();
      if (state.speech.wordIndex >= 0 && state.speech.wordIndex < totalWords - 1) {
        const nextWord = speechWordElementAt(state.speech.wordIndex + 1);
        if (isHTMLElement(nextWord)) {
          nextTarget = speechTargetScrollTop(container, nextWord);
        }
      }

      const intervalMs = speechCurrentTickDurationMs();
      const progress = state.speechTickStartedAt
        ? Math.max(0, Math.min((timestamp - state.speechTickStartedAt) / intervalMs, 1))
        : 0;

      container.scrollTop = currentTarget + ((nextTarget - currentTarget) * progress);
      state.speechScrollFrame = windowRef.requestAnimationFrame(step);
    };

    state.speechScrollFrame = windowRef.requestAnimationFrame(step);
  }

  function scrollContainerTo(container, top, behavior = "auto") {
    if (typeof container.scrollTo === "function") {
      container.scrollTo({
        top,
        behavior,
      });
      return;
    }
    container.scrollTop = top;
  }

  function centerSpeechFocusWord({ behavior = "auto", force = false } = {}) {
    if ((!speechAutoscrollEnabled() && !force) || !currentSessionIsSpeech()) {
      return;
    }

    const container = speechScrollContainer();
    syncSpeechScrollPadding();
    const word = speechFocusWordElement();
    if (!isHTMLElement(container) || !isHTMLElement(word)) {
      return;
    }

    const targetScrollTop = speechTargetScrollTop(container, word);
    if (behavior === "smooth" && state.speech.playing) {
      syncSpeechContinuousScroll();
      return;
    }

    cancelSpeechScrollAnimation();
    scrollContainerTo(container, targetScrollTop);
  }

  function resetSpeechScrollPosition() {
    const container = speechScrollContainer();
    if (!isHTMLElement(container) || !currentSessionIsSpeech()) {
      return;
    }

    syncSpeechScrollPadding();

    if (speechAutoscrollEnabled()) {
      centerSpeechFocusWord({ behavior: "auto", force: true });
      return;
    }

    cancelSpeechScrollAnimation();
    scrollContainerTo(container, 0);
  }

  function clearWordHighlightClasses() {
    speechWordElements().forEach((word) => {
      word.classList.remove("active", "spoken");
    });
  }

  function applySpeechWordHighlight() {
    const words = speechWordElements();
    const totalWords = words.length;
    const completed = totalWords > 0 && state.speech.wordIndex >= totalWords;

    words.forEach((word, index) => {
      const active = !completed
        && state.speech.wordIndex >= 0
        && state.speech.wordIndex < totalWords
        && index === state.speech.wordIndex;
      const spoken = completed || index < state.speech.wordIndex;
      word.classList.toggle("active", active);
      word.classList.toggle("spoken", spoken);
    });
  }

  function syncSpeechAutoscrollToggle() {
    if (!isHTMLButtonElement(speechAutoscrollButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    speechAutoscrollButton.disabled = !hasScript
      || state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing();
    speechAutoscrollButton.textContent = state.speech.autoscrollEnabled ? "On" : "Off";
    speechAutoscrollButton.title = state.speech.autoscrollEnabled
      ? "Keep the highlighted word centered while the script scrolls."
      : "Scroll the script like end credits and keep the highlighted word centered.";
    speechAutoscrollButton.setAttribute("aria-label", "Speech autoscroll");
    speechAutoscrollButton.setAttribute("aria-pressed", state.speech.autoscrollEnabled ? "true" : "false");
  }

  function setSpeechAutoscrollEnabled(enabled) {
    state.speech.autoscrollEnabled = Boolean(enabled);
    syncSpeechScrollPadding();
    syncSpeechAutoscrollToggle();

    if (!currentSessionIsSpeech() || !state.speech.autoscrollEnabled) {
      return;
    }

    centerSpeechFocusWord({
      behavior: state.speech.playing ? "smooth" : "auto",
      force: true,
    });
  }

  function syncSpeechPunctuationToggle() {
    if (!isHTMLButtonElement(speechPunctuationToggleButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    const enabled = state.speech.punctuationPausesEnabled !== false;
    speechPunctuationToggleButton.disabled = !hasScript
      || state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing();
    speechPunctuationToggleButton.textContent = enabled ? "On" : "Off";
    speechPunctuationToggleButton.title = enabled
      ? "Pause after punctuation during speech highlight."
      : "Use a constant speech highlight pace.";
    speechPunctuationToggleButton.setAttribute("aria-label", "Punctuation-aware speech highlight");
    speechPunctuationToggleButton.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  function setSpeechPunctuationPausesEnabled(enabled) {
    state.speech.punctuationPausesEnabled = Boolean(enabled);
    syncSpeechPunctuationToggle();

    if (currentSessionIsSpeech() && state.speech.playing) {
      preserveActiveSpeechTickProgress(speechHighlightDelayMsForCurrentWord());
      syncSpeechPlaybackTimer();
      syncSpeechContinuousScroll();
    }
  }

  function syncSpeechSpeedControl() {
    const speed = clampSpeechSpeed(state.speech.speed);
    const controlsEnabled = currentSessionIsSpeech()
      && !state.speech.loading
      && speechWordCountForCurrent() > 0
      && !state.sessionRecordingMode
      && !state.compareSourceAudioPlaying
      && !speechTakeFinalizing();

    state.speech.speed = speed;

    if (isHTMLButtonElement(speechSpeedDecreaseButton)) {
      speechSpeedDecreaseButton.disabled = !controlsEnabled || speed <= SPEECH_SPEED_MIN;
    }

    if (isHTMLElement(speechSpeedValue)) {
      speechSpeedValue.textContent = `${speed.toFixed(1)}x`;
    }

    if (isHTMLButtonElement(speechSpeedIncreaseButton)) {
      speechSpeedIncreaseButton.disabled = !controlsEnabled || speed >= SPEECH_SPEED_MAX;
    }
  }

  function setSpeechSpeed(nextSpeed) {
    state.speech.speed = clampSpeechSpeed(nextSpeed);
    syncSpeechSpeedControl();
    if (currentSessionIsSpeech() && state.speech.playing) {
      preserveActiveSpeechTickProgress(speechHighlightDelayMsForCurrentWord());
      syncSpeechPlaybackTimer();
      syncSpeechContinuousScroll();
    }
  }

  function adjustSpeechSpeed(delta) {
    setSpeechSpeed(state.speech.speed + delta);
  }

  function clearSpeechHighlightTimer() {
    if (state.highlightTimer) {
      windowRef.clearTimeout(state.highlightTimer);
      state.highlightTimer = null;
    }
  }

  function syncSpeechPlaybackTimer() {
    clearSpeechHighlightTimer();

    if (!currentSessionIsSpeech() || !state.speech.playing) {
      return;
    }

    const now = currentTimestamp();
    const intervalMs = speechHighlightDelayMsForCurrentWord();
    const elapsedMs = state.speechTickStartedAt
      ? Math.max(0, now - state.speechTickStartedAt)
      : 0;
    const remainingMs = Math.max(0, intervalMs - elapsedMs);

    state.speechTickDurationMs = intervalMs;
    state.highlightTimer = windowRef.setTimeout(() => {
      state.highlightTimer = null;
      advanceSpeechWordPlayback();
      if (currentSessionIsSpeech() && state.speech.playing) {
        syncSpeechPlaybackTimer();
      }
    }, remainingMs);
  }

  function setSpeechPracticePhase() {
    const totalWords = speechWordCountForCurrent();
    const progress = speechWordProgressValueForCurrent(totalWords);
    if (!totalWords) {
      setPhase("Speech mode", "Paste a script with German words to begin.");
      return;
    }

    if (speechPlaybackCompleteForCurrent(totalWords)) {
      setPhase("Speech complete");
      return;
    }

    if (state.speech.playing) {
      setPhase("Speech mode", `Following word ${Math.max(1, progress)} of ${totalWords}.`);
      return;
    }

    if (progress > 0) {
      setPhase("Speech paused", `Paused at word ${progress} of ${totalWords}.`);
      return;
    }

    setPhase("Speech mode", "Press play to follow your script word by word.");
  }

  function resetSpeechPlaybackState({ resetSpeed = false } = {}) {
    clearSpeechHighlightTimer();
    cancelSpeechScrollAnimation();
    flushSpeechStatsTime();
    state.speechTickStartedAt = 0;
    state.speechTickDurationMs = 0;
    state.speech.playing = false;
    setBrandLogoSpeaking(false);
    state.speech.finalizingTake = false;
    state.speech.wordIndex = -1;
    syncSpeechPlayPauseButtonState();
    if (resetSpeed) {
      state.speech.speed = 1;
    }
  }

  function stopSpeechPlaybackUi({ markComplete = false, focusBehavior = "auto" } = {}) {
    clearSpeechHighlightTimer();
    cancelSpeechScrollAnimation();
    flushSpeechStatsTime();
    state.speechTickStartedAt = 0;
    state.speechTickDurationMs = 0;
    state.speech.playing = false;
    setBrandLogoSpeaking(false);

    if (markComplete) {
      const totalWords = speechWordCountForCurrent();
      if (totalWords) {
        state.speech.wordIndex = totalWords;
      }
    }

    applySpeechWordHighlight();
    syncSpeechPlayPauseButtonState();
    centerSpeechFocusWord({ behavior: focusBehavior });
    setSessionStatus("ready");
    setSpeechPracticePhase();
    updateProgress();
    renderPracticeSidebar();
  }

  async function pauseSpeechWordPlayback({ persistRecording = true } = {}) {
    if (!currentSessionIsSpeech()) {
      return;
    }

    if (speechTakeFinalizing()) {
      return;
    }

    stopSpeechPlaybackUi();
    const persisted = speechDraftUsesVideo() && persistRecording
      ? await pauseSpeechVideoTurnRecording()
      : await stopSpeechTurnRecording({ persist: persistRecording });
    if (speechRecordingEnabled() && (persisted || speechRecordingDraftAvailable())) {
      setRecordingStatus(
        persistRecording ? "Speech recording paused." : speechRecordingStatusText(),
      );
    } else if (!speechRecordingEnabled()) {
      setRecordingStatus("");
    }
  }

  function pauseSpeechPlaybackForBackground() {
    if (!currentSessionIsSpeech() || (!state.speech.playing && !speechRecordingActive())) {
      return;
    }

    void pauseSpeechWordPlayback();
  }

  async function completeSpeechTakeAfterPlayback() {
    if (!currentSessionIsSpeech() || speechTakeFinalizing()) {
      return false;
    }

    state.speech.finalizingTake = true;
    stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
    setPhase("Finishing speech recording", "Preparing it for review.");
    setRecordingStatus("Finishing your speech recording...");

    let finalized = false;

    try {
      finalized = await finalizeSpeechTake();
      return finalized;
    } finally {
      state.speech.finalizingTake = false;
      if (!finalized) {
        if (state.statusRecording === "Finishing your speech recording...") {
          setRecordingStatus(speechRecordingStatusText());
        }
        setSpeechPracticePhase();
      }
      renderSpeechControls();
    }
  }

  function advanceSpeechWordPlayback() {
    if (!currentSessionIsSpeech()) {
      resetSpeechPlaybackState();
      return;
    }

    const totalWords = speechWordCountForCurrent();
    if (!totalWords) {
      void pauseSpeechWordPlayback();
      return;
    }

    if (state.speech.wordIndex >= totalWords - 1) {
      if (speechRecordingEnabled()) {
        void completeSpeechTakeAfterPlayback();
      } else {
        stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
      }
      return;
    }

    state.speech.wordIndex += 1;
    state.speechTickStartedAt = currentTimestamp();
    state.speechTickDurationMs = speechHighlightDelayMsForCurrentWord();
    applySpeechWordHighlight();
    centerSpeechFocusWord({ behavior: "smooth" });
    setSpeechPracticePhase();
    updateProgress();
  }

  async function startSpeechWordPlayback({ restart = false } = {}) {
    if (!currentSessionIsSpeech()) {
      return;
    }

    if (speechTakeFinalizing()) {
      setRecordingStatus("Finishing your speech recording...");
      return;
    }

    const totalWords = speechWordCountForCurrent();
    if (!totalWords) {
      setSpeechPracticePhase();
      updateProgress();
      return;
    }

    const restartingTake = restart || speechPlaybackCompleteForCurrent(totalWords) || state.speech.wordIndex < 0;

    if (restart || speechPlaybackCompleteForCurrent(totalWords)) {
      state.speech.wordIndex = -1;
      clearWordHighlightClasses();
    }

    await startSpeechTurnRecording({ restartTake: restartingTake });
    state.speech.playing = true;
    setBrandLogoSpeaking(true);
    state.speechTickStartedAt = currentTimestamp();
    state.speechTickDurationMs = 0;
    startSpeechStatsTimer();
    syncSpeechPlayPauseButtonState();
    syncSpeechRecordingPreview();
    setSessionStatus("running");

    if (state.speech.wordIndex < 0) {
      advanceSpeechWordPlayback();
    } else {
      applySpeechWordHighlight();
      centerSpeechFocusWord({ behavior: "smooth" });
      setSpeechPracticePhase();
      updateProgress();
    }

    if (state.speech.playing) {
      syncSpeechPlaybackTimer();
    }
  }

  async function resetSpeechWordPlayback() {
    if (!currentSessionIsSpeech()) {
      return;
    }

    if (speechTakeFinalizing()) {
      setRecordingStatus("Finishing your speech recording...");
      return;
    }

    flushSpeechStatsTime();
    await stopSpeechTurnRecording({ persist: false });
    clearSpeechRecordingDraft();
    clearSpeechHighlightTimer();
    cancelSpeechScrollAnimation();
    state.speech.playing = false;
    setBrandLogoSpeaking(false);
    state.speechTickStartedAt = 0;
    state.speechTickDurationMs = 0;
    state.speech.wordIndex = -1;
    clearWordHighlightClasses();
    syncSpeechPlayPauseButtonState();
    resetSpeechScrollPosition();
    setSessionStatus("ready");
    setRecordingStatus(speechRecordingStatusText());
    setSpeechPracticePhase();
    updateProgress();
  }

  function setPlayPauseButtonMode(button, mode, label) {
    button.dataset.mode = mode;
    button.setAttribute("data-mode", mode);
    button.setAttribute("aria-label", label);
    button.title = label;

    const playIcon = button.querySelector(".transport-icon-play");
    const pauseIcon = button.querySelector(".transport-icon-pause");
    if (isSVGElement(playIcon)) {
      playIcon.hidden = mode !== "play";
    }
    if (isSVGElement(pauseIcon)) {
      pauseIcon.hidden = mode !== "pause";
    }
  }

  function syncSpeechPlayPauseButtonState() {
    if (!isHTMLButtonElement(speechPlayPauseButton)) {
      return;
    }

    if (speechTakeFinalizing()) {
      speechPlayPauseButton.disabled = true;
      setPlayPauseButtonMode(speechPlayPauseButton, "play", "Finishing speech recording");
      return;
    }

    if (currentSessionIsSpeech() && state.sessionRecordingMode) {
      const recordingLabel = currentPracticeRecordingLabel();
      const actionLabel = state.isPlayingSessionRecording
        ? `Pause ${recordingLabel}`
        : (sessionRecordingPlaybackComplete() ? `Replay ${recordingLabel}` : `Resume ${recordingLabel}`);
      const mode = state.isPlayingSessionRecording ? "pause" : "play";

      speechPlayPauseButton.disabled = !state.sessionRecordingUrl
        || !state.sessionRecordingSegments.length
        || state.compareSourceAudioPlaying;
      setPlayPauseButtonMode(speechPlayPauseButton, mode, actionLabel);
      return;
    }

    const totalWords = speechWordCountForCurrent();
    const progress = speechWordProgressValueForCurrent(totalWords);
    const sessionReady = currentSessionIsSpeech() && totalWords > 0;
    const completed = speechPlaybackCompleteForCurrent(totalWords);
    const unavailable = state.compareSourceAudioPlaying;
    const actionLabel = unavailable
      ? "Speech highlight unavailable during recording playback"
      : (state.speech.playing
        ? "Pause speech highlight"
        : (completed ? "Play speech highlight again" : (progress > 0 ? "Resume speech highlight" : "Play speech highlight")));
    const mode = state.speech.playing ? "pause" : "play";

    speechPlayPauseButton.disabled = !sessionReady || unavailable;
    setPlayPauseButtonMode(speechPlayPauseButton, mode, actionLabel);
  }

  function syncEndSpeechButton() {
    if (!isHTMLButtonElement(endSpeechButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    const controlsBusy = state.sessionRecordingMode || state.compareSourceAudioPlaying || speechTakeFinalizing();
    let actionLabel = "End speech";
    if (speechTakeFinalizing()) {
      actionLabel = "Finishing speech recording";
    } else if (!speechRecordingEnabled() || speechRecordingReviewReady()) {
      actionLabel = "Reset speech";
    }

    endSpeechButton.hidden = !currentSessionIsSpeech();
    endSpeechButton.disabled = !hasScript || controlsBusy;
    endSpeechButton.setAttribute("aria-label", actionLabel);
    endSpeechButton.title = actionLabel;
  }

  function syncExitSpeechButton() {
    if (!isHTMLButtonElement(exitSpeechButton)) {
      return;
    }

    exitSpeechButton.disabled = !currentSessionIsSpeech() || speechTakeFinalizing();
  }

  function syncSpeechTransportControls() {
    syncSpeechPlayPauseButtonState();
    syncExitSpeechButton();
    syncEndSpeechButton();
  }

  function bindEvents() {
    if (isHTMLButtonElement(speechSpeedDecreaseButton)) {
      speechSpeedDecreaseButton.addEventListener("click", () => {
        adjustSpeechSpeed(-SPEECH_SPEED_STEP);
      });
    }
    if (isHTMLButtonElement(speechSpeedIncreaseButton)) {
      speechSpeedIncreaseButton.addEventListener("click", () => {
        adjustSpeechSpeed(SPEECH_SPEED_STEP);
      });
    }
    if (isHTMLButtonElement(speechAutoscrollButton)) {
      speechAutoscrollButton.addEventListener("click", () => {
        setSpeechAutoscrollEnabled(!state.speech.autoscrollEnabled);
      });
    }
    if (isHTMLButtonElement(speechPunctuationToggleButton)) {
      speechPunctuationToggleButton.addEventListener("click", () => {
        setSpeechPunctuationPausesEnabled(!state.speech.punctuationPausesEnabled);
      });
    }
    if (isHTMLButtonElement(speechPlayPauseButton)) {
      speechPlayPauseButton.addEventListener("click", async () => {
        await handleSpeechPlayPauseAction();
      });
    }
    if (isHTMLButtonElement(exitSpeechButton)) {
      exitSpeechButton.addEventListener("click", async () => {
        await exitSpeechPractice();
      });
    }
    if (isHTMLButtonElement(endSpeechButton)) {
      endSpeechButton.addEventListener("click", async () => {
        await endSpeechPractice();
      });
    }
  }

  return {
    advanceSpeechWordPlayback,
    applySpeechWordHighlight,
    adjustSpeechSpeed,
    bindEvents,
    cancelSpeechScrollAnimation,
    centerSpeechFocusWord,
    clearWordHighlightClasses,
    completeSpeechTakeAfterPlayback,
    pauseSpeechPlaybackForBackground,
    pauseSpeechWordPlayback,
    resetSpeechPlaybackState,
    resetSpeechScrollPosition,
    setSpeechAutoscrollEnabled,
    setSpeechPunctuationPausesEnabled,
    setSpeechSpeed,
    setSpeechPracticePhase,
    speechAutoscrollEnabled,
    speechHighlightIntervalMs: speechHighlightIntervalMsForCurrent,
    speechPlaybackComplete: speechPlaybackCompleteForCurrent,
    speechWordCount: speechWordCountForCurrent,
    speechWordElements,
    speechWordProgressValue: speechWordProgressValueForCurrent,
    startSpeechWordPlayback,
    stopSpeechPlaybackUi,
    syncSpeechAutoscrollToggle,
    syncSpeechContinuousScroll,
    syncEndSpeechButton,
    syncExitSpeechButton,
    syncSpeechPlaybackTimer,
    syncSpeechPlayPauseButtonState,
    syncSpeechPunctuationToggle,
    syncSpeechScrollPadding,
    syncSpeechSpeedControl,
    syncSpeechTransportControls,
    resetSpeechWordPlayback,
  };
}
