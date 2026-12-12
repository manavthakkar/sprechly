import {
  persistBooleanPreference,
  SPEECH_ENGLISH_VISIBLE_STORAGE_KEY,
  storedBooleanPreference,
} from "../preferences.js";
import { SETTINGS_LOCATION } from "../chatgpt.js";
import { youtubeVideoIdForImportedItem } from "./youtube-video.js";

const PROGRESS_POLL_MS = 800;
const FIT_MIN_SCALE = 0.6;
const FIT_STEP = 0.05;
const TRANSLATE_LABEL = "Translate to English with ChatGPT";
const NO_API_KEY_LABEL = `Connect ChatGPT in ${SETTINGS_LOCATION} to translate to English`;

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
    apiKeyPresent = () => false,
    translateEnglish = async () => null,
    getProgress = async () => null,
    onItemUpdated = () => {},
    onLayoutChange = () => {},
  } = callbacks;
  let visible = storedBooleanPreference(SPEECH_ENGLISH_VISIBLE_STORAGE_KEY, true);
  let renderedSignature = "";
  let renderedSnippets = [];
  let snippetElement = null;
  let wordStarts = [];
  let activeIndex = -1;
  let split = false;
  // Only one translation runs at a time: { slug, current, total }.
  let translating = null;
  let progressTimer = null;
  let pendingConfirm = null;
  const translateErrors = new Map();

  function youtubeItem() {
    const item = currentItem();
    return currentSessionIsSpeech() && youtubeVideoIdForImportedItem(item) ? item : null;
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
    toggleButton.hidden = !item;
    if (!item) {
      toggleButton.disabled = true;
      toggleButton.removeAttribute("aria-keyshortcuts");
      return;
    }
    const hasEnglish = englishSnippetsForItem(item).length > 0;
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
      label = error ? `${error} Click to try again.` : TRANSLATE_LABEL;
      // A running translation of another text blocks starting a second one.
      disabled = Boolean(translating);
    }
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
  function buildSnippets(item, snippets) {
    renderedSignature = snippetSignature(item, snippets);
    renderedSnippets = snippets;
    wordStarts = wordTimingStartsForItem(item);
    activeIndex = -1;
    snippetElement = windowRef.document.createElement("p");
    snippetElement.className = "speech-english-snippet";
    pane.replaceChildren(snippetElement);
  }

  function showProgress() {
    renderedSignature = "";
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
    const item = youtubeItem();
    syncToggleButton(item);
    const snippets = item ? englishSnippetsForItem(item) : [];
    const progressShown = Boolean(pane && translatingItem(item));
    const show = progressShown || Boolean(pane && item && visible && snippets.length);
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

  // Shrinks a long sentence until it fits the fixed pane, so the English never scrolls.
  function fitSnippet() {
    if (!snippetElement || !pane || pane.hidden) {
      return;
    }
    let scale = 1;
    snippetElement.style.fontSize = "";
    while (pane.scrollHeight > pane.clientHeight + 1 && scale > FIT_MIN_SCALE) {
      scale = Math.max(FIT_MIN_SCALE, scale - FIT_STEP);
      snippetElement.style.fontSize = `${scale.toFixed(2)}em`;
    }
  }

  function confirmationText(item) {
    const words = Math.max(0, Math.trunc(Number(item?.word_count) || 0));
    const size = words ? `This text has ${words.toLocaleString("en")} words. ` : "";
    return `${size}Sprechly will translate it sentence by sentence through your connected ChatGPT plan and save the English translation. `
      + "This counts toward your ChatGPT plan’s usage limits.";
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

  async function startTranslation(item) {
    const slug = itemSlug(item);
    const progressId = `english-${slug}-${Date.now()}`.replace(/[^A-Za-z0-9_.-]/gu, "-").slice(0, 120);
    translateErrors.delete(slug);
    translating = { slug, progressId, current: 0, total: 0 };
    render();
    scheduleProgressPolling(progressId);
    try {
      const updatedItem = await translateEnglish(slug, progressId);
      if (updatedItem && Array.isArray(updatedItem.lines)) {
        visible = true;
        persistBooleanPreference(SPEECH_ENGLISH_VISIBLE_STORAGE_KEY, visible);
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

  // The E key only shows or hides existing English; it never starts a paid translation.
  function toggleVisibility() {
    const item = youtubeItem();
    if (!item || translatingItem(item) || !englishSnippetsForItem(item).length) {
      return false;
    }
    visible = !visible;
    persistBooleanPreference(SPEECH_ENGLISH_VISIBLE_STORAGE_KEY, visible);
    render();
    return true;
  }

  // A YouTube text in Speech mode that has no English and none on the way.
  function englishMissing() {
    const item = youtubeItem();
    return Boolean(item) && !translatingItem(item) && !englishSnippetsForItem(item).length;
  }

  async function handleToggleClick() {
    const item = youtubeItem();
    if (!item) {
      return;
    }
    if (toggleVisibility()) {
      return;
    }
    // Only one translation runs at a time.
    if (translating || !apiKeyPresent() || !(await confirmTranslation(item))) {
      return;
    }
    // The text may have changed while the dialog was open.
    const latest = youtubeItem();
    if (latest && !translating && itemSlug(latest) === itemSlug(item) && !englishSnippetsForItem(latest).length) {
      await startTranslation(latest);
    }
  }

  function bindEvents() {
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
