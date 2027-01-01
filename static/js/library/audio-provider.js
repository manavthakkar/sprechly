import { persistNumberPreference, storedNumberPreference } from "../preferences.js";

export const LOCAL_TTS_AUDIO_PROVIDER = "thorsten_libretranslate";
export const LOCAL_TTS_DEFAULT_PLAYBACK_SPEED = 0.8;
export const STANDARD_DEFAULT_PLAYBACK_SPEED = 1.0;

export function isSupertonicVoice(voice) {
  return String(voice || "").startsWith("supertonic-");
}

// "supertonic-woman-2" reads as "Supertonic, woman 2" and "thorsten-medium" as "Thorsten Medium".
export function voiceLabel(voice) {
  const value = String(voice || "").trim();
  if (isSupertonicVoice(value)) {
    return `Supertonic, ${value.split("-").slice(1).join(" ")}`;
  }
  return value
    .split("-")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function savedItemUsesLocalTts(item) {
  return String(item?.audio_provider || "").trim() === LOCAL_TTS_AUDIO_PROVIDER;
}

// Thorsten speaks fast, the Supertonic voices at a normal pace.
function savedItemUsesFastVoice(item) {
  return savedItemUsesLocalTts(item) && !isSupertonicVoice(item?.voice);
}

export function playbackSpeedDefaultForSavedItem(item) {
  return savedItemUsesFastVoice(item)
    ? LOCAL_TTS_DEFAULT_PLAYBACK_SPEED
    : STANDARD_DEFAULT_PLAYBACK_SPEED;
}

// Repeat and Speech mode each remember a speed for Thorsten, for other audio,
// and for Speech texts without audio, where it is the scrolling speed.
function playbackSpeedStorageKey(item, speech) {
  const kind = !item?.has_audio ? "silent" : savedItemUsesFastVoice(item) ? "local" : "standard";
  return `sprechly-${speech ? "speech" : "repeat"}-speed-${kind}`;
}

export function rememberedPlaybackSpeed(item, { speech = false } = {}) {
  return storedNumberPreference(playbackSpeedStorageKey(item, speech), playbackSpeedDefaultForSavedItem(item));
}

export function persistPlaybackSpeed(item, speed, { speech = false } = {}) {
  persistNumberPreference(playbackSpeedStorageKey(item, speech), Number(Number(speed).toFixed(1)));
}
