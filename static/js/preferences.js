export const THEME_STORAGE_KEY = "sprechly-theme";
export const GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main";
export const GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript";
export const DEFAULT_THEME = "sky";
export const AVAILABLE_THEMES = new Set(["classic", "dark", "sky"]);

export function normalizeTheme(theme) {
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
}

export function installPreferencesBridge(target = window) {
  target.sprechlyPreferences = {
    DEFAULT_THEME,
    GRAMMAR_HINTS_MAIN_STORAGE_KEY,
    GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY,
    THEME_STORAGE_KEY,
    loadPersistedGrammarHintSettings,
    normalizeTheme,
    persistBooleanPreference,
    persistThemePreference,
    storedBooleanPreference,
    storedThemePreference,
  };
}
