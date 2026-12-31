import { uiSpelling } from "../i18n/language.js";
import { persistBooleanPreference, WORD_CHECK_STORAGE_KEY } from "../preferences.js";

// Speech that runs into the last moment of the recording was probably cut off.
const CUT_OFF_SECONDS = 0.15;

// Recognition is no mark for pronunciation, so no text here may say that a word was wrong.
export function createWordCheckController({ state, refs, api, toWav, callbacks }) {
  const { panel, title, sentence, heard, heardText, timeHint, againButton, toggleButton, toggleNote } = refs;
  const { canDownload = () => true, openDownloads, repeatLine, setRecordingEnabled } = callbacks;
  let requestId = 0;
  let checkedIndex = 0;

  const installed = () => Boolean(state.localProvider.status?.recognition?.model);
  const active = () => state.recordingEnabled && state.wordCheckEnabled && installed();

  function renderToggle() {
    toggleButton.textContent = active() ? "On" : "Off";
    toggleButton.setAttribute("aria-pressed", active() ? "true" : "false");
    toggleNote.textContent = installed()
      ? "after each recording"
      : canDownload() ? "needs a download" : "needs a download on your computer";
    toggleButton.disabled = !installed() && !canDownload();
  }

  async function toggle() {
    if (!installed()) {
      openDownloads(toggleButton);
      return;
    }
    const enable = !active();
    state.wordCheckEnabled = enable;
    persistBooleanPreference(WORD_CHECK_STORAGE_KEY, enable);
    if (enable && !state.recordingEnabled) await setRecordingEnabled(true);
    renderToggle();
  }

  function show(text, { words = [], heardWords = "", cutOff = false, canRepeat = true } = {}) {
    title.textContent = text;
    sentence.hidden = !words.length;
    sentence.replaceChildren(...words.flatMap(({ text: word, understood }) => {
      const element = document.createElement(understood ? "span" : "mark");
      element.textContent = word;
      return [element, " "];
    }));
    heard.hidden = !heardWords;
    heardText.textContent = uiSpelling(heardWords);
    timeHint.hidden = !cutOff;
    againButton.hidden = !canRepeat;
    panel.hidden = false;
  }

  function clear() {
    requestId += 1;
    panel.hidden = true;
  }

  function showResult({ expected_words: words, text, words: spoken, duration_seconds: seconds }) {
    const understood = words.every(word => word.understood);
    if (!text) show("The app heard nothing. Check your microphone.");
    else if (understood) show("The app understood every word.", { words });
    else {
      show("The app did not understand these words:", {
        words,
        heardWords: text,
        cutOff: !words.at(-1).understood && seconds - spoken.at(-1).end < CUT_OFF_SECONDS,
      });
    }
    return understood;
  }

  // Resolves to whether every word was understood, or to null without a check.
  async function check({ blob, lineIndex } = {}, line) {
    if (!active() || !blob?.size) return null;
    const id = ++requestId;
    checkedIndex = lineIndex;
    show("Checking your words…", { canRepeat: false });
    try {
      const result = await api.recognizeSpeech(await toWav(blob), { expected: line.german });
      return id === requestId ? showResult(result) : null;
    } catch (error) {
      if (id === requestId) show(error?.message || "Your words could not be checked.");
      return null;
    }
  }

  toggleButton.addEventListener("click", toggle);
  againButton.addEventListener("click", () => repeatLine(checkedIndex));

  return { active, check, clear, renderToggle };
}
