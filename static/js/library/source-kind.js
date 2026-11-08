// Which import made a saved item. Only an import's own fields count: a
// YouTube link pasted as a text's source does not make it an import. Keep
// in step with saved_item_is_timed_external_transcript in server.py.
export const YOUTUBE_SOURCE_KIND = "youtube";
export const EASY_GERMAN_SOURCE_KIND = "easy_german_podcast";

function itemSourceKind(item) {
  return String(item?.source_kind || "").trim().toLowerCase();
}

function itemHasYouTubeVideoId(item) {
  return Boolean(String(item?.youtube_video_id || "").trim());
}

export function itemIsYouTubeImport(item) {
  const sourceKind = itemSourceKind(item);
  return sourceKind ? sourceKind === YOUTUBE_SOURCE_KIND : itemHasYouTubeVideoId(item);
}

export function itemIsEasyGermanImport(item) {
  return itemSourceKind(item) === EASY_GERMAN_SOURCE_KIND;
}

// Timed transcript imports (YouTube, Easy German) play source audio and only
// work in speech mode.
export function itemIsTimedTranscriptImport(item) {
  const sourceKind = itemSourceKind(item);
  return sourceKind === YOUTUBE_SOURCE_KIND
    || sourceKind === EASY_GERMAN_SOURCE_KIND
    || itemHasYouTubeVideoId(item);
}
