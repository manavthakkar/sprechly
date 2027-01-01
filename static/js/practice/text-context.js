const PRACTICE_TEXT_SEGMENT_RE = /\s+|\d+(?:[.,:/-]\d+)*|[\p{L}]+(?:[-’'][\p{L}]+)*|[^\s]/gu;
const SENTENCE_END_RE = /[.!?。！？…]/u;
const CLOSING_SENTENCE_BOUNDARY_CHARS = "\"')]}»”“’";
const OPENING_SENTENCE_BOUNDARY_CHARS = "\"'([{»“‘„‚";

const GERMAN_SENTENCE_ABBREVIATIONS = [
  "z.B.",
  "z. B.",
  "bspw.",
  "d.h.",
  "d. h.",
  "d.h.a.",
  "d. h. a.",
  "bzw.",
  "u.a.",
  "u. a.",
  "u.U.",
  "u. U.",
  "ggf.",
  "usw.",
  "etc.",
  "v.a.",
  "v. a.",
  "vllt.",
  "ca.",
  "sog.",
  "inkl. MwSt.",
  "inkl.",
  "exkl.",
  "bzgl.",
  "hins.",
  "lt.",
  "gem.",
  "i.d.R.",
  "i. d. R.",
  "i.A.",
  "i. A.",
  "i.V.m.",
  "i. V. m.",
  "i.V.",
  "i. V.",
  "i.S.v.",
  "i. S. v.",
  "o.Ä.",
  "o. Ä.",
  "o.g.",
  "o. g.",
  "u.g.",
  "u. g.",
  "s.o.",
  "s. o.",
  "s.u.",
  "s. u.",
  "z.T.",
  "z. T.",
  "z.Zt.",
  "z. Zt.",
  "m.E.",
  "m. E.",
  "m.W.",
  "m. W.",
  "a.D.",
  "a. D.",
  "b.a.w.",
  "b. a. w.",
  "z.Hd.",
  "z. Hd.",
  "evtl.",
  "näml.",
  "u.s.w.",
  "u. s. w.",
  "u.v.m.",
  "u. v. m.",
  "u.v.a.",
  "u. v. a.",
  "o.k.",
  "o. k.",
  "Nr.",
  "Abs.",
  "Art.",
  "Anm.",
  "Abb.",
  "Tab.",
  "vgl.",
  "insb.",
  "allg.",
  "rel.",
  "ggü.",
  "zw.",
  "zzgl.",
  "MwSt.",
  "u. Ä.",
  "u.Ä.",
  "u. dgl.",
  "u.dgl.",
  "f.",
  "ff.",
  "s.a.",
  "s. a.",
  "Hr.",
  "Fr.",
  "geb.",
  "gest.",
  "Dr.",
  "Prof.",
  "bsp.",
  "u.z.",
  "u. z.",
  "zzt.",
  "od.",
  "b.",
  "glz.",
  "entspr.",
  "insges.",
  "wahrsch.",
  "verm.",
  "tel.",
  "pers.",
  "öfftl.",
  "min.",
  "max.",
  "std.",
  "tgl.",
  "wöchentl.",
  "mtl.",
  "jährl.",
];

const GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATIONS = new Set([
  "inkl. mwst.",
  "usw.",
  "etc.",
  "b.a.w.",
  "b. a. w.",
  "u.s.w.",
  "u. s. w.",
  "u.v.m.",
  "u. v. m.",
  "u.v.a.",
  "u. v. a.",
  "o.k.",
  "o. k.",
  "mwst.",
  "f.",
  "ff.",
]);

const GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATIONS = new Set([
  "ggf.",
  "vllt.",
  "u.a.",
  "u. a.",
  "i.d.r.",
  "i. d. r.",
  "o.ä.",
  "o. ä.",
  "s.o.",
  "s. o.",
  "s.u.",
  "s. u.",
  "z.t.",
  "z. t.",
  "m.e.",
  "m. e.",
  "m.w.",
  "m. w.",
  "a.d.",
  "a. d.",
  "evtl.",
  "u. ä.",
  "u.ä.",
  "u. dgl.",
  "u.dgl.",
  "s.a.",
  "s. a.",
  "zzt.",
  "wahrsch.",
  "verm.",
  "min.",
  "max.",
  "std.",
  "tgl.",
  "wöchentl.",
  "mtl.",
  "jährl.",
]);

const LIKELY_ABBREVIATION_SENTENCE_START_WORDS = new Set([
  "aber",
  "anschließend",
  "ausserdem",
  "außerdem",
  "beide",
  "bitte",
  "da",
  "dabei",
  "dadurch",
  "dafür",
  "dagegen",
  "daher",
  "damit",
  "danach",
  "dann",
  "darauf",
  "daraufhin",
  "darum",
  "das",
  "dass",
  "denn",
  "der",
  "deshalb",
  "deswegen",
  "die",
  "dies",
  "diese",
  "dieser",
  "dieses",
  "doch",
  "dort",
  "du",
  "ein",
  "eine",
  "einer",
  "eines",
  "er",
  "es",
  "heute",
  "hier",
  "ich",
  "ihr",
  "im",
  "in",
  "jetzt",
  "man",
  "morgen",
  "nachher",
  "nun",
  "sie",
  "so",
  "trotzdem",
  "und",
  "wir",
  "zudem",
  "zuerst",
  "zuletzt",
]);

const ABBREVIATION_VARIANTS = abbreviationVariants();

function abbreviationVariants() {
  const variants = new Map();
  for (const abbreviation of GERMAN_SENTENCE_ABBREVIATIONS) {
    const key = abbreviation.toLocaleLowerCase();
    const values = abbreviation.endsWith(".")
      ? [abbreviation, abbreviation.slice(0, -1)]
      : [abbreviation];
    for (const value of values) {
      if (value.includes(".")) {
        variants.set(value.toLocaleLowerCase(), { value, key });
      }
    }
  }

  return Array.from(variants.values()).sort((left, right) => right.value.length - left.value.length);
}

function isWordChar(char) {
  return Boolean(char && /[\p{L}\p{N}_]/u.test(char));
}

function abbreviationHasWordBoundary(value, start, end) {
  return !isWordChar(value[start - 1]) && !isWordChar(value[end]);
}

export function abbreviationMatchForPeriod(value, periodIndex) {
  for (const abbreviation of ABBREVIATION_VARIANTS) {
    const lowerAbbreviation = abbreviation.value.toLocaleLowerCase();
    for (let dotIndex = lowerAbbreviation.indexOf("."); dotIndex >= 0; dotIndex = lowerAbbreviation.indexOf(".", dotIndex + 1)) {
      const start = periodIndex - dotIndex;
      const end = start + lowerAbbreviation.length;
      if (
        start >= 0
        && end <= value.length
        && value.slice(start, end).toLocaleLowerCase() === lowerAbbreviation
        && abbreviationHasWordBoundary(value, start, end)
      ) {
        return {
          ...abbreviation,
          start,
          end,
        };
      }
    }
  }

  return null;
}

function sentenceStartTokenAfterIndex(text, index) {
  let cursor = index;
  while (cursor < text.length && CLOSING_SENTENCE_BOUNDARY_CHARS.includes(text[cursor])) {
    cursor += 1;
  }
  if (cursor >= text.length || !/\s/u.test(text[cursor])) {
    return "";
  }
  while (cursor < text.length && /\s/u.test(text[cursor])) {
    cursor += 1;
  }
  while (cursor < text.length && OPENING_SENTENCE_BOUNDARY_CHARS.includes(text[cursor])) {
    cursor += 1;
  }
  if (cursor >= text.length) {
    return "";
  }

  const start = cursor;
  while (cursor < text.length && /[\p{L}\p{N}_-]/u.test(text[cursor])) {
    cursor += 1;
  }
  return text.slice(start, cursor);
}

function textAfterIndexStartsSentence(text, index, { requireLikelyWord = false } = {}) {
  const token = sentenceStartTokenAfterIndex(text, index);
  if (!token) {
    return false;
  }
  const first = token[0];
  if (/\d/u.test(first)) {
    return !requireLikelyWord;
  }
  if (first !== first.toLocaleUpperCase()) {
    return false;
  }
  return (
    !requireLikelyWord
    || LIKELY_ABBREVIATION_SENTENCE_START_WORDS.has(token.toLocaleLowerCase())
  );
}

function dotRunRangeAt(value, index) {
  if (value[index] !== ".") {
    return null;
  }

  let start = index;
  while (start > 0 && value[start - 1] === ".") {
    start -= 1;
  }

  let end = index + 1;
  while (end < value.length && value[end] === ".") {
    end += 1;
  }

  return end - start >= 2 ? { start, end } : null;
}

function ellipsisContinuationTokenAfterIndex(text, index) {
  let cursor = index;
  while (cursor < text.length && CLOSING_SENTENCE_BOUNDARY_CHARS.includes(text[cursor])) {
    cursor += 1;
  }
  while (cursor < text.length && /\s/u.test(text[cursor])) {
    cursor += 1;
  }
  while (cursor < text.length && OPENING_SENTENCE_BOUNDARY_CHARS.includes(text[cursor])) {
    cursor += 1;
  }
  while (cursor < text.length && /[,;:]/u.test(text[cursor])) {
    cursor += 1;
    while (cursor < text.length && /\s/u.test(text[cursor])) {
      cursor += 1;
    }
  }
  if (cursor >= text.length) {
    return "";
  }

  const start = cursor;
  while (cursor < text.length && /[\p{L}\p{N}_-]/u.test(text[cursor])) {
    cursor += 1;
  }
  return text.slice(start, cursor);
}

function textAfterEllipsisContinuesSentence(text, index) {
  const token = ellipsisContinuationTokenAfterIndex(text, index);
  if (!token) {
    return false;
  }

  const first = token[0];
  return first !== first.toLocaleUpperCase();
}

function ellipsisContinuesSentenceAt(value, index) {
  if (value[index] === "…") {
    return textAfterEllipsisContinuesSentence(value, index + 1);
  }

  const dotRun = dotRunRangeAt(value, index);
  return Boolean(dotRun && textAfterEllipsisContinuesSentence(value, dotRun.end));
}

function periodIsProtectedAbbreviation(value, index) {
  const abbreviation = abbreviationMatchForPeriod(value, index);
  if (!abbreviation) {
    return false;
  }

  const isFinalAbbreviationPeriod = index === abbreviation.end - 1 && abbreviation.value.endsWith(".");
  if (
    isFinalAbbreviationPeriod
    && GERMAN_STRONG_SENTENCE_FINAL_ABBREVIATIONS.has(abbreviation.key)
    && textAfterIndexStartsSentence(value, abbreviation.end)
  ) {
    return false;
  }
  if (
    isFinalAbbreviationPeriod
    && GERMAN_CONTEXTUAL_SENTENCE_FINAL_ABBREVIATIONS.has(abbreviation.key)
    && textAfterIndexStartsSentence(value, abbreviation.end, { requireLikelyWord: true })
  ) {
    return false;
  }

  return true;
}

const ORDINAL_NOUNS = new Set([
  "januar", "februar", "märz", "maerz", "april", "mai", "juni", "juli", "august",
  "september", "oktober", "november", "dezember", "advent", "jahrhundert", "geburtstag",
  "stock", "etage", "klasse", "platz", "preis", "versuch", "mal", "bundesliga", "liga",
  "kapitel", "artikel", "abschnitt", "teil", "akt", "weltkrieg",
]);

function periodInsideNumberOrOrdinal(value, index) {
  if (!/\d/u.test(value[index - 1])) return false;
  if (/\d/u.test(value[index + 1])) return true;
  // Require evidence of an ordinal. A capital alone also fits "Ich bin 20. Meine …".
  const before = value.slice(0, index);
  if (!/(?<!\d[.,])\b\d{1,2}$/u.test(before)) return false;
  const next = /^[^\S\n]+(\p{L}+)/u.exec(value.slice(index + 1))?.[1];
  if (!next) return false;
  if (/^\p{Ll}/u.test(next) || ORDINAL_NOUNS.has(next.toLocaleLowerCase())) return true;
  return /\b(?:am|im|zum|vom)\s+\d{1,2}$/iu.test(before)
    && !LIKELY_ABBREVIATION_SENTENCE_START_WORDS.has(next.toLocaleLowerCase());
}

function sentenceBoundaryEndAt(value, index) {
  const char = value[index];
  if (char === "\n") {
    return index + 1;
  }
  if (!SENTENCE_END_RE.test(char)) {
    return null;
  }
  if (ellipsisContinuesSentenceAt(value, index)) {
    return null;
  }
  if (char === "." && (periodInsideNumberOrOrdinal(value, index) || periodIsProtectedAbbreviation(value, index))) {
    return null;
  }

  const dotRun = dotRunRangeAt(value, index);
  let end = dotRun ? dotRun.end : index + 1;
  while (end < value.length && CLOSING_SENTENCE_BOUNDARY_CHARS.includes(value[end])) end += 1;
  return end;
}

export function tokenizePracticeGerman(text) {
  const value = String(text || "");
  const segments = [];
  const tokens = [];
  let wordIndex = 0;

  for (const match of value.matchAll(PRACTICE_TEXT_SEGMENT_RE)) {
    const part = match[0];
    if (!part) {
      continue;
    }
    const start = Number.isInteger(match.index) ? match.index : 0;
    const end = start + part.length;

    if (/^\s+$/u.test(part)) {
      segments.push({
        text: part,
        kind: "whitespace",
        tokenIndex: -1,
        wordIndex: null,
        start,
        end,
      });
      continue;
    }

    const isWord = /[\p{L}\d]/u.test(part);
    const tokenIndex = tokens.length;
    tokens.push(part);
    segments.push({
      text: part,
      kind: isWord ? "word" : "punctuation",
      tokenIndex,
      wordIndex: isWord ? wordIndex : null,
      start,
      end,
    });
    if (isWord) {
      wordIndex += 1;
    }
  }

  return { segments, tokens };
}

export function sentenceContextRangeForSegment(text, segment) {
  const value = String(text || "");
  if (!value || !segment || !Number.isInteger(segment.start) || !Number.isInteger(segment.end)) {
    return {
      start: 0,
      end: value.length,
      context: value.trim(),
    };
  }

  let start = 0;
  for (let index = Math.max(0, segment.start - 1); index >= 0; index -= 1) {
    const boundary = sentenceBoundaryEndAt(value, index);
    if (boundary) {
      start = boundary;
      break;
    }
  }

  let end = value.length;
  for (let index = Math.min(value.length, segment.end); index < value.length; index += 1) {
    const boundary = sentenceBoundaryEndAt(value, index);
    if (boundary) {
      end = boundary;
      break;
    }
  }

  return {
    start,
    end,
    context: value.slice(start, end).trim() || value.trim(),
  };
}

export function sentenceEndIndexBetween(text, start, end) {
  const value = String(text || "");
  const sliceStart = Math.max(0, start);
  const sliceEnd = Math.max(sliceStart, end);
  for (let index = sliceStart; index < sliceEnd; index += 1) {
    const boundary = sentenceBoundaryEndAt(value, index);
    if (boundary) {
      return boundary - 1;
    }
  }
  return -1;
}

export function youtubeTranscriptContextRangeForSegment(
  text,
  segment,
  wordWindow = 30,
  preparedWordSegments = null,
) {
  const value = String(text || "");
  if (!value || !segment || !Number.isInteger(segment.wordIndex)) {
    return {
      start: 0,
      end: value.length,
      context: value.trim(),
      hidden_context: true,
    };
  }

  const wordSegments = Array.isArray(preparedWordSegments)
    ? preparedWordSegments
    : tokenizePracticeGerman(value).segments
      .filter((item) => item.kind === "word" && Number.isInteger(item.wordIndex));
  let selectedIndex = Number(segment.wordIndex);
  if (
    selectedIndex < 0
    || selectedIndex >= wordSegments.length
    || wordSegments[selectedIndex].wordIndex !== segment.wordIndex
  ) {
    let lower = 0;
    let upper = wordSegments.length - 1;
    selectedIndex = -1;
    while (lower <= upper) {
      const middle = Math.floor((lower + upper) / 2);
      const wordIndex = wordSegments[middle].wordIndex;
      if (wordIndex === segment.wordIndex) {
        selectedIndex = middle;
        break;
      }
      if (wordIndex < segment.wordIndex) {
        lower = middle + 1;
      } else {
        upper = middle - 1;
      }
    }
  }
  if (selectedIndex < 0) {
    return {
      start: 0,
      end: value.length,
      context: value.trim(),
      hidden_context: true,
    };
  }

  let startWordIndex = selectedIndex;
  let start = wordSegments[selectedIndex].start;
  let leftBoundaryFound = false;
  const leftLimit = Math.max(0, selectedIndex - wordWindow);
  for (let index = selectedIndex - 1; index >= leftLimit; index -= 1) {
    const boundaryIndex = sentenceEndIndexBetween(value, wordSegments[index].end, wordSegments[index + 1].start);
    if (boundaryIndex >= 0) {
      start = boundaryIndex + 1;
      leftBoundaryFound = true;
      break;
    }
    startWordIndex = index;
    start = wordSegments[index].start;
  }

  let endWordIndex = selectedIndex;
  let end = wordSegments[selectedIndex].end;
  let rightBoundaryFound = false;
  const rightLimit = Math.min(wordSegments.length - 1, selectedIndex + wordWindow);
  for (let index = selectedIndex; index <= rightLimit; index += 1) {
    endWordIndex = index;
    end = wordSegments[index].end;
    if (index >= wordSegments.length - 1) {
      break;
    }
    const boundaryIndex = sentenceEndIndexBetween(value, wordSegments[index].end, wordSegments[index + 1].start);
    if (boundaryIndex >= 0) {
      end = boundaryIndex + 1;
      rightBoundaryFound = true;
      break;
    }
  }

  const context = value.slice(start, end).trim();
  return {
    start,
    end,
    context,
    start_word_index: wordSegments[startWordIndex].wordIndex,
    end_word_index: wordSegments[endWordIndex].wordIndex + 1,
    hidden_context: !(leftBoundaryFound || rightBoundaryFound),
  };
}

export function sentenceContextForSegment(text, segment) {
  return sentenceContextRangeForSegment(text, segment).context;
}
