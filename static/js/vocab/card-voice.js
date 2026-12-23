import { openAiSpeechAvailable } from "../openai-key.js";
import { enhanceSelects } from "../select-menu.js";
import {
  persistStringPreference,
  storedStringPreference,
  VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY,
} from "../preferences.js";

// Settings → AI & voice picker for vocab card sentence audio: Local TTS
// (empty value) or an OpenAI voice, saved per browser.
export function createCardVoiceSetting({ select, playPreview = () => {} }) {
  const menu = select instanceof HTMLSelectElement ? enhanceSelects(document, [select]) : null;
  let stored = storedStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, "");
  let status = null;
  let renderedVoices = null;

  // Redraws the menu only on a real change: a redraw replaces the open list's
  // buttons and drops keyboard focus.
  function render(serverStatus) {
    if (!menu) return;
    status = serverStatus;
    const voices = Array.isArray(serverStatus?.voice_options) ? serverStatus.voice_options : [];
    const keyUsable = openAiSpeechAvailable(serverStatus);
    const cached = keyUsable && serverStatus?.retired_voice_options?.includes(stored) ? stored : "";
    let changed = false;
    const voicesKey = [...voices, cached].join("\n");
    if (voicesKey !== renderedVoices) {
      renderedVoices = voicesKey;
      const options = (cached ? [...voices, cached] : voices).map(voice => {
        const label = voice.charAt(0).toUpperCase() + voice.slice(1);
        return new Option(voice === cached ? `${label} (cached only)` : label, voice);
      });
      // The themed menu draws a group heading above an option with data-group.
      if (options.length) options[0].dataset.group = "OpenAI";
      select.replaceChildren(new Option("Local TTS", ""), ...options);
      changed = true;
    }
    // Setting the same value still counts as an attribute change and redraws.
    if (select.disabled !== !keyUsable) {
      select.disabled = !keyUsable;
      changed = true;
    }
    const next = keyUsable && voices.includes(stored) ? stored : cached;
    if (select.value !== next) {
      select.value = next;
      changed = true;
    }
    if (changed) menu.sync();
  }

  // The OpenAI voice to ask for, or "" for Local TTS.
  function voice() {
    return openAiSpeechAvailable(status) && select?.value === stored ? stored : "";
  }

  window.addEventListener("storage", event => {
    if (!menu || (event.key !== VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY && event.key !== null)) return;
    stored = storedStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, "");
    render(status);
  });

  select?.addEventListener("change", () => {
    stored = select.value;
    persistStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, stored);
    render(status);
    if (status?.voice_options?.includes(stored)) void playPreview(stored);
  });

  return { render, voice };
}
