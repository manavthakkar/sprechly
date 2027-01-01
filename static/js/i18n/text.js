import common from "./german/common.js";
import guide from "./german/guide.js";
import library from "./german/library.js";
import phone from "./german/phone.js";
import practice from "./german/practice.js";
import serverLibrary from "./german/server-library.js";
import serverSystem from "./german/server-system.js";
import serverWords from "./german/server-words.js";
import settings from "./german/settings.js";
import speaking from "./german/speaking.js";
import stats from "./german/stats.js";
import vocab from "./german/vocab.js";
import writing from "./german/writing.js";
import { uiIsGerman } from "./language.js";
import { createTranslator } from "./translator.js";

export const translator = uiIsGerman() ? createTranslator({
  ...common, ...guide, ...library, ...phone, ...practice,
  ...serverLibrary, ...serverSystem, ...serverWords, ...settings,
  ...speaking, ...stats, ...vocab, ...writing,
}) : null;

// For texts that end up in saved data or in a request to an AI, where the page translator does not reach.
export function uiText(english) {
  const german = translator?.translate(english);
  if (translator && !german) translator.report(english, "uiText");
  return german ?? english;
}

// A message from outside, such as an AI service, may have no German text.
export function uiError(english) {
  if (!translator || !english || translator.translate(english) !== null) return english;
  console.warn(english);
  return "Something went wrong. Try again.";
}
