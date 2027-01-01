import { uiText } from "../i18n/text.js";
import { SPEECH_CHECKPOINTS_STORAGE_KEY } from "../preferences.js";
import { animateFeedback, popIcon } from "../motion.js";

const SPEECH_CHECKPOINT_LINE_TOLERANCE_PX = 2;

export function normalizeSpeechCheckpoints(value) {
  let parsed = value;
  if (typeof value === "string") {
    try {
      parsed = JSON.parse(value);
    } catch (_error) {
      return {};
    }
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    return {};
  }

  const checkpoints = {};
  for (const [slug, entry] of Object.entries(parsed)) {
    const wordIndex = Number(entry?.word_index);
    const totalWords = Number(entry?.total_words);
    if (
      !slug
      || !Number.isInteger(wordIndex)
      || !Number.isInteger(totalWords)
      || wordIndex < 0
      || wordIndex >= totalWords
    ) {
      continue;
    }
    checkpoints[slug] = {
      word_index: wordIndex,
      total_words: totalWords,
      updated_at: String(entry?.updated_at || ""),
    };
  }
  return checkpoints;
}

export function readSpeechCheckpoint(checkpoints, slug, totalWords) {
  const entry = normalizeSpeechCheckpoints(checkpoints)[slug];
  if (!entry || entry.total_words !== totalWords) {
    return null;
  }
  return entry.word_index;
}

export function writeSpeechCheckpoint(checkpoints, slug, wordIndex, totalWords, updatedAt = "") {
  const next = normalizeSpeechCheckpoints(checkpoints);
  if (!slug) {
    return next;
  }
  if (!Number.isInteger(wordIndex) || wordIndex < 0 || wordIndex >= totalWords) {
    delete next[slug];
    return next;
  }
  next[slug] = { word_index: wordIndex, total_words: totalWords, updated_at: updatedAt };
  return next;
}

// Returns the first word on the visual line under `y`, given word boxes in
// document order. `boxAt(index)` returns `{ top, bottom }` of the word's first
// line box in the same coordinate space as `y`.
export function lineStartWordIndex(count, boxAt, y, tolerance = SPEECH_CHECKPOINT_LINE_TOLERANCE_PX) {
  if (!count || !Number.isFinite(y)) {
    return -1;
  }

  let lower = 0;
  let upper = count - 1;
  let lineWord = -1;
  while (lower <= upper) {
    const middle = Math.floor((lower + upper) / 2);
    if (boxAt(middle).bottom >= y) {
      lineWord = middle;
      upper = middle - 1;
    } else {
      lower = middle + 1;
    }
  }
  if (lineWord < 0) {
    return -1;
  }

  return lineStartForWord(lineWord, boxAt, tolerance);
}

export function lineStartForWord(wordIndex, boxAt, tolerance = SPEECH_CHECKPOINT_LINE_TOLERANCE_PX) {
  const lineTop = boxAt(wordIndex).top;
  let lower = 0;
  let upper = wordIndex;
  while (lower < upper) {
    const middle = Math.floor((lower + upper) / 2);
    if (boxAt(middle).top >= lineTop - tolerance) {
      upper = middle;
    } else {
      lower = middle + 1;
    }
  }
  return lower;
}

export function createSpeechCheckpointController({
  refs = {},
  callbacks = {},
  windowRef = window,
} = {}) {
  const { sentenceCard, speechCheckpointButton } = refs;
  const {
    currentCheckpointSlug = () => "",
    currentSessionIsSpeech = () => false,
    jumpToWord = async () => {},
    speechWordCount = () => 0,
    speechWordElements = () => [],
    announce = () => {},
  } = callbacks;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  let gutter = null;
  let checkpointDot = null;
  let hoverDot = null;
  let resizeObserver = null;
  let observedCopy = null;
  let positionFrame = null;

  function isHTMLElement(value) {
    return typeof HTMLElementClass === "function" && value instanceof HTMLElementClass;
  }

  function storedCheckpoints() {
    try {
      return normalizeSpeechCheckpoints(windowRef.localStorage.getItem(SPEECH_CHECKPOINTS_STORAGE_KEY));
    } catch (_error) {
      return {};
    }
  }

  function persistCheckpoints(checkpoints) {
    try {
      windowRef.localStorage.setItem(SPEECH_CHECKPOINTS_STORAGE_KEY, JSON.stringify(checkpoints));
    } catch (_error) {
      // Ignore storage failures; the checkpoint just won't survive a reload.
    }
  }

  function speechCopy() {
    if (!isHTMLElement(sentenceCard)) {
      return null;
    }
    const copy = sentenceCard.querySelector(".sentence-card-copy");
    return isHTMLElement(copy) ? copy : null;
  }

  function available() {
    return Boolean(
      currentSessionIsSpeech()
      && currentCheckpointSlug()
      && speechWordCount() > 0
      && speechCopy()
      && !sentenceCard.classList.contains("muted"),
    );
  }

  function checkpointWordIndex() {
    if (!available()) {
      return null;
    }
    return readSpeechCheckpoint(storedCheckpoints(), currentCheckpointSlug(), speechWordCount());
  }

  // Copy-relative geometry in unzoomed CSS pixels, so it matches `top` styles
  // even when the app shell is scaled.
  function geometry(copy) {
    const copyRect = copy.getBoundingClientRect();
    const scale = copy.offsetHeight > 0 ? (copyRect.height / copy.offsetHeight) || 1 : 1;
    return { copyRect, scale };
  }

  function wordBox(word, { copyRect, scale }) {
    const rect = word.getClientRects()[0] || word.getBoundingClientRect();
    return {
      top: (rect.top - copyRect.top) / scale,
      bottom: (rect.bottom - copyRect.top) / scale,
    };
  }

  function boxReader(words, frame) {
    const cache = new Map();
    return (index) => {
      if (!cache.has(index)) {
        cache.set(index, wordBox(words[index], frame));
      }
      return cache.get(index);
    };
  }

  function placeDot(dot, box) {
    const center = (box.top + box.bottom) / 2;
    dot.style.top = `${center}px`;
    dot.hidden = false;
  }

  function hideHover() {
    if (hoverDot) {
      hoverDot.hidden = true;
      delete hoverDot.dataset.wordIndex;
    }
  }

  function syncButton(wordIndex = checkpointWordIndex()) {
    if (!isHTMLElement(speechCheckpointButton)) {
      return;
    }
    const hasCheckpoint = wordIndex !== null;
    speechCheckpointButton.disabled = !hasCheckpoint;
    speechCheckpointButton.title = hasCheckpoint
      ? "Go to checkpoint"
      : "No checkpoint set (click left of a line, or press C)";
  }

  function positionCheckpointDot(wordIndex = checkpointWordIndex()) {
    const copy = speechCopy();
    const words = speechWordElements();
    if (!checkpointDot || !copy || wordIndex === null || !words[wordIndex]) {
      if (checkpointDot) {
        checkpointDot.hidden = true;
      }
      return;
    }
    placeDot(checkpointDot, wordBox(words[wordIndex], geometry(copy)));
  }

  // Reading word geometry forces layout of the whole text, so positioning
  // after a render waits for the browser's own layout pass.
  function schedulePositionCheckpointDot() {
    if (positionFrame !== null) {
      return;
    }
    positionFrame = windowRef.requestAnimationFrame(() => {
      positionFrame = null;
      positionCheckpointDot();
    });
  }

  function observeCopy(copy) {
    if (observedCopy === copy || typeof windowRef.ResizeObserver !== "function") {
      return;
    }
    resizeObserver?.disconnect();
    resizeObserver = new windowRef.ResizeObserver(() => {
      positionCheckpointDot();
      hideHover();
    });
    resizeObserver.observe(copy);
    observedCopy = copy;
  }

  function lineWordIndexForPointer(event) {
    const copy = speechCopy();
    const words = speechWordElements();
    if (!copy || !words.length) {
      return -1;
    }
    const frame = geometry(copy);
    const y = (event.clientY - frame.copyRect.top) / frame.scale;
    return lineStartWordIndex(words.length, boxReader(words, frame), y);
  }

  function handlePointerMove(event) {
    if (!hoverDot) {
      return;
    }
    const lineWord = lineWordIndexForPointer(event);
    const copy = speechCopy();
    const words = speechWordElements();
    if (lineWord < 0 || !copy || lineWord === checkpointWordIndex()) {
      hideHover();
      return;
    }
    placeDot(hoverDot, wordBox(words[lineWord], geometry(copy)));
    hoverDot.dataset.wordIndex = String(lineWord);
  }

  function handleGutterClick(event) {
    event.preventDefault();
    event.stopPropagation();
    if (event.target instanceof windowRef.Element && event.target.closest(".speech-checkpoint-dot.is-set")) {
      if (clear()) announce("Checkpoint removed");
      return;
    }
    const lineWord = lineWordIndexForPointer(event);
    if (lineWord >= 0) {
      if (setAt(lineWord)) announce("Checkpoint set");
    }
  }

  function render() {
    const copy = speechCopy();
    if (!copy || !available()) {
      gutter?.remove();
      syncButton(null);
      return;
    }

    if (!gutter) {
      gutter = windowRef.document.createElement("div");
      gutter.className = "speech-checkpoint-gutter";
      gutter.setAttribute("aria-hidden", "true");
      gutter.title = uiText("Click to set a checkpoint");
      hoverDot = windowRef.document.createElement("span");
      hoverDot.className = "speech-checkpoint-dot is-hover";
      hoverDot.hidden = true;
      checkpointDot = windowRef.document.createElement("span");
      checkpointDot.className = "speech-checkpoint-dot is-set";
      checkpointDot.title = uiText("Remove checkpoint");
      checkpointDot.hidden = true;
      gutter.append(hoverDot, checkpointDot);
      gutter.addEventListener("pointermove", handlePointerMove);
      gutter.addEventListener("pointerleave", hideHover);
      gutter.addEventListener("click", handleGutterClick);
    }
    if (gutter.parentElement !== copy) {
      copy.prepend(gutter);
    }
    hideHover();
    observeCopy(copy);
    schedulePositionCheckpointDot();
    syncButton();
  }

  function setAt(wordIndex) {
    const slug = currentCheckpointSlug();
    const totalWords = speechWordCount();
    if (!available() || !Number.isInteger(wordIndex)) {
      return false;
    }
    persistCheckpoints(writeSpeechCheckpoint(
      storedCheckpoints(),
      slug,
      wordIndex,
      totalWords,
      new Date().toISOString(),
    ));
    hideHover();
    positionCheckpointDot(wordIndex);
    popIcon(checkpointDot);
    syncButton(wordIndex);
    return true;
  }

  function clear() {
    const slug = currentCheckpointSlug();
    if (!slug) {
      return false;
    }
    persistCheckpoints(writeSpeechCheckpoint(storedCheckpoints(), slug, -1, 0));
    positionCheckpointDot(null);
    syncButton(null);
    return true;
  }

  // Toggles the checkpoint on the visual line holding `wordIndex` (the C key).
  function toggleAtLineOfWord(wordIndex) {
    const copy = speechCopy();
    const words = speechWordElements();
    const word = Number.isInteger(wordIndex) ? words[wordIndex] : null;
    // A word without layout boxes (the text is hidden) has no line to put the checkpoint on.
    if (!available() || !copy || !word || !word.getClientRects().length) {
      return false;
    }
    const lineWord = lineStartForWord(wordIndex, boxReader(words, geometry(copy)));
    if (lineWord === checkpointWordIndex()) {
      if (clear()) announce("Checkpoint removed");
    } else {
      if (setAt(lineWord)) announce("Checkpoint set");
    }
    return true;
  }

  async function goTo() {
    const wordIndex = checkpointWordIndex();
    if (wordIndex === null) {
      return false;
    }
    await jumpToWord(wordIndex);
    highlightLine(wordIndex);
    return true;
  }

  function highlightLine(wordIndex) {
    const copy = speechCopy();
    const words = speechWordElements();
    if (!copy || !words[wordIndex]?.getClientRects().length) return;
    const boxAt = boxReader(words, geometry(copy));
    const top = boxAt(wordIndex).top;
    for (let i = lineStartForWord(wordIndex, boxAt); i < words.length; i++) {
      if (boxAt(i).top > top + SPEECH_CHECKPOINT_LINE_TOLERANCE_PX) break;
      animateFeedback(words[i], [
        { backgroundColor: "rgba(255, 170, 72, 0.42)", offset: 0.45 },
        { backgroundColor: "transparent" },
      ], 950);
    }
  }

  function bindEvents() {
    if (isHTMLElement(speechCheckpointButton)) {
      speechCheckpointButton.addEventListener("click", () => {
        void goTo();
      });
    }
  }

  return {
    bindEvents,
    checkpointWordIndex,
    clear,
    goTo,
    render,
    setAt,
    toggleAtLineOfWord,
  };
}
