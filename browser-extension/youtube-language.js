// Runs in YouTube's own script world, the only place its player API is reachable.
document.addEventListener("sprechly-caption-language", ({ target }) => {
  let track;
  try {
    track = target.getOption("captions", "track");
  } catch {
    track = null;
  }
  target.dataset.sprechlyCaptions = track?.translationLanguage?.languageCode || track?.languageCode || "";
});
