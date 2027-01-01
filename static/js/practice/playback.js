import { versionedMediaUrl } from "../audio/media.js";

export const MIN_PARTIAL_REPEAT_WINDOW_SECONDS = 1;
export const MIN_REPEAT_WINDOW_SECONDS = 2;
export const MAX_REPEAT_WINDOW_SECONDS = 24;
export const REPEAT_WINDOW_WORD_SECONDS = 0.85;
// Learners speak more slowly than the audio, and a word that is cut off cannot be understood.
export const WORD_CHECK_WINDOW_FACTOR = 1.5;

function noop() {}

export function createPracticePlaybackController({
  state,
  refs = {},
  callbacks = {},
  windowRef = window,
} = {}) {
  const {
    rateInput,
    pauseInput,
    sentenceCard,
    sessionRecordingVideo,
  } = refs;
  const {
    abortCompletedSessionRevision = noop,
    checkWords = noop,
    checksWords = () => false,
    clearActiveVocabHelp = noop,
    clearAudioListeners = noop,
    clearSessionRecordingState = noop,
    clearSessionPlaybackTimer = noop,
    clearSessionRecordingVideoListeners = noop,
    clearTurnProgress = noop,
    clearWordHighlight = noop,
    completeCompletedSessionRevision = noop,
    currentLines = () => [],
    currentPracticeRecordingLabel = () => "recording",
    currentSessionIsSpeech = () => false,
    currentSessionRecordingSegmentIndex = () => -1,
    finalizeSessionRecording = noop,
    focusLine = noop,
    logSpeakingWindow = noop,
    pauseSessionRecordingPlayback = noop,
    pauseSpeechWordPlayback = noop,
    resetStatsSessionTracking = noop,
    resumeSessionRecordingPlayback = noop,
    scrollActiveTranscriptLine = noop,
    seekSessionRecordingSegment = noop,
    setCompletedSessionRevision = noop,
    setPhase = noop,
    setRecordingStatus = noop,
    setSentenceCard = noop,
    setSessionStatus = noop,
    setBrandLogoSpeaking = noop,
    startTurnProgress = noop,
    startTurnRecording = noop,
    startSpeechWordPlayback = noop,
    stopTurnRecording = noop,
    stopVoicePreview = noop,
    transportReadyStatus = () => "ready",
    updateTransportControls = noop,
    updateTransportMetadata = noop,
  } = callbacks;

  let spokenMs = 0;
  let segmentStartMs = 0;
  let wordCheck = null;

  function repeatElapsedMs() {
    const elapsed = windowRef.performance.now() - state.repeatWindowStartedAt;
    return Math.min(state.repeatWindowSeconds * 1000, Math.max(0, elapsed));
  }

  function repeatSpeakingMs(elapsedMs) {
    return spokenMs + (state.listeningModeEnabled ? 0 : elapsedMs - segmentStartMs);
  }

  function repeatSpeakingSeconds() {
    return state.repeatWindowResolve ? repeatSpeakingMs(repeatElapsedMs()) / 1000 : 0;
  }

  function setListeningMode(enabled) {
    if (state.repeatWindowResolve) {
      const elapsedMs = repeatElapsedMs();
      spokenMs = repeatSpeakingMs(elapsedMs);
      segmentStartMs = elapsedMs;
    }
    state.listeningModeEnabled = enabled;
  }

  function finishRepeatWindowWait({ interrupted = false } = {}) {
    if (!state.repeatWindowResolve) {
      if (state.repeatWindowTimer) {
        windowRef.clearTimeout(state.repeatWindowTimer);
        state.repeatWindowTimer = null;
      }
      state.repeatWindowStartedAt = 0;
      state.repeatWindowSeconds = 0;
      return null;
    }

    const resolve = state.repeatWindowResolve;
    const allottedSeconds = state.repeatWindowSeconds;
    const elapsedMs = interrupted ? repeatElapsedMs() : allottedSeconds * 1000;
    const speakingSeconds = repeatSpeakingMs(elapsedMs) / 1000;

    state.repeatWindowResolve = null;
    if (state.repeatWindowTimer) {
      windowRef.clearTimeout(state.repeatWindowTimer);
      state.repeatWindowTimer = null;
    }
    state.repeatWindowStartedAt = 0;
    state.repeatWindowSeconds = 0;

    const result = {
      interrupted,
      allottedSeconds,
      elapsedSeconds: elapsedMs / 1000,
      speakingSeconds,
    };
    resolve(result);
    return result;
  }

  function clearRepeatWindowWait() {
    return finishRepeatWindowWait({ interrupted: true });
  }

  function waitForRepeatWindow(seconds) {
    clearRepeatWindowWait();

    return new Promise((resolve) => {
      state.repeatWindowResolve = resolve;
      spokenMs = 0;
      segmentStartMs = 0;
      state.repeatWindowStartedAt = windowRef.performance.now();
      state.repeatWindowSeconds = seconds;
      state.repeatWindowTimer = windowRef.setTimeout(() => {
        finishRepeatWindowWait({ interrupted: false });
      }, seconds * 1000);
    });
  }

  function hasActiveRepeatWindow() {
    return Boolean(state.mediaRecorder || state.repeatWindowResolve);
  }

  function partialSpeakingSecondsForRepeatWindow(waitResult) {
    if (!waitResult?.interrupted) {
      return 0;
    }

    const speakingSeconds = Number(waitResult.speakingSeconds ?? waitResult.elapsedSeconds) || 0;
    if (speakingSeconds < MIN_PARTIAL_REPEAT_WINDOW_SECONDS) {
      return 0;
    }

    const allottedSeconds = Number(waitResult.allottedSeconds) || 0;
    return Math.min(allottedSeconds, Math.max(1, Math.round(speakingSeconds)));
  }

  function stopAudioPlayback() {
    clearAudioListeners();
    clearSessionRecordingVideoListeners();
    clearWordHighlight();
    clearSessionPlaybackTimer();
    state.audio.pause();
    state.audio.currentTime = 0;
    if (sessionRecordingVideo instanceof HTMLVideoElement) {
      sessionRecordingVideo.pause();
      sessionRecordingVideo.currentTime = 0;
    }
    state.sessionRecordingMode = false;
    state.compareSourceAudioRequestId += 1;
    state.compareSourceAudioPlaying = false;
    updateTransportMetadata();
    updateTransportControls();
  }

  async function interruptCurrentLoop({ persistRecording = false, countPartialRepeatWindow = false } = {}) {
    state.activeLoopId += 1;
    clearTurnProgress();
    const repeatWindowResult = clearRepeatWindowWait();
    setBrandLogoSpeaking(false);
    const partialSpeakingSeconds = countPartialRepeatWindow
      ? partialSpeakingSecondsForRepeatWindow(repeatWindowResult)
      : 0;
    if (partialSpeakingSeconds > 0) {
      void logSpeakingWindow(partialSpeakingSeconds);
    }
    stopAudioPlayback();
    await stopTurnRecording({ persist: persistRecording });
  }

  function currentPlaybackDurationSeconds(playbackRate = Number(rateInput.value) || 1) {
    const audioDuration = Number(state.audio.duration);
    if (!Number.isFinite(audioDuration) || audioDuration <= 0) {
      return 0;
    }
    return audioDuration / (playbackRate > 0 ? playbackRate : 1);
  }

  function clampRepeatSeconds(seconds) {
    return Math.max(
      MIN_REPEAT_WINDOW_SECONDS,
      Math.min(MAX_REPEAT_WINDOW_SECONDS, seconds),
    );
  }

  function repeatSecondsForLine(line) {
    const words = String(line?.german || "").split(/\s+/).filter(Boolean).length;
    const playbackRate = Number(rateInput.value) || 1;
    const extraSeconds = Math.max(0, Number(pauseInput.value) || 0);
    const playbackDurationSeconds = currentPlaybackDurationSeconds(playbackRate);
    if (playbackDurationSeconds > 0) {
      const factor = checksWords() ? WORD_CHECK_WINDOW_FACTOR : 1;
      return clampRepeatSeconds(playbackDurationSeconds * factor + extraSeconds);
    }

    const wordEstimateSeconds = Math.max(
      MIN_REPEAT_WINDOW_SECONDS,
      Math.ceil((words * REPEAT_WINDOW_WORD_SECONDS) / playbackRate),
    );
    return clampRepeatSeconds(wordEstimateSeconds + extraSeconds);
  }

  async function runRepeatWindowForLine(index, line, loopId, phaseText, { recordTurn = true } = {}) {
    const pauseSeconds = repeatSecondsForLine(line);
    setPhase(phaseText);
    if (recordTurn) {
      await startTurnRecording(index);
    }
    setBrandLogoSpeaking(true);
    let repeatWindowResult = null;
    try {
      startTurnProgress(pauseSeconds, loopId);
      repeatWindowResult = await waitForRepeatWindow(pauseSeconds);
    } finally {
      clearTurnProgress();
      setBrandLogoSpeaking(false);
    }
    // The interrupting action already stopped the recorder and owns its final audio.
    if (recordTurn && !repeatWindowResult.interrupted) {
      wordCheck = checkWords(await stopTurnRecording(), line);
    }
    const completedWindow = Boolean(repeatWindowResult)
      && !repeatWindowResult.interrupted
      && loopId === state.activeLoopId
      && !state.paused;
    if (completedWindow && repeatWindowResult.speakingSeconds > 0) {
      void logSpeakingWindow(repeatWindowResult.speakingSeconds);
    }
    return completedWindow;
  }

  async function playLineAudio(line, { preserveSessionRecordingMode = false } = {}) {
    stopVoicePreview();
    if (preserveSessionRecordingMode) {
      clearAudioListeners();
      clearWordHighlight();
      clearSessionPlaybackTimer();
      state.audio.pause();
      state.audio.currentTime = 0;
      updateTransportMetadata();
      updateTransportControls();
    } else {
      stopAudioPlayback();
    }
    const playbackRate = Number(rateInput.value) || 1;
    const wordSpans = state.highlightPlayback
      ? Array.from(sentenceCard.querySelectorAll(".sentence-word"))
      : [];
    state.audio.src = versionedMediaUrl(line.audio_url, line.audio_cache_key);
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
      state.audio.play()
        .then(() => {
          if (state.audioCleanup === cleanup) {
            scrollActiveTranscriptLine();
          }
        })
        .catch((error) => {
          if (state.audioCleanup === cleanup) {
            cleanup();
            clearWordHighlight();
          }
          reject(error);
        });

      if (wordSpans.length) {
        state.highlightTimer = windowRef.setInterval(() => {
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

  async function completeSession() {
    await interruptCurrentLoop({ persistRecording: hasActiveRepeatWindow() });
    state.paused = true;
    state.completedSessionRevision = false;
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
    const loopId = ++state.activeLoopId;
    const currentLine = lines[index];
    setSessionStatus("running");
    focusLine(index);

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

      if (state.completedSessionRevision) {
        await completeCompletedSessionRevision();
        return;
      }

      if (index === lines.length - 1) {
        await completeSession();
        return;
      }

      if (state.autoplayEnabled) {
        // Words the app did not understand stay on screen until the learner goes on.
        const understood = await wordCheck;
        if (loopId !== state.activeLoopId || state.paused) {
          return;
        }
        if (understood !== false) {
          await runLineLoop(index + 1);
          return;
        }
      }

      setSessionStatus("ready");
      setPhase("Ready for next line", "Use next or play again.");
    } catch (error) {
      if (loopId !== state.activeLoopId) {
        return;
      }
      if (state.completedSessionRevision) {
        abortCompletedSessionRevision(error?.message || String(error));
        return;
      }

      setSessionStatus(transportReadyStatus());
      setPhase("Playback failed", error?.message || String(error));
    }
  }

  async function playLineLoopAt(index, { countPartialRepeatWindow = false } = {}) {
    if (!currentLines().length) {
      return;
    }

    if (state.sessionStatus === "ended") {
      setCompletedSessionRevision(true);
    }

    await interruptCurrentLoop({
      persistRecording: hasActiveRepeatWindow(),
      countPartialRepeatWindow,
    });
    await runLineLoop(index);
  }

  async function restartSessionFromBeginning() {
    if (!currentLines().length) {
      return;
    }

    await interruptCurrentLoop({ persistRecording: false });
    clearSessionRecordingState();
    resetStatsSessionTracking();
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
    state.completedSessionRevision = false;
    setSessionStatus("ended");

    const detail = state.recordedTurns.length
      ? "Review your recording below or revisit a line with the transport controls."
      : "Use the transport controls to revisit a line or load another practice set.";
    setPhase("Session ended", detail);
    await finalizeSessionRecording();
  }

  async function handlePreviousAction() {
    if (state.compareSourceAudioPlaying) {
      return;
    }

    if (state.sessionRecordingMode) {
      const segmentIndex = currentSessionRecordingSegmentIndex();
      if (segmentIndex <= 0) {
        return;
      }

      seekSessionRecordingSegment(segmentIndex - 1);
      return;
    }

    if (currentSessionIsSpeech()) {
      return;
    }

    const previousIndex = state.currentIndex - 1;
    if (previousIndex < 0) {
      return;
    }

    await playLineLoopAt(previousIndex);
  }

  async function handlePlayPauseAction() {
    if (state.compareSourceAudioPlaying) {
      return;
    }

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
        clearSessionRecordingVideoListeners();
        state.sessionRecordingMode = false;
        state.sessionRecordingPlaybackComplete = false;
        updateTransportMetadata();
        updateTransportControls();
        setRecordingStatus(error?.message || `Could not play the ${currentPracticeRecordingLabel()}.`);
      }
      return;
    }

    if (currentSessionIsSpeech()) {
      if (state.speech.playing) {
        await pauseSpeechWordPlayback();
        return;
      }
      clearActiveVocabHelp();
      await startSpeechWordPlayback();
      return;
    }

    if (state.sessionStatus === "running") {
      await pauseCurrentSession();
      return;
    }

    await playLineLoopAt(state.currentIndex);
  }

  async function handleNextAction() {
    if (state.compareSourceAudioPlaying) {
      return;
    }

    if (state.sessionRecordingMode) {
      const segmentIndex = currentSessionRecordingSegmentIndex();
      if (segmentIndex === -1 || segmentIndex >= state.sessionRecordingSegments.length - 1) {
        return;
      }

      seekSessionRecordingSegment(segmentIndex + 1);
      return;
    }

    if (currentSessionIsSpeech()) {
      return;
    }

    const lines = currentLines();
    if (!lines.length) {
      return;
    }

    const nextIndex = state.currentIndex + 1;
    if (nextIndex >= lines.length) {
      return;
    }

    await playLineLoopAt(nextIndex, { countPartialRepeatWindow: true });
  }

  // A running session carries on from the clicked line; otherwise only the position moves.
  async function jumpToLine(index) {
    if (state.compareSourceAudioPlaying || index === state.currentIndex || !currentLines()[index]) {
      return;
    }

    if (state.sessionRecordingMode) {
      const segmentIndex = state.sessionRecordingSegments.findIndex((segment) => segment.lineIndex === index);
      if (segmentIndex >= 0) {
        seekSessionRecordingSegment(segmentIndex);
      }
      return;
    }

    if (state.sessionStatus === "running") {
      await playLineLoopAt(index, { countPartialRepeatWindow: index > state.currentIndex });
      return;
    }

    stopVoicePreview();
    focusLine(index);
    if (state.sessionStatus === "paused") {
      setPhase("Paused", "Press play to run this line.");
    }
  }

  return {
    clearRepeatWindowWait,
    completeSession,
    currentPlaybackDurationSeconds,
    endCurrentSession,
    finishRepeatWindowWait,
    handleNextAction,
    handlePlayPauseAction,
    handlePreviousAction,
    hasActiveRepeatWindow,
    interruptCurrentLoop,
    jumpToLine,
    partialSpeakingSecondsForRepeatWindow,
    playLineAudio,
    playLineLoopAt,
    repeatSecondsForLine,
    repeatSpeakingSeconds,
    restartSessionFromBeginning,
    runRepeatWindowForLine,
    runLineLoop,
    pauseCurrentSession,
    setListeningMode,
    stopAudioPlayback,
    waitForRepeatWindow,
  };
}
