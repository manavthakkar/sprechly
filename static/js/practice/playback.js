export const MIN_PARTIAL_REPEAT_WINDOW_SECONDS = 1;
export const MIN_REPEAT_WINDOW_SECONDS = 2;
export const MAX_REPEAT_WINDOW_SECONDS = 24;
export const REPEAT_WINDOW_WORD_SECONDS = 0.85;
export const REPEAT_WINDOW_AUDIO_BUFFER_SECONDS = 1;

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
    clearAudioListeners = noop,
    clearSessionPlaybackTimer = noop,
    clearSessionRecordingVideoListeners = noop,
    clearTurnProgress = noop,
    clearWordHighlight = noop,
    logSpeakingWindow = noop,
    scrollActiveTranscriptLine = noop,
    setPhase = noop,
    startTurnProgress = noop,
    startTurnRecording = noop,
    stopTurnRecording = noop,
    stopVoicePreview = noop,
    updateTransportControls = noop,
    updateTransportMetadata = noop,
  } = callbacks;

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
    const startedAt = state.repeatWindowStartedAt;
    const allottedSeconds = state.repeatWindowSeconds;
    const elapsedSeconds = startedAt
      ? Math.min(allottedSeconds, Math.max(0, (Date.now() - startedAt) / 1000))
      : 0;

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
      elapsedSeconds,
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
      state.repeatWindowStartedAt = Date.now();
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

    const elapsedSeconds = Number(waitResult.elapsedSeconds) || 0;
    if (elapsedSeconds < MIN_PARTIAL_REPEAT_WINDOW_SECONDS) {
      return 0;
    }

    const allottedSeconds = Number(waitResult.allottedSeconds) || 0;
    return Math.min(allottedSeconds, Math.max(1, Math.round(elapsedSeconds)));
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

  function repeatSecondsForLine(line) {
    const words = String(line?.german || "").split(/\s+/).filter(Boolean).length;
    const playbackRate = Number(rateInput.value) || 1;
    const allowance = Number(pauseInput.value) || 1;
    const playbackDurationSeconds = currentPlaybackDurationSeconds(playbackRate);
    const wordEstimateSeconds = Math.max(
      MIN_REPEAT_WINDOW_SECONDS,
      Math.ceil((words * REPEAT_WINDOW_WORD_SECONDS) / playbackRate),
    );
    const audioBasedSeconds = playbackDurationSeconds > 0
      ? Math.ceil(playbackDurationSeconds + REPEAT_WINDOW_AUDIO_BUFFER_SECONDS)
      : 0;
    const baselineSeconds = Math.max(wordEstimateSeconds, audioBasedSeconds);
    return Math.max(
      MIN_REPEAT_WINDOW_SECONDS,
      Math.min(MAX_REPEAT_WINDOW_SECONDS, Math.round(baselineSeconds * allowance)),
    );
  }

  async function runRepeatWindowForLine(index, line, loopId, phaseText, { recordTurn = true } = {}) {
    const pauseSeconds = repeatSecondsForLine(line);
    setPhase(phaseText);
    if (recordTurn) {
      await startTurnRecording(index);
    }
    startTurnProgress(pauseSeconds, loopId);
    const repeatWindowResult = await waitForRepeatWindow(pauseSeconds);
    clearTurnProgress();
    if (recordTurn) {
      await stopTurnRecording();
    }
    const completedWindow = Boolean(repeatWindowResult)
      && !repeatWindowResult.interrupted
      && loopId === state.activeLoopId
      && !state.paused;
    if (completedWindow) {
      void logSpeakingWindow(pauseSeconds);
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
      state.audio.play()
        .then(() => {
          scrollActiveTranscriptLine();
        })
        .catch((error) => {
          cleanup();
          clearWordHighlight();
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

  return {
    clearRepeatWindowWait,
    currentPlaybackDurationSeconds,
    finishRepeatWindowWait,
    hasActiveRepeatWindow,
    interruptCurrentLoop,
    partialSpeakingSecondsForRepeatWindow,
    playLineAudio,
    repeatSecondsForLine,
    runRepeatWindowForLine,
    stopAudioPlayback,
    waitForRepeatWindow,
  };
}

export function installPracticePlaybackBridge(target = window) {
  target.sprechlyPracticePlayback = {
    MAX_REPEAT_WINDOW_SECONDS,
    MIN_PARTIAL_REPEAT_WINDOW_SECONDS,
    MIN_REPEAT_WINDOW_SECONDS,
    REPEAT_WINDOW_AUDIO_BUFFER_SECONDS,
    REPEAT_WINDOW_WORD_SECONDS,
    createPracticePlaybackController,
  };
}
