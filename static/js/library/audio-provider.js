import { persistNumberPreference, storedNumberPreference } from "../preferences.js";

export const LOCAL_TTS_AUDIO_PROVIDER = "thorsten_libretranslate";
export const LOCAL_TTS_DEFAULT_PLAYBACK_SPEED = 0.8;
export const STANDARD_DEFAULT_PLAYBACK_SPEED = 1.0;

export function savedItemUsesLocalTts(item) {
  return String(item?.audio_provider || "").trim() === LOCAL_TTS_AUDIO_PROVIDER;
}

export function playbackSpeedDefaultForSavedItem(item) {
  return savedItemUsesLocalTts(item)
    ? LOCAL_TTS_DEFAULT_PLAYBACK_SPEED
    : STANDARD_DEFAULT_PLAYBACK_SPEED;
}

// Repeat and Speech mode each remember a speed for the local voice, for other
// audio, and for Speech texts without audio, where it is the scrolling speed.
function playbackSpeedStorageKey(item, speech) {
  const kind = !item?.has_audio ? "silent" : savedItemUsesLocalTts(item) ? "local" : "standard";
  return `sprechly-${speech ? "speech" : "repeat"}-speed-${kind}`;
}

export function rememberedPlaybackSpeed(item, { speech = false } = {}) {
  return storedNumberPreference(playbackSpeedStorageKey(item, speech), playbackSpeedDefaultForSavedItem(item));
}

export function persistPlaybackSpeed(item, speed, { speech = false } = {}) {
  persistNumberPreference(playbackSpeedStorageKey(item, speech), Number(Number(speed).toFixed(1)));
}
