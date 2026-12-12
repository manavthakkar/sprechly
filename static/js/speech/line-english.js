// Saved line English for the Speech mode English pane. A long line is split into sentences so the
// pane follows playback one sentence at a time; this only works when the German and English have
// the same number of sentences, so a line whose counts differ stays whole.

// Longer English than this does not fit the three-line pane at full size.
export const LINE_ENGLISH_SPLIT_CHARS = 200;
// A paired English sentence is normally about half to twice as long as its German one. A pair far
// outside this range means the sentences are split differently, so the line stays whole. Very short
// pairs ("Ja." / "Yes, of course.") are not checked.
const PAIR_MIN_RATIO = 0.3;
const PAIR_MAX_RATIO = 3.5;
const PAIR_CHECK_MIN_CHARS = 25;

function sentencesPairUp(german, english) {
  if (Math.max(german.length, english.length) < PAIR_CHECK_MIN_CHARS) {
    return true;
  }
  const ratio = english.length / Math.max(1, german.length);
  return ratio >= PAIR_MIN_RATIO && ratio <= PAIR_MAX_RATIO;
}

// Mirrors sprechly/speech_translation.py: a full stop between digits ("100.000") is part of the number.
const SENTENCE_RE = /(?:[^.!?]|(?<=\d)\.(?=\d))+(?:[.!?]+["'»“”)\]]*|$)/gu;
// A full stop after a one- or two-digit ordinal ("20. Jahrhundert") or a single letter ("z. B.",
// "e.g.") rarely ends a sentence.
const NON_SENTENCE_END_RE = /(?:(?<!\d\.)\b\d{1,2}|(?<![\p{L}\p{N}_])\p{L})\.$/u;
// Common abbreviations that end with a full stop inside a sentence.
const ABBREVIATION_END_RE = /(?<![\p{L}])(?:dr|prof|mr|mrs|ms|st|vs|etc|bzw|usw|ca|evtl|ggf|inkl|nr|vgl|jh|mio|mrd)\.$/iu;

export function splitSentences(text) {
  const value = String(text || "").replace(/\s+/gu, " ").trim();
  const spans = [];
  for (const match of value.matchAll(SENTENCE_RE)) {
    const start = match.index;
    const end = start + match[0].length;
    if (!match[0].trim()) {
      continue;
    }
    const previous = spans.length ? value.slice(spans[spans.length - 1][0], spans[spans.length - 1][1]).trim() : "";
    const continues = spans.length > 0 && (
      NON_SENTENCE_END_RE.test(previous)
      || ABBREVIATION_END_RE.test(previous)
      || /^\p{Ll}/u.test(match[0].trimStart())
    );
    if (continues) {
      spans[spans.length - 1][1] = end;
    } else {
      spans.push([start, end]);
    }
  }
  return spans.map(([start, end]) => value.slice(start, end).trim());
}

// One source line's English as pane segments: [{ startWordIndex, endWordIndex, text }].
// countWords(text) must count words the way Speech mode does, so the sentences add up to the line.
export function lineEnglishSegments({ german, english, startWordIndex, endWordIndex, countWords }) {
  const text = String(english || "").trim();
  const whole = [{ startWordIndex, endWordIndex, text }];
  if (text.length <= LINE_ENGLISH_SPLIT_CHARS || typeof countWords !== "function") {
    return whole;
  }
  const germanSentences = splitSentences(german);
  const englishSentences = splitSentences(text);
  if (germanSentences.length < 2 || germanSentences.length !== englishSentences.length) {
    return whole;
  }
  const segments = [];
  let wordIndex = startWordIndex;
  for (let index = 0; index < germanSentences.length; index += 1) {
    const words = countWords(germanSentences[index]);
    if (!words || !sentencesPairUp(germanSentences[index], englishSentences[index])) {
      return whole;
    }
    segments.push({ startWordIndex: wordIndex, endWordIndex: wordIndex + words, text: englishSentences[index] });
    wordIndex += words;
  }
  return wordIndex === endWordIndex ? segments : whole;
}
