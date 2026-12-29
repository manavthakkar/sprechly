import { versionedMediaUrl } from "../audio/media.js";
import { persistPlaybackSpeed } from "../library/audio-provider.js";
import { lineEnglishSegments } from "./line-english.js";

export const SPEECH_SPEED_MIN = 0.6;
export const SPEECH_SPEED_MAX = 2.0;
export const SPEECH_SPEED_STEP = 0.1;
export const SPEECH_HIGHLIGHT_BASE_INTERVAL_MS = 380;
export const SPEECH_HIGHLIGHT_MIN_INTERVAL_MS = 120;
export const SPEECH_HIGHLIGHT_UI_TO_INTERNAL_SPEED_FACTOR = 0.8;
export const SPEECH_COMMA_PAUSE_MULTIPLIER = 1.45;
export const SPEECH_CLAUSE_PAUSE_MULTIPLIER = 1.65;
export const SPEECH_SENTENCE_PAUSE_MULTIPLIER = 2.2;
export const SPEECH_SOURCE_TIMING_MIN_STEP_FALLBACK_SECONDS = 0.16;
export const SPEECH_SOURCE_TIMING_MIN_STEP_FACTOR = 0.6;
export const SPEECH_SOURCE_TIMING_MIN_STEP_MIN_SECONDS = 0.08;
export const SPEECH_SOURCE_TIMING_MIN_STEP_MAX_SECONDS = 0.26;

const SPEECH_SOURCE_AUDIO_END_EPSILON_SECONDS = 0.03;
const SPEECH_SOURCE_AUDIO_RESUME_SEEK_TOLERANCE_SECONDS = 0.35;
const SPEECH_HIGHLIGHT_SYNC_JUMP_LIMIT = 80;
const SPEECH_COMMA_PAUSE_RE = /[,،，、]/u;
const SPEECH_CLAUSE_PAUSE_RE = /[;:\-–—―]/u;
const SPEECH_SENTENCE_PAUSE_RE = /[.!?。！？…]/u;

export function speechWordMetadata(line, tokenizePracticeGerman) {
  if (typeof tokenizePracticeGerman !== "function") {
    return {
      wordCount: String(line?.german || "").split(/\s+/).filter(Boolean).length,
      pauseMultipliers: [],
    };
  }

  const segments = tokenizePracticeGerman(line?.german || "").segments || [];
  const pauseMultipliers = [];
  let wordCount = 0;
  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    if (segment.kind !== "word" || !Number.isInteger(segment.wordIndex)) {
      continue;
    }

    wordCount += 1;
    let multiplier = 1;
    for (let nextIndex = index + 1; nextIndex < segments.length; nextIndex += 1) {
      const nextSegment = segments[nextIndex];
      if (nextSegment.kind === "word") {
        break;
      }
      if (nextSegment.kind === "punctuation") {
        multiplier = Math.max(multiplier, speechPauseMultiplierForPunctuation(nextSegment.text));
      }
    }
    pauseMultipliers[segment.wordIndex] = multiplier;
  }
  return { wordCount, pauseMultipliers };
}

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
  return speechWordMetadata(line, tokenizePracticeGerman).pauseMultipliers;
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

export function mediaUrlsReferToSameSource(currentUrl, expectedUrl, baseUrl = "") {
  const current = String(currentUrl || "").trim();
  const expected = String(expectedUrl || "").trim();
  if (!current || !expected) {
    return false;
  }
  const normalize = (value) => {
    try {
      return new URL(value, baseUrl || undefined).href;
    } catch (_error) {
      return value;
    }
  };
  return normalize(current) === normalize(expected);
}

function speechSourceTimingMinStepSeconds(timingCount, {
  audioStart = 0,
  audioEnd = 0,
  audioDuration = 0,
} = {}) {
  const explicitDuration = Math.max(0, Number(audioDuration) || 0);
  const start = Math.max(0, Number(audioStart) || 0);
  const end = Math.max(0, Number(audioEnd) || 0);
  const duration = explicitDuration || Math.max(0, end - start);
  if (duration > 0 && timingCount > 0) {
    return Math.max(
      SPEECH_SOURCE_TIMING_MIN_STEP_MIN_SECONDS,
      Math.min(
        SPEECH_SOURCE_TIMING_MIN_STEP_MAX_SECONDS,
        (duration / timingCount) * SPEECH_SOURCE_TIMING_MIN_STEP_FACTOR,
      ),
    );
  }
  return SPEECH_SOURCE_TIMING_MIN_STEP_FALLBACK_SECONDS;
}

function redistributeOverlappingSpeechSourceTimingChunks(timings, minStep) {
  if (!Array.isArray(timings) || timings.length < 2) {
    return timings;
  }

  const chunks = [];
  let currentChunk = [];
  for (const timing of timings) {
    const previousTiming = currentChunk.length ? currentChunk[currentChunk.length - 1] : null;
    if (previousTiming && timing.start < previousTiming.start) {
      chunks.push(currentChunk);
      currentChunk = [];
    }
    currentChunk.push(timing);
  }
  if (currentChunk.length) {
    chunks.push(currentChunk);
  }
  if (chunks.length < 2) {
    return timings;
  }

  const redistributed = [];
  chunks.forEach((chunk, chunkIndex) => {
    const chunkStart = chunk[0].start;
    const rawChunkEnd = chunk.reduce(
      (maxEnd, timing) => Math.max(maxEnd, timing.start, timing.end),
      chunkStart,
    );
    const nextChunkStart = chunkIndex + 1 < chunks.length ? chunks[chunkIndex + 1][0].start : null;
    const chunkEnd = Number.isFinite(nextChunkStart)
      && nextChunkStart > chunkStart
      && nextChunkStart < rawChunkEnd
      ? nextChunkStart
      : rawChunkEnd;
    const duration = Math.max(0, chunkEnd - chunkStart);
    const perWord = duration > 0
      ? duration / chunk.length
      : minStep;

    chunk.forEach((timing, offset) => {
      const start = chunkStart + (perWord * offset);
      const end = chunkStart + (perWord * (offset + 1));
      redistributed.push({
        ...timing,
        start,
        end: Math.max(start, end),
      });
    });
  });

  return redistributed;
}

export function normalizeSpeechSourceWordTimingsForPlayback(wordTimings, {
  startWordIndex = 0,
  wordCount = 0,
  audioStart = 0,
  audioEnd = 0,
  audioDuration = 0,
} = {}) {
  const normalizedStartWordIndex = Math.max(0, Number(startWordIndex) || 0);
  const normalizedWordCount = Math.max(0, Number(wordCount) || 0);
  if (!Array.isArray(wordTimings) || !normalizedWordCount) {
    return [];
  }

  const timings = wordTimings
    .map((timing, fallbackIndex) => {
      const rawWordIndex = Math.max(0, Number(timing?.word_index ?? fallbackIndex) || 0);
      const globalWordIndex = normalizedStartWordIndex + rawWordIndex;
      const start = Math.max(0, Number(timing?.start) || 0);
      const end = Math.max(start, Number(timing?.end) || start);
      return {
        wordIndex: globalWordIndex,
        start,
        end,
      };
    })
    .filter((timing) => (
      timing.wordIndex >= normalizedStartWordIndex
      && timing.wordIndex < normalizedStartWordIndex + normalizedWordCount
    ))
    .sort((left, right) => left.wordIndex - right.wordIndex);

  const minStep = speechSourceTimingMinStepSeconds(timings.length, {
    audioStart,
    audioEnd,
    audioDuration,
  });
  const playbackTimings = redistributeOverlappingSpeechSourceTimingChunks(timings, minStep);
  const starts = [];
  for (const timing of playbackTimings) {
    const previousStart = starts.length ? starts[starts.length - 1] : null;
    starts.push(previousStart === null
      ? timing.start
      : Math.max(timing.start, previousStart + minStep));
  }

  return playbackTimings.map((timing, index) => {
    const start = starts[index];
    const nextStart = index + 1 < starts.length ? starts[index + 1] : null;
    const rawEnd = Math.max(start, timing.end);
    const end = nextStart === null
      ? Math.max(rawEnd, start + minStep)
      : Math.min(rawEnd, nextStart);
    return {
      wordIndex: timing.wordIndex,
      start,
      end: Math.max(start, end),
    };
  });
}

export function speechSourceAudioTranscriptEndTime(range) {
  const audioEnd = Math.max(0, Number(range?.audioEnd) || 0);
  if (audioEnd > 0) {
    return audioEnd;
  }

  if (!Array.isArray(range?.wordTimings) || !range.wordTimings.length) {
    return 0;
  }

  return range.wordTimings.reduce((maxEnd, timing) => Math.max(
    maxEnd,
    Math.max(0, Number(timing?.start) || 0),
    Math.max(0, Number(timing?.end) || 0),
  ), 0);
}

export function speechSourceAudioReachedTranscriptEnd(
  range,
  currentTime,
  epsilonSeconds = SPEECH_SOURCE_AUDIO_END_EPSILON_SECONDS,
) {
  const endTime = speechSourceAudioTranscriptEndTime(range);
  if (endTime <= 0) {
    return false;
  }

  const normalizedCurrentTime = Math.max(0, Number(currentTime) || 0);
  const epsilon = Math.max(0, Number(epsilonSeconds) || 0);
  return normalizedCurrentTime + epsilon >= endTime;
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
    speechAutoscrollButton,
    speechAudioToggleButton,
    speechMeaningPauseToggleButton,
    speechPlayPauseButton,
    speechPunctuationToggleButton,
    speechSpeedDecreaseButton,
    speechSpeedIncreaseButton,
    speechSpeedValue,
  } = refs;
  const {
    clearActiveVocabHelp = () => {},
    clearAudioListeners = () => {},
    clearSpeechRecordingDraft = () => {},
    currentLine = () => null,
    currentPracticeRecordingLabel = () => "recording",
    currentPracticeTitle = () => "",
    currentSessionIsSpeech = () => false,
    endSpeechPractice = async () => {},
    finalizeSpeechTake = async () => false,
    flushSpeechStatsTime = () => {},
    handleSpeechPlayPauseAction = async () => {},
    handleSpeechSourceAudioUnavailable = async () => {},
    pauseSpeechVideoTurnRecording = async () => false,
    persistSpeechPlaybackProgress = () => {},
    renderPracticeSidebar = () => {},
    renderSpeechControls = () => {},
    reviewSavedMeaningWord = () => {},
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
    speechSourceAudioUnavailableActionAvailable = () => false,
    speechTakeFinalizing = () => false,
    speechWordNavigationBlocked = () => false,
    startSpeechStatsTimer = () => {},
    startSpeechTurnRecording = async () => {},
    stopSpeechTurnRecording = async () => false,
    stopVoicePreview = () => {},
    syncSpeechRecordingPreview = () => {},
    syncSpeechVideo = () => {},
    tokenizePracticeGerman,
    updateProgress = () => {},
  } = callbacks;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  const HTMLButtonElementClass = windowRef.HTMLButtonElement || globalThis.HTMLButtonElement;
  const SVGElementClass = windowRef.SVGElement || globalThis.SVGElement;
  let speechPlaybackStarting = false;
  let speechPlaybackStartId = 0;

  // Invalidates a start that is still waiting on recording setup, so a later
  // stop, pause, reset, or item change wins over it.
  function cancelPendingSpeechPlaybackStart() {
    speechPlaybackStartId += 1;
    speechPlaybackStarting = false;
  }
  let speechSourceAudioRangesCache = null;
  let speechSourceAudioResumePending = () => false;
  let speechWordElementsCacheContainer = null;
  let speechWordElementsCache = [];
  let renderedSpeechWordElements = null;
  let renderedSpeechWordIndex = null;
  let renderedSpeechWordCompleted = false;
  let renderedSpeechWordActive = false;
  let speechWordMetadataCacheLine = null;
  let speechWordMetadataCacheText = "";
  let speechWordMetadataCache = { wordCount: 0, pauseMultipliers: [] };
  let speechScrollGeometryCache = null;
  let speechHighlightReconcileRevision = 0;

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

  function speechWordMetadataForCurrent(line = currentLine()) {
    const text = String(line?.german || "");
    if (speechWordMetadataCacheLine === line && speechWordMetadataCacheText === text) {
      return speechWordMetadataCache;
    }

    speechWordMetadataCacheLine = line;
    speechWordMetadataCacheText = text;
    speechWordMetadataCache = speechWordMetadata(line, tokenizePracticeGerman);
    return speechWordMetadataCache;
  }

  function speechWordCountForCurrent(line = currentLine()) {
    return speechWordMetadataForCurrent(line).wordCount;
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

    const multipliers = speechWordMetadataForCurrent().pauseMultipliers;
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

  function sourceAudioLineItemsForCurrent(line = currentLine()) {
    if (!line) {
      return [];
    }

    if (Array.isArray(line.speech_source_lines) && line.speech_source_lines.length) {
      return line.speech_source_lines;
    }

    return [line];
  }

  function speechSourceAudioTimingSignature(timings) {
    if (!Array.isArray(timings) || !timings.length) {
      return [null, 0];
    }
    const first = timings[0];
    const last = timings[timings.length - 1];
    return [
      timings,
      timings.length,
      first,
      Number(first?.word_index) || 0,
      Number(first?.start) || 0,
      Number(first?.end) || 0,
      last,
      Number(last?.word_index) || 0,
      Number(last?.start) || 0,
      Number(last?.end) || 0,
    ];
  }

  function speechSourceAudioRangesSignature(line, sourceLines) {
    const signature = [
      line,
      String(line?.german || ""),
      sourceLines.length,
    ];

    sourceLines.forEach((sourceLine) => {
      signature.push(
        sourceLine,
        String(sourceLine?.german || ""),
        String(sourceLine?.audio_url || ""),
        String(sourceLine?.audio_cache_key || ""),
        Math.max(0, Number(sourceLine?.audio_start) || 0),
        Math.max(0, Number(sourceLine?.audio_end) || 0),
        Math.max(0, Number(sourceLine?.audio_duration) || 0),
        ...speechSourceAudioTimingSignature(sourceLine?.word_timings),
      );
    });

    return signature;
  }

  function speechSourceAudioRangesCacheMatches(signature) {
    const cachedSignature = speechSourceAudioRangesCache?.signature;
    return Array.isArray(cachedSignature)
      && cachedSignature.length === signature.length
      && cachedSignature.every((item, index) => item === signature[index]);
  }

  function normalizedSourceLineWordTimings(sourceLine, startWordIndex, wordCount) {
    return normalizeSpeechSourceWordTimingsForPlayback(sourceLine?.word_timings, {
      startWordIndex,
      wordCount,
      audioStart: sourceLine?.audio_start,
      audioEnd: sourceLine?.audio_end,
      audioDuration: sourceLine?.audio_duration,
    });
  }

  function speechSourceAudioRangesForCurrent() {
    if (!currentSessionIsSpeech()) {
      return [];
    }

    const line = currentLine();
    const sourceLines = sourceAudioLineItemsForCurrent(line);
    if (!sourceLines.length) {
      return [];
    }

    const signature = speechSourceAudioRangesSignature(line, sourceLines);
    if (speechSourceAudioRangesCacheMatches(signature)) {
      return speechSourceAudioRangesCache.ranges;
    }

    const totalWords = speechWordCountForCurrent(line);
    if (!totalWords) {
      speechSourceAudioRangesCache = { signature, ranges: [] };
      return [];
    }

    const ranges = [];
    let wordOffset = 0;

    for (let index = 0; index < sourceLines.length; index += 1) {
      const sourceLine = sourceLines[index];
      const german = String(sourceLine?.german || "").trim();
      const audioUrl = String(sourceLine?.audio_url || "").trim();
      const audioCacheKey = String(sourceLine?.audio_cache_key || "").trim();
      const wordCount = speechWordCount({ german }, tokenizePracticeGerman);

      if (!german || !wordCount) {
        return [];
      }

      ranges.push({
        sourceIndex: index,
        audioUrl: versionedMediaUrl(audioUrl, audioCacheKey),
        startWordIndex: wordOffset,
        endWordIndex: wordOffset + wordCount,
        wordCount,
        audioStart: Math.max(0, Number(sourceLine?.audio_start) || 0),
        audioEnd: Math.max(0, Number(sourceLine?.audio_end) || 0),
        audioDuration: Math.max(0, Number(sourceLine?.audio_duration) || 0),
        wordTimings: normalizedSourceLineWordTimings(sourceLine, wordOffset, wordCount),
      });
      wordOffset += wordCount;
    }

    const resolvedRanges = wordOffset === totalWords ? ranges : [];
    speechSourceAudioRangesCache = { signature, ranges: resolvedRanges };
    return resolvedRanges;
  }

  // Each source line's word range with its saved English, for the Speech mode English pane.
  // Long lines are split into sentences when the German and English sentences pair up.
  function speechSourceLineEnglish() {
    const sourceLines = sourceAudioLineItemsForCurrent();
    const countWords = (german) => speechWordCount({ german }, tokenizePracticeGerman);
    return speechSourceAudioRangesForCurrent().flatMap((range) => lineEnglishSegments({
      german: sourceLines[range.sourceIndex]?.german,
      english: sourceLines[range.sourceIndex]?.english,
      startWordIndex: range.startWordIndex,
      endWordIndex: range.endWordIndex,
      countWords,
    }));
  }

  function speechSourceAudioAvailable() {
    const ranges = speechSourceAudioRangesForCurrent();
    return Boolean(ranges.length && ranges.every((range) => range.audioUrl));
  }

  function speechSourceAudioEnabled() {
    return Boolean(state.speech.audioEnabled && speechSourceAudioAvailable());
  }

  function audioSourceMatches(audio, expectedUrl) {
    if (!audio || !String(expectedUrl || "").trim()) {
      return false;
    }
    const candidates = [
      typeof audio.getAttribute === "function" ? audio.getAttribute("src") : "",
      audio.currentSrc,
      audio.src,
    ];
    return candidates.some((candidate) => mediaUrlsReferToSameSource(
      candidate,
      expectedUrl,
      windowRef.location?.href || "",
    ));
  }

  function speechSourceAudioRangeForWord(wordIndex, ranges = speechSourceAudioRangesForCurrent()) {
    if (!ranges.length) {
      return null;
    }

    const normalizedWordIndex = Number.isInteger(wordIndex) && wordIndex >= 0
      ? wordIndex
      : 0;
    return ranges.find((range) => (
      normalizedWordIndex >= range.startWordIndex
      && normalizedWordIndex < range.endWordIndex
    )) || ranges[ranges.length - 1];
  }

  function speechSourceAudioRangeIndexForWord(wordIndex, ranges = speechSourceAudioRangesForCurrent()) {
    const range = speechSourceAudioRangeForWord(wordIndex, ranges);
    return range ? ranges.indexOf(range) : -1;
  }

  // Source audio and imported word timings both use the original video's clock.
  // Pausing speech may reset the audio element, so use the selected word then.
  function speechVideoPlaybackSnapshot() {
    if (!currentSessionIsSpeech()) {
      return null;
    }
    const range = speechSourceAudioRangeForWord(state.speech.wordIndex);
    if (!range) {
      return null;
    }
    const audio = state.audio;
    const playing = Boolean(state.speech.playing && speechSourceAudioEnabled()
      && !state.sessionRecordingMode && !state.compareSourceAudioPlaying
      && audio && !audio.paused && !audio.seeking && audio.readyState >= 3
      && !speechSourceAudioResumePending() && audioSourceMatches(audio, range.audioUrl));
    const completed = speechPlaybackCompleteForCurrent();
    const wordTime = speechSourceAudioSeekTimeForWord(range, Math.max(0, state.speech.wordIndex));
    const progress = Math.max(0, Math.min(1,
      (state.speech.wordIndex - range.startWordIndex) / Math.max(1, range.wordCount)));
    const endTime = range.audioEnd || (range.audioStart + range.audioDuration);
    const timeSeconds = playing ? Math.max(0, Number(audio.currentTime) || 0)
      : (completed ? endTime : (wordTime ?? (range.audioStart + progress * (endTime - range.audioStart))));
    return { timeSeconds, playbackRate: speechSourceAudioPlaybackRate(), playing };
  }

  function interpolatedSpeechSourceWordIndex(
    range,
    activeTiming,
    nextTiming,
    progress,
    { includeNext = false } = {},
  ) {
    const startWordIndex = Math.max(
      range.startWordIndex,
      Math.min(range.endWordIndex - 1, activeTiming.wordIndex),
    );
    const nextWordIndex = Math.max(
      range.startWordIndex,
      Math.min(range.endWordIndex - 1, nextTiming.wordIndex),
    );
    const wordSpan = nextWordIndex - startWordIndex;
    if (wordSpan <= 0 || (!includeNext && wordSpan <= 1)) {
      return startWordIndex;
    }

    const boundedProgress = Math.max(0, Math.min(includeNext ? 1 : 0.999, Number(progress) || 0));
    const maxOffset = includeNext ? wordSpan : wordSpan - 1;
    const stepCount = includeNext ? wordSpan + 1 : wordSpan;
    const offset = Math.max(0, Math.min(maxOffset, Math.floor(boundedProgress * stepCount)));
    return startWordIndex + offset;
  }

  function speechSourceAudioSeekTimeForWord(range, wordIndex, audioDuration = 0) {
    if (!Array.isArray(range?.wordTimings) || !range.wordTimings.length) {
      if (!range || !Number.isFinite(audioDuration) || audioDuration <= 0) {
        return null;
      }
      const offset = Math.max(0, Math.min(range.wordCount - 1, wordIndex - range.startWordIndex));
      const progress = range.wordCount > 0 ? offset / range.wordCount : 0;
      return Math.max(0, Math.min(audioDuration - 0.05, audioDuration * progress));
    }

    const boundedWordIndex = Math.max(
      range.startWordIndex,
      Math.min(range.endWordIndex - 1, wordIndex),
    );
    let lower = 0;
    let upper = range.wordTimings.length - 1;
    let exactTiming = null;
    while (lower <= upper) {
      const middle = Math.floor((lower + upper) / 2);
      const timing = range.wordTimings[middle];
      if (timing.wordIndex === boundedWordIndex) {
        exactTiming = timing;
        lower = middle;
        break;
      }
      if (timing.wordIndex < boundedWordIndex) {
        lower = middle + 1;
      } else {
        upper = middle - 1;
      }
    }
    if (exactTiming) {
      return Math.max(0, Number(exactTiming.start) || 0);
    }

    const previousTiming = range.wordTimings[Math.max(0, lower - 1)]?.wordIndex < boundedWordIndex
      ? range.wordTimings[Math.max(0, lower - 1)]
      : null;
    const nextTiming = range.wordTimings[lower]?.wordIndex > boundedWordIndex
      ? range.wordTimings[lower]
      : null;
    if (previousTiming && nextTiming && nextTiming.wordIndex > previousTiming.wordIndex) {
      const wordProgress = (boundedWordIndex - previousTiming.wordIndex)
        / (nextTiming.wordIndex - previousTiming.wordIndex);
      const previousStart = Math.max(0, Number(previousTiming.start) || 0);
      const nextStart = Math.max(previousStart, Number(nextTiming.start) || previousStart);
      return previousStart + ((nextStart - previousStart) * Math.max(0, Math.min(1, wordProgress)));
    }
    if (previousTiming && previousTiming.wordIndex < boundedWordIndex) {
      const wordSpan = Math.max(1, range.endWordIndex - previousTiming.wordIndex);
      const wordProgress = (boundedWordIndex - previousTiming.wordIndex) / wordSpan;
      const previousStart = Math.max(0, Number(previousTiming.start) || 0);
      const previousEnd = Math.max(previousStart, Number(previousTiming.end) || previousStart);
      return previousStart + ((previousEnd - previousStart) * Math.max(0, Math.min(1, wordProgress)));
    }
    const fallbackTiming = nextTiming || previousTiming;
    return fallbackTiming ? Math.max(0, Number(fallbackTiming.start) || 0) : null;
  }

  function speechWordElements() {
    if (!isHTMLElement(sentenceCard)) {
      return [];
    }
    const copy = typeof sentenceCard.querySelector === "function"
      ? sentenceCard.querySelector(".sentence-card-copy")
      : null;
    const cacheContainer = isHTMLElement(copy) ? copy : sentenceCard;
    if (speechWordElementsCacheContainer === cacheContainer) {
      return speechWordElementsCache;
    }

    speechWordElementsCacheContainer = cacheContainer;
    speechWordElementsCache = Array.from(cacheContainer.querySelectorAll(".sentence-word"));
    renderedSpeechWordElements = null;
    renderedSpeechWordIndex = null;
    renderedSpeechWordCompleted = false;
    renderedSpeechWordActive = false;
    return speechWordElementsCache;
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
    state.speechScrollTransition = null;
  }

  function invalidateSpeechScrollGeometry() {
    speechScrollGeometryCache = null;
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

  function activeSpeechWordElement() {
    const words = speechWordElements();
    const wordIndex = state.speech.wordIndex;
    if (!Number.isInteger(wordIndex) || wordIndex < 0 || wordIndex >= words.length) {
      return null;
    }
    return words[wordIndex] || null;
  }

  function activeSpeechWordHasSavedMeaning() {
    return activeSpeechWordElement()?.classList.contains("has-meaning") || false;
  }

  function shouldPauseSpeechForSavedMeaning() {
    if (!state.speech.pauseOnMeaningEnabled || !currentSessionIsSpeech() || !state.speech.playing) {
      return false;
    }

    const wordIndex = state.speech.wordIndex;
    if (!Number.isInteger(wordIndex) || wordIndex < 0) {
      return false;
    }

    if (state.speech.meaningPauseSkipWordIndex === wordIndex) {
      return false;
    }

    state.speech.meaningPauseSkipWordIndex = null;
    return activeSpeechWordHasSavedMeaning();
  }

  function pauseSpeechForSavedMeaningReview() {
    const wordIndex = state.speech.wordIndex;
    if (!Number.isInteger(wordIndex) || wordIndex < 0) {
      return false;
    }

    state.speech.meaningPauseSkipWordIndex = wordIndex;
    const wordElement = activeSpeechWordElement();
    const pausePromise = pauseSpeechWordPlayback();
    if (wordElement) {
      reviewSavedMeaningWord(wordElement);
    }
    void pausePromise;
    return true;
  }

  function syncSpeechScrollPadding() {
    invalidateSpeechScrollGeometry();
    const container = speechScrollContainer();
    if (isHTMLElement(sentenceCard)) {
      sentenceCard.classList.toggle("speech-autoscroll", speechAutoscrollEnabled());
    }
    const metrics = isHTMLElement(container) ? speechScrollMetrics(container) : null;
    const copy = metrics?.copy || null;

    // Removing the end spacer can force the browser to scroll up near the last line.
    if (!isHTMLElement(container) || !isHTMLElement(copy) || !currentSessionIsSpeech()) {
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
    invalidateSpeechScrollGeometry();
  }

  function speechTargetScrollTop(container, word) {
    const copy = speechTextContainer();
    if (!isHTMLElement(copy) || !isHTMLElement(word)) {
      return container.scrollTop;
    }

    if (
      !speechScrollGeometryCache
      || speechScrollGeometryCache.container !== container
      || speechScrollGeometryCache.copy !== copy
    ) {
      const metrics = speechScrollMetrics(container);
      speechScrollGeometryCache = {
        container,
        copy,
        targetOffset: metrics.targetOffset,
        maxScrollTop: Math.max(0, container.scrollHeight - container.clientHeight),
        wordTargets: new WeakMap(),
      };
    }

    const cachedTarget = speechScrollGeometryCache.wordTargets.get(word);
    if (Number.isFinite(cachedTarget)) {
      return cachedTarget;
    }

    const wordTop = copy.offsetTop + word.offsetTop;
    const wordHeight = word.offsetHeight;
    const rawTargetScrollTop = wordTop
      + (wordHeight / 2)
      - speechScrollGeometryCache.targetOffset;
    const target = Math.max(0, Math.min(rawTargetScrollTop, speechScrollGeometryCache.maxScrollTop));
    speechScrollGeometryCache.wordTargets.set(word, target);
    return target;
  }

  function speechSourceAudioActiveTimingIndex(wordTimings, currentTime) {
    let lower = 0;
    let upper = wordTimings.length - 1;
    let activeIndex = 0;
    while (lower <= upper) {
      const middle = Math.floor((lower + upper) / 2);
      if (wordTimings[middle].start <= currentTime) {
        activeIndex = middle;
        lower = middle + 1;
      } else {
        upper = middle - 1;
      }
    }
    return activeIndex;
  }

  function speechSourceAudioScrollProgress(totalWords) {
    if (!speechSourceAudioEnabled() || !state.audio
      || speechSourceAudioResumePending() || state.audio.seeking) {
      return null;
    }

    const ranges = speechSourceAudioRangesForCurrent();
    const range = ranges[state.speech.audioSourceIndex]
      || speechSourceAudioRangeForWord(state.speech.wordIndex, ranges);
    if (!range) {
      return null;
    }

    if (Array.isArray(range.wordTimings) && range.wordTimings.length) {
      const currentTime = Math.max(0, Number(state.audio.currentTime) || 0);
      const activeIndex = speechSourceAudioActiveTimingIndex(range.wordTimings, currentTime);
      const activeTiming = range.wordTimings[activeIndex];
      const nextTiming = range.wordTimings[Math.min(activeIndex + 1, range.wordTimings.length - 1)] || activeTiming;
      const trailingGap = nextTiming === activeTiming && activeTiming.wordIndex < range.endWordIndex - 1;
      const nextTimingStart = trailingGap
        ? Math.max(activeTiming.start, activeTiming.end || activeTiming.start)
        : nextTiming.start;
      const span = Math.max(0.001, (nextTimingStart || activeTiming.end || activeTiming.start) - activeTiming.start);
      const progress = nextTiming === activeTiming && !trailingGap
        ? 0
        : Math.max(0, Math.min(1, (currentTime - activeTiming.start) / span));
      const interpolationNextTiming = trailingGap
        ? { ...activeTiming, wordIndex: range.endWordIndex - 1 }
        : nextTiming;
      const wordIndex = interpolatedSpeechSourceWordIndex(
        range,
        activeTiming,
        interpolationNextTiming,
        progress,
        { includeNext: trailingGap },
      );
      const nextWordIndex = trailingGap
        ? range.endWordIndex - 1
        : Math.max(
          range.startWordIndex,
          Math.min(range.endWordIndex - 1, nextTiming.wordIndex),
        );
      return {
        wordIndex,
        nextWordIndex: Math.max(0, Math.min(totalWords - 1, nextWordIndex)),
        progress,
      };
    }

    const duration = state.audio.duration;

    if (!Number.isFinite(duration) || duration <= 0) {
      return null;
    }

    const audioProgress = Math.max(0, Math.min(1, state.audio.currentTime / duration));
    const rawWordProgress = audioProgress * range.wordCount;
    const boundedWordProgress = Math.max(
      0,
      Math.min(Math.max(0, range.wordCount - 0.001), rawWordProgress),
    );
    const activeOffset = Math.floor(boundedWordProgress);
    const wordIndex = Math.max(
      range.startWordIndex,
      Math.min(range.endWordIndex - 1, range.startWordIndex + activeOffset),
    );
    const nextWordIndex = wordIndex < range.endWordIndex - 1
      ? wordIndex + 1
      : wordIndex;

    return {
      wordIndex,
      nextWordIndex: Math.max(0, Math.min(totalWords - 1, nextWordIndex)),
      progress: Math.max(0, Math.min(1, boundedWordProgress - activeOffset)),
    };
  }

  function ensureSpeechContinuousScroll() {
    if (!state.speechScrollFrame) {
      syncSpeechContinuousScroll({ preserveTransition: true });
    }
  }

  function easeSpeechScrollTransition(progress) {
    const value = Math.max(0, Math.min(1, progress));
    return 1 - ((1 - value) * (1 - value) * (1 - value));
  }

  function speechScrollTransitionTop(timestamp) {
    const transition = state.speechScrollTransition;
    if (!transition) {
      return null;
    }

    const durationMs = Number(transition.durationMs) || 1;
    const elapsedMs = Math.max(0, timestamp - transition.startedAt);
    const progress = Math.min(1, elapsedMs / durationMs);
    const easedProgress = easeSpeechScrollTransition(progress);
    const top = transition.fromTop + ((transition.toTop - transition.fromTop) * easedProgress);

    if (progress >= 1) {
      state.speechScrollTransition = null;
    }

    return top;
  }

  function scheduleSpeechSourceAudioScrollTransition(wordIndex, durationMs = 420) {
    if (!speechAutoscrollEnabled() || !currentSessionIsSpeech()) {
      return;
    }

    const container = speechScrollContainer();
    const word = speechWordElementAt(wordIndex);
    if (!isHTMLElement(container) || !isHTMLElement(word)) {
      return;
    }

    const fromTop = container.scrollTop;
    const toTop = speechTargetScrollTop(container, word);
    if (Math.abs(toTop - fromTop) < 1) {
      state.speechScrollTransition = null;
      return;
    }

    state.speechScrollTransition = {
      fromTop,
      toTop,
      startedAt: currentTimestamp(),
      durationMs,
    };
    ensureSpeechContinuousScroll();
  }

  function syncSpeechContinuousScroll({ preserveTransition = false, easeIn = false } = {}) {
    if (preserveTransition) {
      if (state.speechScrollFrame) {
        windowRef.cancelAnimationFrame(state.speechScrollFrame);
        state.speechScrollFrame = null;
      }
    } else {
      cancelSpeechScrollAnimation();
    }

    if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
      return;
    }

    let resumeFrom;
    const step = (timestamp) => {
      if (!speechAutoscrollEnabled() || !currentSessionIsSpeech() || !state.speech.playing) {
        state.speechScrollFrame = null;
        return;
      }

      const container = speechScrollContainer();
      if (!isHTMLElement(container)) {
        state.speechScrollFrame = null;
        return;
      }

      const totalWords = speechWordCountForCurrent();
      const sourceAudioScroll = speechSourceAudioScrollProgress(totalWords);
      const transitionTop = speechScrollTransitionTop(timestamp);
      if (Number.isFinite(transitionTop)) {
        container.scrollTop = transitionTop;
        state.speechScrollFrame = windowRef.requestAnimationFrame(step);
        return;
      }

      if (!sourceAudioScroll && speechSourceAudioEnabled()) {
        state.speechScrollFrame = windowRef.requestAnimationFrame(step);
        return;
      }

      const currentWord = sourceAudioScroll
        ? speechWordElementAt(sourceAudioScroll.wordIndex)
        : speechFocusWordElement();
      if (!isHTMLElement(container) || !isHTMLElement(currentWord)) {
        state.speechScrollFrame = null;
        return;
      }

      const currentTarget = speechTargetScrollTop(container, currentWord);
      let nextTarget = currentTarget;
      if (sourceAudioScroll) {
        const nextWord = speechWordElementAt(sourceAudioScroll.nextWordIndex);
        if (isHTMLElement(nextWord)) {
          nextTarget = speechTargetScrollTop(container, nextWord);
        }
      } else if (state.speech.wordIndex >= 0 && state.speech.wordIndex < totalWords - 1) {
        const nextWord = speechWordElementAt(state.speech.wordIndex + 1);
        if (isHTMLElement(nextWord)) {
          nextTarget = speechTargetScrollTop(container, nextWord);
        }
      }

      const intervalMs = speechCurrentTickDurationMs();
      const progress = sourceAudioScroll
        ? sourceAudioScroll.progress
        : (state.speechTickStartedAt && intervalMs > 0
        ? Math.max(0, Math.min((timestamp - state.speechTickStartedAt) / intervalMs, 1))
        : 0);

      let targetTop = currentTarget + ((nextTarget - currentTarget) * progress);
      if (easeIn) {
        resumeFrom ??= { top: container.scrollTop, time: timestamp };
        const eased = easeSpeechScrollTransition((timestamp - resumeFrom.time) / 180);
        targetTop = resumeFrom.top + (targetTop - resumeFrom.top) * eased;
        easeIn = eased < 1;
      }
      if (Math.abs(container.scrollTop - targetTop) >= 0.1) {
        container.scrollTop = targetTop;
      }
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
      ensureSpeechContinuousScroll();
      return;
    }

    cancelSpeechScrollAnimation();
    scrollContainerTo(container, targetScrollTop, behavior);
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
    speechHighlightReconcileRevision += 1;
    const words = speechWordElements();
    words.forEach((word) => {
      word.classList.remove("active", "spoken");
    });
    renderedSpeechWordElements = words;
    renderedSpeechWordIndex = -1;
    renderedSpeechWordCompleted = false;
    renderedSpeechWordActive = false;
  }

  function scheduleSpeechHighlightReconcile(words, activeWordIndex, completed, activeEnabled) {
    const revision = speechHighlightReconcileRevision + 1;
    speechHighlightReconcileRevision = revision;
    let index = 0;

    const step = (deadline = null) => {
      if (
        revision !== speechHighlightReconcileRevision
        || renderedSpeechWordElements !== words
        || renderedSpeechWordIndex !== activeWordIndex
        || renderedSpeechWordCompleted !== completed
        || renderedSpeechWordActive !== activeEnabled
      ) {
        return;
      }

      let processed = 0;
      while (index < words.length) {
        const word = words[index];
        word.classList.toggle("active", activeEnabled && index === activeWordIndex);
        word.classList.toggle("spoken", completed || index < activeWordIndex);
        index += 1;
        processed += 1;
        if (processed >= 320) {
          break;
        }
        if (processed >= 40 && deadline && deadline.timeRemaining() <= 1) {
          break;
        }
      }

      if (index >= words.length) {
        return;
      }
      if (typeof windowRef.requestIdleCallback === "function") {
        windowRef.requestIdleCallback(step, { timeout: 500 });
      } else if (typeof windowRef.setTimeout === "function") {
        windowRef.setTimeout(step, 0);
      }
    };

    if (typeof windowRef.requestIdleCallback === "function") {
      windowRef.requestIdleCallback(step, { timeout: 500 });
    } else if (typeof windowRef.setTimeout === "function") {
      windowRef.setTimeout(step, 0);
    }
  }

  function applySpeechWordHighlight({ active = true } = {}) {
    syncSpeechVideo();
    const words = speechWordElements();
    const totalWords = words.length;
    const completed = totalWords > 0 && state.speech.wordIndex >= totalWords;
    const numericWordIndex = Number(state.speech.wordIndex);
    const activeWordIndex = completed
      ? totalWords
      : (Number.isInteger(numericWordIndex)
        ? Math.max(-1, Math.min(totalWords - 1, numericWordIndex))
        : -1);
    const activeEnabled = Boolean(active) && !completed && activeWordIndex >= 0;

    if (
      renderedSpeechWordElements === words
      && renderedSpeechWordIndex === activeWordIndex
      && renderedSpeechWordCompleted === completed
      && renderedSpeechWordActive === activeEnabled
    ) {
      return;
    }

    if (renderedSpeechWordElements !== words || renderedSpeechWordIndex === null) {
      words.forEach((word, index) => {
        word.classList.toggle("active", activeEnabled && index === activeWordIndex);
        word.classList.toggle("spoken", completed || index < activeWordIndex);
      });
      renderedSpeechWordElements = words;
      renderedSpeechWordIndex = activeWordIndex;
      renderedSpeechWordCompleted = completed;
      renderedSpeechWordActive = activeEnabled;
      return;
    }

    const previousWordIndex = renderedSpeechWordIndex;
    if (previousWordIndex >= 0 && previousWordIndex < totalWords) {
      words[previousWordIndex].classList.remove("active");
    }

    if (Math.abs(activeWordIndex - previousWordIndex) > SPEECH_HIGHLIGHT_SYNC_JUMP_LIMIT) {
      if (activeWordIndex > previousWordIndex) {
        if (previousWordIndex >= 0 && previousWordIndex < totalWords) {
          words[previousWordIndex].classList.add("spoken");
        }
        const startIndex = Math.max(0, activeWordIndex - SPEECH_HIGHLIGHT_SYNC_JUMP_LIMIT);
        for (let index = startIndex; index < Math.min(totalWords, activeWordIndex); index += 1) {
          words[index].classList.remove("active");
          words[index].classList.add("spoken");
        }
      } else {
        const endIndex = Math.min(totalWords - 1, activeWordIndex + SPEECH_HIGHLIGHT_SYNC_JUMP_LIMIT);
        for (let index = Math.max(0, activeWordIndex); index <= endIndex; index += 1) {
          words[index].classList.remove("active", "spoken");
        }
      }
      if (activeEnabled && activeWordIndex < totalWords) {
        words[activeWordIndex].classList.remove("spoken");
        words[activeWordIndex].classList.add("active");
      }
      renderedSpeechWordElements = words;
      renderedSpeechWordIndex = activeWordIndex;
      renderedSpeechWordCompleted = completed;
      renderedSpeechWordActive = activeEnabled;
      scheduleSpeechHighlightReconcile(words, activeWordIndex, completed, activeEnabled);
      return;
    }

    if (activeWordIndex > previousWordIndex) {
      const startIndex = Math.max(0, previousWordIndex);
      const endIndex = Math.min(totalWords, activeWordIndex);
      for (let index = startIndex; index < endIndex; index += 1) {
        words[index].classList.remove("active");
        words[index].classList.add("spoken");
      }
    } else {
      const startIndex = Math.max(0, activeWordIndex);
      const endIndex = Math.min(totalWords - 1, previousWordIndex);
      for (let index = startIndex; index <= endIndex; index += 1) {
        words[index].classList.remove("active", "spoken");
      }
    }

    if (activeEnabled && activeWordIndex < totalWords) {
      words[activeWordIndex].classList.remove("spoken");
      words[activeWordIndex].classList.add("active");
    }

    renderedSpeechWordElements = words;
    renderedSpeechWordIndex = activeWordIndex;
    renderedSpeechWordCompleted = completed;
    renderedSpeechWordActive = activeEnabled;
  }

  function applySpeechSourceAudioHighlight(range, progress = 0) {
    if (!range) {
      applySpeechWordHighlight();
      return;
    }

    const normalizedProgress = Number.isFinite(progress)
      ? Math.max(0, Math.min(1, progress))
      : 0;
    const activeOffset = normalizedProgress >= 1
      ? range.wordCount
      : Math.min(range.wordCount - 1, Math.floor(normalizedProgress * range.wordCount));
    const activeWordIndex = normalizedProgress >= 1
      ? range.endWordIndex
      : range.startWordIndex + Math.max(0, activeOffset);

    state.speech.wordIndex = activeWordIndex;
    applySpeechWordHighlight({ active: normalizedProgress < 1 });
  }

  function stopSpeechSourceAudioPlayback({ resetAudio = true, invalidate = true } = {}) {
    if (invalidate) {
      state.speech.audioRequestId += 1;
    }
    stopVoicePreview();
    clearAudioListeners();
    clearSpeechHighlightTimer();
    if (state.audio) {
      state.audio.pause();
      if (resetAudio) {
        state.audio.currentTime = 0;
      }
    }
    state.speech.audioSourceIndex = -1;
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
      ? "Keep the highlighted word centered while the text scrolls."
      : "Scroll the text like end credits and keep the highlighted word centered.";
    speechAutoscrollButton.setAttribute("aria-label", "Speech autoscroll");
    speechAutoscrollButton.setAttribute("aria-pressed", state.speech.autoscrollEnabled ? "true" : "false");
  }

  function syncSpeechAudioToggle() {
    if (!isHTMLButtonElement(speechAudioToggleButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    const available = hasScript && speechSourceAudioAvailable();
    const unavailableActionAvailable = !available
      && hasScript
      && speechSourceAudioUnavailableActionAvailable();
    if (!available && state.speech.audioEnabled) {
      state.speech.audioEnabled = false;
      stopSpeechSourceAudioPlayback();
    }

    const enabled = available && state.speech.audioEnabled;
    const busy = state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing();
    const mode = available
      ? (enabled ? "on" : "off")
      : "unavailable";
    const label = !available
      ? "Source audio unavailable"
      : (enabled ? "Disable source audio" : "Enable source audio");

    speechAudioToggleButton.disabled = busy || (!available && !unavailableActionAvailable);
    speechAudioToggleButton.dataset.audioMode = mode;
    speechAudioToggleButton.setAttribute("data-audio-mode", mode);
    speechAudioToggleButton.setAttribute("aria-label", label);
    speechAudioToggleButton.setAttribute("aria-pressed", enabled ? "true" : "false");
    speechAudioToggleButton.title = label;
  }

  function setSpeechAutoscrollEnabled(enabled) {
    state.speech.autoscrollEnabled = Boolean(enabled);
    syncSpeechScrollPadding();
    syncSpeechAutoscrollToggle();
    syncSpeechContinuousScroll({
      easeIn: !windowRef.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
    });
  }

  function syncSpeechPunctuationToggle() {
    if (!isHTMLButtonElement(speechPunctuationToggleButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    const enabled = state.speech.punctuationPausesEnabled !== false;
    const sourceAudioEnabled = speechSourceAudioEnabled();
    speechPunctuationToggleButton.disabled = !hasScript
      || state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing()
      || sourceAudioEnabled;
    speechPunctuationToggleButton.textContent = enabled ? "On" : "Off";
    speechPunctuationToggleButton.title = sourceAudioEnabled
      ? "Punctuation pauses are handled by the audio."
      : (enabled
        ? "Pause after punctuation during speech highlight."
        : "Use a constant speech highlight pace.");
    speechPunctuationToggleButton.setAttribute("aria-label", "Punctuation-aware speech highlight");
    speechPunctuationToggleButton.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  function setSpeechPunctuationPausesEnabled(enabled) {
    state.speech.punctuationPausesEnabled = Boolean(enabled);
    syncSpeechPunctuationToggle();

    if (currentSessionIsSpeech() && state.speech.playing && !speechSourceAudioEnabled()) {
      preserveActiveSpeechTickProgress(speechHighlightDelayMsForCurrentWord());
      syncSpeechPlaybackTimer();
      syncSpeechContinuousScroll();
    }
  }

  function syncSpeechMeaningPauseToggle() {
    if (!isHTMLButtonElement(speechMeaningPauseToggleButton)) {
      return;
    }

    const hasScript = currentSessionIsSpeech() && speechWordCountForCurrent() > 0;
    const enabled = state.speech.pauseOnMeaningEnabled === true;
    speechMeaningPauseToggleButton.disabled = !hasScript
      || state.sessionRecordingMode
      || state.compareSourceAudioPlaying
      || speechTakeFinalizing();
    speechMeaningPauseToggleButton.textContent = enabled ? "On" : "Off";
    speechMeaningPauseToggleButton.title = enabled
      ? "Pause speech playback at saved meaning words."
      : "Follow saved meaning words without pausing.";
    speechMeaningPauseToggleButton.setAttribute("aria-label", "Pause at saved meaning words");
    speechMeaningPauseToggleButton.setAttribute("aria-pressed", enabled ? "true" : "false");
  }

  function setSpeechMeaningPauseEnabled(enabled) {
    state.speech.pauseOnMeaningEnabled = Boolean(enabled);
    state.speech.meaningPauseSkipWordIndex = (
      state.speech.pauseOnMeaningEnabled && activeSpeechWordHasSavedMeaning()
    )
      ? state.speech.wordIndex
      : null;
    syncSpeechMeaningPauseToggle();
  }

  async function setSpeechAudioEnabled(enabled) {
    const nextEnabled = Boolean(enabled);
    const available = speechSourceAudioAvailable();
    const wasPlaying = currentSessionIsSpeech() && state.speech.playing;

    if (nextEnabled && !available) {
      state.speech.audioEnabled = false;
      stopSpeechSourceAudioPlayback();
      syncSpeechAudioToggle();
      syncSpeechPunctuationToggle();
      syncSpeechMeaningPauseToggle();
      return;
    }

    if (state.speech.audioEnabled === nextEnabled) {
      syncSpeechAudioToggle();
      syncSpeechPunctuationToggle();
      syncSpeechMeaningPauseToggle();
      return;
    }

    if (wasPlaying) {
      stopSpeechSourceAudioPlayback({ invalidate: true });
    }

    state.speech.audioEnabled = nextEnabled;
    syncSpeechAudioToggle();
    syncSpeechPunctuationToggle();
    syncSpeechMeaningPauseToggle();
    syncSpeechPlayPauseButtonState();
    syncSpeechSpeedControl();

    if (!wasPlaying) {
      return;
    }

    if (nextEnabled) {
      try {
        await startSpeechSourceAudioPlayback();
      } catch (error) {
        handleSpeechSourceAudioPlaybackError(error);
      }
      return;
    }

    state.speechTickStartedAt = currentTimestamp();
    state.speechTickDurationMs = speechHighlightDelayMsForCurrentWord();
    syncSpeechPlaybackTimer();
    syncSpeechContinuousScroll();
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
      if (speechSourceAudioEnabled()) {
        syncSpeechSourceAudioPlaybackRate();
        return;
      }
      preserveActiveSpeechTickProgress(speechHighlightDelayMsForCurrentWord());
      syncSpeechPlaybackTimer();
      syncSpeechContinuousScroll();
    }
  }

  function adjustSpeechSpeed(delta) {
    setSpeechSpeed(state.speech.speed + delta);
    persistPlaybackSpeed(state.practiceSourceItem, state.speech.speed, { speech: true });
  }

  function clearSpeechHighlightTimer() {
    if (state.highlightTimer) {
      windowRef.clearTimeout(state.highlightTimer);
      windowRef.clearInterval(state.highlightTimer);
      state.highlightTimer = null;
    }
  }

  function syncSpeechPlaybackTimer() {
    if (speechSourceAudioEnabled()) {
      return;
    }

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

  function speechSourceAudioPlaybackRate() {
    return clampSpeechSpeed(state.speech.speed);
  }

  function syncSpeechSourceAudioPlaybackRate() {
    if (!state.audio) {
      return;
    }

    const rate = speechSourceAudioPlaybackRate();
    state.audio.defaultPlaybackRate = rate;
    state.audio.playbackRate = rate;
    syncSpeechVideo();
  }

  function handleSpeechSourceAudioPlaybackError(error) {
    if (!currentSessionIsSpeech()) {
      return;
    }

    stopSpeechSourceAudioPlayback();
    stopSpeechPlaybackUi();
    void stopSpeechTurnRecording({ persist: true });
    setPhase("Playback failed", error?.message || "Source audio playback failed.");
    setRecordingStatus("Could not play the source audio.");
    renderSpeechControls();
  }

  function applySpeechSourceAudioMetadataSeek(range, resumeWordIndex) {
    if (!state.audio || !range || !Number.isInteger(resumeWordIndex)) {
      return;
    }

    const targetTime = speechSourceAudioSeekTimeForWord(range, resumeWordIndex, state.audio.duration);
    if (targetTime === null) {
      return;
    }

    try {
      state.audio.currentTime = targetTime;
    } catch (_error) {
      // Some browsers reject seeks before media is fully ready.
    }
  }

  function syncSpeechSourceAudioHighlight(range) {
    if (!state.audio || !range) {
      return;
    }

    if (Array.isArray(range.wordTimings) && range.wordTimings.length) {
      const previousWordIndex = state.speech.wordIndex;
      const sourceAudioScroll = speechSourceAudioScrollProgress(speechWordCountForCurrent());
      if (!sourceAudioScroll) {
        return;
      }
      state.speech.wordIndex = sourceAudioScroll.wordIndex;
      applySpeechWordHighlight();

      if (state.speech.wordIndex !== previousWordIndex) {
        ensureSpeechContinuousScroll();
        setSpeechPracticePhase();
        updateProgress();
      }

      if (shouldPauseSpeechForSavedMeaning()) {
        pauseSpeechForSavedMeaningReview();
      }
      return;
    }

    const duration = state.audio.duration;
    const progress = Number.isFinite(duration) && duration > 0
      ? Math.max(0, Math.min(1, state.audio.currentTime / duration))
      : 0;
    const previousWordIndex = state.speech.wordIndex;
    applySpeechSourceAudioHighlight(range, progress);

    if (state.speech.wordIndex !== previousWordIndex) {
      ensureSpeechContinuousScroll();
      setSpeechPracticePhase();
      updateProgress();
    }

    if (shouldPauseSpeechForSavedMeaning()) {
      pauseSpeechForSavedMeaningReview();
    }
  }

  async function playSpeechSourceAudioRange(
    rangeIndex,
    requestId,
    { resumeWordIndex = null, preserveScroll = false } = {},
  ) {
    const ranges = speechSourceAudioRangesForCurrent();
    const range = ranges[rangeIndex];
    const audio = state.audio;

    if (!audio || !range || requestId !== state.speech.audioRequestId || !speechSourceAudioEnabled()) {
      return;
    }

    stopVoicePreview();
    clearAudioListeners();
    clearSpeechHighlightTimer();
    if (preserveScroll) {
      ensureSpeechContinuousScroll();
    } else {
      cancelSpeechScrollAnimation();
    }
    state.speech.audioSourceIndex = rangeIndex;
    state.speechTickStartedAt = currentTimestamp();
    state.speechTickDurationMs = 0;

    let initialSeekApplied = false;
    const resumeWordInRange = Number.isInteger(resumeWordIndex)
      && resumeWordIndex >= range.startWordIndex
      && resumeWordIndex < range.endWordIndex;
    let resumeSeekTime = resumeWordInRange
      ? speechSourceAudioSeekTimeForWord(range, resumeWordIndex)
      : null;
    let resumeSeekGuardUntil = resumeWordInRange ? currentTimestamp() + 1800 : 0;
    speechSourceAudioResumePending = () => resumeSeekGuardUntil > 0;
    let rangeCompletionHandled = false;
    const speechAudioIsCurrent = () => requestId === state.speech.audioRequestId
      && currentSessionIsSpeech()
      && state.speech.playing
      && speechSourceAudioEnabled();
    const applyResumeWordHighlight = () => {
      if (!resumeWordInRange) {
        return;
      }
      state.speech.wordIndex = resumeWordIndex;
      applySpeechWordHighlight();
    };
    const preserveResumeSeekHighlight = () => {
      if (!resumeWordInRange || !resumeSeekGuardUntil || currentTimestamp() > resumeSeekGuardUntil) {
        resumeSeekGuardUntil = 0;
        return false;
      }
      if (resumeSeekTime === null) {
        applyResumeWordHighlight();
        return true;
      }
      const currentTime = Math.max(0, Number(audio.currentTime) || 0);
      const targetTime = Math.max(0, Number(resumeSeekTime) || 0);
      if (Math.abs(currentTime - targetTime) <= SPEECH_SOURCE_AUDIO_RESUME_SEEK_TOLERANCE_SECONDS) {
        resumeSeekGuardUntil = 0;
        return false;
      }
      applySpeechSourceAudioMetadataSeek(range, resumeWordIndex);
      applyResumeWordHighlight();
      return true;
    };
    const applyInitialSeek = () => {
      if (initialSeekApplied || !speechAudioIsCurrent()) {
        return;
      }
      if (!Number.isFinite(audio.duration) || audio.duration <= 0) {
        return;
      }
      initialSeekApplied = true;
      // Untimed audio uses the same duration-based target for seeking and the
      // resume guard. Otherwise the guard holds the word until its timeout.
      if (resumeWordInRange) {
        resumeSeekTime = speechSourceAudioSeekTimeForWord(range, resumeWordIndex, audio.duration);
      }
      applySpeechSourceAudioMetadataSeek(range, resumeWordIndex);
      applyResumeWordHighlight();
      if (
        resumeSeekTime !== null
        && Math.abs((Number(audio.currentTime) || 0) - resumeSeekTime)
          <= SPEECH_SOURCE_AUDIO_RESUME_SEEK_TOLERANCE_SECONDS
      ) {
        resumeSeekGuardUntil = 0;
      }
    };
    const cleanup = () => {
      resumeSeekGuardUntil = 0;
      audio.removeEventListener("ended", onEnded);
      audio.removeEventListener("error", onError);
      audio.removeEventListener("loadedmetadata", onLoadedMetadata);
      audio.removeEventListener("durationchange", onLoadedMetadata);
      clearSpeechHighlightTimer();
      if (state.audioCleanup === cleanup) {
        state.audioCleanup = null;
      }
    };
    const completeRangePlayback = () => {
      if (rangeCompletionHandled) {
        return;
      }
      rangeCompletionHandled = true;
      cleanup();
      if (!speechAudioIsCurrent()) {
        return;
      }

      try {
        audio.pause();
      } catch (_error) {
        // Some media implementations can reject pause during source swaps.
      }

      applySpeechSourceAudioHighlight(range, 1);
      setSpeechPracticePhase();
      updateProgress();

      if (rangeIndex >= ranges.length - 1) {
        if (speechRecordingEnabled()) {
          void completeSpeechTakeAfterPlayback();
        } else {
          stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
        }
        return;
      }

      const nextRange = ranges[rangeIndex + 1];
      state.speech.audioSourceIndex = rangeIndex + 1;
      state.speech.wordIndex = nextRange.startWordIndex;
      applySpeechSourceAudioHighlight(nextRange, 0);
      scheduleSpeechSourceAudioScrollTransition(nextRange.startWordIndex);
      setSpeechPracticePhase();
      updateProgress();
      void playSpeechSourceAudioRange(rangeIndex + 1, requestId, {
        preserveScroll: true,
        resumeWordIndex: nextRange.startWordIndex,
      }).catch((error) => {
        handleSpeechSourceAudioPlaybackError(error);
      });
    };
    const onLoadedMetadata = () => {
      if (!speechAudioIsCurrent()) {
        return;
      }
      applyInitialSeek();
      if (preserveResumeSeekHighlight() || audio.seeking) {
        return;
      }
      syncSpeechSourceAudioHighlight(range);
    };
    const onEnded = () => {
      completeRangePlayback();
    };
    const onError = () => {
      cleanup();
      if (speechAudioIsCurrent()) {
        handleSpeechSourceAudioPlaybackError(new Error("Source audio playback failed."));
      }
    };

    audio.addEventListener("ended", onEnded, { once: true });
    audio.addEventListener("error", onError, { once: true });
    audio.addEventListener("loadedmetadata", onLoadedMetadata);
    audio.addEventListener("durationchange", onLoadedMetadata);
    state.audioCleanup = cleanup;
    const sourceChanged = !audioSourceMatches(audio, range.audioUrl);
    if (sourceChanged) {
      audio.src = range.audioUrl;
      audio.load();
    } else if (audio.error) {
      audio.load();
    }
    syncSpeechSourceAudioPlaybackRate();
    if (
      Array.isArray(range.wordTimings)
      && range.wordTimings.length
      && Number.isInteger(resumeWordIndex)
      && resumeWordIndex >= range.startWordIndex
      && resumeWordIndex < range.endWordIndex
    ) {
      state.speech.wordIndex = resumeWordIndex;
      applySpeechWordHighlight();
    } else {
      const initialProgress = Number.isInteger(resumeWordIndex)
        && resumeWordIndex >= range.startWordIndex
        && resumeWordIndex < range.endWordIndex
        ? Math.max(0, Math.min(1, (resumeWordIndex - range.startWordIndex) / range.wordCount))
        : 0;
      applySpeechSourceAudioHighlight(range, initialProgress);
    }
    if (preserveScroll) {
      ensureSpeechContinuousScroll();
    } else {
      centerSpeechFocusWord({ behavior: "smooth" });
    }
    setSpeechPracticePhase();
    updateProgress();
    state.highlightTimer = windowRef.setInterval(() => {
      if (!speechAudioIsCurrent()) {
        clearSpeechHighlightTimer();
        return;
      }
      applyInitialSeek();
      if (preserveResumeSeekHighlight() || audio.seeking) {
        return;
      }
      syncSpeechSourceAudioHighlight(range);
      if (speechSourceAudioReachedTranscriptEnd(range, audio.currentTime)) {
        completeRangePlayback();
      }
    }, 60);

    try {
      applyInitialSeek();
      await audio.play();
      if (speechAudioIsCurrent()) state.speech.keepSavedPlaybackProgress = false;
      applyInitialSeek();
    } catch (error) {
      if (!speechAudioIsCurrent()) {
        return;
      }
      cleanup();
      throw error;
    }
  }

  async function startSpeechSourceAudioPlayback({ restart = false } = {}) {
    const ranges = speechSourceAudioRangesForCurrent();
    if (!ranges.length || !speechSourceAudioAvailable()) {
      state.speech.audioEnabled = false;
      syncSpeechAudioToggle();
      syncSpeechPunctuationToggle();
      return;
    }

    const totalWords = speechWordCountForCurrent();
    if (restart || speechPlaybackCompleteForCurrent(totalWords) || state.speech.wordIndex < 0) {
      state.speech.wordIndex = 0;
      clearWordHighlightClasses();
    }

    const requestId = ++state.speech.audioRequestId;
    const pendingResumeWordIndex = !restart && Number.isInteger(state.speech.pendingResumeWordIndex)
      ? state.speech.pendingResumeWordIndex
      : null;
    state.speech.pendingResumeWordIndex = null;
    const resumeWordIndex = Math.max(
      0,
      Math.min(totalWords - 1, pendingResumeWordIndex ?? state.speech.wordIndex),
    );
    const rangeIndex = Math.max(0, speechSourceAudioRangeIndexForWord(resumeWordIndex, ranges));
    await playSpeechSourceAudioRange(rangeIndex, requestId, { resumeWordIndex });
  }

  function seekSpeechSourceAudioToWord(wordIndex) {
    if (!Number.isInteger(wordIndex) || wordIndex < 0) {
      return false;
    }
    state.speech.pendingResumeWordIndex = wordIndex;
    const ranges = speechSourceAudioRangesForCurrent();
    const rangeIndex = speechSourceAudioRangeIndexForWord(wordIndex, ranges);
    const range = ranges[rangeIndex];
    if (!state.audio || !range || !speechSourceAudioEnabled()) {
      return false;
    }
    if (!audioSourceMatches(state.audio, range.audioUrl)) {
      return false;
    }
    applySpeechSourceAudioMetadataSeek(range, wordIndex);
    state.speech.wordIndex = Math.max(
      range.startWordIndex,
      Math.min(range.endWordIndex - 1, wordIndex),
    );
    // Force-sync first so the highlight's own video sync sees the new time
    // and does not seek a second time.
    syncSpeechVideo({ forceSeek: true });
    applySpeechWordHighlight();
    ensureSpeechContinuousScroll();
    updateProgress();
    return true;
  }

  function moveSpeechCursorToWord(wordIndex, { persistProgress = true } = {}) {
    state.speechTickStartedAt = 0;
    // A successful seek already places the cursor (clamped to its audio range)
    // and syncs highlight, progress, and video; otherwise move the cursor here
    // and let the next Play load the right source from pendingResumeWordIndex.
    if (!seekSpeechSourceAudioToWord(wordIndex)) {
      state.speech.wordIndex = wordIndex;
      state.speech.pendingResumeWordIndex = wordIndex;
      syncSpeechVideo({ forceSeek: true });
      applySpeechWordHighlight();
      updateProgress();
    }
    syncSpeechPlayPauseButtonState();
    setSpeechPracticePhase();
    if (persistProgress) {
      void persistSpeechPlaybackProgress({ force: true });
    }
  }

  // Returns true when the key press belongs to word navigation (even if it is
  // blocked or already at a boundary), false when it should fall through.
  function moveSpeechCursorByWord(direction, { repeat = false } = {}) {
    if (!currentSessionIsSpeech() || state.speech.playing || speechPlaybackStarting
      || state.sessionRecordingMode || state.compareSourceAudioPlaying) {
      return false;
    }
    const totalWords = speechWordCountForCurrent();
    if (!totalWords || ![-1, 1].includes(direction)) {
      return false;
    }
    if (speechTakeFinalizing()) {
      setRecordingStatus("Finishing your speech recording…");
      return true;
    }
    if (speechWordNavigationBlocked()) {
      return true;
    }
    // -1 (reset) and totalWords (completed) sit just outside the text, so the
    // first step from either lands on the nearest word instead of jumping.
    const currentIndex = Math.max(-1, Math.min(totalWords, state.speech.wordIndex));
    const wordIndex = currentIndex + direction;
    if (wordIndex < 0 || wordIndex >= totalWords) {
      return true;
    }
    clearActiveVocabHelp();
    // Key-repeat saves progress once on keyup instead of on every step.
    moveSpeechCursorToWord(wordIndex, { persistProgress: !repeat });
    centerSpeechFocusWord({ behavior: "auto", force: true });
    return true;
  }

  function setSpeechPracticePhase() {
    const totalWords = speechWordCountForCurrent();
    const progress = speechWordProgressValueForCurrent(totalWords);
    const title = String(currentPracticeTitle() || "").trim();
    if (!totalWords) {
      setPhase(title || "Speech mode", "Paste a German text to begin.");
      return;
    }

    if (speechPlaybackCompleteForCurrent(totalWords)) {
      setPhase(title || "Speech complete");
      return;
    }

    if (state.speech.playing) {
      setPhase(title || "Speech mode");
      return;
    }

    if (progress > 0) {
      setPhase(title || "Speech paused");
      return;
    }

    setPhase(title || "Speech mode", title ? "" : "Press play to follow your text word by word.");
  }

  function resetSpeechPlaybackState({ resetSpeed = false } = {}) {
    cancelPendingSpeechPlaybackStart();
    clearSpeechHighlightTimer();
    stopSpeechSourceAudioPlayback();
    cancelSpeechScrollAnimation();
    flushSpeechStatsTime();
    state.speechTickStartedAt = 0;
    state.speechTickDurationMs = 0;
    state.speech.playing = false;
    setBrandLogoSpeaking(false);
    state.speech.finalizingTake = false;
    state.speech.wordIndex = -1;
    state.speech.pendingResumeWordIndex = null;
    state.speech.meaningPauseSkipWordIndex = null;
    syncSpeechPlayPauseButtonState();
    if (resetSpeed) {
      state.speech.speed = 1;
    }
    syncSpeechAudioToggle();
    syncSpeechPunctuationToggle();
    syncSpeechMeaningPauseToggle();
  }

  function stopSpeechPlaybackUi({ markComplete = false, focusBehavior = "auto", resetAudio = true } = {}) {
    cancelPendingSpeechPlaybackStart();
    clearSpeechHighlightTimer();
    stopSpeechSourceAudioPlayback({ resetAudio });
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
    void persistSpeechPlaybackProgress({ clear: markComplete, force: true });
  }

  async function pauseSpeechWordPlayback({ persistRecording = true, resetAudio = true } = {}) {
    if (!currentSessionIsSpeech()) {
      return;
    }

    if (speechTakeFinalizing()) {
      return;
    }

    stopSpeechPlaybackUi({ resetAudio });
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
    if (!currentSessionIsSpeech() || (!speechPlaybackStarting && !state.speech.playing && !speechRecordingActive())) {
      return;
    }

    void pauseSpeechWordPlayback();
  }

  async function completeSpeechTakeAfterPlayback() {
    if (!currentSessionIsSpeech() || speechTakeFinalizing()) {
      return false;
    }

    const loopId = state.activeLoopId;
    state.speech.finalizingTake = true;
    stopSpeechPlaybackUi({ markComplete: true, focusBehavior: "smooth" });
    setPhase("Finishing speech recording", "Preparing it for review.");
    setRecordingStatus("Finishing your speech recording…");

    let finalized = false;

    try {
      finalized = await finalizeSpeechTake();
      return finalized;
    } finally {
      if (loopId === state.activeLoopId) {
        state.speech.finalizingTake = false;
        if (!finalized) {
          if (state.statusRecording === "Finishing your speech recording…") {
            setRecordingStatus(speechRecordingStatusText());
          }
          setSpeechPracticePhase();
        }
        renderSpeechControls();
      }
    }
  }

  function advanceSpeechWordPlayback() {
    if (!currentSessionIsSpeech()) {
      resetSpeechPlaybackState();
      return;
    }

    if (speechSourceAudioEnabled()) {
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

    if (shouldPauseSpeechForSavedMeaning()) {
      pauseSpeechForSavedMeaningReview();
    }
  }

  async function startSpeechWordPlayback({ restart = false } = {}) {
    if (!currentSessionIsSpeech()) {
      return;
    }

    if (speechTakeFinalizing()) {
      setRecordingStatus("Finishing your speech recording…");
      return;
    }

    if (speechPlaybackStarting) {
      return;
    }

    const totalWords = speechWordCountForCurrent();
    if (!totalWords) {
      setSpeechPracticePhase();
      updateProgress();
      return;
    }

    const restartingTake = restart || speechPlaybackCompleteForCurrent(totalWords) || state.speech.wordIndex < 0;

    if (restartingTake) {
      state.speech.meaningPauseSkipWordIndex = null;
    } else if (state.speech.pauseOnMeaningEnabled && activeSpeechWordHasSavedMeaning()) {
      state.speech.meaningPauseSkipWordIndex = state.speech.wordIndex;
    }

    if (restart || speechPlaybackCompleteForCurrent(totalWords)) {
      state.speech.wordIndex = -1;
      clearWordHighlightClasses();
    }

    clearActiveVocabHelp();
    const startId = ++speechPlaybackStartId;
    const startIsCurrent = () => startId === speechPlaybackStartId && currentSessionIsSpeech();
    speechPlaybackStarting = true;
    try {
      // Recording setup checks startIsCurrent before creating a recorder, so a
      // cancelled start never leaves one running.
      await startSpeechTurnRecording({ restartTake: restartingTake, shouldStart: startIsCurrent });
    } finally {
      if (startId === speechPlaybackStartId) {
        speechPlaybackStarting = false;
      }
    }
    if (!startIsCurrent()) {
      return;
    }
    state.speech.playing = true;
    setBrandLogoSpeaking(true);
    state.speechTickStartedAt = currentTimestamp();
    state.speechTickDurationMs = 0;
    startSpeechStatsTimer();
    syncSpeechPlayPauseButtonState();
    syncSpeechAudioToggle();
    syncSpeechPunctuationToggle();
    syncSpeechMeaningPauseToggle();
    syncSpeechRecordingPreview();
    setSessionStatus("running");

    if (speechSourceAudioEnabled()) {
      try {
        await startSpeechSourceAudioPlayback({ restart: restartingTake });
      } catch (error) {
        handleSpeechSourceAudioPlaybackError(error);
      }
      return;
    }

    state.speech.keepSavedPlaybackProgress = false;
    state.speech.pendingResumeWordIndex = null;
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
      setRecordingStatus("Finishing your speech recording…");
      return;
    }

    cancelPendingSpeechPlaybackStart();
    flushSpeechStatsTime();
    await stopSpeechTurnRecording({ persist: false });
    clearSpeechRecordingDraft();
    clearSpeechHighlightTimer();
    stopSpeechSourceAudioPlayback();
    cancelSpeechScrollAnimation();
    state.speech.playing = false;
    setBrandLogoSpeaking(false);
    state.speechTickStartedAt = 0;
    state.speechTickDurationMs = 0;
    state.speech.wordIndex = -1;
    state.speech.meaningPauseSkipWordIndex = null;
    clearWordHighlightClasses();
    syncSpeechPlayPauseButtonState();
    syncSpeechAudioToggle();
    syncSpeechPunctuationToggle();
    syncSpeechMeaningPauseToggle();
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
    syncSpeechVideo();
    if (!isHTMLButtonElement(speechPlayPauseButton)) {
      return;
    }

    syncSpeechAudioToggle();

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
    const actionTarget = speechSourceAudioEnabled() ? "speech audio" : "speech highlight";
    const actionLabel = unavailable
      ? `${actionTarget[0].toUpperCase()}${actionTarget.slice(1)} unavailable during recording playback`
      : (state.speech.playing
        ? `Pause ${actionTarget}`
        : (completed ? `Play ${actionTarget} again` : (progress > 0 ? `Resume ${actionTarget}` : `Play ${actionTarget}`)));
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
    let actionKind = "end";
    if (speechTakeFinalizing()) {
      actionLabel = "Finishing speech recording";
    } else if (!speechRecordingEnabled() || speechRecordingReviewReady()) {
      actionLabel = "Reset speech";
      actionKind = "reset";
    }

    endSpeechButton.hidden = !currentSessionIsSpeech();
    endSpeechButton.disabled = !hasScript || controlsBusy;
    endSpeechButton.dataset.action = actionKind;
    endSpeechButton.setAttribute("aria-label", actionLabel);
    endSpeechButton.title = actionLabel;
  }

  function syncSpeechTransportControls() {
    syncSpeechPlayPauseButtonState();
    syncSpeechAudioToggle();
    syncEndSpeechButton();
  }

  function bindEvents() {
    if (state.audio?.addEventListener) {
      for (const event of ["playing", "pause", "waiting", "seeking", "seeked", "ended", "ratechange"]) {
        state.audio.addEventListener(event, () => syncSpeechVideo());
      }
    }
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
    if (isHTMLButtonElement(speechMeaningPauseToggleButton)) {
      speechMeaningPauseToggleButton.addEventListener("click", () => {
        setSpeechMeaningPauseEnabled(!state.speech.pauseOnMeaningEnabled);
      });
    }
    if (isHTMLButtonElement(speechAudioToggleButton)) {
      speechAudioToggleButton.addEventListener("click", async () => {
        if (!speechSourceAudioAvailable()) {
          await handleSpeechSourceAudioUnavailable();
          return;
        }
        await setSpeechAudioEnabled(!state.speech.audioEnabled);
      });
    }
    if (isHTMLButtonElement(speechPlayPauseButton)) {
      speechPlayPauseButton.addEventListener("click", async () => {
        await handleSpeechPlayPauseAction();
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
    moveSpeechCursorByWord,
    moveSpeechCursorToWord,
    speechPlaybackStarting: () => speechPlaybackStarting,
    pauseSpeechPlaybackForBackground,
    pauseSpeechWordPlayback,
    resetSpeechPlaybackState,
    resetSpeechScrollPosition,
    setSpeechAutoscrollEnabled,
    setSpeechAudioEnabled,
    setSpeechMeaningPauseEnabled,
    setSpeechPunctuationPausesEnabled,
    setSpeechSpeed,
    setSpeechPracticePhase,
    seekSpeechSourceAudioToWord,
    speechSourceAudioAvailable,
    speechSourceLineEnglish,
    speechVideoPlaybackSnapshot,
    speechAutoscrollEnabled,
    speechHighlightIntervalMs: speechHighlightIntervalMsForCurrent,
    speechPlaybackComplete: speechPlaybackCompleteForCurrent,
    speechWordCount: speechWordCountForCurrent,
    speechWordElements,
    speechWordProgressValue: speechWordProgressValueForCurrent,
    startSpeechWordPlayback,
    stopSpeechPlaybackUi,
    syncSpeechAutoscrollToggle,
    syncSpeechAudioToggle,
    syncSpeechContinuousScroll,
    syncEndSpeechButton,
    syncSpeechPlaybackTimer,
    syncSpeechPlayPauseButtonState,
    syncSpeechMeaningPauseToggle,
    syncSpeechPunctuationToggle,
    syncSpeechScrollPadding,
    syncSpeechSpeedControl,
    syncSpeechTransportControls,
    resetSpeechWordPlayback,
  };
}
