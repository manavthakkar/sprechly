import {
  persistBooleanPreference,
  SPEECH_COLUMNS_SWAPPED_STORAGE_KEY,
  storedBooleanPreference,
} from "../preferences.js";

export function createSpeechLayoutController({ refs = {}, callbacks = {} } = {}) {
  const { practiceLayout, speechColumnsSwapButton } = refs;
  const {
    currentSessionIsSpeech = () => false,
    onLayoutChange = () => {},
  } = callbacks;
  let swapped = storedBooleanPreference(SPEECH_COLUMNS_SWAPPED_STORAGE_KEY, false);

  function render() {
    const available = currentSessionIsSpeech();
    practiceLayout?.classList.toggle("speech-columns-swapped", available && swapped);
    if (!speechColumnsSwapButton) {
      return;
    }
    const label = swapped ? "Move script to the left" : "Move script to the right";
    speechColumnsSwapButton.hidden = !available;
    speechColumnsSwapButton.disabled = !available;
    speechColumnsSwapButton.setAttribute("aria-pressed", available && swapped ? "true" : "false");
    speechColumnsSwapButton.setAttribute("aria-label", label);
    speechColumnsSwapButton.title = label;
  }

  function bindEvents() {
    speechColumnsSwapButton?.addEventListener("click", () => {
      if (!currentSessionIsSpeech()) {
        return;
      }
      swapped = !swapped;
      persistBooleanPreference(SPEECH_COLUMNS_SWAPPED_STORAGE_KEY, swapped);
      render();
      onLayoutChange();
    });
  }

  return { render, bindEvents };
}
