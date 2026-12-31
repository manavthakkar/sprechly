import { isSupertonicVoice, voiceLabel } from "../library/audio-provider.js";
import { openAiSpeechAvailable } from "../openai-key.js";
import { enhanceSelects } from "../select-menu.js";
import {
  persistStringPreference,
  storedStringPreference,
  VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY,
} from "../preferences.js";

// Settings → AI & voice picker for vocab card sentence audio: the default local
// voice (empty value), another local voice or an OpenAI voice, saved per browser.
export function createCardVoiceSetting({ select, playPreview = () => {} }) {
  const menu = select instanceof HTMLSelectElement ? enhanceSelects(document, [select]) : null;
  let stored = storedStringPreference(VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY, "");
  let status = null;
  let localStatus = null;
  let localVoices = [];
  let renderedVoices = null;

  // Redraws the menu only on a real change: a redraw replaces the open list's
  // buttons and drops keyboard focus.
  function render(serverStatus, localProviderStatus = localStatus) {
    if (!menu) return;
    status = serverStatus;
    localStatus = localProviderStatus;
    const ready = (localStatus?.voices || []).filter(voice => voice.ready).map(({ voice }) => voice);
    // Thorsten alone is simply "Local TTS".
    localVoices = ready.some(isSupertonicVoice) ? ready : [];
    const keyUsable = openAiSpeechAvailable(serverStatus);
    const openAiVoices = Array.isArray(serverStatus?.voice_options) ? serverStatus.voice_options : [];
    const voices = keyUsable || !localVoices.length ? openAiVoices : [];
    const cached = keyUsable && serverStatus?.retired_voice_options?.includes(stored) ? stored : "";
    let changed = false;
    const voicesKey = [...localVoices, "", ...voices, cached].join("\n");
    if (voicesKey !== renderedVoices) {
      renderedVoices = voicesKey;
      const options = (cached ? [...voices, cached] : voices).map(voice => {
        const label = voiceLabel(voice);
        return new Option(voice === cached ? `${label} (cached only)` : label, voice);
      });
      const localOptions = localVoices.length
        ? localVoices.map(voice => new Option(voiceLabel(voice), voice === localStatus.default_voice ? "" : voice))
        : [new Option("Local TTS", "")];
      // The themed menu draws a group heading above an option with data-group.
      if (localVoices.length) localOptions[0].dataset.group = "Local TTS";
      if (options.length) options[0].dataset.group = "OpenAI";
      select.replaceChildren(...localOptions, ...options);
      changed = true;
    }
    const disabled = !keyUsable && !localVoices.length;
    // Setting the same value still counts as an attribute change and redraws.
    if (select.disabled !== disabled) {
      select.disabled = disabled;
      changed = true;
    }
    const offered = stored !== localStatus?.default_voice && localVoices.includes(stored)
      || keyUsable && voices.includes(stored);
    const next = offered ? stored : cached;
    if (select.value !== next) {
      select.value = next;
      changed = true;
    }
    if (changed) menu.sync();
  }

  // The OpenAI voice to ask for, or "" for a local one.
  function voice() {
    return openAiSpeechAvailable(status) && select?.value === stored && !localVoices.includes(stored) ? stored : "";
  }

  // The local voice to ask for, or "" for the default one.
  function localVoice() {
    return localVoices.includes(select?.value) ? select.value : "";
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
    const chosen = stored || localVoices.length && localStatus.default_voice;
    if (chosen) void playPreview(chosen);
  });

  return { render, voice, localVoice };
}
