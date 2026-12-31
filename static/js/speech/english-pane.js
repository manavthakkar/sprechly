import {
  persistBooleanPreference,
  SPEECH_ENGLISH_VISIBLE_STORAGE_KEY,
  storedBooleanPreference,
} from "../preferences.js";
import { AI_SETUP, aiUsageText, keyBiller } from "../chatgpt.js";
import { uiIsGerman } from "../i18n/language.js";
import { itemIsTimedTranscriptImport } from "../library/source-kind.js";

const PROGRESS_POLL_MS = 800;
const PEEK_HOLD_MS = 350;
const FIT_MIN_SCALE = 0.6;
const FIT_STEP = 0.05;
const NO_API_KEY_LABEL = `${AI_SETUP} to translate to English`;

function translatingLabel({ current = 0, total = 0 } = {}) {
  return total > 0 ? `Translating to English… ${current} / ${total}` : "Translating to English…";
}

export function englishSnippetsForItem(item) {
  const lines = Array.isArray(item?.lines) ? item.lines : [];
  const snippets = lines.length === 1 && Array.isArray(lines[0]?.english_snippets)
    ? lines[0].english_snippets
    : [];
  return snippets
    .map((snippet) => {
      const start = Math.max(0, Number(snippet?.start) || 0);
      return {
        start,
        end: Math.max(start, Number(snippet?.end) || start),
        text: String(snippet?.text || "").trim(),
      };
    })
    .filter((snippet) => snippet.text)
    .sort((left, right) => left.start - right.start);
}

// Last snippet starting at or before the time; -1 before the first one.
export function englishSnippetIndexAtTime(snippets, time) {
  if (!Array.isArray(snippets) || !snippets.length || !Number.isFinite(time)) {
    return -1;
  }
  let low = 0;
  let high = snippets.length - 1;
  let found = -1;
  while (low <= high) {
    const middle = Math.floor((low + high) / 2);
    if (snippets[middle].start <= time) {
      found = middle;
      low = middle + 1;
    } else {
      high = middle - 1;
    }
  }
  return found;
}

export function wordTimingStartsForItem(item) {
  const lines = Array.isArray(item?.lines) ? item.lines : [];
  const timings = lines.length === 1 && Array.isArray(lines[0]?.word_timings) ? lines[0].word_timings : [];
  const starts = [];
  for (const timing of timings) {
    const wordIndex = Number(timing?.word_index);
    const start = Number(timing?.start);
    if (Number.isInteger(wordIndex) && wordIndex >= 0 && Number.isFinite(start)) {
      starts[wordIndex] = start;
    }
  }
  return starts;
}

export function createSpeechEnglishPaneController({ refs = {}, callbacks = {}, windowRef = window } = {}) {
  const {
    speechEnglishPane: pane,
    speechEnglishCard: card,
    speechEnglishToggleButton: toggleButton,
    englishTranslationDialog: dialog,
    englishTranslationDialogText: dialogText,
    confirmEnglishTranslationButton: confirmButton,
    cancelEnglishTranslationButton: cancelButton,
  } = refs;
  const practiceTextPanel = refs.practiceTextPanel || pane?.parentElement || null;
  const {
    currentSessionIsSpeech = () => false,
    currentItem = () => null,
    speechWordIndex = () => -1,
    // Word ranges of the text's lines with their saved English: [{ startWordIndex, endWordIndex, text }].
    speechLineEnglish = () => [],
    apiKeyPresent = () => false,
    aiProvider = () => "chatgpt",
    translateEnglish = async () => null,
    getProgress = async () => null,
    onItemUpdated = () => {},
    onLayoutChange = () => {},
    // Runs the change when the learner shows or hides the English, and may animate it.
    slideLayout = (change) => change(),
  } = callbacks;
  let visible = storedBooleanPreference(SPEECH_ENGLISH_VISIBLE_STORAGE_KEY, true);
  let peek = null;
  let renderedSignature = "";
  let renderedSnippets = [];
  // Set while the pane shows a multi-line text's saved line English instead of timed snippets.
  let renderedLines = null;
  let snippetElement = null;
  let wordStarts = [];
  let activeIndex = -1;
  let split = false;
  // Only one translation runs at a time: { slug, current, total }.
  let translating = null;
  let progressTimer = null;
  let pendingConfirm = null;
  const translateErrors = new Map();

  function importedItem() {
    const item = currentItem();
    return !uiIsGerman() && currentSessionIsSpeech() && itemIsTimedTranscriptImport(item) ? item : null;
  }

  // A text (such as a grammar explainer) whose lines already have English, as in Repeat mode, with
  // at least two lines or sentences to step through. Its English is only shown or hidden, never translated.
  function lineEnglishRanges() {
    const ranges = speechLineEnglish();
    if (!Array.isArray(ranges) || ranges.length < 2) {
      return [];
    }
    const normalized = ranges.map((range) => ({
      startWordIndex: Math.max(0, Math.trunc(Number(range?.startWordIndex) || 0)),
      endWordIndex: Math.max(0, Math.trunc(Number(range?.endWordIndex) || 0)),
      text: String(range?.text || "").trim(),
    }));
    return normalized.some((range) => range.text) ? normalized : [];
  }

  function lineEnglishItem() {
    const item = currentItem();
    if (!item || !currentSessionIsSpeech() || itemIsTimedTranscriptImport(item)) {
      return null;
    }
    return lineEnglishRanges().length ? item : null;
  }

  function englishItem() {
    return importedItem() || lineEnglishItem();
  }

  function hasSavedEnglish(item) {
    if (!item) {
      return false;
    }
    return itemIsTimedTranscriptImport(item)
      ? englishSnippetsForItem(item).length > 0
      : lineEnglishRanges().length > 0;
  }

  function itemSlug(item) {
    return String(item?.slug || "").trim();
  }

  function translatingItem(item) {
    return Boolean(translating && item && translating.slug === itemSlug(item));
  }

  function syncToggleButton(item) {
    if (!toggleButton) {
      return;
    }
    if (card) {
      card.hidden = !item;
    }
    toggleButton.hidden = !item;
    if (!item) {
      toggleButton.disabled = true;
      toggleButton.removeAttribute("aria-keyshortcuts");
      return;
    }
    const hasEnglish = hasSavedEnglish(item);
    let label;
    let disabled = false;
    if (translatingItem(item)) {
      label = translatingLabel(translating);
      disabled = true;
    } else if (hasEnglish) {
      label = visible ? "Hide English text (E)" : "Show English text (E)";
    } else if (!apiKeyPresent()) {
      label = NO_API_KEY_LABEL;
      disabled = true;
    } else {
      const error = translateErrors.get(itemSlug(item));
      const biller = keyBiller(aiProvider());
      const provider = biller ? `${biller} (paid API key)` : "ChatGPT";
      label = error ? `${error} Click to try again.` : `Translate to English with ${provider}`;
      // A running translation of another text blocks starting a second one.
      disabled = Boolean(translating);
    }
    toggleButton.textContent = hasEnglish && visible ? "On" : "Off";
    toggleButton.disabled = disabled;
    // E only shows or hides saved English, so it is not announced for the translate action.
    if (hasEnglish && !translatingItem(item)) {
      toggleButton.setAttribute("aria-keyshortcuts", "E");
    } else {
      toggleButton.removeAttribute("aria-keyshortcuts");
    }
    toggleButton.setAttribute("aria-pressed", hasEnglish && visible ? "true" : "false");
    toggleButton.setAttribute("aria-label", label);
    toggleButton.title = label;
  }

  function snippetSignature(item, snippets) {
    const last = snippets[snippets.length - 1];
    return `${itemSlug(item)}:${snippets.length}:${last?.start ?? ""}:${last?.text ?? ""}`;
  }

  // Only the current sentence is shown, so the English never scrolls.
  function lineSignature(item, lines) {
    // Every range takes part, so an edit anywhere in the text rebuilds the pane.
    const ranges = lines.map((line) => `${line.startWordIndex}-${line.endWordIndex}:${line.text}`).join("\n");
    return `lines:${itemSlug(item)}:${ranges}`;
  }

  function createSnippetElement() {
    activeIndex = -1;
    snippetElement = windowRef.document.createElement("p");
    snippetElement.className = "speech-english-snippet";
    pane.replaceChildren(snippetElement);
  }

  function buildLines(item, lines) {
    renderedSignature = lineSignature(item, lines);
    renderedLines = lines;
    renderedSnippets = [];
    wordStarts = [];
    createSnippetElement();
  }

  function buildSnippets(item, snippets) {
    renderedSignature = snippetSignature(item, snippets);
    renderedLines = null;
    renderedSnippets = snippets;
    wordStarts = wordTimingStartsForItem(item);
    createSnippetElement();
  }

  function showProgress() {
    renderedSignature = "";
    renderedLines = null;
    renderedSnippets = [];
    activeIndex = -1;
    snippetElement = null;
    const message = windowRef.document.createElement("p");
    message.className = "speech-english-snippet speech-english-progress";
    message.textContent = translatingLabel(translating);
    pane.replaceChildren(message);
  }

  function setSplit(enabled) {
    if (split === enabled) {
      return;
    }
    split = enabled;
    practiceTextPanel?.classList.toggle("speech-english-split", enabled);
    onLayoutChange();
  }

  function render() {
    const item = englishItem();
    if (peek && (!item || peek.slug !== itemSlug(item))) {
      visible = peek.previous;
      peek = null;
    }
    syncToggleButton(item);
    const lines = item && !itemIsTimedTranscriptImport(item) ? lineEnglishRanges() : null;
    const snippets = item && !lines ? englishSnippetsForItem(item) : [];
    const progressShown = Boolean(pane && !lines && translatingItem(item));
    const show = progressShown || Boolean(pane && item && visible && (lines ? lines.length : snippets.length));
    if (pane) {
      pane.hidden = !show;
    }
    setSplit(show);
    if (!show) {
      return;
    }
    if (progressShown) {
      showProgress();
      return;
    }
    if (lines) {
      if (renderedSignature !== lineSignature(item, lines)) {
        buildLines(item, lines);
        sync({ force: true });
        return;
      }
      sync();
      return;
    }
    if (renderedSignature !== snippetSignature(item, snippets)) {
      buildSnippets(item, snippets);
      sync({ force: true });
      return;
    }
    wordStarts = wordTimingStartsForItem(item);
    sync();
  }

  function timeForWord(wordIndex) {
    if (!wordStarts.length) {
      return Number.NaN;
    }
    const index = Math.max(0, Math.min(wordStarts.length - 1, Math.trunc(Number(wordIndex) || 0)));
    for (let candidate = index; candidate >= 0; candidate -= 1) {
      if (Number.isFinite(wordStarts[candidate])) {
        return wordStarts[candidate];
      }
    }
    return Number.NaN;
  }

  // Cheap enough for every word change: it only touches the DOM when the sentence changes.
  // Before playback reaches the first word it shows the first sentence.
  function sync({ force = false } = {}) {
    if (!split || !pane || pane.hidden || !snippetElement) {
      return;
    }
    const wordIndex = Number(speechWordIndex());
    if (renderedLines) {
      syncLine(wordIndex, force);
      return;
    }
    let nextIndex = 0;
    if (wordIndex >= 0) {
      const time = timeForWord(wordIndex);
      // A word before the first sentence or past its sentence's last word belongs to a stretch
      // without English (noise, or a sentence left untranslated), so the pane goes blank.
      nextIndex = englishSnippetIndexAtTime(renderedSnippets, time);
      if (nextIndex >= 0 && time > renderedSnippets[nextIndex].end) {
        nextIndex = -1;
      }
    }
    if (nextIndex === activeIndex && !force) {
      return;
    }
    activeIndex = nextIndex;
    snippetElement.dataset.index = String(activeIndex);
    snippetElement.textContent = renderedSnippets[activeIndex]?.text || "";
    fitSnippet();
  }

  // Before playback starts it shows the first line, and after the last word the last line.
  function syncLine(wordIndex, force) {
    const lines = renderedLines;
    const position = Number.isFinite(wordIndex) && wordIndex >= 0 ? Math.trunc(wordIndex) : 0;
    let nextIndex = lines.findIndex((line) => position >= line.startWordIndex && position < line.endWordIndex);
    if (nextIndex < 0) {
      nextIndex = position >= (lines[lines.length - 1]?.endWordIndex ?? 0) ? lines.length - 1 : 0;
    }
    if (nextIndex === activeIndex && !force) {
      return;
    }
    activeIndex = nextIndex;
    snippetElement.dataset.index = String(activeIndex);
    snippetElement.textContent = lines[activeIndex]?.text || "";
    fitSnippet();
  }

  // Shrinks a long sentence until it fits the fixed pane. English that still does not fit at the
  // smallest size (a long line that could not be split into sentences) can be scrolled instead.
  function fitSnippet() {
    if (!snippetElement || !pane || pane.hidden) {
      return;
    }
    let scale = 1;
    snippetElement.style.fontSize = "";
    pane.classList.remove("is-scrollable");
    pane.scrollTop = 0;
    while (pane.scrollHeight > pane.clientHeight + 1 && scale > FIT_MIN_SCALE) {
      scale = Math.max(FIT_MIN_SCALE, scale - FIT_STEP);
      snippetElement.style.fontSize = `${scale.toFixed(2)}em`;
    }
    pane.classList.toggle("is-scrollable", pane.scrollHeight > pane.clientHeight + 1);
  }

  function confirmationText(item) {
    const words = Math.max(0, Math.trunc(Number(item?.word_count) || 0));
    const size = words ? `This text has ${words.toLocaleString("en")} words. ` : "";
    return `${size}Sprechly will translate the text sentence by sentence and save the English translation. `
      + aiUsageText(aiProvider());
  }

  function settleConfirmation(confirmed) {
    const resolve = pendingConfirm;
    pendingConfirm = null;
    if (dialog?.open) {
      dialog.close();
    }
    resolve?.(confirmed);
  }

  function confirmTranslation(item) {
    const text = confirmationText(item);
    if (!dialog || typeof dialog.showModal !== "function") {
      return Promise.resolve(Boolean(windowRef.confirm?.(`Translate this text to English?\n\n${text}`)));
    }
    settleConfirmation(false);
    if (dialogText) {
      dialogText.textContent = text;
    }
    return new Promise((resolve) => {
      pendingConfirm = resolve;
      dialog.showModal();
    });
  }

  function stopProgressPolling() {
    windowRef.clearTimeout(progressTimer);
    progressTimer = null;
  }

  function scheduleProgressPolling(progressId) {
    stopProgressPolling();
    progressTimer = windowRef.setTimeout(async () => {
      progressTimer = null;
      if (translating?.progressId !== progressId) {
        return;
      }
      try {
        const progress = await getProgress(progressId);
        if (translating?.progressId === progressId && progress && Number(progress.total) > 0) {
          translating.current = Math.max(0, Math.trunc(Number(progress.current) || 0));
          translating.total = Math.max(0, Math.trunc(Number(progress.total) || 0));
          render();
        }
      } catch {
        // The translation request itself reports failures.
      }
      if (translating?.progressId === progressId) {
        scheduleProgressPolling(progressId);
      }
    }, PROGRESS_POLL_MS);
  }

  async function startTranslation(item, provider) {
    const slug = itemSlug(item);
    const progressId = `english-${slug}-${Date.now()}`.replace(/[^A-Za-z0-9_.-]/gu, "-").slice(0, 120);
    translateErrors.delete(slug);
    translating = { slug, progressId, current: 0, total: 0 };
    render();
    scheduleProgressPolling(progressId);
    try {
      const updatedItem = await translateEnglish(slug, progressId, provider);
      if (updatedItem && Array.isArray(updatedItem.lines)) {
        saveVisibility(true);
        onItemUpdated(updatedItem);
      }
    } catch (error) {
      // Nothing is saved for a failed translation, so it can be retried.
      translateErrors.set(slug, String(error?.message || "").trim() || "Could not translate this text.");
    } finally {
      translating = null;
      stopProgressPolling();
      render();
    }
  }

  function saveVisibility(value) {
    peek = null;
    visible = value;
    persistBooleanPreference(SPEECH_ENGLISH_VISIBLE_STORAGE_KEY, visible);
  }

  // Show the change immediately, but only save a keyboard toggle once we know it was a tap.
  function toggleVisibility({ fromKey = false } = {}) {
    const item = englishItem();
    if (!item || translatingItem(item) || !hasSavedEnglish(item)) {
      return false;
    }
    if (fromKey) {
      peek = { previous: visible, slug: itemSlug(item), since: windowRef.performance.now() };
      visible = !visible;
    } else {
      saveVisibility(!visible);
    }
    slideLayout(render);
    return true;
  }

  function releaseEnglishKey(event) {
    if (!peek || (event.type === "keyup" && event.key.toLowerCase() !== "e")) return;
    if (event.type === "keyup" && windowRef.performance.now() - peek.since < PEEK_HOLD_MS) {
      saveVisibility(visible);
      return;
    }
    visible = peek.previous;
    peek = null;
    slideLayout(render);
  }

  // An imported transcript in Speech mode that has no English and none on the way.
  function englishMissing() {
    const item = importedItem();
    return Boolean(item) && !translatingItem(item) && !englishSnippetsForItem(item).length;
  }

  async function handleToggleClick() {
    if (toggleVisibility()) {
      return;
    }
    const item = importedItem();
    if (!item) {
      return;
    }
    // Only one translation runs at a time.
    const provider = aiProvider();
    if (translating || !apiKeyPresent() || !(await confirmTranslation(item))) {
      return;
    }
    // A provider change needs a new confirmation.
    if (!apiKeyPresent() || provider !== aiProvider()) return;
    const latest = importedItem();
    if (latest && !translating && itemSlug(latest) === itemSlug(item) && !englishSnippetsForItem(latest).length) {
      await startTranslation(latest, provider);
    }
  }

  function bindEvents() {
    windowRef.addEventListener("keyup", releaseEnglishKey);
    windowRef.addEventListener("blur", releaseEnglishKey);
    toggleButton?.addEventListener("click", () => {
      void handleToggleClick();
    });
    confirmButton?.addEventListener("click", () => settleConfirmation(true));
    cancelButton?.addEventListener("click", () => settleConfirmation(false));
    dialog?.addEventListener("close", () => settleConfirmation(false));
    // The pane's width changes with the window and the column divider.
    if (pane && typeof windowRef.ResizeObserver === "function") {
      let lastWidth = 0;
      new windowRef.ResizeObserver(([entry]) => {
        const width = Math.round(entry?.contentRect?.width || 0);
        if (width && width !== lastWidth) {
          lastWidth = width;
          fitSnippet();
        }
      }).observe(pane);
    }
  }

  return { render, sync, bindEvents, toggleVisibility, englishMissing };
}
