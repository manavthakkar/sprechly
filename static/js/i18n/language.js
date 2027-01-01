export const UI_LANGUAGE_STORAGE_KEY = "sprechly-ui-language";

// index.html decides before the first paint, so every module sees the same language.
export function uiIsGerman() {
  return globalThis.document?.documentElement?.dataset?.uiLanguage === "de";
}

// For dates and numbers. In English the browser's own format stays.
export function uiLocale() {
  return uiIsGerman() ? "de-CH" : undefined;
}

// The German interface uses Swiss spelling, also for what the speech recognition or a built-in topic writes.
export function uiSpelling(german) {
  return uiIsGerman() ? String(german ?? "").replaceAll("ß", "ss") : german;
}

// Asks the server for AI answers in the language of the interface.
export function requestLanguage() {
  return uiIsGerman() ? { language: "de" } : {};
}

export function bindLanguageSelect(select, { storage = window.localStorage, page = window.location } = {}) {
  select.value = uiIsGerman() ? "de" : "en";
  select.addEventListener("change", () => {
    storage.setItem(UI_LANGUAGE_STORAGE_KEY, select.value);
    page.reload();
  });
}
