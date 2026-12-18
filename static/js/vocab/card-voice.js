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
  let keyUsable = false;
  let renderedVoices = null;

  // Redraws the menu only on a real change: a redraw replaces the open list's
  // buttons and drops keyboard focus.
  function syncVoice(changed = false) {
    const next = keyUsable && Array.from(select.options).some(option => option.value === stored) ? stored : "";
    if (select.value !== next) {
      select.value = next;
      changed = true;
    }
    if (changed) menu.sync();
  }

  function render(serverStatus) {
    if (!menu) return;
    const voices = Array.isArray(serverStatus?.voice_options) ? serverStatus.voice_options : [];
    keyUsable = Boolean(serverStatus?.api_key_present && !serverStatus.api_key_rejected
      && serverStatus.local_app_request !== false);
    let changed = false;
    const voicesKey = voices.join("\n");
    if (voicesKey !== renderedVoices) {
      renderedVoices = voicesKey;
      const options = voices.map(voice => new Option(`${voice.charAt(0).toUpperCase()}${voice.slice(1)}`, voice));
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
    syncVoice(changed);
  }

  // The OpenAI voice to ask for, or "" for Local TTS.
  function voice() {
    return keyUsable && stored && select?.value === stored ? stored : "";
  }

  window.addEventListener("storage", event => {
    if (!menu || (event.key !== VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY && event.key !== null)) return;
    stored = storedStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, "");
    syncVoice();
  });

  select?.addEventListener("change", () => {
    stored = select.value;
    persistStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, stored);
    if (stored) void playPreview(stored);
  });

  return { render, voice };
}
