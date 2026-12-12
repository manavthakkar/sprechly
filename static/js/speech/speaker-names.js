import {
  persistBooleanPreference,
  SPEECH_SPEAKER_NAMES_VISIBLE_STORAGE_KEY,
  storedBooleanPreference,
} from "../preferences.js";

const SPEAKER_LABEL_SELECTOR = ".speech-speaker-label";
const HIDDEN_CLASS = "speech-speaker-names-hidden";

// A turn's speaker name, shown above it when the speaker changes.
export function createSpeechSpeakerLabel(name, color) {
  const label = document.createElement("span");
  label.className = "speech-speaker-label";
  label.setAttribute("aria-hidden", "true");
  label.textContent = name;
  if (color) {
    label.style.setProperty("--speech-speaker-color", color);
  }
  return label;
}

// The Speakers switch: shown only while the text has named turns, on by default.
export function createSpeechSpeakerNamesController({ refs }) {
  const { sentenceCard, speechSpeakerNamesCard: card, speechSpeakerNamesToggleButton: button } = refs;
  let visible = storedBooleanPreference(SPEECH_SPEAKER_NAMES_VISIBLE_STORAGE_KEY, true);

  function sync() {
    const hasNames = Boolean(sentenceCard?.querySelector(SPEAKER_LABEL_SELECTOR));
    sentenceCard?.classList.toggle(HIDDEN_CLASS, !visible);
    if (card) {
      card.hidden = !hasNames;
    }
    if (button) {
      button.textContent = visible ? "On" : "Off";
      button.title = visible ? "Hide speaker names." : "Show speaker names above each turn.";
      button.setAttribute("aria-label", "Show speaker names");
      button.setAttribute("aria-pressed", visible ? "true" : "false");
    }
  }

  button?.addEventListener("click", () => {
    visible = !visible;
    persistBooleanPreference(SPEECH_SPEAKER_NAMES_VISIBLE_STORAGE_KEY, visible);
    sync();
  });

  sync();
  return { sync };
}
