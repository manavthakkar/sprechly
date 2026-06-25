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
