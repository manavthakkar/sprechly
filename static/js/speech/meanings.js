import { aiUsageText, ASK_AI_UNAVAILABLE_MESSAGE, setTextWithSettingsLink } from "../chatgpt.js";
import { uiIsGerman } from "../i18n/language.js";
import { localMeaningHeadings } from "../i18n/meaning.js";
import { uiText } from "../i18n/text.js";
import { itemIsYouTubeImport } from "../library/source-kind.js";
import { revealMeaning } from "../motion.js";

// Sentences longer than this many words get the trim slider in the meaning panel.
const SENTENCE_TRIM_MIN_WORDS = 12;
// Matches the "Corrected sentence" line of a meaning answer, bold or not.
export const CORRECTED_SENTENCE_LINE_RE =
  /^\s*(?:[-*]\s*)?(?:\*\*)?\s*corrected sentence\s*(?:\*\*)?\s*[:：]\s*(?:\*\*\s*)?(.*?)\s*$/imu;

const MEANING_LABEL_LINE_RE =
  /^(?:[-*]\s*)?(?:\*\*)?\s*(?:dictionary form|sentence translation|meaning in this sentence|other common meanings|word details|synonyms|useful notes|examples?|example sentence)\s*(?:\*\*)?\s*[:：]/iu;

// Finds the "Corrected sentence" label line and the sentence it carries, which
// the model sometimes puts on the next non-empty line instead.
function correctedSentenceLines(lines) {
  const labelIndex = lines.findIndex((line) => CORRECTED_SENTENCE_LINE_RE.test(line));
  if (labelIndex < 0) {
    return null;
  }
  const inline = String(lines[labelIndex].match(CORRECTED_SENTENCE_LINE_RE)?.[1] || "").trim();
  if (inline) {
    return { labelIndex, sentenceIndex: labelIndex, sentence: inline };
  }
  for (let index = labelIndex + 1; index < lines.length; index += 1) {
    const line = String(lines[index] || "").trim();
    if (!line) {
      continue;
    }
    // A heading or another of the answer's labels ("**Dictionary form:** ...",
    // "Dictionary form: ...") means the sentence is missing.
    return /^#{1,6}\s/u.test(line) || MEANING_LABEL_LINE_RE.test(line)
      ? { labelIndex, sentenceIndex: labelIndex, sentence: "" }
      : { labelIndex, sentenceIndex: index, sentence: line };
  }
  return { labelIndex, sentenceIndex: labelIndex, sentence: "" };
}

// Removes the "Corrected sentence" label and its sentence from a meaning so
// previews and review cards do not repeat it.
export function withoutCorrectedSentence(markdown) {
  const lines = String(markdown || "").split(/\r?\n/u);
  const found = correctedSentenceLines(lines);
  if (!found) {
    return String(markdown || "");
  }
  return lines
    .filter((_line, index) => index < found.labelIndex || index > found.sentenceIndex)
    .join("\n")
    .replace(/^\s*\n/u, "");
}

// "## Sentence translation" (optionally with a colon) or a bold
// "**Sentence translation:**" label, whose group holds any inline text.
// sprechly/vocab.py uses the same patterns when it saves a card.
const SENTENCE_TRANSLATION_HEADING_RE = /^\s{0,3}#{1,6}\s+sentence translation\s*[:：]?\s*#*\s*$/iu;
const SENTENCE_TRANSLATION_LABEL_RE =
  /^\s*(?:[-*]\s*)?\*\*\s*sentence translation\s*(?:\*\*\s*[:：]|[:：]\s*\*\*)\s*(.*?)\s*$/iu;
// A section ends at the next heading or bold label such as "**Dictionary form:**".
const MARKDOWN_SECTION_START_RE = /^\s{0,3}#{1,6}\s|^\s*(?:[-*]\s*)?\*\*[^*\n]+(?:\*\*\s*[:：]|[:：]\s*\*\*)/u;

function withoutSentenceTranslationSections(markdown, { onlyEmpty }) {
  const source = String(markdown || "");
  const lines = source.split(/\r?\n/u);
  const keptLines = [];
  let removed = false;
  let index = 0;
  while (index < lines.length) {
    const labelMatch = lines[index].match(SENTENCE_TRANSLATION_LABEL_RE);
    if (!SENTENCE_TRANSLATION_HEADING_RE.test(lines[index]) && !labelMatch) {
      keptLines.push(lines[index]);
      index += 1;
      continue;
    }
    let sectionEnd = lines.length;
    for (let end = index + 1; end < lines.length; end += 1) {
      if (MARKDOWN_SECTION_START_RE.test(lines[end])) {
        sectionEnd = end;
        break;
      }
    }
    const hasTranslation = Boolean(labelMatch?.[1])
      || lines.slice(index + 1, sectionEnd).some((line) => line.trim());
    if (onlyEmpty && hasTranslation) {
      keptLines.push(...lines.slice(index, sectionEnd));
    } else {
      removed = true;
    }
    index = sectionEnd;
  }
  return removed ? keptLines.join("\n").replace(/\n{3,}/gu, "\n\n").trim() : source;
}

// Removes "Sentence translation" sections the model left without a
// translation, so previews and review cards never show an empty section.
export function withoutEmptySentenceTranslation(markdown) {
  return withoutSentenceTranslationSections(markdown, { onlyEmpty: true });
}

// Removes the "Sentence translation" sections entirely, for short meaning
// snippets where a long English sentence would crowd out the meaning.
export function withoutSentenceTranslation(markdown) {
  return withoutSentenceTranslationSections(markdown, { onlyEmpty: false });
}

// A saved meaning as the learner reads it: with German headings and no English sentence in the German interface.
export function shownMeaning(markdown) {
  const source = withoutCorrectedSentence(markdown);
  return uiIsGerman() ? localMeaningHeadings(withoutSentenceTranslation(source)) : withoutEmptySentenceTranslation(source);
}

// The app finds the sections of a card by these English headings and shows them in German.
const GERMAN_EXPLANATION_RULES = [
  "Write every explanation in simple German with short sentences and common words. Use Swiss spelling: always ss, never ß.",
  "Keep the headings and labels of the structure below exactly as they are, in English. Apart from them, do not use any English.",
];

export function buildSpeechMeaningPrompt({
  word = "",
  surfaceWord = "",
  context = "",
  generateExampleSentence = false,
  includeCardHeading = false,
  correctTranscript = false,
} = {}) {
  const displayWord = String(surfaceWord || word || "").trim();
  const normalizedWord = String(word || displayWord).trim();
  const sentence = String(context || "").trim();
  const shouldGenerateExample = Boolean(generateExampleSentence);
  // Only YouTube transcripts ask for a corrected sentence.
  const shouldCorrectSentence = Boolean(correctTranscript) && !shouldGenerateExample;
  const german = uiIsGerman();
  return [
    german
      ? "You are a German tutor helping a learner (level B1 to B2) create a useful vocabulary flash card in German."
      : "You are a German tutor helping an English-speaking learner create a useful vocabulary flash card.",
    "",
    ...(german ? GERMAN_EXPLANATION_RULES : []),
    "Respond with Markdown only.",
    "Do not add greetings, praise, conversational filler, or closing remarks.",
    "Do not wrap the response in markdown code fences.",
    shouldGenerateExample
      ? "Create one natural German example sentence and explain the target word as it is used in that sentence."
      : "Focus on the target German word as it is used in the sentence.",
    "Keep the explanation clear, simple, practical, and suitable for later flash-card review.",
    "The flash card will be saved under the dictionary form, not necessarily the shown form.",
    "",
    "Use this exact structure:",
    "",
    ...(includeCardHeading ? [
      "# Vocabulary card: <target word exactly as entered>",
      "",
    ] : []),
    ...(shouldGenerateExample ? [
      "## Example sentence",
      "Give one natural, idiomatic German sentence using the target word or its grammatically appropriate inflected form.",
      "Write the German sentence as plain text on the next line.",
      "",
    ] : []),
    ...(!shouldCorrectSentence ? [] : [
      "**Corrected sentence:** <the sentence with only transcription errors fixed>",
      "",
    ]),
    "**Dictionary form:** <the dictionary form of the target German word>",
    "",
    ...(german ? [] : [
      "## Sentence translation",
      shouldGenerateExample
        ? "Translate the example sentence into natural English."
        : shouldCorrectSentence
          ? "Translate the corrected sentence into natural English."
          : "Translate the sentence into natural English.",
      "",
    ]),
    "## Meaning in this sentence",
    german
      ? "Explain in one or two simple German sentences what the target word means in this exact sentence. Do not use the target word itself in the explanation."
      : "Give a concise English meaning of the target word as used in this exact sentence.",
    "",
    "## Other common meanings",
    german
      ? "Explain other common meanings of the target word in simple German if they exist. If none are important, omit this section entirely."
      : "List other common English meanings of the target word if they exist. If none are important, write \"None important here.\"",
    "",
    "## Word details",
    "State the part of speech. If the target word is a noun as used here, include lemma, article, gender, and plural. If it is a verb, include the infinitive and a brief note on tense/form, separable/reflexive behavior, and useful auxiliary if applicable. For adjectives, include the positive base form. For other word types, include only practical details that matter in this sentence.",
    "",
    "## Synonyms",
    `List only proper German synonyms for the target word as used in this sentence, with ${german ? "a short German note on the difference" : "concise English glosses"} when helpful. If no proper synonyms are available, omit this Synonyms section entirely.`,
    "",
    "## Useful notes",
    "Explain grammar or usage that matters here, including case, prepositions, word order, separable verbs, reflexive usage, or common learner traps only when relevant.",
    "",
    "## Examples",
    `Give up to 5 distinct German example sentences using the target word, each with ${german ? "" : "an English translation and "}a short tense or usage label${german ? " in German" : ""}.`,
    "Use different tenses where natural. Each example must describe a clearly different real-world situation.",
    "Do not merely rewrite the same sentence idea in different tenses. Vary the subject, setting, nouns, verbs, and sentence structure.",
    "Avoid reusing the same non-target noun or scenario across most examples.",
    "Use exactly this format for every example item:",
    "1. **<German example sentence>**",
    german ? "   *(<tense or usage label>)*" : "   <English translation>. *(<tense or usage label>*)",
    "Keep the numbering consecutive.",
    "",
    "Dictionary form rules:",
    "- For a verb form such as \"gesagt\", write \"sagen\".",
    "- For a verb form such as \"läuft\", write \"laufen\".",
    "- For an adjective form such as \"kleinen\", write \"klein\".",
    "- For a noun form such as \"Häusern\", include the nominative singular article plus lemma, for example \"das Haus\".",
    "- For a noun form such as \"Zimmer\", write \"das Zimmer\".",
    "- For reflexive verbs, include \"sich\" when it belongs to the dictionary form, for example \"sich erinnern\".",
    "- Include an article in the Dictionary form line only for nouns. Do not include an article for verbs, adjectives, adverbs, pronouns, prepositions, or other non-noun word types.",
    "",
    ...(!shouldCorrectSentence ? [] : [
      "Corrected sentence rules:",
      "- The sentence may come from an automatically generated transcript of spoken German.",
      "- Fix only speech-recognition errors: similar-sounding wrong words (for example \"ausdrucken\" where \"ausdrücken\" was said), missing umlauts or ß, capitalization, and punctuation.",
      "- Keep the speaker's own wording, word order, and grammar, even when it is not standard German. Do not rephrase, shorten, or complete the sentence.",
      "- If nothing needs fixing, repeat the sentence unchanged.",
      "- If the target word itself was misrecognized, explain the corrected word everywhere in your answer, including the Dictionary form line.",
      "",
    ]),
    `Target word as shown: "${displayWord}"`,
    `Normalized word: "${normalizedWord}"`,
    ...(shouldGenerateExample ? [] : [`Sentence: "${sentence}"`]),
  ].join("\n");
}

function defaultNormalizeNote(value) {
  return String(value || "").trim();
}

function defaultNormalizeVocabWord(value) {
  return String(value || "").trim().toLocaleLowerCase();
}

function defaultTokenizeGerman(text) {
  const source = String(text || "");
  const segments = [];
  let wordIndex = 0;
  for (const match of source.matchAll(/\S+/gu)) {
    segments.push({
      kind: "word",
      text: match[0],
      start: match.index || 0,
      end: (match.index || 0) + match[0].length,
      wordIndex,
    });
    wordIndex += 1;
  }
  return { segments };
}

function defaultSentenceContextRange(text) {
  const context = String(text || "");
  return {
    context,
    start: 0,
    end: context.length,
  };
}

export function createSpeechMeaningHelpers({
  normalizePracticeLineNote = defaultNormalizeNote,
  normalizeVocabLemma = defaultNormalizeNote,
  normalizeVocabWord = defaultNormalizeVocabWord,
  sentenceContextForSegment = (text) => String(text || "").trim(),
  sentenceContextRangeForSegment = defaultSentenceContextRange,
  tokenizePracticeGerman = defaultTokenizeGerman,
} = {}) {
  function lemmaFromMeaningMarkdown(markdown) {
    const source = normalizePracticeLineNote(markdown);
    if (!source) {
      return "";
    }

    const match = source.match(/^\s*(?:[-*]\s*)?(?:\*\*)?\s*(?:dictionary form|lemma|base form|infinitive)\s*(?:\*\*)?\s*[:：]\s*(.+?)\s*$/imu);
    return normalizeVocabLemma(match?.[1] || "");
  }

  function correctedSentenceFromMeaningMarkdown(markdown) {
    const found = correctedSentenceLines(normalizePracticeLineNote(markdown).split(/\r?\n/u));
    return String(found?.sentence || "")
      .replace(/^\*{1,2}(.+?)\*{1,2}$/u, "$1")
      .trim();
  }

  function foldedCorrectionWord(value) {
    return String(value || "")
      .toLocaleLowerCase()
      .replace(/ß/gu, "ss")
      .normalize("NFD")
      .replace(/\p{M}/gu, "");
  }

  // Checks an LLM-corrected transcript sentence against the sentence it should
  // fix. Returns null when there is nothing to change, { applied: false } when
  // the correction looks like a rewrite or belongs to a different part of the
  // text, and otherwise the corrected sentence, the corrected form of the
  // selected word, and which corrected words changed.
  function minorSentenceCorrection(source, corrected, selectedWordIndex = -1) {
    const sourceText = String(source || "").trim();
    let correctedText = String(corrected || "").trim();
    // Strip quotes the model wrapped around the whole sentence, but never
    // quotes that belong inside it ("Ja", sagte er, "gut").
    const wrappingQuotes = { "\"": "\"", "„": "“", "“": "”", "‚": "‘", "»": "«", "«": "»", "'": "'" };
    const wraps = (text) => {
      const close = wrappingQuotes[text[0]];
      const inner = text.slice(1, -1);
      return Boolean(close) && text.length > 2 && text.endsWith(close)
        && !inner.includes(text[0]) && !inner.includes(close);
    };
    if (wraps(correctedText) && !wraps(sourceText)) {
      correctedText = correctedText.slice(1, -1).trim();
    }
    if (!sourceText || !correctedText || correctedText === sourceText) {
      return null;
    }

    const sourceWords = speechMeaningContextWordSegments(sourceText);
    const correctedWords = speechMeaningContextWordSegments(correctedText);
    if (!sourceWords.length || !correctedWords.length) {
      return { applied: false };
    }

    const sourceFolded = sourceWords.map((word) => foldedCorrectionWord(word.text));
    const correctedFolded = correctedWords.map((word) => foldedCorrectionWord(word.text));
    const lengths = Array.from(
      { length: sourceWords.length + 1 },
      () => new Array(correctedWords.length + 1).fill(0),
    );
    for (let i = sourceWords.length - 1; i >= 0; i -= 1) {
      for (let j = correctedWords.length - 1; j >= 0; j -= 1) {
        lengths[i][j] = sourceFolded[i] === correctedFolded[j]
          ? lengths[i + 1][j + 1] + 1
          : Math.max(lengths[i + 1][j], lengths[i][j + 1]);
      }
    }

    // Align matching words, then pair the gaps between them: equal-length
    // gaps word by word (das -> dass), and several source words merged into
    // one corrected word (auf geschrieben -> aufgeschrieben) all to that word.
    const alignment = new Map();
    const splitCorrectedSources = new Map();
    const splitSpans = new Map();
    let gapStart = [0, 0];
    const pairGap = (sourceEnd, correctedEnd) => {
      const [sourceStart, correctedStart] = gapStart;
      const sourceCount = sourceEnd - sourceStart;
      const correctedCount = correctedEnd - correctedStart;
      if (sourceCount === correctedCount) {
        for (let offset = 0; offset < sourceCount; offset += 1) {
          alignment.set(sourceStart + offset, correctedStart + offset);
        }
      } else if (correctedCount === 1 && sourceCount > 1) {
        for (let index = sourceStart; index < sourceEnd; index += 1) {
          alignment.set(index, correctedStart);
        }
      } else if (sourceCount === 1 && correctedCount > 1) {
        // garnicht -> gar nicht: every corrected word comes from the one
        // source word, which maps to the first of them.
        alignment.set(sourceStart, correctedStart);
        splitSpans.set(sourceStart, [correctedStart, correctedEnd]);
        for (let index = correctedStart + 1; index < correctedEnd; index += 1) {
          splitCorrectedSources.set(index, sourceStart);
        }
      }
    };
    let i = 0;
    let j = 0;
    while (i < sourceWords.length && j < correctedWords.length) {
      if (sourceFolded[i] === correctedFolded[j]) {
        pairGap(i, j);
        alignment.set(i, j);
        i += 1;
        j += 1;
        gapStart = [i, j];
      } else if (lengths[i + 1][j] >= lengths[i][j + 1]) {
        i += 1;
      } else {
        j += 1;
      }
    }
    pairGap(sourceWords.length, correctedWords.length);

    const sourceIndexByCorrected = new Map(splitCorrectedSources);
    for (const [sourceIndex, correctedIndex] of alignment) {
      if (!sourceIndexByCorrected.has(correctedIndex)) {
        sourceIndexByCorrected.set(correctedIndex, sourceIndex);
      }
    }
    // A correction for a wider or narrower part of the text leaves words
    // unaligned at an edge; a rewrite changes too many words.
    const edgesAligned = alignment.has(0)
      && alignment.has(sourceWords.length - 1)
      && sourceIndexByCorrected.has(0)
      && sourceIndexByCorrected.has(correctedWords.length - 1);
    const editedWordCount = correctedWords.filter((_word, index) => {
      const sourceIndex = sourceIndexByCorrected.get(index);
      return sourceIndex === undefined || sourceFolded[sourceIndex] !== correctedFolded[index];
    }).length + sourceWords.filter((_word, index) => !alignment.has(index)).length;
    const longest = Math.max(sourceWords.length, correctedWords.length);
    // At least half the words must survive (ignoring case and umlauts), so a
    // short sentence cannot be swapped for a different one.
    if (
      lengths[0][0] < Math.ceil(longest / 2)
      || !edgesAligned
      || Math.abs(sourceWords.length - correctedWords.length) > 2
      || editedWordCount > Math.max(2, Math.ceil(longest * 0.25))
    ) {
      return { applied: false };
    }

    const changedWordIndexes = correctedWords
      .map((word, index) => {
        const sourceIndex = sourceIndexByCorrected.get(index);
        return sourceIndex === undefined || sourceWords[sourceIndex].text !== word.text ? index : -1;
      })
      .filter((index) => index >= 0);
    const correctedIndex = alignment.get(selectedWordIndex);
    const [spanStart, spanEnd] = splitSpans.get(selectedWordIndex)
      || (correctedIndex === undefined ? [] : [correctedIndex, correctedIndex + 1]);
    return {
      applied: true,
      sentence: correctedText,
      surfaceWord: spanStart === undefined
        ? ""
        : correctedText.slice(correctedWords[spanStart].start, correctedWords[spanEnd - 1].end),
      changedWordIndexes,
    };
  }

  function normalizeSpeechMeaningTokenIndex(value) {
    return value === null || value === undefined ? "" : String(value).trim();
  }

  function normalizeSpeechMeaningOccurrenceIndex(value) {
    return value === null || value === undefined ? "" : String(value).trim();
  }

  function normalizedSpeechMeaningContext(value) {
    return String(value || "").replace(/\s+/gu, " ").trim();
  }

  function normalizeSpeechMeaningSurface(value) {
    return normalizeVocabWord(value).toLocaleLowerCase();
  }

  function speechMeaningRenderLookupKey(normalizedContext, surface) {
    return JSON.stringify([normalizedContext, surface]);
  }

  // Long transcripts have hundreds of source lines and this runs once per
  // sentence while rendering, so each line's normalized text is cached.
  const normalizedSourceLineGermanCache = new WeakMap();

  function normalizedSourceLineGerman(sourceLine) {
    const german = String(sourceLine?.german || "");
    if (!sourceLine || typeof sourceLine !== "object") {
      return normalizedSpeechMeaningContext(german);
    }
    const cached = normalizedSourceLineGermanCache.get(sourceLine);
    if (cached?.german === german) {
      return cached.normalized;
    }
    const normalized = normalizedSpeechMeaningContext(german);
    normalizedSourceLineGermanCache.set(sourceLine, { german, normalized });
    return normalized;
  }

  function speechMeaningSourceLineIdForLineContext(line, context = "") {
    const fallbackLineId = Math.max(0, Number(line?.id) || 0);
    const normalizedContext = normalizedSpeechMeaningContext(context);
    const sourceLines = Array.isArray(line?.speech_source_lines)
      ? line.speech_source_lines
      : [];
    if (!normalizedContext || !sourceLines.length) {
      return fallbackLineId;
    }

    const sourceLine = sourceLines.find((sourceLineItem) => (
      Math.max(0, Number(sourceLineItem?.id) || 0)
      && normalizedSourceLineGerman(sourceLineItem).includes(normalizedContext)
    ));
    return Math.max(0, Number(sourceLine?.id) || fallbackLineId);
  }

  function speechMeaningPersistenceKey({
    lineId = 0,
    tokenIndex = "",
    surfaceWord = "",
    context = "",
  } = {}) {
    return JSON.stringify([
      Math.max(0, Number(lineId) || 0),
      normalizeSpeechMeaningTokenIndex(tokenIndex),
      String(surfaceWord || "").trim(),
      String(context || "").trim(),
    ]);
  }

  function speechMeaningRequestKey({
    word = "",
    surfaceWord = "",
    context = "",
    prompt = "",
    lineId = 0,
    tokenIndex = "",
  } = {}) {
    return JSON.stringify([
      Math.max(0, Number(lineId) || 0),
      normalizeSpeechMeaningTokenIndex(tokenIndex),
      normalizeSpeechMeaningSurface(surfaceWord || word),
      normalizedSpeechMeaningContext(context),
      String(prompt || "").trim(),
    ]);
  }

  function speechMeaningOccurrenceStatsForLine(
    line,
    {
      tokenIndex = "",
      word = "",
      surfaceWord = "",
      context = "",
    } = {},
  ) {
    const german = String(line?.german || "");
    const normalizedContext = normalizedSpeechMeaningContext(context);
    const surface = normalizeSpeechMeaningSurface(surfaceWord || word);
    const normalizedTokenIndex = normalizeSpeechMeaningTokenIndex(tokenIndex);
    if (!german || !normalizedContext || !surface) {
      return {
        occurrenceIndex: "",
        occurrenceCount: 0,
      };
    }

    const tokenized = tokenizePracticeGerman(german);
    let occurrenceCount = 0;
    let occurrenceIndex = "";

    for (const segment of tokenized.segments) {
      if (segment.kind !== "word") {
        continue;
      }
      if (normalizeSpeechMeaningSurface(segment.text) !== surface) {
        continue;
      }
      if (normalizedSpeechMeaningContext(sentenceContextForSegment(german, segment)) !== normalizedContext) {
        continue;
      }
      if (normalizeSpeechMeaningTokenIndex(segment.wordIndex) === normalizedTokenIndex) {
        occurrenceIndex = String(occurrenceCount);
      }
      occurrenceCount += 1;
    }

    return {
      occurrenceIndex,
      occurrenceCount,
    };
  }

  // Meanings and marks share the stored word fields and dedupe rules.
  function normalizeStoredSpeechWordEntries(items, buildEntry) {
    if (!Array.isArray(items)) {
      return [];
    }

    const entries = [];
    const seen = new Set();
    for (const item of items) {
      if (!item || typeof item !== "object") {
        continue;
      }
      const key = String(item.key || "").trim();
      const context = String(item.context || "").trim();
      if (!key || !context) {
        continue;
      }
      const dedupeKey = key.toLocaleLowerCase();
      if (seen.has(dedupeKey)) {
        continue;
      }
      const extra = buildEntry(item);
      if (!extra) {
        continue;
      }
      seen.add(dedupeKey);
      entries.push({
        key,
        token_index: normalizeSpeechMeaningTokenIndex(item.token_index),
        occurrence_index: normalizeSpeechMeaningOccurrenceIndex(item.occurrence_index),
        word: String(item.word || "").trim(),
        surface_word: String(item.surface_word || item.word || "").trim(),
        context,
        ...extra,
      });
    }
    return entries;
  }

  function normalizePracticeLineSpeechMeanings(items) {
    const meanings = normalizeStoredSpeechWordEntries(items, (item) => {
      const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
      if (!meaningMarkdown) {
        return null;
      }
      return {
        lemma: normalizeVocabLemma(item.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
        meaning_markdown: meaningMarkdown,
        updated_at: String(item.updated_at || "").trim(),
      };
    });

    meanings.sort((left, right) => {
      const updatedComparison = right.updated_at.localeCompare(left.updated_at);
      if (updatedComparison !== 0) {
        return updatedComparison;
      }
      return right.key.localeCompare(left.key);
    });
    return meanings;
  }

  function normalizePracticeLineSpeechMarks(items) {
    return normalizeStoredSpeechWordEntries(items, (item) => ({
      marked_at: String(item.marked_at || "").trim(),
    }));
  }

  // Same word as the server's clear_speech_marks_for_word: exact key, or same
  // context and surface with a matching token or occurrence index.
  function storedSpeechWordIsSameWord(entry, { key, tokenIndex, occurrenceIndex, surfaceWord, context }) {
    const normalizedKey = String(key || "").trim().toLocaleLowerCase();
    if (normalizedKey && String(entry?.key || "").trim().toLocaleLowerCase() === normalizedKey) {
      return true;
    }
    if (
      normalizedSpeechMeaningContext(entry?.context) !== normalizedSpeechMeaningContext(context)
      || normalizeSpeechMeaningSurface(entry?.surface_word || entry?.word) !== normalizeSpeechMeaningSurface(surfaceWord)
    ) {
      return false;
    }
    const token = normalizeSpeechMeaningTokenIndex(tokenIndex);
    const occurrence = normalizeSpeechMeaningOccurrenceIndex(occurrenceIndex);
    return Boolean(
      (token && entry?.token_index === token)
      || (occurrence && entry?.occurrence_index === occurrence)
    );
  }

  function speechMeaningSurfaceAppearsInText(meaning, text) {
    const surface = normalizeSpeechMeaningSurface(meaning?.surface_word || meaning?.word);
    if (!surface) {
      return false;
    }

    const tokenized = tokenizePracticeGerman(text);
    return tokenized.segments.some((segment) => (
      segment.kind === "word"
      && normalizeSpeechMeaningSurface(segment.text) === surface
    ));
  }

  function speechMeaningAppliesToLine(meaning, line) {
    const context = normalizedSpeechMeaningContext(meaning?.context);
    const lineText = normalizedSpeechMeaningContext(line?.german);
    if (!context || !lineText) {
      return false;
    }

    if (lineText === context || lineText.includes(context)) {
      return true;
    }

    return context.includes(lineText) && speechMeaningSurfaceAppearsInText(meaning, lineText);
  }

  function distributeStoredSpeechWordsToMatchingLines(lines, field, normalizeEntries) {
    const allEntries = [];
    const seen = new Set();
    for (const line of lines) {
      for (const entry of normalizeEntries(line?.[field])) {
        const key = String(entry.key || "").trim().toLocaleLowerCase();
        if (!key || seen.has(key)) {
          continue;
        }
        seen.add(key);
        allEntries.push(entry);
      }
    }

    if (!allEntries.length) {
      return lines;
    }

    let changed = false;
    const normalizedLines = lines.map((line) => {
      const ownEntries = normalizeEntries(line?.[field]);
      const ownKeys = new Set(ownEntries.map((entry) => String(entry.key || "").trim().toLocaleLowerCase()));
      const inheritedEntries = allEntries.filter((entry) => (
        !ownKeys.has(String(entry.key || "").trim().toLocaleLowerCase())
        && speechMeaningAppliesToLine(entry, line)
      ));
      if (!inheritedEntries.length) {
        return line;
      }

      changed = true;
      return {
        ...line,
        [field]: normalizeEntries([
          ...ownEntries,
          ...inheritedEntries,
        ]),
      };
    });

    return changed ? normalizedLines : lines;
  }

  // Marks follow the same lines as meanings so both show on a split context.
  function distributeSpeechMeaningsToMatchingLines(lines) {
    if (!Array.isArray(lines) || lines.length < 2) {
      return Array.isArray(lines) ? lines : [];
    }

    const withMeanings = distributeStoredSpeechWordsToMatchingLines(
      lines,
      "speech_meanings",
      normalizePracticeLineSpeechMeanings,
    );
    return distributeStoredSpeechWordsToMatchingLines(
      withMeanings,
      "speech_marks",
      normalizePracticeLineSpeechMarks,
    );
  }

  function indexStoredSpeechWords(items) {
    const exactKeys = new Set();
    const byContextSurface = new Map();
    for (const item of Array.isArray(items) ? items : []) {
      const key = String(item?.key || "").trim();
      if (key) {
        exactKeys.add(key);
      }

      const normalizedContext = normalizedSpeechMeaningContext(item?.context);
      const surface = normalizeSpeechMeaningSurface(item?.surface_word || item?.word);
      if (!normalizedContext || !surface) {
        continue;
      }

      const lookupKey = speechMeaningRenderLookupKey(normalizedContext, surface);
      if (!byContextSurface.has(lookupKey)) {
        byContextSurface.set(lookupKey, []);
      }
      byContextSurface.get(lookupKey).push({
        occurrenceIndex: normalizeSpeechMeaningOccurrenceIndex(item?.occurrence_index),
        tokenIndex: normalizeSpeechMeaningTokenIndex(item?.token_index),
      });
    }
    return {
      exactKeys,
      byContextSurface,
      empty: exactKeys.size === 0 && byContextSurface.size === 0,
    };
  }

  const resolvedWordIndexCache = new WeakMap();

  function createSpeechMeaningRenderLookup(line, german, tokenized) {
    const wordMetaByIndex = new Map();
    const occurrenceCounts = new Map();
    const sourceLineIdByContext = new Map();
    let previousRange = null;

    const resolved = line?.speech_word_state;
    let resolvedIndices = resolved && resolvedWordIndexCache.get(resolved);
    if (resolved && !resolvedIndices) {
      resolvedIndices = { meanings: new Set(resolved.meaning_token_indices), marks: new Set(resolved.marked_token_indices) };
      resolvedWordIndexCache.set(resolved, resolvedIndices);
    }
    const meaningIndex = indexStoredSpeechWords(resolved ? [] : line?.speech_meanings);
    const markIndex = indexStoredSpeechWords(resolved ? [] : line?.speech_marks);
    const hasStoredMeanings = !meaningIndex.empty || !markIndex.empty;

    const contextForSegment = (segment) => {
      if (
        previousRange
        && segment.start >= previousRange.start
        && segment.end <= previousRange.end
      ) {
        return previousRange.context;
      }

      previousRange = sentenceContextRangeForSegment(german, segment, tokenized);
      return previousRange.context;
    };

    for (const segment of tokenized.segments) {
      if (segment.kind !== "word") {
        continue;
      }

      const range = previousRange
        && segment.start >= previousRange.start
        && segment.end <= previousRange.end
        ? previousRange
        : sentenceContextRangeForSegment(german, segment, tokenized);
      previousRange = range;
      const context = range.context;
      if (!hasStoredMeanings) {
        wordMetaByIndex.set(segment.wordIndex, { context, range });
        continue;
      }
      const normalizedContext = normalizedSpeechMeaningContext(context);
      const surface = normalizeSpeechMeaningSurface(segment.text);
      const occurrenceKey = speechMeaningRenderLookupKey(normalizedContext, surface);
      const occurrenceIndex = occurrenceCounts.get(occurrenceKey) || 0;
      occurrenceCounts.set(occurrenceKey, occurrenceIndex + 1);
      wordMetaByIndex.set(segment.wordIndex, {
        context,
        range,
        normalizedContext,
        surface,
        occurrenceKey,
        occurrenceIndex: String(occurrenceIndex),
      });
    }

    if (hasStoredMeanings) {
      for (const meta of wordMetaByIndex.values()) {
        meta.occurrenceCount = occurrenceCounts.get(meta.occurrenceKey) || 0;
      }
    }

    const sourceLineIdForContext = (context) => {
      const normalizedContext = normalizedSpeechMeaningContext(context);
      if (!sourceLineIdByContext.has(normalizedContext)) {
        sourceLineIdByContext.set(
          normalizedContext,
          speechMeaningSourceLineIdForLineContext(line, context),
        );
      }
      return sourceLineIdByContext.get(normalizedContext);
    };

    return {
      contextRangeForSegment(segment) {
        return wordMetaByIndex.get(segment.wordIndex)?.range || contextForSegment(segment);
      },
      contextForSegment(segment) {
        return wordMetaByIndex.get(segment.wordIndex)?.context || contextForSegment(segment);
      },
      hasMeaningForSegment(segment) {
        return resolvedIndices ? resolvedIndices.meanings.has(segment.wordIndex) : storedWordMatchesSegment(meaningIndex, segment);
      },
      hasMarkForSegment(segment) {
        return resolvedIndices ? resolvedIndices.marks.has(segment.wordIndex) : storedWordMatchesSegment(markIndex, segment);
      },
    };

    function storedWordMatchesSegment(index, segment) {
      if (index.empty) {
        return false;
      }
      const meta = wordMetaByIndex.get(segment.wordIndex);
      if (!meta?.normalizedContext || !meta.surface) {
        return false;
      }

      const exactKey = speechMeaningPersistenceKey({
        lineId: sourceLineIdForContext(meta.context),
        tokenIndex: segment.wordIndex,
        surfaceWord: segment.text,
        context: meta.context,
      });
      if (index.exactKeys.has(exactKey)) {
        return true;
      }

      const matches = index.byContextSurface.get(
        speechMeaningRenderLookupKey(meta.normalizedContext, meta.surface),
      ) || [];
      if (!matches.length) {
        return false;
      }

      const occurrenceMatch = matches.some((item) => (
        item.occurrenceIndex
        && item.occurrenceIndex === meta.occurrenceIndex
      ));
      if (occurrenceMatch) {
        return true;
      }

      const tokenIndex = normalizeSpeechMeaningTokenIndex(segment.wordIndex);
      const tokenMatch = tokenIndex && matches.some((item) => item.tokenIndex === tokenIndex);
      if (tokenMatch) {
        return true;
      }

      return meta.occurrenceCount === 1 && matches.length === 1;
    }
  }

  function speechMeaningContextWordSegments(context) {
    return (tokenizePracticeGerman(String(context || "")).segments || [])
      .filter((segment) => segment.kind === "word");
  }

  // Maps a word-boundary trim ({ start, end }) onto the context text. The kept
  // text runs from the first kept word through any punctuation before the next
  // word, minus a dangling comma-like separator so prompts and audio end cleanly.
  function speechMeaningContextTrimRange(context, trim, cachedWords = null) {
    const text = String(context || "");
    if (!trim) {
      return { start: 0, end: text.length, context: text.trim(), trimmed: false, startWord: 0 };
    }
    const words = cachedWords || speechMeaningContextWordSegments(text);
    const start = Math.max(0, Math.min(Number(trim?.start) || 0, words.length - 1));
    const end = Math.max(start + 1, Math.min(Number(trim?.end) || words.length, words.length));
    if (!words.length || (start === 0 && end === words.length)) {
      return { start: 0, end: text.length, context: text.trim(), trimmed: false, startWord: 0 };
    }

    // Keep opening quotes or brackets attached to the first kept word so they
    // stay paired with the closing marks kept at the end.
    let startChar = start === 0 ? 0 : words[start].start;
    while (startChar > 0 && start > 0 && /["'„“‚‘»«(\[]/u.test(text[startChar - 1])) {
      startChar -= 1;
    }
    let endChar = end >= words.length ? text.length : words[end].start;
    const kept = text.slice(startChar, endChar);
    // Drop an opening quote or bracket that belonged to the next word, then
    // any dangling separator.
    const keptEnd = kept
      .replace(/\s+["'„“‚‘»«(\[]+$/u, "")
      .replace(/[\s,;:\-–—]+$/u, "")
      .length;
    endChar = startChar + Math.max(keptEnd, words[end - 1].end - startChar);
    return {
      start: startChar,
      end: endChar,
      context: text.slice(startChar, endChar).trim(),
      trimmed: true,
      startWord: start,
    };
  }

  return {
    buildSpeechMeaningPrompt,
    correctedSentenceFromMeaningMarkdown,
    createSpeechMeaningRenderLookup,
    distributeSpeechMeaningsToMatchingLines,
    lemmaFromMeaningMarkdown,
    minorSentenceCorrection,
    normalizePracticeLineSpeechMarks,
    normalizePracticeLineSpeechMeanings,
    normalizeSpeechMeaningOccurrenceIndex,
    normalizeSpeechMeaningSurface,
    normalizeSpeechMeaningTokenIndex,
    normalizedSpeechMeaningContext,
    speechMeaningContextTrimRange,
    speechMeaningContextWordSegments,
    speechMeaningOccurrenceStatsForLine,
    speechMeaningPersistenceKey,
    speechMeaningRenderLookupKey,
    speechMeaningRequestKey,
    speechMeaningSourceLineIdForLineContext,
    storedSpeechWordIsSameWord,
    tokenizePracticeGerman,
  };
}

function noop() {}

function defaultRenderMarkdownPreview(container, markdown) {
  container.textContent = String(markdown || "");
}

export function createSpeechMeaningsController({
  state,
  helpers,
  refs = {},
  callbacks = {},
  constants = {},
  windowRef = window,
} = {}) {
  const {
    controlPanel,
    contextHeaderActions,
    endSpeechButton,
    notesEditModeButton,
    notesPreviewModeButton,
    pendingMeaningsButton,
    sentenceCard,
    speechControlActions,
    speechControlPanel,
    speechPlayPauseButton,
    transcriptList,
    transcriptPanel,
  } = refs;
  const {
    applyUpdatedSavedItem = noop,
    centerSpeechFocusWord = noop,
    clearVocabSaveState = noop,
    clearWordHighlightClasses = noop,
    confirmPracticeLoss,
    currentLine = () => null,
    currentPracticeSourceItem = () => null,
    currentSessionIsSpeech = () => false,
    emptyVocabMeaningState = () => ({}),
    ensureSpeechMode = async () => false,
    flashSpeechStatus = noop,
    getApi = () => {
      throw new Error("Sprechly API module is not loaded.");
    },
    moveSpeechCursorToWord = noop,
    normalizePracticeLineNote = defaultNormalizeNote,
    normalizePracticeNoteDraftValue = defaultNormalizeNote,
    normalizeVocabLemma = defaultNormalizeNote,
    normalizeVocabWord = defaultNormalizeNote,
    pausePlaybackForVocabLookup = async () => {},
    renderContextPanel = noop,
    renderMarkdownPreview = defaultRenderMarkdownPreview,
    renderPracticeSidebar = noop,
    practiceItemIsYouTubeSource = () => false,
    saveCurrentVocabCard = async () => {},
    saveVocabBookmarkIcon = () => "",
    seekSpeechSourceAudioToWord = noop,
    setSentenceCardFromLine = noop,
    setSpeechPracticePhase = noop,
    speechWordElements: cachedSpeechWordElements = () => [],
    syncActiveVocabSaveState = () => false,
    syncSelectedSentenceWord = noop,
    syncSpeechPlayPauseButtonState = noop,
    updateProgress = noop,
    vocabBackendBlocked = () => false,
    vocabBackendUnavailableMessage = () => "",
    writeClipboardText = async () => {},
  } = callbacks;
  const {
    loadingMessage = "Asking AI… This may take some time.",
  } = constants;
  const documentRef = windowRef.document || globalThis.document;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  const HTMLButtonElementClass = windowRef.HTMLButtonElement || globalThis.HTMLButtonElement;
  const HTMLTextAreaElementClass = windowRef.HTMLTextAreaElement || globalThis.HTMLTextAreaElement;
  const timerByKey = new Map();
  let transientStatusTimer = null;
  let promptCopiedTimer = null;
  let statusAnnouncer = null;
  let transcriptCorrectionStatusTimer = null;
  let lastPendingSlug = "";
  let lastPendingIndex = -1;
  let lastIndicatorState = Symbol();
  // Set while a sentence-trim thumb is held, so a panel rebuild cannot cut
  // the drag short; the deferred render runs on release.
  let trimDrag = null;

  function deferRenderForTrimDrag() {
    if (!trimDrag) {
      return false;
    }
    trimDrag.renderPending = true;
    return true;
  }

  function isHTMLElement(value) {
    return typeof HTMLElementClass === "function" && value instanceof HTMLElementClass;
  }

  function isHTMLButtonElement(value) {
    return typeof HTMLButtonElementClass === "function" && value instanceof HTMLButtonElementClass;
  }

  function createElement(tagName) {
    return documentRef.createElement(tagName);
  }

  // Success messages are not shown in the panel (the copy tick and the
  // preview show them), so a persistent live region reads them out.
  function announceSpeechMeaningStatus(message) {
    const body = documentRef?.body;
    if (!body || typeof body.append !== "function") {
      return;
    }
    if (!statusAnnouncer || statusAnnouncer.isConnected === false) {
      statusAnnouncer = createElement("p");
      statusAnnouncer.className = "speech-meaning-announcer";
      statusAnnouncer.setAttribute("role", "status");
      body.append(statusAnnouncer);
    }
    const announcer = statusAnnouncer;
    // Clear first so the same message is announced again.
    announcer.textContent = "";
    windowRef.setTimeout(() => {
      announcer.textContent = message;
    }, 50);
  }

  function vocabMeaningActive() {
    return state.vocab.mode === "vocab"
      && Boolean(state.vocab.word)
      && Boolean(state.vocab.context);
  }

  function speechMeaningActive() {
    return currentSessionIsSpeech() && vocabMeaningActive();
  }

  function transcriptCorrectionState() {
    if (!state.vocab.transcriptCorrection || typeof state.vocab.transcriptCorrection !== "object") {
      state.vocab.transcriptCorrection = {
        editing: false,
        saving: false,
        value: "",
        initialValue: "",
        status: "",
        error: false,
      };
    }
    return state.vocab.transcriptCorrection;
  }

  function resetTranscriptCorrectionState({ preserveStatus = false } = {}) {
    const previousStatus = preserveStatus ? transcriptCorrectionState().status : "";
    const previousError = preserveStatus ? transcriptCorrectionState().error : false;
    state.vocab.transcriptCorrection = {
      editing: false,
      saving: false,
      value: "",
      initialValue: "",
      status: previousStatus,
      error: previousError,
    };
  }

  function clearTranscriptCorrectionStatusTimer() {
    if (!transcriptCorrectionStatusTimer) {
      return;
    }

    windowRef.clearTimeout(transcriptCorrectionStatusTimer);
    transcriptCorrectionStatusTimer = null;
  }

  function scheduleTranscriptCorrectionStatusClear(status) {
    clearTranscriptCorrectionStatusTimer();
    transcriptCorrectionStatusTimer = windowRef.setTimeout(() => {
      transcriptCorrectionStatusTimer = null;
      const correction = transcriptCorrectionState();
      if (correction.status !== status || correction.error || correction.editing || correction.saving) {
        return;
      }
      correction.status = "";
      renderContextPanel();
    }, 3000);
  }

  function currentTranscriptCorrectionWordIndex() {
    const wordIndex = Number.parseInt(state.vocab.tokenIndex, 10);
    return Number.isInteger(wordIndex) && wordIndex >= 0 ? wordIndex : -1;
  }

  function speechTranscriptWordCount(text) {
    const tokenized = helpers.tokenizePracticeGerman?.(text) || { segments: [] };
    return (tokenized.segments || []).filter((segment) => segment?.kind === "word").length;
  }

  function currentTranscriptCorrectionTarget() {
    const globalWordIndex = currentTranscriptCorrectionWordIndex();
    if (globalWordIndex < 0) {
      return null;
    }

    const activeLine = currentLine();
    const sourceLines = Array.isArray(activeLine?.speech_source_lines)
      ? activeLine.speech_source_lines
      : [];
    if (sourceLines.length) {
      let wordOffset = 0;
      for (const sourceLine of sourceLines) {
        const wordCount = speechTranscriptWordCount(sourceLine?.german || "");
        const sourceLineId = Math.max(0, Number(sourceLine?.id) || 0);
        if (globalWordIndex >= wordOffset && globalWordIndex < wordOffset + wordCount) {
          return sourceLineId > 0
            ? {
              lineId: sourceLineId,
              wordIndex: globalWordIndex - wordOffset,
              globalWordIndex,
              german: String(sourceLine?.german || ""),
            }
            : null;
        }
        wordOffset += wordCount;
      }
    }

    const lineId = speechMeaningSourceLineIdForContext(state.vocab.context);
    return lineId > 0
      ? { lineId, wordIndex: globalWordIndex, globalWordIndex, german: String(activeLine?.german || "") }
      : null;
  }

  function transcriptCorrectionEditableValue(target = currentTranscriptCorrectionTarget()) {
    const fallback = state.vocab.surfaceWord || state.vocab.word;
    const text = String(target?.german || "");
    if (!target || !text) {
      return fallback;
    }

    const tokenized = helpers.tokenizePracticeGerman?.(text) || { segments: [] };
    const segments = tokenized.segments || [];
    const wordSegmentIndex = segments.findIndex((segment) => (
      segment?.kind === "word"
      && Number.isInteger(segment.wordIndex)
      && segment.wordIndex === target.wordIndex
    ));
    if (wordSegmentIndex < 0) {
      return fallback;
    }

    const wordSegment = segments[wordSegmentIndex];
    let end = Number.isInteger(wordSegment.end) ? wordSegment.end : 0;
    let index = wordSegmentIndex + 1;
    let foundPunctuation = false;
    while (index < segments.length) {
      const segment = segments[index];
      const segmentText = String(segment?.text || "");
      if (segment?.kind === "whitespace") {
        if (foundPunctuation) {
          break;
        }
        index += 1;
        continue;
      }
      if (segment?.kind === "punctuation" && /^[,.;:!?…]+$/u.test(segmentText.trim())) {
        end = Number.isInteger(segment.end) ? segment.end : end;
        foundPunctuation = true;
        index += 1;
        continue;
      }
      break;
    }

    const start = Number.isInteger(wordSegment.start) ? wordSegment.start : 0;
    const value = text.slice(start, Math.max(start, end)).trim();
    return value || fallback;
  }

  function transcriptWordCorrectionAvailable() {
    const sourceItem = currentPracticeSourceItem();
    const target = currentTranscriptCorrectionTarget();
    return speechMeaningActive()
      && practiceItemIsYouTubeSource(sourceItem)
      && Boolean(String(sourceItem?.slug || "").trim())
      && Boolean(target);
  }

  function selectedSentenceWordElementByTokenIndex(wordIndex) {
    if (!isHTMLElement(sentenceCard) || wordIndex < 0) {
      return null;
    }
    return sentenceCard.querySelector(`.sentence-word[data-token-index="${wordIndex}"]`);
  }

  function createVocabSection(title) {
    const section = createElement("section");
    section.className = "vocab-section";

    if (title) {
      const heading = createElement("h4");
      heading.className = "vocab-section-title";
      heading.textContent = title;
      section.append(heading);
    }

    return section;
  }

  function currentSpeechMeaningPrompt() {
    if (!state.vocab.word || !state.vocab.context) {
      return "";
    }
    return helpers.buildSpeechMeaningPrompt({
      word: state.vocab.word,
      surfaceWord: state.vocab.surfaceWord,
      context: effectiveVocabContext(),
      correctTranscript: currentItemIsTranscript(),
    });
  }

  // Trims are remembered per word for the session (never persisted), so
  // reopening a word restores the same prompt, AI request, and saved state.
  function rememberedContextTrim() {
    return state.vocab.contextTrims?.get(currentSpeechMeaningPersistenceKey()) || null;
  }

  function rememberContextTrim() {
    const key = currentSpeechMeaningPersistenceKey();
    if (!state.vocab.contextTrims || !key) {
      return;
    }
    if (state.vocab.contextTrim) {
      state.vocab.contextTrims.set(key, { ...state.vocab.contextTrim });
    } else {
      state.vocab.contextTrims.delete(key);
    }
  }

  // The prompt, AI request, and saved card read the user-trimmed sentence;
  // state.vocab.context stays whole because it keys persisted meanings.
  function effectiveVocabContext() {
    return helpers.speechMeaningContextTrimRange(state.vocab.context, state.vocab.contextTrim).context;
  }

  // The preview hides the "Corrected sentence" line: the LLM repeats the
  // sentence there even when nothing changed, and an applied correction is
  // already shown under the sentence as "Card uses". It also drops a
  // "Sentence translation" section the LLM left empty.
  function meaningPreviewMarkdown(markdown) {
    return shownMeaning(markdown);
  }

  // Only YouTube transcripts get corrected. Captions marked as manual are
  // included because creators often upload auto-generated ones; Easy German
  // transcripts are accurate.
  function currentItemIsTranscript() {
    return itemIsYouTubeImport(currentPracticeSourceItem());
  }

  // The meaning answer may carry a "Corrected sentence" line that fixes
  // auto-transcript errors in the (trimmed) sentence; the saved card and its
  // audio use it, and the selected word maps to its corrected form. The result
  // is cached because save-state checks ask for it several times per render.
  let sentenceCorrectionCache = { key: "", value: null };

  function currentSentenceCorrection() {
    const draftMarkdown = state.vocab.meaning?.draftMarkdown || "";
    if (state.vocab.meaning?.asking || !currentItemIsTranscript()) {
      return null;
    }
    const corrected = helpers.correctedSentenceFromMeaningMarkdown(draftMarkdown);
    if (!corrected) {
      return null;
    }
    const context = String(state.vocab.context || "");
    const cacheKey = JSON.stringify([
      corrected,
      currentLine()?.id ?? "",
      context,
      state.vocab.contextTrim,
      state.vocab.tokenIndex,
      state.vocab.surfaceWord,
    ]);
    if (sentenceCorrectionCache.key === cacheKey) {
      return sentenceCorrectionCache.value;
    }
    const trimRange = helpers.speechMeaningContextTrimRange(context, state.vocab.contextTrim);
    const range = selectedWordRangeInContext(context);
    const selectedOffset = range
      ? helpers.speechMeaningContextWordSegments(context)
        .findIndex((word) => word.start <= range.start && range.end <= word.end)
      : -1;
    const value = helpers.minorSentenceCorrection(
      trimRange.context,
      corrected,
      selectedOffset < 0 ? -1 : selectedOffset - trimRange.startWord,
    );
    sentenceCorrectionCache = { key: cacheKey, value };
    return value;
  }

  function speechMeaningSourceLineIdForContext(context = state.vocab.context) {
    return helpers.speechMeaningSourceLineIdForLineContext(currentLine(), context);
  }

  function currentSpeechMeaningOccurrenceStats() {
    return helpers.speechMeaningOccurrenceStatsForLine(currentLine(), {
      tokenIndex: state.vocab.tokenIndex,
      word: state.vocab.word,
      surfaceWord: state.vocab.surfaceWord,
      context: state.vocab.context,
    });
  }

  function currentSpeechMeaningOccurrenceIndex() {
    return currentSpeechMeaningOccurrenceStats().occurrenceIndex;
  }

  function currentSpeechMeaningOccurrenceCount() {
    return currentSpeechMeaningOccurrenceStats().occurrenceCount;
  }

  function currentSpeechMeaningRequestKey(prompt = currentSpeechMeaningPrompt()) {
    return helpers.speechMeaningRequestKey({
      lineId: speechMeaningSourceLineIdForContext(state.vocab.context),
      tokenIndex: state.vocab.tokenIndex,
      word: state.vocab.word,
      surfaceWord: state.vocab.surfaceWord,
      context: state.vocab.context,
      prompt,
    });
  }

  function speechMeaningPersistenceKey({
    lineId = speechMeaningSourceLineIdForContext(),
    tokenIndex = state.vocab.tokenIndex,
    surfaceWord = state.vocab.surfaceWord,
    context = state.vocab.context,
  } = {}) {
    return helpers.speechMeaningPersistenceKey({
      lineId,
      tokenIndex,
      surfaceWord,
      context,
    });
  }

  function currentSpeechMeaningPersistenceKey() {
    return speechMeaningPersistenceKey();
  }

  function setSpeechMeaningViewMode(mode) {
    if (!vocabMeaningActive()) {
      return;
    }
    const nextMode = mode === "preview" ? "preview" : "edit";
    if (state.vocab.meaning.viewMode === nextMode) {
      return;
    }
    state.vocab.meaning.viewMode = nextMode;
    saveSpeechMeaningDraftForActiveWord();
    renderContextPanel();
  }

  function renderSpeechMeaningHeaderControls() {
    if (!vocabMeaningActive()) {
      return;
    }

    const previewMode = state.vocab.meaning.viewMode === "preview";
    if (isHTMLButtonElement(notesEditModeButton)) {
      notesEditModeButton.classList.toggle("active", !previewMode);
      notesEditModeButton.setAttribute("aria-selected", previewMode ? "false" : "true");
      notesEditModeButton.disabled = state.vocab.meaning.asking
        || state.vocab.meaning.saving
        || state.vocab.savingCard;
    }
    if (isHTMLButtonElement(notesPreviewModeButton)) {
      notesPreviewModeButton.classList.toggle("active", previewMode);
      notesPreviewModeButton.setAttribute("aria-selected", previewMode ? "true" : "false");
      notesPreviewModeButton.disabled = state.vocab.meaning.asking
        || state.vocab.meaning.saving
        || state.vocab.savingCard;
    }
  }

  function upsertLineSpeechMeaning(line, payload) {
    if (!line || typeof line !== "object") {
      return;
    }

    const normalizedKey = String(payload?.key || "").trim();
    if (!normalizedKey) {
      return;
    }

    const meanings = helpers.normalizePracticeLineSpeechMeanings(line.speech_meanings).filter((item) => (
      String(item.key || "").trim().toLocaleLowerCase() !== normalizedKey.toLocaleLowerCase()
    ));

    const meaningMarkdown = normalizePracticeLineNote(payload?.meaning_markdown);
    if (meaningMarkdown) {
      meanings.unshift({
        key: normalizedKey,
        token_index: helpers.normalizeSpeechMeaningTokenIndex(payload?.token_index),
        occurrence_index: helpers.normalizeSpeechMeaningOccurrenceIndex(payload?.occurrence_index),
        word: String(payload?.word || "").trim(),
        surface_word: String(payload?.surface_word || payload?.word || "").trim(),
        context: String(payload?.context || "").trim(),
        lemma: normalizeVocabLemma(payload?.lemma) || helpers.lemmaFromMeaningMarkdown(meaningMarkdown),
        meaning_markdown: meaningMarkdown,
        updated_at: new Date().toISOString(),
      });
    }

    if (meanings.length) {
      line.speech_meanings = meanings;
      return;
    }

    delete line.speech_meanings;
  }

  function applySpeechMeaningPayloadLocally(payload) {
    if (!payload) {
      return;
    }

    const activeLine = currentLine();
    if (!activeLine) {
      return;
    }

    if (currentSessionIsSpeech()) {
      const sourceLineId = Math.max(0, Number(payload.line_id) || 0);
      const sourceLines = Array.isArray(activeLine.speech_source_lines)
        ? activeLine.speech_source_lines
        : [];
      const sourceLine = sourceLines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId);
      if (sourceLine) {
        upsertLineSpeechMeaning(sourceLine, payload);
      }
      upsertLineSpeechMeaning(activeLine, payload);
      return;
    }

    upsertLineSpeechMeaning(activeLine, payload);
  }

  function findPersistedSpeechMeaningInLine(
    line,
    {
      key = currentSpeechMeaningPersistenceKey(),
      normalizedContext = helpers.normalizedSpeechMeaningContext(state.vocab.context),
      surface = helpers.normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word),
      tokenIndex = helpers.normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex),
      occurrenceIndex = currentSpeechMeaningOccurrenceIndex(),
      occurrenceCount = currentSpeechMeaningOccurrenceCount(),
    } = {},
  ) {
    if (!line || !Array.isArray(line.speech_meanings)) {
      return null;
    }

    const exact = line.speech_meanings.find((item) => item.key === key);
    if (exact) {
      return exact;
    }

    if (!normalizedContext || !surface) {
      return null;
    }

    const matchingItems = line.speech_meanings.filter((item) => (
      helpers.normalizedSpeechMeaningContext(item.context) === normalizedContext
      && helpers.normalizeSpeechMeaningSurface(item.surface_word || item.word) === surface
    ));
    if (!matchingItems.length) {
      return null;
    }

    const normalizedOccurrenceIndex = helpers.normalizeSpeechMeaningOccurrenceIndex(occurrenceIndex);
    if (normalizedOccurrenceIndex) {
      const exactOccurrenceMatch = matchingItems.find((item) => (
        helpers.normalizeSpeechMeaningOccurrenceIndex(item.occurrence_index) === normalizedOccurrenceIndex
      ));
      if (exactOccurrenceMatch) {
        return exactOccurrenceMatch;
      }
    }

    if (tokenIndex) {
      const exactTokenMatch = matchingItems.find((item) => (
        helpers.normalizeSpeechMeaningTokenIndex(item.token_index) === tokenIndex
      ));
      if (exactTokenMatch) {
        return exactTokenMatch;
      }
    }

    return occurrenceCount === 1 && matchingItems.length === 1 ? matchingItems[0] : null;
  }

  function candidateLinesForPersistedSpeechMeaning() {
    const candidates = [];
    const seen = new Set();
    const pushLine = (line) => {
      if (!line || typeof line !== "object") {
        return;
      }
      if (seen.has(line)) {
        return;
      }
      seen.add(line);
      candidates.push(line);
    };

    const activeLine = currentLine();
    pushLine(activeLine);

    const sourceLineId = speechMeaningSourceLineIdForContext(state.vocab.context);
    if (Array.isArray(activeLine?.speech_source_lines)) {
      pushLine(activeLine.speech_source_lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId));
    }

    const slug = String(state.currentItem?.slug || "").trim();
    if (!slug) {
      return candidates;
    }

    const currentItemLine = Array.isArray(state.currentItem?.lines)
      ? state.currentItem.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
      : null;
    pushLine(currentItemLine);

    const previewLine = Array.isArray(state.savedPreview.item?.lines) && state.savedPreview.item?.slug === slug
      ? state.savedPreview.item.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
      : null;
    pushLine(previewLine);

    const savedItem = state.savedLibrary.items.find((item) => item.slug === slug);
    const libraryLine = Array.isArray(savedItem?.lines)
      ? savedItem.lines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId)
      : null;
    pushLine(libraryLine);

    return candidates;
  }

  function persistedSpeechMeaningForActiveWord() {
    const resolved = currentSessionIsSpeech() ? state.currentItem?.speech_word_state : currentLine()?.speech_word_state;
    if (resolved) {
      const key = resolved.meaning_keys?.[state.vocab.tokenIndex];
      if (!key) return null;
      const source = currentPracticeSourceItem() || state.currentItem;
      for (const line of source?.lines || []) {
        const match = line.speech_meanings?.find((meaning) => meaning.key === key);
        if (match) return match;
      }
      return null;
    }
    const candidateLines = candidateLinesForPersistedSpeechMeaning();
    if (!candidateLines.some((line) => Array.isArray(line?.speech_meanings) && line.speech_meanings.length)) {
      return null;
    }

    const key = currentSpeechMeaningPersistenceKey();
    const normalizedContext = helpers.normalizedSpeechMeaningContext(state.vocab.context);
    const surface = helpers.normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word);
    const tokenIndex = helpers.normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex);
    for (const line of candidateLines) {
      const match = findPersistedSpeechMeaningInLine(line, {
        key,
        normalizedContext,
        surface,
        tokenIndex,
        occurrenceIndex: "",
        occurrenceCount: 0,
      });
      if (match) {
        return match;
      }
    }

    const hasOccurrenceCandidate = candidateLines.some((line) => (
      Array.isArray(line?.speech_meanings) && line.speech_meanings.some((item) => (
        helpers.normalizedSpeechMeaningContext(item.context) === normalizedContext
        && helpers.normalizeSpeechMeaningSurface(item.surface_word || item.word) === surface
      ))
    ));
    if (!hasOccurrenceCandidate) {
      return null;
    }

    const { occurrenceIndex, occurrenceCount } = currentSpeechMeaningOccurrenceStats();
    for (const line of candidateLines) {
      const match = findPersistedSpeechMeaningInLine(line, {
        key,
        normalizedContext,
        surface,
        tokenIndex,
        occurrenceIndex,
        occurrenceCount,
      });
      if (match) {
        return match;
      }
    }
    return null;
  }

  function restorePersistedSpeechMeaningForActiveWord() {
    if (!vocabMeaningActive()) {
      return false;
    }

    const meaning = persistedSpeechMeaningForActiveWord();
    if (!meaning || !normalizePracticeLineNote(meaning.meaning_markdown)) {
      return false;
    }

    const draftMarkdown = normalizePracticeNoteDraftValue(meaning.meaning_markdown);
    state.vocab.meaning.draftMarkdown = draftMarkdown;
    state.vocab.meaning.lemma = normalizeVocabLemma(meaning.lemma)
      || helpers.lemmaFromMeaningMarkdown(draftMarkdown);
    state.vocab.meaning.viewMode = "preview";
    state.vocab.meaning.asking = false;
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    saveSpeechMeaningDraftForActiveWord();
    return true;
  }

  function currentSpeechMeaningSavedMarkdown() {
    return normalizePracticeLineNote(persistedSpeechMeaningForActiveWord()?.meaning_markdown);
  }

  // The server drops an empty "Sentence translation" section when it saves a
  // meaning, so the draft is compared the same way to match its saved copy.
  function comparableSpeechMeaningDraft() {
    return withoutEmptySentenceTranslation(normalizePracticeLineNote(state.vocab.meaning.draftMarkdown));
  }

  function speechMeaningDraftDirty() {
    return comparableSpeechMeaningDraft() !== currentSpeechMeaningSavedMarkdown();
  }

  function speechMeaningHasSavableChange() {
    const draft = comparableSpeechMeaningDraft();
    const saved = currentSpeechMeaningSavedMarkdown();
    return draft !== saved && (Boolean(draft) || Boolean(saved));
  }

  function speechMeaningReadyForFlashcard() {
    const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
    return Boolean(draft) && !speechMeaningHasSavableChange();
  }

  function speechMeaningFlashcardButtonDisabled({ backendBlocked = vocabBackendBlocked(), savedFlashcard = false } = {}) {
    return backendBlocked
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || savedFlashcard
      || !speechMeaningReadyForFlashcard();
  }

  function configureSpeechMeaningFlashcardButton(button, { backendBlocked, savedFlashcard }) {
    const waitingForMeaningSave = state.vocab.meaning.saving
      && !backendBlocked
      && !state.vocab.savingCard
      && !savedFlashcard
      && Boolean(normalizePracticeLineNote(state.vocab.meaning.draftMarkdown));
    button.disabled = !waitingForMeaningSave
      && speechMeaningFlashcardButtonDisabled({ backendBlocked, savedFlashcard });
    button.classList.toggle("is-pending-meaning-save", waitingForMeaningSave);
    if (waitingForMeaningSave) {
      // Native disabled buttons cannot receive focus. Keep this one
      // focusable while explicitly blocking its action until persistence
      // finishes.
      button.setAttribute("aria-disabled", "true");
    } else if (typeof button.removeAttribute === "function") {
      button.removeAttribute("aria-disabled");
    }
  }

  function speechMeaningFlashcardButtonTitle(savedFlashcard = false) {
    if (state.vocab.savingCard) {
      return "Saving card";
    }
    if (state.vocab.meaning.saving) {
      return "Saving meaning before creating card";
    }
    if (savedFlashcard) {
      return "Saved as card";
    }
    if (!normalizePracticeLineNote(state.vocab.meaning.draftMarkdown)) {
      return "Add a meaning before saving as a card";
    }
    if (!speechMeaningReadyForFlashcard()) {
      return "Save meaning first";
    }
    return "Save as card";
  }

  function speechMeaningSaveButtonLabel() {
    if (state.vocab.meaning.saving) {
      return "Saving…";
    }

    const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
    return !draft && currentSpeechMeaningSavedMarkdown()
      ? "Clear meaning"
      : "Save meaning";
  }

  function speechMeaningStatusMessage() {
    return state.vocab.meaning.status
      || (vocabBackendBlocked() ? vocabBackendUnavailableMessage() : "")
      || (speechMeaningHasSavableChange() ? "Unsaved changes" : "");
  }

  function clearSpeechMeaningTransientStatusTimer() {
    if (!transientStatusTimer) {
      return;
    }

    windowRef.clearTimeout(transientStatusTimer);
    transientStatusTimer = null;
  }

  function scheduleSpeechMeaningTransientStatusClear(status) {
    clearSpeechMeaningTransientStatusTimer();
    transientStatusTimer = windowRef.setTimeout(() => {
      transientStatusTimer = null;
      if (state.vocab.meaning.status !== status || state.vocab.meaning.error) {
        return;
      }
      state.vocab.meaning.status = "";
      renderContextPanel();
    }, 3000);
  }

  function sentenceWordElements() {
    if (!isHTMLElement(sentenceCard)) {
      return [];
    }
    const cached = cachedSpeechWordElements();
    if (Array.isArray(cached) && cached.length) {
      return cached.filter(isHTMLElement);
    }
    return Array.from(sentenceCard.querySelectorAll(".sentence-word")).filter(isHTMLElement);
  }

  // Navigation stops on words with a saved meaning and on words marked for later.
  function savedMeaningWordElements() {
    const line = currentLine();
    const hasEntries = (item) => (
      (Array.isArray(item?.speech_meanings) && item.speech_meanings.length)
      || (Array.isArray(item?.speech_marks) && item.speech_marks.length)
    );
    const sourceHasEntries = Array.isArray(line?.speech_source_lines) && line.speech_source_lines.some(hasEntries);
    if (!hasEntries(line) && !sourceHasEntries) {
      return [];
    }
    return sentenceWordElements().filter((element) => (
      element.classList.contains("has-meaning") || element.classList.contains("is-marked")
    ));
  }

  function renderPendingMeaningsIndicator() {
    const wordState = state.currentItem?.speech_word_state || null;
    if (!state.currentItem) {
      lastPendingSlug = "";
      lastPendingIndex = -1;
    }
    if (lastIndicatorState === wordState) return;
    lastIndicatorState = wordState;
    const count = wordState?.pending?.length || 0;
    if (isHTMLButtonElement(pendingMeaningsButton)) {
      pendingMeaningsButton.hidden = count === 0;
      pendingMeaningsButton.textContent = `${count} meaning${count === 1 ? "" : "s"} pending`;
      pendingMeaningsButton.setAttribute("aria-label", `${count} meaning${count === 1 ? "" : "s"} pending. Go to next marked word without a meaning`);
    }
  }

  function syncResolvedSpeechWordClasses() {
    const resolved = currentLine()?.speech_word_state;
    if (!resolved) return;
    const meanings = new Set(resolved.meaning_token_indices);
    const marks = new Set(resolved.marked_token_indices);
    const slug = state.currentItem?.slug || "";
    for (const element of sentenceWordElements()) {
      const index = Number(element.dataset.tokenIndex);
      element.classList[meanings.has(index) ? "add" : "remove"]("has-meaning");
      if (!pendingSpeechMarks.has(pendingSpeechMarkKey(slug, index))) {
        element.classList[marks.has(index) ? "add" : "remove"]("is-marked");
      }
    }
  }

  async function navigatePendingSpeechMeaning() {
    const slug = state.currentItem?.slug;
    if (!slug) return false;
    if (!currentSessionIsSpeech()) {
      const switched = await ensureSpeechMode();
      if (!switched || !currentSessionIsSpeech()) {
        flashSpeechStatus("Pending-word navigation cancelled; still in Repeat mode.");
        return false;
      }
    }
    if (state.currentItem?.slug !== slug) return false;
    if (speechMeaningHasSavableChange()) {
      state.vocab.meaning.status = "Unsaved changes";
      state.vocab.meaning.error = false;
      renderContextPanel();
      return false;
    }
    if (state.vocab.meaning.saving || state.vocab.savingCard) {
      flashSpeechStatus("Wait for the current meaning to finish saving.");
      return false;
    }
    const pending = state.currentItem?.speech_word_state?.pending || [];
    if (!pending.length) {
      renderPendingMeaningsIndicator();
      return false;
    }
    if (lastPendingSlug !== slug) {
      lastPendingSlug = slug;
      lastPendingIndex = -1;
    }
    const activeWord = sentenceWordElements().find(wordElementMatchesActiveSpeechMeaning);
    const position = activeWord ? Number.parseInt(activeWord.dataset.tokenIndex, 10)
      : state.speech.wordIndex == null ? NaN : Number(state.speech.wordIndex);
    const cursorIndex = Number.isInteger(position) && position >= 0 ? position : lastPendingIndex;
    const next = pending.find((word) => word.token_index > cursorIndex) || pending[0];
    const findTarget = () => sentenceWordElements().find((element) => (
      Number(element.dataset.tokenIndex) === next.token_index
      && (element.dataset.surfaceWord || element.textContent || "") === next.surface_word
    ));
    let target = findTarget();
    if (!target) {
      setSentenceCardFromLine(currentLine(), false, { preserveVocabHelp: true });
      target = findTarget();
    }
    if (!target) {
      flashSpeechStatus("Pending word unavailable. Reopen this text to refresh it.");
      return false;
    }
    // Copy without moving focus so repeated Enter keeps stepping through pending words.
    await jumpToSpeechWordElement(target, { autoCopyPrompt: true, focusPlaybackAfterCopy: false });
    lastPendingIndex = next.token_index;
    return true;
  }

  function wordElementMatchesActiveSpeechMeaning(element) {
    if (!isHTMLElement(element)) {
      return false;
    }

    const context = element.dataset.contextSentence || "";
    const surfaceWord = element.dataset.surfaceWord || element.textContent || "";
    return element.dataset.tokenIndex === state.vocab.tokenIndex
      && helpers.normalizedSpeechMeaningContext(context)
        === helpers.normalizedSpeechMeaningContext(state.vocab.context)
      && helpers.normalizeSpeechMeaningSurface(surfaceWord)
        === helpers.normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word);
  }

  function speechMeaningNavigationState() {
    const savedWords = savedMeaningWordElements();
    if (!savedWords.length) {
      return {
        previous: null,
        next: null,
        total: 0,
      };
    }

    const allWords = sentenceWordElements();
    const activeWord = allWords.find((element) => wordElementMatchesActiveSpeechMeaning(element)) || null;
    const activeSavedIndex = activeWord ? savedWords.indexOf(activeWord) : -1;
    if (activeSavedIndex >= 0) {
      return {
        previous: savedWords[activeSavedIndex - 1] || null,
        next: savedWords[activeSavedIndex + 1] || null,
        total: savedWords.length,
      };
    }

    const activeWordIndex = activeWord ? allWords.indexOf(activeWord) : -1;
    if (activeWordIndex < 0) {
      return {
        previous: null,
        next: savedWords[0] || null,
        total: savedWords.length,
      };
    }

    let previous = null;
    let next = null;
    for (const savedWord of savedWords) {
      const savedIndex = allWords.indexOf(savedWord);
      if (savedIndex < 0) {
        continue;
      }
      if (savedIndex < activeWordIndex) {
        previous = savedWord;
      } else if (savedIndex > activeWordIndex && !next) {
        next = savedWord;
      }
    }

    return {
      previous,
      next,
      total: savedWords.length,
    };
  }

  async function navigateSpeechMeaning(direction) {
    if (!speechMeaningActive()) {
      return;
    }

    if (speechMeaningHasSavableChange()) {
      state.vocab.meaning.status = "Unsaved changes";
      state.vocab.meaning.error = false;
      renderContextPanel();
      return;
    }

    const navigation = speechMeaningNavigationState();
    await jumpToSpeechWordElement(direction === "previous" ? navigation.previous : navigation.next);
  }

  async function jumpToSpeechWordElement(target, { autoCopyPrompt = false, focusPlaybackAfterCopy = true } = {}) {
    if (!isHTMLElement(target) || state.vocab.meaning.saving || state.vocab.savingCard) {
      return;
    }

    const context = target.dataset.contextSentence || state.vocab.context;
    const surfaceWord = target.dataset.surfaceWord || target.textContent || "";
    const tokenIndex = target.dataset.tokenIndex || "";
    const normalizedWord = normalizeVocabWord(surfaceWord);
    if (!normalizedWord || !context) {
      return;
    }

    await pausePlaybackForVocabLookup();
    const wordIndex = Number.parseInt(tokenIndex, 10);
    if (Number.isInteger(wordIndex) && wordIndex >= 0) {
      state.speech.wordIndex = wordIndex;
      state.speech.pendingResumeWordIndex = wordIndex;
      state.speechTickStartedAt = 0;
      clearWordHighlightClasses();
      seekSpeechSourceAudioToWord(wordIndex);
      syncSpeechPlayPauseButtonState();
      setSpeechPracticePhase();
      updateProgress();
      centerSpeechFocusWord({ behavior: "smooth", force: true });
    }
    await activateSpeechMeaningWord(surfaceWord, tokenIndex, normalizedWord, context, {
      autoCopyPrompt,
      focusPlaybackAfterCopy,
    });
  }

  function currentSpeechMeaningPersistPayload() {
    const line = currentLine();
    const slug = String(state.currentItem?.slug || "").trim();
    if (!vocabMeaningActive() || !line || !slug) {
      return null;
    }

    const meaningMarkdown = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
    const lineId = speechMeaningSourceLineIdForContext(state.vocab.context);
    const persistedMeaning = persistedSpeechMeaningForActiveWord();
    const key = String(persistedMeaning?.key || "").trim() || speechMeaningPersistenceKey({
      lineId,
      tokenIndex: state.vocab.tokenIndex,
      surfaceWord: state.vocab.surfaceWord || state.vocab.word,
      context: state.vocab.context,
    });
    return {
      slug,
      line_id: lineId,
      key,
      token_index: state.vocab.tokenIndex,
      occurrence_index: currentSpeechMeaningOccurrenceIndex(),
      word: state.vocab.word,
      surface_word: state.vocab.surfaceWord || state.vocab.word,
      context: state.vocab.context,
      lemma: normalizeVocabLemma(state.vocab.meaning.lemma) || helpers.lemmaFromMeaningMarkdown(meaningMarkdown),
      meaning_markdown: meaningMarkdown,
    };
  }

  function currentSpeechMeaningStillMatchesPersistPayload(payload) {
    if (
      !vocabMeaningActive()
      || String(state.currentItem?.slug || "").trim() !== String(payload?.slug || "").trim()
    ) {
      return false;
    }

    if (currentSpeechMeaningPersistenceKey() === String(payload?.key || "")) {
      return true;
    }

    if (
      Math.max(0, Number(payload?.line_id) || 0) !== speechMeaningSourceLineIdForContext(state.vocab.context)
      || helpers.normalizedSpeechMeaningContext(payload?.context) !== helpers.normalizedSpeechMeaningContext(state.vocab.context)
      || helpers.normalizeSpeechMeaningSurface(payload?.surface_word || payload?.word)
        !== helpers.normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word)
    ) {
      return false;
    }

    const occurrenceIndex = currentSpeechMeaningOccurrenceIndex();
    const payloadOccurrenceIndex = helpers.normalizeSpeechMeaningOccurrenceIndex(payload?.occurrence_index);
    if (occurrenceIndex && payloadOccurrenceIndex) {
      return occurrenceIndex === payloadOccurrenceIndex;
    }

    const tokenIndex = helpers.normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex);
    const payloadTokenIndex = helpers.normalizeSpeechMeaningTokenIndex(payload?.token_index);
    if (tokenIndex && payloadTokenIndex) {
      return tokenIndex === payloadTokenIndex;
    }

    return currentSpeechMeaningOccurrenceCount() === 1;
  }

  // The server drops a word's mark when its meaning is saved; mirror that in
  // the DOM even if the user has already moved on to another word. Words with
  // a mark save still in flight keep their optimistic state.
  function clearSpeechWordMarkElement(payload, updatedItem) {
    if (String(state.currentItem?.slug || "").trim() !== String(payload?.slug || "").trim()) {
      return;
    }
    const tokenIndex = String(payload?.token_index ?? "");
    if (pendingSpeechMarks.has(pendingSpeechMarkKey(payload.slug, tokenIndex))) {
      return;
    }
    const element = sentenceWordElements().find((item) => (
      item.dataset.tokenIndex === tokenIndex
      && helpers.normalizedSpeechMeaningContext(item.dataset.contextSentence || "")
        === helpers.normalizedSpeechMeaningContext(payload?.context)
      && helpers.normalizeSpeechMeaningSurface(item.dataset.surfaceWord || item.textContent || "")
        === helpers.normalizeSpeechMeaningSurface(payload?.surface_word || payload?.word)
    ));
    if (element && Array.isArray(updatedItem?.lines) && !savedItemHasSpeechMark(updatedItem, payload)) {
      element.classList.remove("is-marked");
    }
  }

  async function persistSpeechMeaningPayload(payload) {
    if (!payload) {
      return false;
    }

    try {
      const updatedItem = await getApi().saveLibrarySpeechMeaning(payload);
      const draft = state.vocab.meaningDrafts.get(meaningDraftKey(payload));
      if (draft) draft.dirty = normalizePracticeLineNote(draft.draftMarkdown) !== payload.meaning_markdown;
      applyUpdatedSavedItem(updatedItem, { rerenderPractice: false });
      if (normalizePracticeLineNote(payload.meaning_markdown)) {
        clearSpeechWordMarkElement(payload, updatedItem);
      }
      if (currentSpeechMeaningStillMatchesPersistPayload(payload) && !state.vocab.meaning.asking) {
        const activeLine = currentLine();
        if (activeLine && isHTMLElement(sentenceCard)) {
          setSentenceCardFromLine(activeLine, sentenceCard.classList.contains("muted"), { preserveVocabHelp: true });
          // The re-render draws marks from the server copy, which may not
          // include marks that are still saving.
          restorePendingSpeechMarkClasses();
        }
        // A saved meaning shows in the preview, so only clearing gets a status.
        clearSpeechMeaningTransientStatusTimer();
        state.vocab.meaning.status = payload.meaning_markdown ? "" : "Meaning cleared";
        state.vocab.meaning.error = false;
        if (payload.meaning_markdown) {
          announceSpeechMeaningStatus("Meaning saved");
        }
        if (state.vocab.meaning.status) {
          scheduleSpeechMeaningTransientStatusClear(state.vocab.meaning.status);
        }
        // The saved meaning may change the card's word or corrected sentence.
        syncActiveVocabSaveState();
        renderContextPanel();
      }
      return true;
    } catch (error) {
      if (currentSpeechMeaningStillMatchesPersistPayload(payload)) {
        state.vocab.meaning.status = error?.message || "Could not save meaning.";
        state.vocab.meaning.error = true;
        renderContextPanel();
      }
      return false;
    }
  }

  async function saveSpeechMeaningForActiveWord({ keepLoading = false } = {}) {
    if (!vocabMeaningActive()) {
      return;
    }

    if (vocabBackendBlocked()) {
      state.vocab.meaning.status = vocabBackendUnavailableMessage();
      state.vocab.meaning.error = true;
      renderContextPanel();
      return;
    }

    const payload = currentSpeechMeaningPersistPayload();
    const draft = normalizePracticeLineNote(state.vocab.meaning.draftMarkdown);
    const savedMeaning = currentSpeechMeaningSavedMarkdown();
    if (!payload || (!draft && !savedMeaning)) {
      state.vocab.meaning.status = "Add a meaning before saving.";
      state.vocab.meaning.error = true;
      renderContextPanel();
      return;
    }
    const savesMeaning = Boolean(normalizePracticeLineNote(payload.meaning_markdown));

    if (!speechMeaningHasSavableChange()) {
      state.vocab.meaning.status = "Meaning already saved";
      state.vocab.meaning.error = false;
      if (savesMeaning) {
        state.vocab.meaning.viewMode = "preview";
        clearSpeechMeaningTransientStatusTimer();
      }
      renderContextPanel();
      if (savesMeaning) {
        focusSaveAsFlashcardButton();
      }
      return;
    }

    state.vocab.meaning.saving = true;
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    // Keep the Ask AI loading panel in place until the preview can fade in.
    if (!keepLoading) {
      renderContextPanel();
      if (savesMeaning) {
        focusSaveAsFlashcardButton();
      }
    }

    const saved = await persistSpeechMeaningPayload(payload);

    if (!currentSpeechMeaningStillMatchesPersistPayload(payload)) {
      return;
    }

    state.vocab.meaning.saving = false;
    if (saved) {
      state.vocab.meaning.viewMode = "preview";
      if (savesMeaning) {
        // The transient status clear would replace the newly focused button
        // a few seconds later. The next flashcard action will replace the
        // status naturally, so keep this render stable in the meantime.
        clearSpeechMeaningTransientStatusTimer();
      }
    }
    renderContextPanel();
    if (saved && savesMeaning) {
      focusSaveAsFlashcardButton();
    }
  }

  function schedulePersistSpeechMeaningForActiveWord({ delay = 600 } = {}) {
    const payload = currentSpeechMeaningPersistPayload();
    if (!payload) {
      return;
    }

    const timerKey = `${payload.slug}\n${payload.key}`;
    const existingTimer = timerByKey.get(timerKey);
    if (existingTimer) {
      windowRef.clearTimeout(existingTimer);
    }

    const run = () => {
      timerByKey.delete(timerKey);
      void persistSpeechMeaningPayload(payload);
    };

    if (delay <= 0) {
      run();
      return;
    }

    timerByKey.set(timerKey, windowRef.setTimeout(run, delay));
  }

  // The prompt changes when the sentence is trimmed, but the draft belongs to the same word.
  function meaningDraftKey(payload) {
    const wordKey = payload ? speechMeaningPersistenceKey({
      lineId: payload.line_id, tokenIndex: payload.token_index,
      surfaceWord: payload.surface_word, context: payload.context,
    }) : currentSpeechMeaningPersistenceKey();
    return `${payload?.slug ?? state.currentItem?.slug}\n${wordKey}`;
  }

  function saveSpeechMeaningDraftForActiveWord() {
    if (!vocabMeaningActive()) {
      return "";
    }

    const key = meaningDraftKey();
    const draftMarkdown = normalizePracticeNoteDraftValue(state.vocab.meaning.draftMarkdown);
    const draft = normalizePracticeLineNote(draftMarkdown);
    if (!draft) {
      state.vocab.meaningDrafts.delete(key);
      return key;
    }

    const lemma = normalizeVocabLemma(state.vocab.meaning.lemma)
      || helpers.lemmaFromMeaningMarkdown(draftMarkdown);
    state.vocab.meaningDrafts.set(key, {
      draftMarkdown,
      tokenIndex: Number(state.vocab.tokenIndex),
      dirty: speechMeaningHasSavableChange(),
      lemma,
      viewMode: state.vocab.meaning.viewMode === "preview" ? "preview" : "edit",
    });
    return key;
  }

  function restoreSpeechMeaningDraftForActiveWord() {
    if (!vocabMeaningActive()) {
      return false;
    }

    const entry = state.vocab.meaningDrafts.get(meaningDraftKey());
    if (!entry || !normalizePracticeLineNote(entry.draftMarkdown)) {
      return false;
    }

    const draftMarkdown = normalizePracticeNoteDraftValue(entry.draftMarkdown);
    state.vocab.meaning.draftMarkdown = draftMarkdown;
    state.vocab.meaning.lemma = normalizeVocabLemma(entry.lemma)
      || helpers.lemmaFromMeaningMarkdown(draftMarkdown);
    state.vocab.meaning.viewMode = entry.viewMode === "preview" ? "preview" : "edit";
    state.vocab.meaning.asking = false;
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    return true;
  }

  function restoreSpeechMeaningForSpeechActivation() {
    const restoredDraft = restoreSpeechMeaningDraftForActiveWord();
    const restoredPersisted = !restoredDraft && restorePersistedSpeechMeaningForActiveWord();
    const hasMeaning = Boolean(normalizePracticeLineNote(state.vocab.meaning.draftMarkdown));
    state.vocab.meaning.viewMode = hasMeaning ? "preview" : "edit";
    if (restoredDraft) {
      saveSpeechMeaningDraftForActiveWord();
    }
    return { restoredPersisted, restoredDraft };
  }

  function createSpeechMeaningRequest({ key, word, surfaceWord, context, prompt }) {
    const entry = {
      key,
      word,
      surfaceWord,
      context,
      prompt,
      status: "pending",
      payload: null,
      error: null,
      promise: null,
    };

    entry.promise = getApi().getVocabMeaning({
      word,
      surface_word: surfaceWord,
      context,
      prompt,
    })
      .then((payload) => {
        if (!normalizePracticeLineNote(payload?.meaning_markdown)) {
          throw new Error("AI returned an empty meaning. Try again.");
        }
        entry.status = "fulfilled";
        entry.payload = payload;
        return payload;
      })
      .catch((error) => {
        entry.status = "rejected";
        entry.error = error;
        throw error;
      });

    state.vocab.meaningRequests.set(key, entry);
    return entry;
  }

  function currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId) {
    return vocabMeaningActive()
      && state.vocab.requestId === vocabRequestId
      && state.vocab.meaning.requestId === requestId
      && currentSpeechMeaningRequestKey() === key;
  }

  function applySpeechMeaningPayload(payload) {
    const draftMarkdown = normalizePracticeNoteDraftValue(payload?.meaning_markdown);
    state.vocab.meaning.draftMarkdown = draftMarkdown;
    state.vocab.meaning.lemma = normalizeVocabLemma(payload?.lemma) || helpers.lemmaFromMeaningMarkdown(draftMarkdown);
    state.vocab.meaning.status = "AI meaning ready to review";
    state.vocab.meaning.error = false;
    clearVocabSaveState();
    saveSpeechMeaningDraftForActiveWord();
  }

  function syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId) {
    if (!currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId)) {
      return false;
    }

    if (entry.status === "fulfilled") {
      state.vocab.meaning.asking = false;
      state.vocab.meaning.viewMode = "preview";
      applySpeechMeaningPayload(entry.payload);
      return true;
    }

    if (entry.status === "rejected") {
      state.vocab.meaning.asking = false;
      state.vocab.meaning.status = entry.error?.message || "Could not ask AI.";
      state.vocab.meaning.error = true;
      return true;
    }

    state.vocab.meaning.asking = true;
    state.vocab.meaning.viewMode = "edit";
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    return true;
  }

  function watchSpeechMeaningRequest(entry, key) {
    const vocabRequestId = state.vocab.requestId;
    const requestId = state.vocab.meaning.requestId + 1;
    const wasPending = entry.status === "pending";
    state.vocab.meaning.requestId = requestId;

    const finish = async () => {
      if (!syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId)) {
        return;
      }
      if (entry.status === "fulfilled") {
        // The answer now lives in the word's draft (and is saved below).
        // Re-activating the word must not resume it and write it back after
        // the user edits or deletes the saved meaning; an explicit Ask AI
        // reuses it only while it is still the saved meaning.
        entry.applied = true;
        // Save the generated meaning through the same path as the Save
        // button, including its success state and flashcard focus.
        syncActiveVocabSaveState();
        await saveSpeechMeaningForActiveWord({ keepLoading: wasPending });
        if (currentSpeechMeaningMatchesRequest(key, vocabRequestId, requestId) && !state.vocab.meaning.error) {
          const panel = currentSessionIsSpeech() ? speechControlPanel : controlPanel;
          revealMeaning(panel?.querySelector?.("[data-role='speech-meaning-preview']"));
        }
      } else {
        renderContextPanel();
      }
    };

    if (!wasPending) {
      return finish();
    }

    if (syncSpeechMeaningRequestEntry(entry, key, vocabRequestId, requestId)) {
      renderContextPanel();
    }

    return entry.promise
      .catch(() => null)
      .then(finish);
  }

  function resumeSpeechMeaningRequestForActiveWord() {
    if (!vocabMeaningActive()) {
      return false;
    }

    const prompt = currentSpeechMeaningPrompt();
    const key = currentSpeechMeaningRequestKey(prompt);
    const entry = state.vocab.meaningRequests.get(key);
    if (!entry || entry.status === "rejected" || entry.applied) {
      return false;
    }

    watchSpeechMeaningRequest(entry, key);
    return true;
  }

  function focusEmptySpeechMeaningInput() {
    const selector = "textarea[data-action='speech-meaning-input']";
    const roots = [speechControlPanel, controlPanel, transcriptPanel, documentRef];
    for (const root of roots) {
      if (!root || typeof root.querySelector !== "function") {
        continue;
      }
      const input = root.querySelector(selector);
      if (
        !input
        || input.disabled
        || normalizePracticeLineNote(input.value)
        || typeof input.focus !== "function"
      ) {
        continue;
      }
      input.focus();
      return true;
    }
    return false;
  }

  function focusSaveAsFlashcardButton() {
    const selector = "button[data-action='save-vocab']";
    const roots = currentSessionIsSpeech()
      ? [speechControlPanel, contextHeaderActions, transcriptPanel, documentRef]
      : [controlPanel, contextHeaderActions, transcriptPanel, documentRef];
    for (const root of roots) {
      if (!root || typeof root.querySelector !== "function") {
        continue;
      }
      const button = root.querySelector(selector);
      if (!button || button.disabled || typeof button.focus !== "function") {
        continue;
      }
      button.classList?.add("is-save-focus-target");
      if (typeof button.addEventListener === "function") {
        button.addEventListener("blur", () => {
          button.classList.remove("is-save-focus-target");
        }, { once: true });
      }
      button.focus();
      return true;
    }
    return false;
  }

  async function copySpeechMeaningPrompt({ focusEmptyInput = false, focusPlayback = false } = {}) {
    if (!vocabMeaningActive()) {
      return;
    }

    const meaningState = state.vocab.meaning;
    let copied = false;
    let copyError = null;
    try {
      await writeClipboardText(currentSpeechMeaningPrompt());
      copied = true;
    } catch (error) {
      copyError = error;
    }

    // Another word may have been selected while copying. Its panel is
    // already drawn and must not show a tick or error for this prompt, but
    // the play/pause focus the caller asked for still applies.
    if (state.vocab.meaning === meaningState) {
      if (copied) {
        if (meaningState.error ? meaningState.status === meaningState.copyErrorStatus : transientStatusTimer) {
          // Drop an earlier copy error or short-lived status so it does not
          // sit beside the copied tick. Other errors, such as a failed save,
          // stay until they are resolved.
          clearSpeechMeaningTransientStatusTimer();
          meaningState.status = "";
          meaningState.error = false;
        }
        showSpeechMeaningPromptCopied();
        announceSpeechMeaningStatus("Prompt copied");
      } else {
        clearSpeechMeaningPromptCopied();
        clearSpeechMeaningTransientStatusTimer();
        meaningState.status = copyError?.message || "Could not copy prompt.";
        meaningState.error = true;
        meaningState.copyErrorStatus = meaningState.status;
      }
      renderContextPanel();
    }

    if (focusPlayback) {
      speechPlayPauseButton?.focus({ preventScroll: true });
    } else if (focusEmptyInput && state.vocab.meaning === meaningState) {
      focusEmptySpeechMeaningInput();
    }
  }

  async function askSpeechMeaningAi() {
    if (
      !vocabMeaningActive()
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
    ) {
      return;
    }

    if (vocabBackendBlocked()) {
      state.vocab.meaning.status = vocabBackendUnavailableMessage();
      state.vocab.meaning.error = true;
      renderContextPanel();
      return;
    }

    const prompt = currentSpeechMeaningPrompt();
    const requestWord = state.vocab.word;
    const requestSurfaceWord = state.vocab.surfaceWord;
    const requestContext = state.vocab.context;
    const key = currentSpeechMeaningRequestKey(prompt);
    let entry = state.vocab.meaningRequests.get(key);

    // An applied answer is reused only while it is still the saved meaning.
    // Once the user has edited or deleted it, asking again gets a fresh one
    // instead of writing the old answer back over their change.
    const appliedAnswerReplaced = Boolean(entry?.applied)
      && withoutEmptySentenceTranslation(normalizePracticeLineNote(entry.payload?.meaning_markdown))
        !== currentSpeechMeaningSavedMarkdown();
    if (!entry || entry.status === "rejected" || appliedAnswerReplaced) {
      // Say how to connect ChatGPT at once, without a request that would fail.
      // An answer already asked for is still applied below.
      if (!speechMeaningAiReady()) {
        state.vocab.meaning.status = ASK_AI_UNAVAILABLE_MESSAGE;
        state.vocab.meaning.error = true;
        renderContextPanel();
        return;
      }
      entry = createSpeechMeaningRequest({
        key,
        word: requestWord,
        surfaceWord: requestSurfaceWord,
        context: requestContext,
        prompt,
      });
    }

    state.vocab.meaning.lemma = "";
    await watchSpeechMeaningRequest(entry, key);
  }

  function syncSpeechMeaningInputDependentUi() {
    const root = currentSessionIsSpeech()
      ? (isHTMLElement(speechControlPanel) ? speechControlPanel : transcriptPanel)
      : (isHTMLElement(controlPanel) ? controlPanel : transcriptPanel);
    const actionRoot = root;
    const preview = root?.querySelector("[data-role='speech-meaning-preview']");
    if (isHTMLElement(preview)) {
      renderMarkdownPreview(preview, meaningPreviewMarkdown(state.vocab.meaning.draftMarkdown), {
        emptyMessage: "Meaning preview will appear here.",
      });
    }

    const hasSavableChange = speechMeaningHasSavableChange();
    const meaningSaveButton = actionRoot?.querySelector("[data-action='save-speech-meaning']");
    if (isHTMLButtonElement(meaningSaveButton)) {
      meaningSaveButton.disabled = vocabBackendBlocked()
        || state.vocab.meaning.asking
        || state.vocab.meaning.saving
        || state.vocab.savingCard
        || !hasSavableChange;
      meaningSaveButton.textContent = speechMeaningSaveButtonLabel();
    }

    const saveButton = actionRoot?.querySelector("[data-action='save-vocab']");
    if (isHTMLButtonElement(saveButton)) {
      const savedFlashcard = state.vocab.saveState === "saved";
      configureSpeechMeaningFlashcardButton(saveButton, {
        backendBlocked: vocabBackendBlocked(),
        savedFlashcard,
      });
      saveButton.title = speechMeaningFlashcardButtonTitle(savedFlashcard);
    }

    const statusRoot = currentSessionIsSpeech()
      ? root
      : root;
    const status = statusRoot?.querySelector("[data-role='speech-meaning-status']");
    if (isHTMLElement(status)) {
      const statusMessage = speechMeaningStatusMessage();
      setTextWithSettingsLink(status, statusMessage);
      status.classList.toggle("is-empty", !statusMessage);
      status.classList.toggle("is-error", state.vocab.meaning.error || vocabBackendBlocked());
      status.classList.remove("vocab-status-error");
      if (statusMessage) {
        status.removeAttribute("aria-hidden");
      } else {
        status.setAttribute("aria-hidden", "true");
      }
    }
  }

  function createSpeechMeaningTransportDivider() {
    const divider = createElement("span");
    divider.className = "speech-meaning-control-divider";
    divider.dataset.speechMeaningControl = "true";
    divider.setAttribute("aria-hidden", "true");
    return divider;
  }

  function createSpeechMeaningTransportButton({ action, label, title, disabled, icon, loading = false }) {
    const button = createElement("button");
    button.type = "button";
    button.className = "transport-button speech-meaning-icon-button";
    button.dataset.action = action;
    button.dataset.speechMeaningControl = "true";
    button.disabled = disabled;
    button.setAttribute("aria-label", label);
    button.title = title || label;
    button.innerHTML = loading
      ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
      : icon;
    return button;
  }

  // Unknown until the app status loads; only a known "not ready" stops Ask AI.
  function speechMeaningAiReady() {
    return !state.serverStatus || Boolean(state.serverStatus.ai_ready);
  }

  function speechMeaningAiTitle() {
    if (!speechMeaningAiReady()) return ASK_AI_UNAVAILABLE_MESSAGE;
    return state.serverStatus ? `Ask AI. ${aiUsageText(state.serverStatus.ai_provider)}` : "Ask AI";
  }

  function syncSpeechMeaningAiReadiness() {
    const meaningState = state.vocab.meaning;
    if (!meaningState?.asking) {
      const title = speechMeaningAiTitle();
      documentRef?.querySelectorAll?.("[data-action='ask-speech-meaning']").forEach((button) => {
        button.title = title;
      });
    }
    if (!speechMeaningAiReady() || meaningState?.status !== ASK_AI_UNAVAILABLE_MESSAGE) {
      return;
    }
    meaningState.status = "";
    meaningState.error = false;
    renderContextPanel();
  }

  function createSpeechMeaningAskButton(extraClass) {
    const meaningState = state.vocab.meaning;
    const button = createSpeechMeaningTransportButton({
      action: "ask-speech-meaning",
      label: meaningState.asking ? "Asking AI" : "Ask AI",
      title: meaningState.asking ? loadingMessage : speechMeaningAiTitle(),
      disabled: vocabBackendBlocked()
        || meaningState.asking
        || meaningState.saving
        || state.vocab.savingCard,
      loading: meaningState.asking,
      icon: askAiIcon(),
    });
    button.classList.add(extraClass);
    button.addEventListener("click", () => {
      void askSpeechMeaningAi();
    });
    return button;
  }

  function configureCopyPromptButton(button) {
    const copied = Boolean(state.vocab.meaning.promptCopied);
    button.dataset.copyPromptButton = "true";
    button.classList.toggle("is-copied", copied);
    button.setAttribute("aria-label", copied ? "Prompt copied" : "Copy meaning prompt");
    button.title = copied ? "Prompt copied" : "Copy meaning prompt";
    button.innerHTML = copied ? copiedPromptIcon() : copyPromptIcon();
  }

  function refreshCopyPromptButtons() {
    if (!documentRef || typeof documentRef.querySelectorAll !== "function") {
      return;
    }
    for (const button of documentRef.querySelectorAll("[data-copy-prompt-button]")) {
      configureCopyPromptButton(button);
    }
  }

  function clearSpeechMeaningPromptCopied() {
    if (promptCopiedTimer) {
      windowRef.clearTimeout(promptCopiedTimer);
      promptCopiedTimer = null;
    }
    state.vocab.meaning.promptCopied = false;
  }

  function showSpeechMeaningPromptCopied() {
    clearSpeechMeaningPromptCopied();
    const meaningState = state.vocab.meaning;
    meaningState.promptCopied = true;
    // Swap the icon back in place so the panel is not rerendered and the
    // control focused by a word click keeps its focus. The timer only resets
    // the word it was set for.
    promptCopiedTimer = windowRef.setTimeout(() => {
      promptCopiedTimer = null;
      meaningState.promptCopied = false;
      if (state.vocab.meaning === meaningState) {
        refreshCopyPromptButtons();
      }
    }, 2000);
  }

  function copiedPromptIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m5.5 12.5 4.2 4.2 8.8-9.2" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"></path>
      </svg>
    `;
  }

  function copyPromptIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="8" y="7" width="10" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"></rect>
        <path d="M6 15.5H5.8A1.8 1.8 0 0 1 4 13.7V5.8A1.8 1.8 0 0 1 5.8 4h7.9A1.8 1.8 0 0 1 15.5 5.8V6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.8"></path>
      </svg>
    `;
  }

  function askAiIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 3.8 13.6 8l4.2 1.6-4.2 1.6L12 15.4l-1.6-4.2-4.2-1.6L10.4 8 12 3.8z" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.7"></path>
        <path d="m17.8 14.2.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8z" fill="currentColor"></path>
      </svg>
    `;
  }

  function sentenceDisclosureIcon() {
    return `
      <svg viewBox="0 0 16 16" aria-hidden="true">
        <path d="M3.5 6 8 11l4.5-5z" fill="currentColor"></path>
      </svg>
    `;
  }

  function markIcon(filled) {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 3.8v16.4M6 4.6h11.2l-2.4 3.9 2.4 3.9H6" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
      </svg>
    `;
  }

  function chevronLeftIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m15 6-6 6 6 6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"></path>
      </svg>
    `;
  }

  function chevronRightIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m9 6 6 6-6 6" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"></path>
      </svg>
    `;
  }

  function resetTrimIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 12a8 8 0 1 0 2.34-5.66M4 4v4h4" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"></path>
      </svg>
    `;
  }

  function editWordIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4.5 19.5 8.7 18.6 18.9 8.4a1.5 1.5 0 0 0 0-2.1l-1.2-1.2a1.5 1.5 0 0 0-2.1 0L5.4 15.3 4.5 19.5Z" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
        <path d="M13.8 6.9 17.1 10.2" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"></path>
      </svg>
    `;
  }

  function checkIcon() {
    return `
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="m5 12.5 4.2 4.2L19 6.8" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"></path>
      </svg>
    `;
  }

  function openTranscriptCorrectionEditor() {
    if (!transcriptWordCorrectionAvailable()) {
      return;
    }
    const correction = transcriptCorrectionState();
    const initialValue = transcriptCorrectionEditableValue();
    correction.editing = true;
    correction.saving = false;
    correction.value = initialValue;
    correction.initialValue = initialValue;
    correction.status = "";
    correction.error = false;
    clearTranscriptCorrectionStatusTimer();
    renderContextPanel();
  }

  function closeTranscriptCorrectionEditor() {
    clearTranscriptCorrectionStatusTimer();
    resetTranscriptCorrectionState();
    renderContextPanel();
  }

  function remapTranscriptDrafts(editedIndex, oldCount, discardEdited) {
    const drafts = state.vocab.meaningDrafts;
    const words = sentenceWordElements();
    const shift = words.length - oldCount;
    const newIndex = index => index > editedIndex ? index + shift : index;
    // Even an unchanged word can have a new sentence, and later words can move.
    const previous = [...drafts.values()];
    drafts.clear();
    for (const draft of previous) {
      if (!draft.dirty || (discardEdited && draft.tokenIndex === editedIndex)) continue;
      draft.tokenIndex = newIndex(draft.tokenIndex);
      const target = speechWordTargetFromElement(words[draft.tokenIndex]);
      if (!target) continue;
      const key = meaningDraftKey({
        line_id: speechMeaningSourceLineIdForContext(target.context),
        token_index: target.tokenIndex, surface_word: target.surfaceWord, context: target.context,
      });
      drafts.set(key, draft);
    }
    return words[newIndex(currentTranscriptCorrectionWordIndex())];
  }

  async function saveTranscriptWordCorrection() {
    if (!transcriptWordCorrectionAvailable()) {
      return;
    }

    const correction = transcriptCorrectionState();
    if (correction.saving) {
      return;
    }

    const replacement = String(correction.value || "").trim();
    const expectedWord = String(state.vocab.surfaceWord || state.vocab.word || "").trim();
    if (replacement === String(correction.initialValue || "").trim()) {
      clearTranscriptCorrectionStatusTimer();
      resetTranscriptCorrectionState();
      renderContextPanel();
      return;
    }

    const sourceItem = currentPracticeSourceItem();
    const slug = String(sourceItem?.slug || "").trim();
    const target = currentTranscriptCorrectionTarget();
    if (!target) {
      return;
    }
    const { lineId, wordIndex, globalWordIndex } = target;
    const discardEdited = state.vocab.meaningDrafts.get(meaningDraftKey())?.dirty
      && (speechTranscriptWordCount(replacement) !== 1 || !normalizeVocabWord(replacement));
    if (discardEdited && !await confirmPracticeLoss({
      title: "Discard this meaning?",
      text: "This correction will discard the unsaved meaning for this word.",
      action: "Discard meaning",
      returnFocus: documentRef.activeElement,
    })) return;

    clearTranscriptCorrectionStatusTimer();
    correction.saving = true;
    correction.status = "";
    correction.error = false;
    renderContextPanel();

    let updatedItem;
    try {
      updatedItem = await getApi().updateLibraryTranscriptWord({
        slug,
        line_id: lineId,
        word_index: wordIndex,
        replacement,
        expected_word: expectedWord,
      });
    } catch (error) {
      clearTranscriptCorrectionStatusTimer();
      correction.saving = false;
      correction.status = error?.message || "Could not correct transcript word.";
      correction.error = true;
      renderContextPanel();
      return;
    }

    const editor = documentRef.activeElement;
    const oldCount = sentenceWordElements().length;
    applyUpdatedSavedItem(updatedItem, { rerenderPractice: true });
    if (!currentSessionIsSpeech() || currentPracticeSourceItem()?.slug !== slug) return;
    const active = remapTranscriptDrafts(globalWordIndex, oldCount, discardEdited);
    if (correction !== transcriptCorrectionState()) {
      // The learner may already be typing on another word in the old sentence.
      if (!speechMeaningActive() || !active) return;
      if (!wordElementMatchesActiveSpeechMeaning(active)) {
        const target = speechWordTargetFromElement(active);
        if (!target) return;
        const { word, surfaceWord, tokenIndex, context, contextHidden } = target;
        Object.assign(state.vocab, { word, surfaceWord, tokenIndex, context, contextHidden });
        state.vocab.contextTrim = rememberedContextTrim();
        state.vocab.meaning.asking = false;
        state.vocab.meaning.saving = false;
        clearVocabSaveState();
        moveSpeechCursorToWord(Number(tokenIndex));
        syncSelectedSentenceWord();
        renderContextPanel();
      }
      if (editor?.dataset?.action === "speech-meaning-input") {
        const input = speechControlPanel.querySelector("textarea.speech-meaning-input");
        input?.focus({ preventScroll: true });
        input?.setSelectionRange(editor.selectionStart, editor.selectionEnd);
      }
      return;
    }

    const correctedWordElement = selectedSentenceWordElementByTokenIndex(globalWordIndex);
    const correctedSurface = String(
      correctedWordElement?.dataset?.surfaceWord
      || correctedWordElement?.textContent
      || replacement,
    ).trim();
    const correctedWord = normalizeVocabWord(correctedSurface) || normalizeVocabWord(replacement);
    if (correctedWord) {
      state.vocab.word = correctedWord;
      state.vocab.surfaceWord = correctedSurface || replacement;
    } else if (!isHTMLElement(correctedWordElement) && !replacement) {
      state.vocab.word = "";
      state.vocab.surfaceWord = "";
      state.vocab.tokenIndex = "";
      state.vocab.context = "";
      state.vocab.contextHidden = false;
      state.vocab.contextTrim = null;
    }
    if (isHTMLElement(correctedWordElement)) {
      state.vocab.context = correctedWordElement.dataset.contextSentence || state.vocab.context;
      state.vocab.contextHidden = correctedWordElement.dataset.contextHidden === "true";
      state.vocab.contextTrim = rememberedContextTrim();
    }
    state.vocab.meaning = emptyVocabMeaningState();
    if (!restoreSpeechMeaningDraftForActiveWord()) restorePersistedSpeechMeaningForActiveWord();
    clearVocabSaveState();
    resetTranscriptCorrectionState({ preserveStatus: true });
    state.vocab.transcriptCorrection.status = "Corrected transcript.";
    state.vocab.transcriptCorrection.error = false;
    syncSelectedSentenceWord();
    renderContextPanel();
    scheduleTranscriptCorrectionStatusClear("Corrected transcript.");
  }

  function createTranscriptCorrectionButton() {
    if (!transcriptWordCorrectionAvailable()) {
      return null;
    }

    const correction = transcriptCorrectionState();
    const button = createElement("button");
    button.type = "button";
    button.className = "transport-button speech-meaning-icon-button speech-meaning-card-action-button";
    button.dataset.action = "correct-transcript-word";
    button.disabled = correction.saving
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
    const editing = Boolean(correction.editing);
    const label = editing ? "Save transcript correction" : "Correct transcript word";
    button.setAttribute("aria-label", label);
    button.title = label;
    if (correction.saving) {
      button.innerHTML = `<span class="vocab-loading-spinner" aria-hidden="true"></span>`;
    } else {
      button.innerHTML = editing ? checkIcon() : editWordIcon();
    }
    button.addEventListener("click", () => {
      if (editing) {
        void saveTranscriptWordCorrection();
        return;
      }
      openTranscriptCorrectionEditor();
    });
    return button;
  }

  function createSpeechMarkButton() {
    const activeElement = activeSpeechMeaningWordElement();
    const marked = Boolean(activeElement?.classList.contains("is-marked"));
    const button = createElement("button");
    button.type = "button";
    button.className = "transport-button speech-meaning-icon-button speech-meaning-card-action-button speech-mark-button";
    button.classList.toggle("is-marked", marked);
    button.dataset.action = "toggle-speech-mark";
    button.disabled = !activeElement;
    button.setAttribute("aria-pressed", marked ? "true" : "false");
    const label = marked ? "Remove mark (M)" : "Mark for later (M)";
    button.setAttribute("aria-label", label);
    button.title = label;
    button.innerHTML = markIcon(marked);
    button.addEventListener("click", () => {
      void toggleSpeechMark();
    });
    return button;
  }

  function createSpeechMeaningNavigationButton({ direction, target, transport = false }) {
    const button = createElement("button");
    button.type = "button";
    button.className = "transport-button speech-meaning-icon-button speech-meaning-nav-button";
    button.dataset.action = `navigate-speech-meaning-${direction}`;
    if (transport) {
      button.dataset.speechMeaningControl = "true";
    }
    button.disabled = !target || state.vocab.meaning.saving || state.vocab.savingCard;
    const label = direction === "previous" ? "Previous saved or marked word" : "Next saved or marked word";
    button.setAttribute("aria-label", label);
    button.title = label;
    button.innerHTML = direction === "previous" ? chevronLeftIcon() : chevronRightIcon();
    button.addEventListener("click", () => {
      void navigateSpeechMeaning(direction);
    });
    return button;
  }

  function createSpeechMeaningContextCard({ selectedWord, actions }) {
    const contextCard = createElement("div");
    contextCard.className = "vocab-ask-context speech-meaning-context";

    const sentenceExpanded = Boolean(state.vocab.meaning.sentenceExpanded);
    const sentenceGroupId = `speechMeaningSentence-${state.vocab.requestId}`;

    const wordLabel = createElement("p");
    wordLabel.className = "field-label vocab-ask-context-label";
    wordLabel.textContent = "Selected word";

    const correction = transcriptCorrectionState();
    let wordValue;
    if (transcriptWordCorrectionAvailable() && correction.editing) {
      wordValue = createElement("input");
      wordValue.type = "text";
      wordValue.className = "vocab-ask-word speech-transcript-correction-input";
      wordValue.value = correction.value;
      wordValue.disabled = correction.saving;
      wordValue.autocomplete = "off";
      wordValue.spellcheck = false;
      wordValue.setAttribute("aria-label", "Corrected transcript text");
      wordValue.addEventListener("input", () => {
        correction.value = wordValue.value;
        correction.status = "";
        correction.error = false;
      });
      wordValue.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          void saveTranscriptWordCorrection();
          return;
        }
        if (event.key === "Escape") {
          event.preventDefault();
          closeTranscriptCorrectionEditor();
        }
      });
      windowRef.requestAnimationFrame?.(() => {
        if (!correction.saving) {
          wordValue.focus();
          wordValue.select();
        }
      });
    } else {
      wordValue = createElement("p");
      wordValue.className = "vocab-ask-word";
      wordValue.textContent = selectedWord;
    }

    const sentenceToggle = createElement("button");
    sentenceToggle.type = "button";
    sentenceToggle.className = "speech-meaning-sentence-toggle";
    sentenceToggle.dataset.expanded = sentenceExpanded ? "true" : "false";
    sentenceToggle.setAttribute("aria-label", sentenceExpanded ? "Hide sentence" : "Show sentence");
    sentenceToggle.setAttribute("aria-expanded", sentenceExpanded ? "true" : "false");
    sentenceToggle.setAttribute("aria-controls", sentenceGroupId);
    sentenceToggle.title = sentenceExpanded ? "Hide sentence" : "Show sentence";
    sentenceToggle.innerHTML = sentenceDisclosureIcon();
    sentenceToggle.addEventListener("click", () => {
      state.vocab.meaning.sentenceExpanded = !state.vocab.meaning.sentenceExpanded;
      renderContextPanel();
    });

    const sentenceGroup = createElement("div");
    sentenceGroup.id = sentenceGroupId;
    sentenceGroup.className = "speech-meaning-sentence-group";
    sentenceGroup.hidden = !sentenceExpanded;

    const sentenceLabel = createElement("p");
    sentenceLabel.className = "field-label vocab-ask-context-label";
    sentenceLabel.textContent = "Sentence";

    const sentenceValue = createElement("p");
    sentenceValue.className = "vocab-ask-sentence";
    appendSentenceWithSelectedWord(sentenceValue, state.vocab.context);
    const sentenceTrim = createSentenceTrimControl(sentenceValue);

    const correctionStatus = correction.status ? createElement("p") : null;
    if (correctionStatus) {
      correctionStatus.className = "notes-status speech-transcript-correction-status";
      if (correction.error) {
        correctionStatus.classList.add("is-error");
      }
      correctionStatus.textContent = correction.status;
    }

    const sentenceCorrection = currentSentenceCorrection();
    const correctedValue = sentenceCorrection ? createCorrectedSentence(sentenceCorrection) : null;

    if (sentenceTrim) {
      const sentenceHeader = createElement("div");
      sentenceHeader.className = "speech-meaning-sentence-header";
      sentenceHeader.append(sentenceLabel, sentenceTrim);
      sentenceGroup.append(sentenceHeader, sentenceValue);
    } else {
      sentenceGroup.append(sentenceLabel, sentenceValue);
    }
    if (correctedValue) {
      sentenceGroup.append(correctedValue);
    }
    // The actions sit in a row beside the word, so they never overlap it.
    const wordText = createElement("div");
    wordText.className = "speech-meaning-word-text";
    wordText.append(wordLabel, wordValue);
    const wordRow = createElement("div");
    wordRow.className = "speech-meaning-word-row";
    wordRow.append(wordText, actions);
    contextCard.append(wordRow);
    if (correctionStatus) {
      contextCard.append(correctionStatus);
    }
    contextCard.append(sentenceToggle, sentenceGroup);
    return contextCard;
  }

  // Locates the selected token by its position in the line, then maps it into
  // the context string so repeated words and sentences highlight correctly.
  function selectedWordRangeInContext(context) {
    const german = String(currentLine()?.german || "");
    const tokenIndex = helpers.normalizeSpeechMeaningTokenIndex(state.vocab.tokenIndex);
    const surface = helpers.normalizeSpeechMeaningSurface(state.vocab.surfaceWord || state.vocab.word);
    let range = null;
    const tokenized = german && tokenIndex && surface && context
      ? helpers.tokenizePracticeGerman?.(german) || { segments: [] }
      : { segments: [] };
    const segment = tokenized.segments.find((item) => (
      item.kind === "word"
      && helpers.normalizeSpeechMeaningTokenIndex(item.wordIndex) === tokenIndex
      && helpers.normalizeSpeechMeaningSurface(item.text) === surface
    ));
    if (segment) {
      for (let start = german.indexOf(context); start !== -1; start = german.indexOf(context, start + 1)) {
        if (start <= segment.start && segment.end <= start + context.length) {
          range = { start: segment.start - start, end: segment.end - start };
          break;
        }
      }
    }
    if (!range && surface && context) {
      // The context may be normalized, corrected, or from another line; only
      // highlight a word it contains exactly once so the choice is unambiguous.
      const matches = (helpers.tokenizePracticeGerman?.(context) || { segments: [] }).segments.filter((item) => (
        item.kind === "word" && helpers.normalizeSpeechMeaningSurface(item.text) === surface
      ));
      if (matches.length === 1) {
        range = { start: matches[0].start, end: matches[0].end };
      }
    }
    return range;
  }

  // Shows the transcript-corrected sentence the card will use, marking the
  // words the correction changed.
  function createCorrectedSentence(correction) {
    const container = createElement("p");
    container.className = "speech-meaning-corrected-sentence";
    const label = createElement("span");
    label.className = "speech-meaning-corrected-label";
    label.textContent = "Card uses";
    container.append(label, " ");
    if (!correction.applied) {
      // Usually the answer was written for a different trim of the sentence.
      container.classList.add("is-unmatched");
      container.append("the sentence above: the answer's corrected sentence changes too much or covers a different part.");
      return container;
    }
    const changed = new Set(correction.changedWordIndexes);
    const text = correction.sentence;
    let cursor = 0;
    helpers.speechMeaningContextWordSegments(text).forEach((word, index) => {
      if (!changed.has(index)) {
        return;
      }
      const mark = createElement("mark");
      mark.className = "speech-meaning-corrected-word";
      mark.textContent = text.slice(word.start, word.end);
      container.append(text.slice(cursor, word.start), mark);
      cursor = word.end;
    });
    container.append(text.slice(cursor));
    return container;
  }

  // `cached` lets the trim slider pass its precomputed selected-word range and
  // word segments so dragging does not re-tokenize the line on every step.
  function appendSentenceWithSelectedWord(container, context, cached = {}) {
    const text = String(context || "");
    const range = cached.range !== undefined ? cached.range : selectedWordRangeInContext(text);
    const trimRange = helpers.speechMeaningContextTrimRange(text, state.vocab.contextTrim, cached.words);
    container.textContent = "";
    const appendText = (start, end) => {
      if (end <= start) {
        return;
      }
      if (!trimRange.trimmed) {
        container.append(text.slice(start, end));
        return;
      }
      // Dim whatever falls outside the kept range; it is left out of the
      // prompt, AI request, and saved card.
      const keptStart = Math.max(start, Math.min(end, trimRange.start));
      const keptEnd = Math.max(keptStart, Math.min(end, trimRange.end));
      const appendTrimmedOut = (from, to) => {
        if (to > from) {
          const span = createElement("span");
          span.className = "is-trimmed-out";
          span.textContent = text.slice(from, to);
          container.append(span);
        }
      };
      appendTrimmedOut(start, keptStart);
      if (keptEnd > keptStart) {
        container.append(text.slice(keptStart, keptEnd));
      }
      appendTrimmedOut(keptEnd, end);
    };

    if (!range) {
      appendText(0, text.length);
      return;
    }

    const highlight = createElement("mark");
    highlight.className = "vocab-ask-sentence-word";
    highlight.textContent = text.slice(range.start, range.end);
    appendText(0, range.start);
    container.append(highlight);
    appendText(range.end, text.length);
  }

  // Long sentences (often cut-off YouTube transcript windows) get a compact
  // two-thumb word slider beside the "Sentence" label, so the prompt and the
  // saved card's audio use only the part the user picks. The selected word
  // always stays inside the kept range.
  function createSentenceTrimControl(sentenceValue) {
    const context = String(state.vocab.context || "");
    const words = helpers.speechMeaningContextWordSegments(context);
    const range = selectedWordRangeInContext(context);
    const selectedOffset = range
      ? words.findIndex((word) => word.start <= range.start && range.end <= word.end)
      : -1;
    if (words.length <= SENTENCE_TRIM_MIN_WORDS || selectedOffset < 0) {
      return null;
    }

    const wordCount = words.length;
    const current = () => ({
      start: Math.max(0, Math.min(Number(state.vocab.contextTrim?.start) || 0, selectedOffset)),
      end: Math.max(
        selectedOffset + 1,
        Math.min(Number(state.vocab.contextTrim?.end) || wordCount, wordCount),
      ),
    });
    const disabled = Boolean(
      state.vocab.meaning.asking || state.vocab.meaning.saving || state.vocab.savingCard,
    );

    const control = createElement("div");
    control.className = "speech-meaning-sentence-trim";

    const resetButton = createElement("button");
    resetButton.type = "button";
    resetButton.className = "speech-meaning-sentence-trim-reset";
    resetButton.dataset.sentenceTrim = "reset";
    resetButton.setAttribute("aria-label", "Use the whole sentence");
    resetButton.title = "Use the whole sentence";
    resetButton.innerHTML = resetTrimIcon();
    resetButton.disabled = disabled;

    const track = createElement("div");
    track.className = "speech-meaning-sentence-trim-track";
    const fill = createElement("div");
    fill.className = "speech-meaning-sentence-trim-fill";
    track.append(fill);

    const createThumb = (edge) => {
      const input = createElement("input");
      input.type = "range";
      input.min = "0";
      input.max = String(wordCount);
      input.step = "1";
      input.disabled = disabled;
      input.dataset.sentenceTrim = edge;
      input.setAttribute("aria-label", edge === "start" ? "Sentence start" : "Sentence end");
      track.append(input);
      return input;
    };
    const startInput = createThumb("start");
    const endInput = createThumb("end");

    const sync = () => {
      const { start, end } = current();
      startInput.value = String(start);
      endInput.value = String(end);
      fill.style.left = `${(start / wordCount) * 100}%`;
      fill.style.right = `${100 - (end / wordCount) * 100}%`;
      resetButton.hidden = start === 0 && end === wordCount;
      control.title = `Using words ${start + 1}–${end} of ${wordCount}`;
    };

    const setTrim = (start, end) => {
      const next = {
        start: Math.max(0, Math.min(start, selectedOffset)),
        end: Math.max(selectedOffset + 1, Math.min(end, wordCount)),
      };
      state.vocab.contextTrim = next.start === 0 && next.end === wordCount ? null : next;
      rememberContextTrim();
      sync();
      appendSentenceWithSelectedWord(sentenceValue, context, { range, words });
    };

    // Commits the trim to the rest of the panel (prompt, Ask AI, Save state)
    // and keeps keyboard focus on the control that was used. The save state is
    // cleared first because "saved" applies to one exact sentence.
    const commit = (id) => {
      trimDrag = null;
      clearVocabSaveState();
      syncActiveVocabSaveState();
      renderContextPanel();
      const target = Array.from(documentRef.querySelectorAll?.(`[data-sentence-trim="${id}"]`) || [])
        .find((element) => !element.disabled && element.getClientRects?.().length);
      target?.focus?.();
    };

    // While a thumb is held, meaning-panel renders wait (deferRenderForTrimDrag).
    // Capturing the pointer makes the release arrive here even over the video
    // iframe; losing capture for any reason also ends the drag.
    const startDrag = (input, id, event) => {
      const drag = { renderPending: false };
      trimDrag = drag;
      try {
        input.setPointerCapture?.(event.pointerId);
      } catch (_error) {
        // Synthetic or already-released pointers cannot be captured.
      }
      const finish = () => {
        input.removeEventListener("pointerup", finish);
        input.removeEventListener("pointercancel", finish);
        input.removeEventListener("lostpointercapture", finish);
        windowRef.removeEventListener?.("blur", finish);
        if (trimDrag !== drag) {
          return;
        }
        trimDrag = null;
        if (drag.renderPending) {
          commit(id);
        }
      };
      input.addEventListener("pointerup", finish);
      input.addEventListener("pointercancel", finish);
      input.addEventListener("lostpointercapture", finish);
      windowRef.addEventListener?.("blur", finish);
    };

    startInput.addEventListener("pointerdown", (event) => startDrag(startInput, "start", event));
    endInput.addEventListener("pointerdown", (event) => startDrag(endInput, "end", event));
    startInput.addEventListener("input", () => {
      setTrim(Number(startInput.value), current().end);
    });
    endInput.addEventListener("input", () => {
      setTrim(current().start, Number(endInput.value));
    });
    startInput.addEventListener("change", () => commit("start"));
    endInput.addEventListener("change", () => commit("end"));
    resetButton.addEventListener("click", () => {
      state.vocab.contextTrim = null;
      rememberContextTrim();
      // The reset button hides once the whole sentence is back, so keep
      // keyboard focus on the slider instead.
      commit("end");
    });

    sync();
    control.append(resetButton, track);
    return control;
  }

  function renderSpeechMeaningTransportControls() {
    if (!isHTMLElement(speechControlActions)) {
      return;
    }

    speechControlActions.querySelectorAll("[data-speech-meaning-control='true']").forEach((element) => {
      element.remove();
    });

    if (!speechMeaningActive()) {
      return;
    }

    if (!isHTMLButtonElement(speechPlayPauseButton)) {
      return;
    }

    const navigation = speechMeaningNavigationState();
    const previousButton = createSpeechMeaningNavigationButton({
      direction: "previous",
      target: navigation.previous,
      transport: true,
    });
    const nextButton = createSpeechMeaningNavigationButton({
      direction: "next",
      target: navigation.next,
      transport: true,
    });

    speechPlayPauseButton.after(createSpeechMeaningTransportDivider());
    const checkpointButton = typeof speechControlActions.querySelector === "function"
      ? speechControlActions.querySelector("#speechCheckpointButton")
      : null;
    const transportAnchor = isHTMLElement(checkpointButton) ? checkpointButton : endSpeechButton;
    if (isHTMLElement(transportAnchor) && speechControlActions.contains(transportAnchor)) {
      transportAnchor.after(createSpeechMeaningTransportDivider(), previousButton, nextButton);
      return;
    }

    speechControlActions.append(createSpeechMeaningTransportDivider(), previousButton, nextButton);
  }

  function speechWordTargetFromElement(element) {
    if (!isHTMLElement(element)) {
      return null;
    }
    const surfaceWord = element.dataset.surfaceWord || element.textContent || "";
    const word = normalizeVocabWord(surfaceWord);
    const context = element.dataset.contextSentence || "";
    if (!word || !context) {
      return null;
    }
    return {
      element,
      surfaceWord,
      word,
      tokenIndex: element.dataset.tokenIndex || "",
      context,
      contextHidden: element.dataset.contextHidden === "true",
    };
  }

  function activeSpeechMeaningWordElement() {
    return sentenceWordElements().find((element) => wordElementMatchesActiveSpeechMeaning(element)) || null;
  }

  function speechCursorWordElement() {
    const wordIndex = state.speech.wordIndex;
    if (!Number.isInteger(wordIndex) || wordIndex < 0) {
      return null;
    }
    return sentenceWordElements().find((element) => element.dataset.tokenIndex === String(wordIndex)) || null;
  }

  function findStoredSpeechMark(line, { key, tokenIndex, surfaceWord, context, occurrenceIndex }) {
    const marks = helpers.normalizePracticeLineSpeechMarks(line?.speech_marks);
    const exact = marks.find((mark) => mark.key === key);
    if (exact) {
      return exact;
    }
    const normalizedContext = helpers.normalizedSpeechMeaningContext(context);
    const surface = helpers.normalizeSpeechMeaningSurface(surfaceWord);
    const matches = marks.filter((mark) => (
      helpers.normalizedSpeechMeaningContext(mark.context) === normalizedContext
      && helpers.normalizeSpeechMeaningSurface(mark.surface_word || mark.word) === surface
    ));
    return matches.find((mark) => occurrenceIndex && mark.occurrence_index === occurrenceIndex)
      || matches.find((mark) => mark.token_index === helpers.normalizeSpeechMeaningTokenIndex(tokenIndex))
      || (matches.length === 1 ? matches[0] : null);
  }

  function upsertLineSpeechMark(line, payload) {
    if (!line || typeof line !== "object") {
      return;
    }
    const word = {
      key: payload?.key,
      tokenIndex: payload?.token_index,
      occurrenceIndex: payload?.occurrence_index,
      surfaceWord: payload?.surface_word || payload?.word,
      context: payload?.context,
    };
    const marks = helpers.normalizePracticeLineSpeechMarks(line.speech_marks).filter((mark) => (
      !helpers.storedSpeechWordIsSameWord(mark, word)
    ));
    if (payload?.marked) {
      marks.unshift({
        key: payload.key,
        token_index: helpers.normalizeSpeechMeaningTokenIndex(payload.token_index),
        occurrence_index: helpers.normalizeSpeechMeaningOccurrenceIndex(payload.occurrence_index),
        word: payload.word,
        surface_word: payload.surface_word,
        context: payload.context,
        marked_at: new Date().toISOString(),
      });
    }
    if (marks.length) {
      line.speech_marks = marks;
      return;
    }
    delete line.speech_marks;
  }

  function applySpeechMarkPayloadLocally(payload) {
    const activeLine = currentLine();
    if (!activeLine) {
      return;
    }
    const sourceLineId = Math.max(0, Number(payload.line_id) || 0);
    const sourceLines = Array.isArray(activeLine.speech_source_lines) ? activeLine.speech_source_lines : [];
    const sourceLine = sourceLines.find((line) => Math.max(0, Number(line?.id) || 0) === sourceLineId);
    if (sourceLine) {
      upsertLineSpeechMark(sourceLine, payload);
    }
    upsertLineSpeechMark(activeLine, payload);
  }

  function speechMarkPayloadForTarget(target, marked, line, slug) {
    if (!target || !line || !slug) {
      return null;
    }
    const lineId = helpers.speechMeaningSourceLineIdForLineContext(line, target.context);
    const { occurrenceIndex } = helpers.speechMeaningOccurrenceStatsForLine(line, {
      tokenIndex: target.tokenIndex,
      word: target.word,
      surfaceWord: target.surfaceWord,
      context: target.context,
    });
    let key = speechMeaningPersistenceKey({
      lineId,
      tokenIndex: target.tokenIndex,
      surfaceWord: target.surfaceWord,
      context: target.context,
    });
    if (!marked) {
      const stored = findStoredSpeechMark(line, {
        key,
        tokenIndex: target.tokenIndex,
        surfaceWord: target.surfaceWord,
        context: target.context,
        occurrenceIndex,
      });
      key = stored?.key || key;
    }
    return {
      slug,
      line_id: lineId,
      key,
      token_index: target.tokenIndex,
      occurrence_index: occurrenceIndex,
      word: target.word,
      surface_word: target.surfaceWord,
      context: target.context,
      marked,
    };
  }

  // The mark feedback is drawn in a fixed overlay above the word, animated
  // with transform/opacity only, so long transcripts are never repainted.
  let speechMarkOverlay = null;

  function speechMarkOverlayParts() {
    const host = documentRef.fullscreenElement || documentRef.body;
    if (!host) {
      return null;
    }
    if (!speechMarkOverlay) {
      const overlay = createElement("div");
      overlay.className = "speech-mark-overlay";
      overlay.setAttribute("aria-hidden", "true");
      const ring = createElement("span");
      ring.className = "speech-mark-overlay-ring";
      const badge = createElement("span");
      badge.className = "speech-mark-overlay-badge";
      overlay.append(ring, badge);
      speechMarkOverlay = { overlay, ring, badge };
    }
    if (speechMarkOverlay.overlay.parentNode !== host) {
      host.append(speechMarkOverlay.overlay);
    }
    return speechMarkOverlay;
  }

  function restartAnimation(node, keyframes, options) {
    if (typeof node.animate !== "function") {
      return;
    }
    node.getAnimations?.().forEach((animation) => animation.cancel());
    node.animate(keyframes, options);
  }

  function flashSpeechMarkedWord(tokenIndex, marked = true) {
    const element = sentenceWordElements().find((item) => item.dataset.tokenIndex === String(tokenIndex));
    if (!isHTMLElement(element) || typeof element.getBoundingClientRect !== "function") {
      return;
    }
    const parts = speechMarkOverlayParts();
    if (!parts) {
      return;
    }

    const rect = element.getBoundingClientRect();
    const { overlay, ring, badge } = parts;
    overlay.style.width = `${rect.width}px`;
    overlay.style.height = `${rect.height}px`;
    overlay.style.transform = `translate(${rect.left}px, ${rect.top}px)`;
    overlay.dataset.state = marked ? "marked" : "unmarked";
    badge.innerHTML = marked ? markIcon(true) : "";
    badge.append(marked ? "Marked" : "Unmarked");

    const reduceMotion = Boolean(windowRef.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
    if (reduceMotion) {
      const fade = [{ opacity: 1 }, { opacity: 1, offset: 0.8 }, { opacity: 0 }];
      restartAnimation(ring, fade, { duration: 1300, fill: "forwards" });
      restartAnimation(badge, fade, { duration: 1300, fill: "forwards" });
      return;
    }
    restartAnimation(ring, [
      { opacity: 1, transform: "scale(0.9)" },
      { opacity: 0, transform: "scale(1.25)" },
    ], { duration: 700, iterations: 2, easing: "ease-out", fill: "forwards" });
    restartAnimation(badge, [
      { opacity: 0, transform: "translate(-50%, 8px) scale(0.7)" },
      { opacity: 1, transform: "translate(-50%, -3px) scale(1.08)", offset: 0.14 },
      { opacity: 1, transform: "translate(-50%, 0) scale(1)", offset: 0.24 },
      { opacity: 1, transform: "translate(-50%, 0) scale(1)", offset: 0.72 },
      { opacity: 0, transform: "translate(-50%, -10px) scale(1)" },
    ], { duration: 1300, easing: "ease-out", fill: "forwards" });
  }

  // Marks update the word in place and save in the background: re-rendering
  // a long transcript after every mark is what made marking feel slow.
  // Saves run in order so quick mark/unmark toggles land in sequence.
  let speechMarkSaveQueue = Promise.resolve();
  let speechMarkActionId = 0;
  // Latest unsettled toggle per word, so an older save's failure or response
  // never overrides a newer toggle of the same word.
  const pendingSpeechMarks = new Map();

  function pendingSpeechMarkKey(slug, tokenIndex) {
    return `${String(slug || "").trim()}\u0000${String(tokenIndex ?? "")}`;
  }

  function setSpeechWordMarkedClass(tokenIndex, isMarked, fallbackElement = null) {
    const element = sentenceWordElements().find((item) => item.dataset.tokenIndex === String(tokenIndex))
      || fallbackElement;
    if (!element) {
      return;
    }
    if (isMarked) {
      element.classList.add("is-marked");
    } else {
      element.classList.remove("is-marked");
    }
  }

  function restorePendingSpeechMarkClasses() {
    const slug = String(state.currentItem?.slug || "").trim();
    for (const pending of pendingSpeechMarks.values()) {
      if (pending.slug === slug) {
        setSpeechWordMarkedClass(pending.tokenIndex, pending.marked);
      }
    }
  }

  // Marks are toggled in Speech mode, whose word indices match the server's
  // item-level resolution; older responses without it fall back to loose matching.
  function savedItemMarksSpeechWord(item, payload, tokenIndex) {
    const marked = item?.speech_word_state?.marked_token_indices;
    if (!Array.isArray(marked)) {
      return savedItemHasSpeechMark(item, payload);
    }
    return marked.includes(Number(tokenIndex));
  }

  function savedItemHasSpeechMark(item, payload) {
    const lineId = Math.max(0, Number(payload?.line_id) || 0);
    const line = (Array.isArray(item?.lines) ? item.lines : [])
      .find((candidate) => Math.max(0, Number(candidate?.id) || 0) === lineId);
    const word = {
      key: payload?.key,
      tokenIndex: payload?.token_index,
      occurrenceIndex: payload?.occurrence_index,
      surfaceWord: payload?.surface_word || payload?.word,
      context: payload?.context,
    };
    return helpers.normalizePracticeLineSpeechMarks(line?.speech_marks)
      .some((mark) => helpers.storedSpeechWordIsSameWord(mark, word));
  }

  // requestAnimationFrame never fires in a background tab, so a timer backs it
  // up; otherwise a queued mark would not be saved until the tab is shown.
  function waitForSpeechMarkPaint() {
    return new Promise((resolve) => {
      let settled = false;
      const finish = () => {
        if (!settled) {
          settled = true;
          resolve();
        }
      };
      if (typeof windowRef.requestAnimationFrame === "function" && !documentRef?.hidden) {
        windowRef.requestAnimationFrame(() => globalThis.setTimeout(finish, 0));
        globalThis.setTimeout(finish, 100);
        return;
      }
      globalThis.setTimeout(finish, 0);
    });
  }

  function showSpeechMarkStatus(status, { error = false } = {}) {
    if (speechMeaningActive()) {
      state.vocab.meaning.status = status;
      state.vocab.meaning.error = error;
      if (!error) {
        scheduleSpeechMeaningTransientStatusClear(status);
      }
      renderContextPanel();
      return;
    }
    flashSpeechStatus(status);
  }

  function toggleSpeechMarkForTarget(target) {
    if (!target) {
      return Promise.resolve(false);
    }
    const actionId = ++speechMarkActionId;
    const slug = String(state.currentItem?.slug || "").trim();
    const originLine = currentLine();
    const originLineId = Number(originLine?.id) || 0;
    // Other saves (meanings, notes) rebuild state.currentItem, so compare by
    // slug and line id rather than object identity.
    const stillActive = () => (
      String(state.currentItem?.slug || "").trim() === slug
      && (Number(currentLine()?.id) || 0) === originLineId
    );
    const marked = !target.element.classList.contains("is-marked");
    const wordKey = pendingSpeechMarkKey(slug, target.tokenIndex);
    const ownsWord = () => pendingSpeechMarks.get(wordKey)?.actionId === actionId;
    const settleWord = (isMarked) => {
      if (!ownsWord()) {
        return false;
      }
      pendingSpeechMarks.delete(wordKey);
      if (stillActive()) {
        setSpeechWordMarkedClass(target.tokenIndex, isMarked, target.element);
      }
      return true;
    };

    pendingSpeechMarks.set(wordKey, { actionId, slug, tokenIndex: target.tokenIndex, marked });
    if (stillActive()) {
      setSpeechWordMarkedClass(target.tokenIndex, marked, target.element);
    }
    flashSpeechMarkedWord(target.tokenIndex, marked);
    showSpeechMarkStatus(marked ? `Marked "${target.surfaceWord}" for later` : `Removed mark from "${target.surfaceWord}"`);

    const save = speechMarkSaveQueue.then(async () => {
      // Let the browser paint (and start the mark animation) before scanning
      // the transcript for the payload.
      await waitForSpeechMarkPaint();
      let payload = null;
      try {
        payload = speechMarkPayloadForTarget(target, marked, stillActive() ? currentLine() : originLine, slug);
        if (!payload) {
          settleWord(!marked);
          return false;
        }
        if (stillActive()) {
          applySpeechMarkPayloadLocally(payload);
        }
        const updatedItem = await getApi().saveLibrarySpeechMark(payload);
        if (stillActive() && actionId === speechMarkActionId) {
          applyUpdatedSavedItem(updatedItem, { rerenderPractice: false });
        }
        // Reconcile the word with what the server saved, without re-rendering.
        settleWord(Array.isArray(updatedItem?.lines)
          ? savedItemMarksSpeechWord(updatedItem, payload, target.tokenIndex)
          : marked);
        return true;
      } catch (requestError) {
        // Only roll back if no newer toggle of this word is waiting to save.
        if (settleWord(!marked) && stillActive()) {
          if (payload) {
            applySpeechMarkPayloadLocally({ ...payload, marked: !marked });
          }
          showSpeechMarkStatus(requestError?.message || "Could not save mark.", { error: true });
        }
        return false;
      }
    });
    // Keep the queue alive even if a step above throws unexpectedly.
    speechMarkSaveQueue = save.catch(() => false);
    return save;
  }

  async function toggleSpeechMark() {
    if (!currentSessionIsSpeech()) {
      return false;
    }
    if (speechMeaningActive()) {
      return toggleSpeechMarkForTarget(speechWordTargetFromElement(activeSpeechMeaningWordElement()));
    }
    const cursorTarget = speechWordTargetFromElement(speechCursorWordElement());
    if (!cursorTarget) {
      showSpeechMarkStatus("Start playback or pick a word to mark.");
      return false;
    }
    await pausePlaybackForVocabLookup();
    return toggleSpeechMarkForTarget(speechWordTargetFromElement(speechCursorWordElement()) || cursorTarget);
  }

  function applySpeechMeaningTextareaInput(textarea, { renderHeader = false } = {}) {
    state.vocab.meaning.draftMarkdown = normalizePracticeNoteDraftValue(textarea.value);
    state.vocab.meaning.lemma = helpers.lemmaFromMeaningMarkdown(state.vocab.meaning.draftMarkdown);
    clearSpeechMeaningTransientStatusTimer();
    state.vocab.meaning.status = "";
    state.vocab.meaning.error = false;
    clearVocabSaveState();
    saveSpeechMeaningDraftForActiveWord();
    syncSpeechMeaningInputDependentUi();
    if (renderHeader) {
      renderVocabHeaderActions();
    }
  }

  function clearAudioMeaningPanel() {
    if (!isHTMLElement(controlPanel)) {
      return;
    }
    controlPanel.querySelector(".audio-meaning-sidebar")?.remove();
  }

  function renderSpeechMeaningPanel() {
    if (!isHTMLElement(speechControlPanel) || deferRenderForTrimDrag()) {
      return;
    }

    speechControlPanel.querySelector(".speech-meaning-sidebar")?.remove();
    if (!speechMeaningActive()) {
      return;
    }

    const meaningState = state.vocab.meaning;
    const backendBlocked = vocabBackendBlocked();
    const selectedWord = state.vocab.surfaceWord || state.vocab.word;
    const savedFlashcard = state.vocab.saveState === "saved";
    const previewMode = meaningState.viewMode === "preview" && !meaningState.asking;

    const body = createElement("div");
    body.className = "notes-panel speech-meaning-content speech-meaning-sidebar";

    const contextSection = createVocabSection("");
    contextSection.classList.add("speech-meaning-context-section");

    const saveButton = createElement("button");
    saveButton.type = "button";
    saveButton.className = "transport-button speech-meaning-icon-button speech-meaning-card-save-button";
    saveButton.classList.toggle("is-saved", savedFlashcard);
    saveButton.dataset.action = "save-vocab";
    configureSpeechMeaningFlashcardButton(saveButton, { backendBlocked, savedFlashcard });
    saveButton.setAttribute("aria-label", savedFlashcard ? "Saved as card" : "Save as card");
    saveButton.title = speechMeaningFlashcardButtonTitle(savedFlashcard);
    saveButton.innerHTML = state.vocab.savingCard
      ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
      : saveVocabBookmarkIcon(savedFlashcard);
    saveButton.addEventListener("click", () => {
      void saveCurrentVocabCard();
    });

    const copyButton = createElement("button");
    copyButton.type = "button";
    copyButton.className = "transport-button speech-meaning-icon-button speech-meaning-card-action-button";
    copyButton.dataset.action = "copy-speech-meaning-prompt";
    copyButton.disabled = meaningState.asking
      || meaningState.saving
      || state.vocab.savingCard
      || !currentSpeechMeaningPrompt();
    configureCopyPromptButton(copyButton);
    copyButton.addEventListener("click", () => {
      void copySpeechMeaningPrompt();
    });

    const askButton = createSpeechMeaningAskButton("speech-meaning-card-action-button");

    const cardActions = createElement("div");
    cardActions.className = "speech-meaning-card-actions";
    const correctionButton = createTranscriptCorrectionButton();
    if (correctionButton) {
      cardActions.append(correctionButton);
    }
    cardActions.append(askButton, copyButton);
    cardActions.append(createSpeechMarkButton());
    cardActions.append(saveButton);

    const contextCard = createSpeechMeaningContextCard({
      selectedWord,
      actions: cardActions,
    });
    contextSection.append(contextCard);
    body.append(contextSection);

    // Everything below the selected-word card scrolls on its own, so the card
    // and the scrollbar never overlap.
    const scrollArea = createElement("div");
    scrollArea.className = "speech-meaning-scroll";
    body.append(scrollArea);

    const editorSection = createElement("label");
    editorSection.className = "notes-editor-field speech-meaning-field";

    const textarea = createElement("textarea");
    textarea.className = "notes-textarea speech-meaning-input";
    textarea.dataset.action = "speech-meaning-input";
    textarea.rows = 8;
    textarea.placeholder = "Enter the meaning in Markdown, or ask AI.";
    textarea.value = meaningState.asking ? uiText(loadingMessage) : meaningState.draftMarkdown;
    textarea.disabled = meaningState.asking || meaningState.saving || state.vocab.savingCard
      || transcriptCorrectionState().saving;
    textarea.setAttribute("aria-label", "Meaning markdown");
    if (meaningState.asking) {
      textarea.setAttribute("aria-busy", "true");
    }
    textarea.addEventListener("input", () => {
      applySpeechMeaningTextareaInput(textarea);
    });
    editorSection.append(textarea);

    editorSection.hidden = previewMode;
    scrollArea.append(editorSection);

    if (!meaningState.asking) {
      const previewSection = createElement("section");
      previewSection.className = "notes-preview-section speech-meaning-preview-section";
      previewSection.hidden = !previewMode;
      const preview = createElement("div");
      preview.className = "notes-preview speech-meaning-preview";
      preview.dataset.role = "speech-meaning-preview";
      renderMarkdownPreview(preview, meaningPreviewMarkdown(meaningState.draftMarkdown), {
        emptyMessage: "Meaning preview will appear here.",
      });
      previewSection.append(preview);
      scrollArea.append(previewSection);
    }

    const statusMessage = speechMeaningStatusMessage();
    const status = createElement("p");
    status.className = "notes-status speech-meaning-status";
    status.dataset.role = "speech-meaning-status";
    setTextWithSettingsLink(status, statusMessage);
    if (meaningState.error || backendBlocked) {
      status.classList.add("is-error");
    }
    scrollArea.append(status);

    const controls = createElement("div");
    controls.className = "notes-actions speech-meaning-controls";

    const saveMeaningButton = createElement("button");
    saveMeaningButton.type = "button";
    saveMeaningButton.className = "primary speech-meaning-library-save-button";
    saveMeaningButton.dataset.action = "save-speech-meaning";
    saveMeaningButton.disabled = backendBlocked
      || meaningState.asking
      || meaningState.saving
      || state.vocab.savingCard
      || !speechMeaningHasSavableChange();
    saveMeaningButton.textContent = speechMeaningSaveButtonLabel();
    saveMeaningButton.addEventListener("click", () => {
      void saveSpeechMeaningForActiveWord();
    });

    controls.append(saveMeaningButton);
    controls.hidden = previewMode;
    scrollArea.append(controls);
    speechControlPanel.append(body);
  }

  function renderAudioMeaningPanel() {
    if (!isHTMLElement(controlPanel) || deferRenderForTrimDrag()) {
      return;
    }

    clearAudioMeaningPanel();
    if (currentSessionIsSpeech() || !vocabMeaningActive()) {
      return;
    }

    const meaningState = state.vocab.meaning;
    const backendBlocked = vocabBackendBlocked();
    const selectedWord = state.vocab.surfaceWord || state.vocab.word;
    const savedFlashcard = state.vocab.saveState === "saved";
    const previewMode = meaningState.viewMode === "preview" && !meaningState.asking;

    const body = createElement("div");
    body.className = "notes-panel speech-meaning-content speech-meaning-sidebar audio-meaning-sidebar";

    const contextSection = createVocabSection("");
    contextSection.classList.add("speech-meaning-context-section");

    const copyButton = createElement("button");
    copyButton.type = "button";
    copyButton.className = "transport-button speech-meaning-icon-button speech-meaning-card-action-button";
    copyButton.dataset.action = "copy-speech-meaning-prompt";
    copyButton.disabled = meaningState.asking
      || meaningState.saving
      || state.vocab.savingCard
      || !currentSpeechMeaningPrompt();
    configureCopyPromptButton(copyButton);
    copyButton.addEventListener("click", () => {
      void copySpeechMeaningPrompt();
    });

    const askButton = createSpeechMeaningAskButton("speech-meaning-card-action-button");

    const saveButton = createElement("button");
    saveButton.type = "button";
    saveButton.className = "transport-button speech-meaning-icon-button speech-meaning-card-save-button";
    saveButton.classList.toggle("is-saved", savedFlashcard);
    saveButton.dataset.action = "save-vocab";
    configureSpeechMeaningFlashcardButton(saveButton, { backendBlocked, savedFlashcard });
    saveButton.setAttribute("aria-label", savedFlashcard ? "Saved as card" : "Save as card");
    saveButton.title = speechMeaningFlashcardButtonTitle(savedFlashcard);
    saveButton.innerHTML = state.vocab.savingCard
      ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
      : saveVocabBookmarkIcon(savedFlashcard);
    saveButton.addEventListener("click", () => {
      void saveCurrentVocabCard();
    });

    const cardActions = createElement("div");
    cardActions.className = "speech-meaning-card-actions";
    cardActions.append(askButton, copyButton, saveButton);

    const contextCard = createSpeechMeaningContextCard({
      selectedWord,
      actions: cardActions,
    });
    contextSection.append(contextCard);
    body.append(contextSection);

    // Everything below the selected-word card scrolls on its own, so the card
    // and the scrollbar never overlap.
    const scrollArea = createElement("div");
    scrollArea.className = "speech-meaning-scroll";
    body.append(scrollArea);

    const editorSection = createElement("label");
    editorSection.className = "notes-editor-field speech-meaning-field";

    const textarea = createElement("textarea");
    textarea.className = "notes-textarea speech-meaning-input";
    textarea.dataset.action = "speech-meaning-input";
    textarea.rows = 8;
    textarea.placeholder = "Enter the meaning in Markdown, or ask AI.";
    textarea.value = meaningState.asking ? uiText(loadingMessage) : meaningState.draftMarkdown;
    textarea.disabled = meaningState.asking || meaningState.saving || state.vocab.savingCard;
    textarea.setAttribute("aria-label", "Meaning markdown");
    if (meaningState.asking) {
      textarea.setAttribute("aria-busy", "true");
    }
    textarea.addEventListener("input", () => {
      applySpeechMeaningTextareaInput(textarea);
    });
    editorSection.append(textarea);

    editorSection.hidden = previewMode;
    scrollArea.append(editorSection);

    if (!meaningState.asking) {
      const previewSection = createElement("section");
      previewSection.className = "notes-preview-section speech-meaning-preview-section";
      previewSection.hidden = !previewMode;
      const preview = createElement("div");
      preview.className = "notes-preview speech-meaning-preview";
      preview.dataset.role = "speech-meaning-preview";
      renderMarkdownPreview(preview, meaningPreviewMarkdown(meaningState.draftMarkdown), {
        emptyMessage: "Meaning preview will appear here.",
      });
      previewSection.append(preview);
      scrollArea.append(previewSection);
    }

    const statusMessage = speechMeaningStatusMessage();
    const status = createElement("p");
    status.className = "notes-status speech-meaning-status";
    status.dataset.role = "speech-meaning-status";
    setTextWithSettingsLink(status, statusMessage);
    if (meaningState.error || backendBlocked) {
      status.classList.add("is-error");
    }
    scrollArea.append(status);

    const controls = createElement("div");
    controls.className = "notes-actions speech-meaning-controls";

    const saveMeaningButton = createElement("button");
    saveMeaningButton.type = "button";
    saveMeaningButton.className = "primary speech-meaning-library-save-button";
    saveMeaningButton.dataset.action = "save-speech-meaning";
    saveMeaningButton.disabled = backendBlocked
      || meaningState.asking
      || meaningState.saving
      || state.vocab.savingCard
      || !speechMeaningHasSavableChange();
    saveMeaningButton.textContent = speechMeaningSaveButtonLabel();
    saveMeaningButton.addEventListener("click", () => {
      void saveSpeechMeaningForActiveWord();
    });

    controls.append(saveMeaningButton);
    controls.hidden = previewMode;
    scrollArea.append(controls);
    controlPanel.append(body);
  }

  function renderVocabMeaningContent(container) {
    const meaningState = state.vocab.meaning;
    const previewMode = meaningState.viewMode === "preview" && !meaningState.asking;

    const body = createElement("div");
    body.className = "notes-panel speech-meaning-content";

    const editorSection = createElement("label");
    editorSection.className = "notes-editor-field speech-meaning-field";

    const textarea = createElement("textarea");
    textarea.className = "notes-textarea speech-meaning-input";
    textarea.dataset.action = "speech-meaning-input";
    textarea.rows = 8;
    textarea.placeholder = "Enter the meaning in Markdown, or copy the prompt into any AI.";
    textarea.value = meaningState.asking ? uiText(loadingMessage) : meaningState.draftMarkdown;
    textarea.disabled = meaningState.asking || meaningState.saving || state.vocab.savingCard;
    textarea.setAttribute("aria-label", "Meaning markdown");
    if (meaningState.asking) {
      textarea.setAttribute("aria-busy", "true");
    }
    editorSection.append(textarea);

    editorSection.hidden = previewMode;
    body.append(editorSection);

    if (!meaningState.asking) {
      const previewSection = createElement("section");
      previewSection.className = "notes-preview-section speech-meaning-preview-section";
      previewSection.hidden = !previewMode;

      const preview = createElement("div");
      preview.className = "notes-preview speech-meaning-preview";
      preview.dataset.role = "speech-meaning-preview";
      renderMarkdownPreview(preview, meaningPreviewMarkdown(meaningState.draftMarkdown), {
        emptyMessage: "Meaning preview will appear here.",
      });

      previewSection.append(preview);
      body.append(previewSection);
    }

    textarea.addEventListener("input", () => {
      applySpeechMeaningTextareaInput(textarea, { renderHeader: true });
    });

    container.append(body);
  }

  function renderVocabHeaderActions() {
    contextHeaderActions.innerHTML = "";
    contextHeaderActions.hidden = false;
    const backendBlocked = vocabBackendBlocked();
    const previewMode = state.vocab.meaning.viewMode === "preview" && !state.vocab.meaning.asking;

    const closeButton = createElement("button");
    closeButton.type = "button";
    closeButton.className = "vocab-close-button";
    closeButton.dataset.action = "close-vocab";
    closeButton.textContent = "Back to context";

    const meaningViewToggle = createElement("div");
    meaningViewToggle.className = "notes-mode-toggle";
    meaningViewToggle.setAttribute("role", "tablist");
    meaningViewToggle.setAttribute("aria-label", "Meaning view");

    const editButton = createElement("button");
    editButton.type = "button";
    editButton.textContent = "Edit";
    editButton.classList.toggle("active", !previewMode);
    editButton.setAttribute("role", "tab");
    editButton.setAttribute("aria-selected", previewMode ? "false" : "true");
    editButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
    editButton.addEventListener("click", () => {
      setSpeechMeaningViewMode("edit");
    });

    const previewButton = createElement("button");
    previewButton.type = "button";
    previewButton.textContent = "Preview";
    previewButton.classList.toggle("active", previewMode);
    previewButton.setAttribute("role", "tab");
    previewButton.setAttribute("aria-selected", previewMode ? "true" : "false");
    previewButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard;
    previewButton.addEventListener("click", () => {
      setSpeechMeaningViewMode("preview");
    });

    meaningViewToggle.append(editButton, previewButton);

    const statusMessage = speechMeaningStatusMessage();
    const meaningStatus = createElement("span");
    meaningStatus.className = "vocab-meaning-status";
    meaningStatus.dataset.role = "speech-meaning-status";
    if (statusMessage) {
      setTextWithSettingsLink(meaningStatus, statusMessage);
      if (state.vocab.meaning.error || backendBlocked) {
        meaningStatus.classList.add("is-error");
      }
    } else {
      meaningStatus.classList.add("is-empty");
      meaningStatus.setAttribute("aria-hidden", "true");
    }

    const copyButton = createElement("button");
    copyButton.type = "button";
    copyButton.className = "transport-button speech-meaning-icon-button vocab-header-icon-button";
    copyButton.disabled = state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !currentSpeechMeaningPrompt();
    configureCopyPromptButton(copyButton);
    copyButton.addEventListener("click", () => {
      void copySpeechMeaningPrompt();
    });

    const askButton = createSpeechMeaningAskButton("vocab-header-icon-button");

    const saveButton = createElement("button");
    saveButton.type = "button";
    saveButton.className = "transport-button speech-meaning-icon-button vocab-header-icon-button";
    saveButton.dataset.action = "save-vocab";
    const savedFlashcard = state.vocab.saveState === "saved";
    saveButton.classList.toggle("is-saved", savedFlashcard);
    configureSpeechMeaningFlashcardButton(saveButton, { backendBlocked, savedFlashcard });
    saveButton.setAttribute("aria-label", savedFlashcard ? "Saved as card" : "Save as card");
    saveButton.title = speechMeaningFlashcardButtonTitle(savedFlashcard);
    saveButton.innerHTML = state.vocab.savingCard
      ? `<span class="vocab-loading-spinner" aria-hidden="true"></span>`
      : saveVocabBookmarkIcon(savedFlashcard);

    const utility = createElement("div");
    utility.className = "vocab-header-utility";
    utility.append(copyButton, askButton, saveButton, closeButton);

    const status = createElement("span");
    status.className = "vocab-save-status";
    if (state.vocab.saveMessage) {
      status.textContent = state.vocab.saveMessage;
      if (state.vocab.saveState === "error") {
        status.classList.add("is-error");
      }
    } else {
      status.classList.add("is-empty");
      status.setAttribute("aria-hidden", "true");
    }

    const controls = createElement("div");
    controls.className = "vocab-header-tabs";

    const meaningSaveButton = createElement("button");
    meaningSaveButton.type = "button";
    meaningSaveButton.className = "vocab-save-button vocab-meaning-save-button";
    meaningSaveButton.dataset.action = "save-speech-meaning";
    meaningSaveButton.disabled = backendBlocked
      || state.vocab.meaning.asking
      || state.vocab.meaning.saving
      || state.vocab.savingCard
      || !speechMeaningHasSavableChange();
    meaningSaveButton.textContent = speechMeaningSaveButtonLabel();
    meaningSaveButton.addEventListener("click", () => {
      void saveSpeechMeaningForActiveWord();
    });

    controls.append(meaningSaveButton, status);
    contextHeaderActions.append(meaningViewToggle, meaningStatus, controls, utility);
  }

  function renderVocabPanel() {
    clearAudioMeaningPanel();

    if (currentSessionIsSpeech()) {
      renderSpeechMeaningPanel();
      return;
    }

    renderAudioMeaningPanel();
  }

  function resetVocabState() {
    state.vocab.requestId += 1;
    state.vocab.mode = "transcript";
    state.vocab.word = "";
    state.vocab.surfaceWord = "";
    state.vocab.tokenIndex = "";
    state.vocab.context = "";
    state.vocab.contextHidden = false;
    state.vocab.contextTrim = null;
    state.vocab.savingCard = false;
    clearVocabSaveState();
    resetTranscriptCorrectionState();
    state.vocab.meaning = emptyVocabMeaningState();
    syncSelectedSentenceWord();
  }

  function clearActiveVocabHelp() {
    if (state.vocab.mode !== "vocab") {
      return;
    }

    const audioMeaningMode = !currentSessionIsSpeech();
    resetVocabState();
    if (audioMeaningMode) {
      state.practiceSidebarMode = "control";
    }
    renderContextPanel();
  }

  async function activateVocabWord(
    surfaceWord,
    tokenIndex,
    word,
    context,
    { contextHidden = false, autoCopyPrompt = false } = {},
  ) {
    if (
      state.vocab.mode === "vocab"
      && state.vocab.word === word
      && state.vocab.context === context
      && state.vocab.tokenIndex === tokenIndex
    ) {
      syncActiveVocabSaveState();
      renderContextPanel();
      if (autoCopyPrompt) {
        await copySpeechMeaningPrompt({ focusEmptyInput: true });
      }
      return;
    }

    state.vocab.requestId += 1;
    state.vocab.mode = "vocab";
    state.vocab.word = word;
    state.vocab.surfaceWord = surfaceWord;
    state.vocab.tokenIndex = tokenIndex;
    state.vocab.context = context;
    state.vocab.contextHidden = Boolean(contextHidden);
    state.vocab.contextTrim = rememberedContextTrim();
    state.vocab.savingCard = false;
    clearVocabSaveState();
    resetTranscriptCorrectionState();
    state.vocab.meaning = emptyVocabMeaningState();
    syncSelectedSentenceWord();
    const restoredDraft = restoreSpeechMeaningDraftForActiveWord();
    const restoredPersisted = !restoredDraft && restorePersistedSpeechMeaningForActiveWord();
    syncActiveVocabSaveState();
    if (restoredDraft || restoredPersisted || !resumeSpeechMeaningRequestForActiveWord()) {
      renderContextPanel();
    }
    if (autoCopyPrompt) {
      await copySpeechMeaningPrompt({ focusEmptyInput: true });
    }
  }

  async function activateSpeechMeaningWord(
    surfaceWord,
    tokenIndex,
    word,
    context,
    { contextHidden = false, autoCopyPrompt = false, focusPlaybackAfterCopy = true } = {},
  ) {
    if (
      state.vocab.mode === "vocab"
      && state.vocab.word === word
      && state.vocab.context === context
      && state.vocab.tokenIndex === tokenIndex
    ) {
      restoreSpeechMeaningForSpeechActivation();
      syncActiveVocabSaveState();
      renderContextPanel();
      if (autoCopyPrompt) {
        await copySpeechMeaningPrompt({ focusPlayback: focusPlaybackAfterCopy });
      }
      return;
    }

    state.vocab.requestId += 1;
    state.vocab.mode = "vocab";
    state.vocab.word = word;
    state.vocab.surfaceWord = surfaceWord;
    state.vocab.tokenIndex = tokenIndex;
    state.vocab.context = context;
    state.vocab.contextHidden = Boolean(contextHidden);
    state.vocab.contextTrim = rememberedContextTrim();
    state.vocab.savingCard = false;
    clearVocabSaveState();
    resetTranscriptCorrectionState();
    state.vocab.meaning = emptyVocabMeaningState();
    syncSelectedSentenceWord();
    const { restoredPersisted, restoredDraft } = restoreSpeechMeaningForSpeechActivation();
    syncActiveVocabSaveState();
    if (restoredDraft || restoredPersisted || !resumeSpeechMeaningRequestForActiveWord()) {
      renderContextPanel();
    }
    if (autoCopyPrompt) {
      await copySpeechMeaningPrompt({ focusPlayback: focusPlaybackAfterCopy });
    }
  }

  function handleMeaningInput(target, { renderHeader = false } = {}) {
    if (!(typeof HTMLTextAreaElementClass === "function" && target instanceof HTMLTextAreaElementClass)) {
      return false;
    }

    if (target.dataset.action !== "speech-meaning-input") {
      return false;
    }

    applySpeechMeaningTextareaInput(target, { renderHeader });
    return true;
  }

  return {
    activateSpeechMeaningWord,
    activateVocabWord,
    applySpeechMeaningPayload,
    applySpeechMeaningPayloadLocally,
    askSpeechMeaningAi,
    candidateLinesForPersistedSpeechMeaning,
    clearActiveVocabHelp,
    copySpeechMeaningPrompt,
    createSpeechMeaningTransportButton,
    createSpeechMeaningTransportDivider,
    createSpeechMeaningRequest,
    currentSpeechMeaningMatchesRequest,
    currentSpeechMeaningOccurrenceCount,
    currentSpeechMeaningOccurrenceIndex,
    currentSpeechMeaningOccurrenceStats,
    currentSpeechMeaningPersistPayload,
    currentSpeechMeaningPersistenceKey,
    currentSpeechMeaningPrompt,
    currentSpeechMeaningRequestKey,
    currentSpeechMeaningSavedMarkdown,
    currentSentenceCorrection,
    currentSpeechMeaningStillMatchesPersistPayload,
    effectiveVocabContext,
    findPersistedSpeechMeaningInLine,
    handleMeaningInput,
    navigateSpeechMeaning,
    navigatePendingSpeechMeaning,
    syncResolvedSpeechWordClasses,
    syncSpeechMeaningAiReadiness,
    persistedSpeechMeaningForActiveWord,
    persistSpeechMeaningPayload,
    renderSpeechMeaningHeaderControls,
    renderPendingMeaningsIndicator,
    renderSpeechMeaningPanel,
    renderSpeechMeaningTransportControls,
    renderVocabHeaderActions,
    renderVocabMeaningContent,
    renderVocabPanel,
    resetVocabState,
    restorePersistedSpeechMeaningForActiveWord,
    restoreSpeechMeaningDraftForActiveWord,
    restoreSpeechMeaningForSpeechActivation,
    resumeSpeechMeaningRequestForActiveWord,
    saveSpeechMeaningDraftForActiveWord,
    saveSpeechMeaningForActiveWord,
    schedulePersistSpeechMeaningForActiveWord,
    setSpeechMeaningViewMode,
    speechMeaningDraftDirty,
    speechMeaningHasSavableChange,
    speechMeaningReadyForFlashcard,
    speechMeaningPersistenceKey,
    speechMeaningSourceLineIdForContext,
    syncSpeechMeaningInputDependentUi,
    syncSpeechMeaningRequestEntry,
    toggleSpeechMark,
    upsertLineSpeechMeaning,
    watchSpeechMeaningRequest,
  };
}
