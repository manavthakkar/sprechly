export const THEME_STORAGE_KEY = "sprechly-theme";
export const GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main";
export const GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript";
export const NOUN_LINE_SHAPES_STORAGE_KEY = "sprechly-noun-line-shapes";
export const SPEECH_SCROLL_SENSITIVITY_STORAGE_KEY = "sprechly-speech-scroll-sensitivity";
export const SPEECH_CHECKPOINTS_STORAGE_KEY = "sprechly-speech-checkpoints";
export const SPEECH_COLUMNS_SWAPPED_STORAGE_KEY = "sprechly-speech-columns-swapped";
export const SPEECH_ENGLISH_VISIBLE_STORAGE_KEY = "sprechly-speech-english-visible";
export const REPEAT_ENGLISH_VISIBLE_STORAGE_KEY = "sprechly-repeat-english-visible";
export const REPEAT_PLAY_TWICE_STORAGE_KEY = "sprechly-repeat-play-twice";
export const REPEAT_AUTOPLAY_STORAGE_KEY = "sprechly-repeat-autoplay";
export const WORD_CHECK_STORAGE_KEY = "sprechly-word-check";
export const SPEECH_SPEAKER_NAMES_VISIBLE_STORAGE_KEY = "sprechly-speech-speaker-names-visible";
export const YOUTUBE_VIDEO_VISIBLE_STORAGE_KEY = "sprechly-youtube-video-visible";
export const YOUTUBE_CONTROL_COLUMN_RATIO_STORAGE_KEY = "sprechly-youtube-control-column-ratio";
export const DAILY_GOAL_PROGRESS_STORAGE_KEY = "sprechly-daily-goal-progress";
export const LISTENING_MODE_STORAGE_KEY = "sprechly-listening-mode";
export const GOAL_CARRY_OVER_STORAGE_KEY = "sprechly-goal-carry-over";
export const HEADER_AUTOHIDE_STORAGE_KEY = "sprechly-header-autohide";
export const HEADER_COLLAPSED_STORAGE_KEY = "sprechly-header-collapsed";
export const APP_SHELL_FULL_WIDTH_STORAGE_KEY = "sprechly-app-shell-full-width";
export const VOCAB_REVIEW_NOTIFICATIONS_STORAGE_KEY = "sprechly-vocab-review-notifications";
export const VOCAB_REVIEW_AUDIO_AUTOPLAY_STORAGE_KEY = "sprechly-vocab-review-audio-autoplay";
export const VOCAB_CARD_AUDIO_AUTOPLAY_STORAGE_KEY = "sprechly-vocab-card-audio-autoplay";
export const VOCAB_CARD_OPENAI_VOICE_STORAGE_KEY = "sprechly-vocab-card-openai-voice";
export const TAGEBUCH_ENTRIES_COLLAPSED_STORAGE_KEY = "sprechly-tagebuch-entries-collapsed";
export const TAGEBUCH_NOTES_OPEN_STORAGE_KEY = "sprechly-tagebuch-notes-open";
export const WRITING_MARKINGS_STORAGE_KEY = "sprechly-writing-markings";
export const WRITING_COLUMNS_SWAPPED_STORAGE_KEY = "sprechly-writing-columns-swapped";
export const TAGEBUCH_SPEECH_VOICE_STORAGE_KEY = "sprechly-tagebuch-speech-voice";
export const TAGEBUCH_DRAFT_STORAGE_KEY = "sprechly-tagebuch-pending-draft";
// Recovered drafts written over an older version than the saved one (the last five), kept but never applied.
export const TAGEBUCH_SET_ASIDE_DRAFT_STORAGE_KEY = "sprechly-tagebuch-set-aside-draft";
export const DEFAULT_THEME = "dark";
export const AVAILABLE_THEMES = new Set(["dark", "light"]);

export function normalizeTheme(theme) {
  if (theme === "sky") {
    return "light";
  }

  return AVAILABLE_THEMES.has(theme) ? theme : DEFAULT_THEME;
}

export function storedThemePreference() {
  try {
    return window.localStorage.getItem(THEME_STORAGE_KEY);
  } catch (_error) {
    return null;
  }
}

export function storedBooleanPreference(key, fallback = true) {
  try {
    const value = window.localStorage.getItem(key);
    if (value === "true") {
      return true;
    }
    if (value === "false") {
      return false;
    }
  } catch (_error) {
    return fallback;
  }
  return fallback;
}

export function persistBooleanPreference(key, value) {
  try {
    window.localStorage.setItem(key, value ? "true" : "false");
  } catch (_error) {
    // Ignore storage failures and keep the selected setting for this session.
  }
}

export function storedStringPreference(key, fallback = "") {
  try {
    const value = window.localStorage.getItem(key);
    return value === null ? fallback : value;
  } catch (_error) {
    return fallback;
  }
}

export function persistStringPreference(key, value) {
  try {
    window.localStorage.setItem(key, String(value));
  } catch (_error) {
    // Ignore storage failures and keep the selected setting for this session.
  }
}

export function storedNumberPreference(key, fallback, normalizeValue = (value) => value) {
  try {
    const value = window.localStorage.getItem(key);
    if (value !== null) {
      return normalizeValue(Number(value));
    }
  } catch (_error) {
    return normalizeValue(fallback);
  }
  return normalizeValue(fallback);
}

export function persistNumberPreference(key, value) {
  try {
    window.localStorage.setItem(key, String(value));
  } catch (_error) {
    // Ignore storage failures and keep the selected setting for this session.
  }
}

export function persistThemePreference(theme) {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, normalizeTheme(theme));
  } catch (_error) {
    // Ignore storage failures and keep the selected theme for this session.
  }
}

export function loadPersistedGrammarHintSettings(state) {
  state.showGrammarHintsMain = storedBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, true);
  state.showGrammarHintsTranscript = storedBooleanPreference(GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY, true);
  state.nounLineShapes = storedBooleanPreference(NOUN_LINE_SHAPES_STORAGE_KEY, false);
}
