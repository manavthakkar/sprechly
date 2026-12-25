// Headphone and keyboard media keys press the app's own play button. Without
// these handlers the browser pauses the audio element itself, and practice
// would carry on in silence, counting speaking time.
export function bindMediaKeys({ isPlaying, canPlay, toggle, stopOtherAudio, mediaSession = navigator.mediaSession }) {
  if (!mediaSession) {
    return;
  }
  const pause = () => (isPlaying() ? toggle() : stopOtherAudio());
  mediaSession.setActionHandler("pause", pause);
  mediaSession.setActionHandler("stop", pause);
  mediaSession.setActionHandler("play", () => {
    if (!isPlaying() && canPlay()) void toggle();
  });
}
