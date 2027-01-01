// The English text in the code is the key, so nothing else has to change when a text does.
// Keys may hold {name} for any text, {n} (or n1, n2) for a number, and <0>…</0> for the first link, key or emphasis inside.
// In the German text {name:t} translates the inserted part as well.
const PLACEHOLDER = /\{(\w+)(:t)?\}/g;
const NUMBER_NAME = /^n\d*$/;
const NUMBER = "\\d[\\d.,:’' ]*";
const HAS_WORD = /\p{L}{2,}/u;
const MAIL_ADDRESS = /\S+@\S+/g;
const CACHE_LIMIT = 4000;
const SENTENCE_END = /[.!?…:]$/;
// More sentences than this are not a message of the app.
const MESSAGE_SENTENCES = 8;
// "Saved. Try again.", "B1 · 3 lines", "3 lines • 12:04"
const JOINTS = [[" · ", " · "], [" • ", " • "], [/(?<=[.!?…]) (?=\p{Lu})/u, " "]];

const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
export const normalize = (text) => String(text ?? "").replace(/\s+/g, " ").trim();

function compile(english, german) {
  const names = [];
  const literals = [];
  let source = "";
  let end = 0;
  for (const match of english.matchAll(PLACEHOLDER)) {
    const literal = english.slice(end, match.index);
    literals.push(literal);
    source += `${escape(literal)}(${NUMBER_NAME.test(match[1]) ? NUMBER : ".+?"})`;
    names.push(match[1]);
    end = match.index + match[0].length;
  }
  literals.push(english.slice(end));
  source += escape(literals.at(-1));
  return {
    names, german,
    expression: new RegExp(`^${source}$`, "su"),
    anchor: literals.reduce((longest, literal) => (literal.length > longest.length ? literal : longest), ""),
    weight: literals.join("").length,
  };
}

export function createTranslator(dictionary) {
  const exact = new Map();
  const patterns = [];
  const known = new Set();
  for (const [english, german] of Object.entries(dictionary)) {
    if (english.search(PLACEHOLDER) >= 0) patterns.push(compile(english, german));
    else {
      exact.set(english, german);
      known.add(german);
    }
  }
  // The pattern with the most fixed text says most about what the text means.
  patterns.sort((first, second) => second.weight - first.weight);
  const cache = new Map();
  const missing = new Set();

  function fromPattern(text) {
    for (const { anchor, expression, names, german } of patterns) {
      if (!text.includes(anchor)) continue;
      const found = expression.exec(text);
      if (!found) continue;
      return german.replace(PLACEHOLDER, (_all, name, translated) => {
        const value = found[names.indexOf(name) + 1] ?? "";
        return translated ? translate(value) ?? value : value;
      });
    }
    return null;
  }

  function fromParts(text) {
    for (const [separator, joint] of JOINTS) {
      const parts = text.split(separator);
      if (parts.length < 2) continue;
      const translated = parts.map((part) => (HAS_WORD.test(part) ? translate(part) : part));
      if (translated.every((part) => part !== null)) return translated.join(joint);
      if (joint !== " " || parts.length > MESSAGE_SENTENCES) continue;
      // An entry of several sentences can stand next to another one.
      for (let cut = 1; cut < parts.length; cut += 1) {
        const halves = [parts.slice(0, cut), parts.slice(cut)].map((half) => translate(half.join(joint)));
        if (halves.every((half) => half !== null)) return halves.join(joint);
      }
    }
    return null;
  }

  // Status lines show their last sentence without its period.
  function fromSentence(text) {
    if (SENTENCE_END.test(text)) return null;
    const sentence = `${text}.`;
    return (exact.get(sentence) ?? fromPattern(sentence) ?? fromParts(sentence))?.replace(/\.$/, "") ?? null;
  }

  // The German text, or null when the dictionary has none.
  function translate(value) {
    const text = normalize(value);
    if (!HAS_WORD.test(text)) return null;
    if (cache.has(text)) return cache.get(text);
    const german = exact.get(text) ?? fromPattern(text) ?? fromSentence(text) ?? fromParts(text);
    if (cache.size >= CACHE_LIMIT) cache.clear();
    cache.set(text, german);
    if (german !== null) known.add(german);
    return german;
  }

  // Keeps what no dictionary knows, for scripts/check-german-ui.mjs.
  function report(value, place) {
    const text = normalize(value);
    if (HAS_WORD.test(text.replace(MAIL_ADDRESS, "")) && !known.has(text) && missing.size < 1000) missing.add(`${place}: ${text}`);
  }

  return {
    missing, report, translate,
    translateLines: (text) => String(text).split("\n").map((line) => translate(line) ?? line).join("\n"),
  };
}

// "Press <0>E</0> to stop." as [["Press "], [0, "E"], [" to stop."]].
export function splitMarkup(text) {
  const parts = [];
  let end = 0;
  for (const match of text.matchAll(/<(\d+)(?:\/>|>(.*?)<\/\1>)/gs)) {
    if (match.index > end) parts.push([text.slice(end, match.index)]);
    parts.push([Number(match[1]), match[2] ?? null]);
    end = match.index + match[0].length;
  }
  if (end < text.length) parts.push([text.slice(end)]);
  return parts;
}
