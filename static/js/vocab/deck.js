import {
  buildSpeechMeaningPrompt,
  shownMeaning,
  withoutCorrectedSentence,
  withoutSentenceTranslation,
} from "../speech/meanings.js";
import { aiUsageText, keyBiller, ASK_AI_UNAVAILABLE_MESSAGE, setTextWithSettingsLink } from "../chatgpt.js";
import { animateFeedback, revealMeaning } from "../motion.js";
import { noMatchesText } from "../german-search.js";
import { uiIsGerman } from "../i18n/language.js";
import { localMeaningHeadings } from "../i18n/meaning.js";
import { uiText } from "../i18n/text.js";
import { normalizeVocabBasketItems } from "./basket.js";
import { bindVocabWordListPaste, normalizeVocabSentence, parseManualVocabWords } from "./word-list.js";
import {
  VOCAB_CARD_AUDIO_AUTOPLAY_STORAGE_KEY,
  persistBooleanPreference,
  storedBooleanPreference,
} from "../preferences.js";

export const VOCAB_BUCKET_LABELS = {
  all: "All",
  due: "Due",
  new: "New",
  learning: "Learning",
  review: "Review",
};
const VOCAB_REVIEW_RATING_TITLES = {
  again: "I don't know",
  hard: "Hard",
  good: "Good",
  easy: "Easy",
};
const VOCAB_REVIEW_AUDIO_AUTOPLAY_DELAY_MS = 1000;
const VOCAB_CARD_AUDIO_AUTOPLAY_DELAY_MS = 500;
const ADD_VOCAB_SENTENCE_PLACEHOLDER = "Sentence where you saw the word";
const ADD_VOCAB_SENTENCE_UNAVAILABLE_PLACEHOLDER = "Only available for a single word";
const ADD_VOCAB_ENGLISH_SENTENCE_PLACEHOLDER = "Optional context, in English or German";
const ADD_VOCAB_WORD_LANGUAGES = {
  de: {
    badge: "DE",
    label: "German word(s)",
    placeholder: "die Erfahrung, der Baum",
    buttonLabel: "Word language: German. Switch to English",
    buttonTitle: "Switch to English: type an English word and AI finds the German one",
  },
  en: {
    badge: "EN",
    label: "English word(s)",
    placeholder: "to sing, to dance",
    buttonLabel: "Word language: English. Switch to German",
    buttonTitle: "Switch back to German words",
  },
};
const ADD_VOCAB_ENGLISH_WRITE_TITLE = "Switch the word to DE to write a meaning yourself";
const ADD_VOCAB_AI_UNAVAILABLE_MESSAGE = ASK_AI_UNAVAILABLE_MESSAGE;
// How long "Close" keeps its meaning after a job ends, so a click aimed at it
// cannot land on a "Cancel" that discards what just arrived.
const ADD_VOCAB_CLOSE_GRACE_MS = 1500;
const ADD_VOCAB_PROMPT_COPIED_MS = 1500;
const ADD_VOCAB_REOPEN_HINT = "Reopen Add vocabulary card to retry.";

const ADD_VOCAB_BACKGROUND_PROGRESS_MESSAGE =
  "Creating vocabulary cards in the background. Reopen Add vocabulary card to check progress.";
const ADD_VOCAB_BACKGROUND_GENERATING_MESSAGE =
  "Generating a meaning in the background. Reopen Add vocabulary card to check progress.";
const ADD_VOCAB_BUTTON_TITLE = "Add vocabulary card";
const ADD_VOCAB_DRAFT_BUTTON_TITLE = "Continue your unfinished card";

function addVocabRetryRemainingMessage(count) {
  return `Retry to create the remaining ${count}.`;
}

// `contexts` holds a sentence per target word (by position) for several words,
// e.g. the sentences saved with basket words; empty entries get a generated one.
// With `english`, the entered words are English and the AI picks the German
// word for each: the card is saved under its Dictionary form line (see
// germanCardsFromEnglishAnswer). A sentence is then only a hint, since it may
// be English; the AI uses it verbatim only when it is German.
function englishInputRules({ several = false, sentence = "" } = {}) {
  const each = several ? "each target word" : "the target word";
  return [
    "English input rules:",
    `- The learner typed ${each} in English because they want the German word for it. It is not German.`,
    `- For ${each}, choose the German word or expression a native speaker would most commonly use for that meaning, and treat that German word as the target word everywhere in the card.`,
    "- Write the chosen German word's dictionary form in the Dictionary form line, following the dictionary form rules. The card is saved under it, so write exactly one German word or expression there, never the English or a list of alternatives.",
    "- If several German words are common translations (for example \"to know\" → wissen / kennen), choose the most common one and, in the Useful notes section, briefly name the alternatives and when each is used.",
    "- The example sentence and all Examples must use the chosen German word.",
    ...(sentence ? [
      `- The learner gave this sentence as context, in English or German: "${sentence}". Use it to choose the German word that fits. If it is a natural German sentence using that word, give exactly this sentence as the example sentence. Otherwise (for example when it is English), translate it into natural German using the chosen word and give that translation as the example sentence. Never give an English sentence as the example sentence.`,
    ] : []),
  ];
}

// For a German word entered with a sentence that may be English: the AI puts
// a German translation on a "**German sentence:**" line, which the dialog
// moves into the sentence field (see germanSentenceFromMeaning).
function sentenceLanguageRules() {
  return [
    "Sentence language rules:",
    `- If the Sentence is not German (for example English), translate it into natural German that uses the target word, and write that translation on a line "**German sentence:** <the German sentence>" directly before the Dictionary form line. Then treat the German sentence as the sentence everywhere in your answer: ${uiIsGerman() ? "" : "translate it in Sentence translation and "}explain the target word as used in it.`,
    "- If the Sentence is German, leave out the German sentence line.",
  ];
}

const GERMAN_SENTENCE_LABEL = /^\s*(?:[-*]\s*)?\*\*\s*German sentence\s*:?\s*\*\*\s*:?\s*(.*?)\s*$/iu;

// The German translation the AI gave for a non-German sentence (on the label's
// line or the next one), and the answer without it. "" when there is none.
export function germanSentenceFromMeaning(markdown) {
  const source = String(markdown || "");
  const lines = source.split(/\r?\n/u);
  const labelIndex = lines.findIndex((line) => GERMAN_SENTENCE_LABEL.test(line));
  if (labelIndex < 0) {
    return { sentence: "", markdown: source };
  }
  const removed = [labelIndex];
  let text = lines[labelIndex].match(GERMAN_SENTENCE_LABEL)[1];
  if (!text) {
    const next = lines.findIndex((line, index) => index > labelIndex && line.trim());
    if (next >= 0 && !/^\s*(?:#|\*\*)/u.test(lines[next])) {
      text = lines[next];
      removed.push(next);
    }
  }
  return {
    sentence: normalizeVocabSentence(String(text || "").replace(/\*+/gu, "").replace(/^["“„]|["“”]$/gu, "")),
    markdown: lines.filter((_line, index) => !removed.includes(index)).join("\n").replace(/\n{3,}/gu, "\n\n").trim(),
  };
}

function sentenceTranslationFromMeaning(markdown) {
  const lines = String(markdown || "").split(/\r?\n/u);
  const heading = lines.findIndex((line) => /^\s{0,3}#{1,6}\s+sentence translation\s*#*\s*$/iu.test(line));
  if (heading < 0) {
    return "";
  }
  for (const line of lines.slice(heading + 1)) {
    if (/^\s{0,3}#{1,6}\s+/u.test(line)) {
      break;
    }
    if (line.trim()) {
      return line.trim();
    }
  }
  return "";
}

function sameSentence(first, second) {
  const normalize = (value) => String(value || "")
    .replace(/[*"“”„']/gu, "")
    .replace(/[\s.!?…]+$/u, "")
    .replace(/\s+/gu, " ")
    .trim()
    .toLocaleLowerCase();
  return Boolean(normalize(first)) && normalize(first) === normalize(second);
}

// Common words of one language only ("in", "an" and "was" are both).
const ENGLISH_WORDS = new Set(("the a an is are were be been being have has had do does did of to on at for with "
  + "and or but not this that these those it its he she they we you i me my your his her our their them "
  + "who which what there here from by will would can could should looked").split(" "));
const GERMAN_WORDS = new Set(("der die das den dem des ein eine einen einem einer eines und oder aber nicht kein "
  + "keine ist sind bin bist war waren hat haben habe ich du er sie es wir ihr mich dich mir dir sich mit auf für "
  + "zu von im am bei nach aus wie wer dass auch noch schon sehr nur gern ja nein").split(" "));

// Whether a sentence is English: its own English translation, or more common
// English words than German ones (umlauts and ß count as German).
export function isEnglishSentence(sentence, translation = "") {
  const text = String(sentence || "");
  if (!text.trim()) {
    return false;
  }
  if (sameSentence(text, translation)) {
    return true;
  }
  const words = text.toLocaleLowerCase().match(/[\p{L}']+/gu) || [];
  const english = words.filter((word) => ENGLISH_WORDS.has(word)).length;
  const german = words.filter((word) => GERMAN_WORDS.has(word)).length + (/[äöüß]/iu.test(text) ? 1 : 0);
  return english > german;
}

// The German sentence a card made from an English entry is saved with: the
// AI's example, else the learner's own sentence; never an English one.
// "" when there is none.
export function germanExampleForEnglishCard(card, ownSentence = "") {
  const translation = sentenceTranslationFromMeaning(card?.meaningMarkdown);
  const german = (sentence) => {
    const value = normalizeVocabSentence(sentence);
    return value && !isEnglishSentence(value, translation) ? value : "";
  };
  return german(card?.exampleSentence) || german(ownSentence);
}

export function buildManualVocabPrompt(value, { context = "", contexts = [], english = false } = {}) {
  const words = parseManualVocabWords(value);
  if (!words.length) {
    return "";
  }
  if (words.length === 1) {
    const sentence = String(context || "").trim();
    if (english) {
      return [
        buildSpeechMeaningPrompt({
          word: words[0],
          surfaceWord: words[0],
          generateExampleSentence: true,
        }),
        "",
        ...englishInputRules({ sentence: normalizeVocabSentence(sentence) }),
      ].join("\n");
    }
    const prompt = buildSpeechMeaningPrompt({
      word: words[0],
      surfaceWord: words[0],
      context: sentence,
      generateExampleSentence: !sentence,
    });
    return sentence ? [prompt, "", ...sentenceLanguageRules()].join("\n") : prompt;
  }

  const perCardPrompt = buildSpeechMeaningPrompt({
    word: "<target word>",
    surfaceWord: "<target word>",
    generateExampleSentence: true,
    includeCardHeading: true,
  });
  const sentences = words.map((_word, index) => String(contexts?.[index] || "").replace(/\s+/gu, " ").trim());
  const hasSentences = sentences.some(Boolean);
  return [
    `Create exactly ${words.length} vocabulary card response sections, one for each target word below.`,
    "Keep the cards in the same order as the target words.",
    "Repeat the complete response structure for every card.",
    "Replace <target word exactly as entered> with that card's target word.",
    "Do not combine multiple target words into one card.",
    "If multiple targets share a dictionary form, still return a section for each; the app may merge them into one stored card.",
    ...(hasSentences && !english ? [
      "When a target word below comes with a sentence, use exactly that sentence as its example sentence and explain the word as it is used there; write a new example sentence only for words without one.",
    ] : []),
    ...(hasSentences && english ? [
      "When a target word below comes with a sentence (English or German), use it to choose the German word that fits; if it is a natural German sentence using that word, give exactly it as the example sentence, otherwise give its natural German translation using that word. Never give an English sentence as the example sentence.",
    ] : []),
    "",
    perCardPrompt,
    "",
    ...(english ? [
      ...englishInputRules({ several: true }),
      "- Keep each card heading as the English target word exactly as entered.",
      "",
    ] : []),
    "Target words in required order:",
    ...words.map((word, index) => (
      sentences[index] ? `${index + 1}. "${word}" (sentence: "${sentences[index]}")` : `${index + 1}. "${word}"`
    )),
  ].join("\n");
}

export function manualVocabContentFromMarkdown(markdown) {
  const source = String(markdown || "").trim();
  const lines = source.split(/\r?\n/u);
  const headingIndex = lines.findIndex((line) => (
    /^\s{0,3}#{1,6}\s+example sentence\s*#*\s*$/iu.test(line)
  ));
  if (headingIndex < 0) {
    return { exampleSentence: "", meaningMarkdown: source };
  }

  let sectionEnd = lines.length;
  for (let index = headingIndex + 1; index < lines.length; index += 1) {
    if (/^\s{0,3}#{1,6}\s+/u.test(lines[index])) {
      sectionEnd = index;
      break;
    }
  }

  let exampleLineIndex = -1;
  for (let index = headingIndex + 1; index < sectionEnd; index += 1) {
    if (String(lines[index] || "").trim()) {
      exampleLineIndex = index;
      break;
    }
  }
  const exampleLine = exampleLineIndex >= 0 ? lines[exampleLineIndex] : "";
  const exampleSentence = String(exampleLine || "")
    .trim()
    .replace(/^\s*(?:[-*+]\s+|\d+[.)]\s+)/u, "")
    .replace(/^\*{0,2}\s*(?:German(?: sentence)?)\s*:\s*\*{0,2}\s*/iu, "")
    .replace(/^\*{1,2}(.+?)\*{1,2}$/u, "$1")
    .trim();
  if (!exampleSentence) {
    return { exampleSentence: "", meaningMarkdown: source };
  }

  return {
    exampleSentence,
    meaningMarkdown: lines
      .filter((_line, index) => index !== headingIndex && index !== exampleLineIndex)
      .join("\n")
      .trim(),
  };
}

function manualVocabCardHeadingWord(line) {
  const match = String(line || "").match(
    /^\s{0,3}#\s+vocabulary card\s*:\s*(.+?)\s*#*\s*$/iu,
  );
  return String(match?.[1] || "")
    .trim()
    .replace(/^\*{1,2}(.+?)\*{1,2}$/u, "$1")
    .replace(/^["“”']+|["“”']+$/gu, "")
    .trim();
}

export function manualVocabCardsFromMarkdown(markdown, value) {
  const words = parseManualVocabWords(value);
  const source = String(markdown || "").trim();
  if (words.length <= 1) {
    const content = manualVocabContentFromMarkdown(source);
    return words.length && content.meaningMarkdown
      ? [{ word: words[0], ...content }]
      : [];
  }

  const lines = source.split(/\r?\n/u);
  const headings = [];
  for (let index = 0; index < lines.length; index += 1) {
    const word = manualVocabCardHeadingWord(lines[index]);
    if (word) {
      headings.push({ index, word });
    }
  }
  if (headings.length !== words.length) {
    return [];
  }

  const blocks = headings.map((heading, index) => {
    const end = headings[index + 1]?.index ?? lines.length;
    const content = manualVocabContentFromMarkdown(
      lines.slice(heading.index + 1, end).join("\n"),
    );
    return { headingWord: heading.word, ...content };
  });
  const requestedKeys = new Set(words.map((word) => word.toLocaleLowerCase()));
  const blocksByKey = new Map();
  for (const block of blocks) {
    const key = block.headingWord.toLocaleLowerCase();
    if (!requestedKeys.has(key) || blocksByKey.has(key) || !block.meaningMarkdown) {
      return [];
    }
    blocksByKey.set(key, block);
  }

  return words.map((word) => {
    const block = blocksByKey.get(word.toLocaleLowerCase());
    if (!block) {
      return null;
    }
    return {
      word,
      exampleSentence: block.exampleSentence,
      meaningMarkdown: block.meaningMarkdown,
    };
  }).filter(Boolean);
}

// The German word from a "**Dictionary form:** singen" line, without
// emphasis, grammar notes ("wissen (weiß, wusste)", "der Baum, -e") or
// alternatives ("wissen / kennen").
export function dictionaryFormFromMeaning(markdown) {
  const match = String(markdown || "").match(
    /^\s*(?:[-*]\s*)?(?:\*\*)?\s*dictionary form\s*(?:\*\*)?\s*[:：]\s*(?:\*\*)?\s*(.+?)\s*$/imu,
  );
  return String(match?.[1] || "")
    .replace(/\*+/gu, "")
    .replace(/\([^)]*\)?/gu, " ")
    .split(/[,;/|]/u)[0]
    .replace(/["“”'„]/gu, "")
    .replace(/\s+/gu, " ")
    .replace(/[\s.:–—-]+$/u, "")
    .trim();
}

// Cards for English entries, each under the German word the AI chose (its
// Dictionary form line). [] unless every entry got a complete card with one.
// Entries that chose the same German word keep the first card.
export function germanCardsFromEnglishAnswer(markdown, value) {
  const englishWords = parseManualVocabWords(value);
  const cards = manualVocabCardsFromMarkdown(markdown, value);
  if (!englishWords.length || cards.length !== englishWords.length) {
    return [];
  }
  const seen = new Set();
  const germanCards = [];
  for (const card of cards) {
    const word = dictionaryFormFromMeaning(card.meaningMarkdown);
    if (!word) {
      return [];
    }
    const key = word.toLocaleLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      germanCards.push({ ...card, word, englishWord: card.word });
    }
  }
  return germanCards;
}

// The form a card's word had in a text it was saved from, when that differs
// from the word. Cards made in Add vocabulary card have no source text (and
// may hold the English entry), so they never show one.
export function vocabCardSeenAsWord(card) {
  const word = String(card?.word || "").trim().toLocaleLowerCase();
  for (const context of Array.isArray(card?.contexts) ? card.contexts : []) {
    const surface = String(context?.surface_word || card?.surface_word || "").trim();
    if (String(context?.source_title || "").trim() && surface && surface.toLocaleLowerCase() !== word) {
      return surface;
    }
  }
  return "";
}

function manualVocabDraftFromCards(cards) {
  const includeHeadings = cards.length > 1;
  return cards.map((card) => [
    ...(includeHeadings ? [`# Vocabulary card: ${card.word}`] : []),
    ...(card.exampleSentence ? [
      ...(includeHeadings ? [""] : []),
      "## Example sentence",
      card.exampleSentence,
    ] : []),
    "",
    card.meaningMarkdown,
  ].join("\n")).join("\n\n");
}

function savedVocabCardIdentity(payload, fallbackIndex) {
  const card = payload?.card && typeof payload.card === "object" ? payload.card : {};
  const identity = String(card.key || card.id || card.word || "").trim().toLocaleLowerCase();
  return identity || `saved-entry-${fallbackIndex}`;
}

function addSavedVocabCardIdentities(keys, payloads, offset = 0) {
  payloads.forEach((payload, index) => {
    keys.add(savedVocabCardIdentity(payload, offset + index));
  });
}

function manualVocabBatchSuccessMessage(entryCount, savedCardCount, words) {
  if (entryCount <= 1) {
    return `Added "${words[0]}" to Vocab.`;
  }
  if (savedCardCount < entryCount) {
    const cardLabel = savedCardCount === 1 ? "card" : "cards";
    return [
      `Saved ${entryCount} entries as ${savedCardCount} vocabulary ${cardLabel};`,
      "matching dictionary forms were merged.",
    ].join(" ");
  }
  return `Added ${entryCount} cards to Vocab.`;
}

export function vocabReviewNotificationState(
  summary,
  enabled = true,
) {
  const due = Math.max(0, Number(summary?.due) || 0);
  const show = Boolean(enabled) && due > 0;
  const wordsLabel = due === 1 ? "word" : "words";

  return {
    due,
    show,
    badgeText: show ? String(due) : "",
    ariaLabel: show ? `Vocab, ${due} ${wordsLabel} due for review` : "Vocab",
    title: show ? `${due} ${wordsLabel} due for review` : "",
  };
}

// The viewer's own calendar day as YYYY-MM-DD. Every summary is stamped
// with one, so a session left open across midnight can tell that the
// counts it is holding were counted for a day that has since ended.
export function vocabLocalDayKey(date = new Date()) {
  const year = String(date.getFullYear()).padStart(4, "0");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

// Whether the Vocab tab should be wearing its "nothing learned yet
// today" warning. Deliberately not tied to the review-notification
// preference: that switch is about being told what is due, and this is
// about the day's own word, which nothing but adding one clears.
//
// deckReady says the count in hand is one worth reading: a deck read has
// landed, it was counted for today, and the backend is reachable.
// Without it the warning would be up during startup and whenever the
// vocab backend is unreachable - nagging over a count that is only zero
// because nothing has been counted yet. An empty deck gets no warning
// either: there is no habit to keep before the first card.
export function vocabDailyWordNotificationState(summary, { deckReady = true } = {}) {
  const addedToday = Math.max(0, Number(summary?.added_today) || 0);
  const hasCards = Number(summary?.total) > 0;
  const show = Boolean(deckReady) && hasCards && addedToday === 0;
  const message = "No word added today";

  return {
    addedToday,
    show,
    ariaLabel: show ? message : "",
    title: show ? message : "",
  };
}

function plural(value, unit) {
  return `${value} ${unit}${value === 1 ? "" : "s"}`;
}

// A delay in seconds as people say it: "1 min", "3 hours", "12 days",
// "1.5 months", "4 months", "1.2 years". Months from 45 days, in halves, and
// years in tenths so Hard and Good tie less often. Months are capped at 11 so
// "12 months" never sits beside "1 year".
export function formatVocabReviewDelay(seconds) {
  const value = Number(seconds);
  if (!Number.isFinite(value) || value <= 0) {
    return "";
  }
  if (value < 3600) {
    return `${Math.max(1, Math.round(value / 60))} min`;
  }
  if (value < 86400) {
    return plural(Math.max(1, Math.round(value / 3600)), "hour");
  }
  const days = value / 86400;
  if (days < 45) {
    return plural(Math.max(1, Math.round(days)), "day");
  }
  if (days < 365) {
    const months = days / 30.44;
    const rounded = Math.min(11, Math.round(months * 2) / 2);
    return `${rounded} month${rounded === 1 ? "" : "s"}`;
  }
  return plural(Math.round(days / 365 * 10) / 10, "year");
}

export function vocabReviewDelayLabel(card, rating) {
  const normalizedRating = String(rating || "").trim().toLowerCase();
  if (!card || !Object.prototype.hasOwnProperty.call(VOCAB_REVIEW_RATING_TITLES, normalizedRating)) {
    return "";
  }

  const seconds = card.review_delays_seconds?.[normalizedRating];
  if (typeof seconds !== "number") {
    return "";
  }
  return formatVocabReviewDelay(seconds);
}

// The second line of a rating button: when the card comes back.
export function vocabReviewRatingDelayCopy(card, rating) {
  const delay = vocabReviewDelayLabel(card, rating);
  return delay ? `in ${delay}` : "";
}

function defaultNormalizePracticeLineNote(value) {
  return String(value || "").trim();
}

function defaultNormalizeVocabText(value) {
  return String(value || "").trim();
}

export function createVocabDeckHelpers({
  normalizePracticeLineNote = defaultNormalizePracticeLineNote,
  normalizeVocabText = defaultNormalizeVocabText,
  root = document,
} = {}) {
  function normalizeVocabSummary(summary) {
    return {
      counted_on: String(summary?.counted_on || "").trim(),
      next_due_at: String(summary?.next_due_at || "").trim(),
      total: Math.max(0, Number(summary?.total) || 0),
      due: Math.max(0, Number(summary?.due) || 0),
      new: Math.max(0, Number(summary?.new) || 0),
      learning: Math.max(0, Number(summary?.learning) || 0),
      review: Math.max(0, Number(summary?.review) || 0),
      added_today: Math.max(0, Number(summary?.added_today) || 0),
    };
  }

  function normalizeVocabContexts(items) {
    if (!Array.isArray(items)) {
      return [];
    }

    const contexts = [];
    const seen = new Set();

    for (const item of items) {
      if (!item || typeof item !== "object") {
        continue;
      }

      const context = String(item.context || "").trim();
      const sourceTitle = String(item.source_title || "").trim();
      const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
      const surfaceWord = String(item.surface_word || "").trim();
      const savedAt = String(item.saved_at || "").trim();
      const contextHidden = Boolean(item.context_hidden);
      if (!context && !(contextHidden && meaningMarkdown)) {
        continue;
      }

      const key = `${context}\n${sourceTitle}`.toLocaleLowerCase();
      if (seen.has(key)) {
        continue;
      }
      seen.add(key);
      contexts.push({
        context,
        source_title: sourceTitle,
        ...(item.source_slug ? { source_slug: String(item.source_slug) } : {}),
        ...(item.source_meaning_key ? { source_meaning_key: String(item.source_meaning_key) } : {}),
        meaning_markdown: meaningMarkdown,
        surface_word: surfaceWord,
        context_hidden: contextHidden,
        saved_at: savedAt,
      });
    }

    return contexts;
  }

  function normalizeSavedVocabCard(card) {
    const word = String(card?.word || "").trim();
    const surfaceWord = String(card?.surface_word || "").trim() || word;
    const srs = card?.srs && typeof card.srs === "object" ? card.srs : {};
    const status = ["new", "learning", "review", "relearning"].includes(String(srs.status || "").trim())
      ? String(srs.status || "").trim()
      : "new";
    const bucket = status === "new" ? "new" : (status === "review" ? "review" : "learning");

    return {
      key: String(card?.key || word).trim() || word,
      word,
      surface_word: surfaceWord,
      contexts: normalizeVocabContexts(card?.contexts),
      saved_count: Math.max(0, Number(card?.saved_count) || 0),
      created_at: String(card?.created_at || "").trim(),
      updated_at: String(card?.updated_at || "").trim(),
      is_due: Boolean(card?.is_due),
      review_delays_seconds: { ...card?.review_delays_seconds },
      bucket,
      srs: {
        status,
        due_at: String(srs.due_at || "").trim(),
        interval_days: Math.max(0, Number(srs.interval_days) || 0),
        ease: Math.max(1.3, Number(srs.ease) || 2.5),
        step_index: Math.max(0, Number(srs.step_index) || 0),
        review_count: Math.max(0, Number(srs.review_count) || 0),
        lapse_count: Math.max(0, Number(srs.lapse_count) || 0),
        last_reviewed_at: String(srs.last_reviewed_at || "").trim(),
        last_rating: String(srs.last_rating || "").trim(),
        ...(srs.fsrs ? { fsrs: { ...srs.fsrs } } : {}),
      },
    };
  }

  function formatVocabDueLabel(value) {
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) {
      return "";
    }

    const deltaMs = parsed.getTime() - Date.now();
    const absMinutes = Math.max(1, Math.round(Math.abs(deltaMs) / 60000));

    if (deltaMs <= 0) {
      return "Due now";
    }
    if (absMinutes < 60) {
      return `Due in ${absMinutes}m`;
    }
    const hours = Math.round(absMinutes / 60);
    if (hours < 48) {
      return `Due in ${hours}h`;
    }
    return `Due in ${Math.round(hours / 24)}d`;
  }

  function formatVocabContextMeta(context) {
    return normalizeVocabText(context?.source_title);
  }

  function markdownPreviewText(markdown, limit = 180) {
    const source = localMeaningHeadings(
      normalizePracticeLineNote(withoutSentenceTranslation(withoutCorrectedSentence(markdown))),
    );
    if (!source) {
      return "";
    }

    const text = source
      .replace(/```[\s\S]*?```/gu, " ")
      .replace(/`([^`]+)`/gu, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/gu, "$1")
      .replace(/^[#>\s-]*[-*+]?\s*/gmu, "")
      .replace(/[*_~|]/gu, "")
      .replace(/\s+/gu, " ")
      .trim();

    if (text.length <= limit) {
      return text;
    }
    return `${text.slice(0, Math.max(0, limit - 1)).trim()}…`;
  }

  function firstVocabMarkdownMeaning(contexts) {
    if (!Array.isArray(contexts)) {
      return "";
    }
    const context = contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown));
    return normalizePracticeLineNote(context?.meaning_markdown);
  }

  function firstVocabMarkdownMeaningContext(contexts) {
    if (!Array.isArray(contexts)) {
      return null;
    }
    return contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown)) || null;
  }

  function visibleVocabContexts(contexts) {
    return Array.isArray(contexts)
      ? contexts.filter((context) => !context.context_hidden)
      : [];
  }

  function vocabContextSentenceText(context) {
    if (!context) {
      return "";
    }
    const storedContext = context.context_hidden ? "" : String(context.context || "").trim();
    return storedContext
      || manualVocabContentFromMarkdown(context.meaning_markdown).exampleSentence;
  }

  function vocabCardSentenceText(card) {
    return vocabContextSentenceText(firstVocabMarkdownMeaningContext(card?.contexts))
      || visibleVocabContexts(card?.contexts).map(vocabContextSentenceText).find(Boolean)
      || "";
  }

  function formatVocabMeaningPreview(card) {
    return markdownPreviewText(firstVocabMarkdownMeaning(card?.contexts));
  }

  function createVocabReviewSection(label) {
    const section = root.createElement("div");
    section.className = "vocab-review-section";

    const sectionLabel = root.createElement("p");
    sectionLabel.className = "field-label";
    sectionLabel.textContent = label;

    section.append(sectionLabel);
    return section;
  }

  return {
    VOCAB_BUCKET_LABELS,
    normalizeVocabSummary,
    normalizeVocabContexts,
    normalizeSavedVocabCard,
    formatVocabDueLabel,
    formatVocabContextMeta,
    markdownPreviewText,
    firstVocabMarkdownMeaning,
    firstVocabMarkdownMeaningContext,
    visibleVocabContexts,
    vocabContextSentenceText,
    vocabCardSentenceText,
    formatVocabMeaningPreview,
    createVocabReviewSection,
  };
}

function defaultRenderMarkdownPreview(container, markdown, { emptyMessage = "" } = {}) {
  const text = defaultNormalizePracticeLineNote(markdown);
  container.textContent = text || emptyMessage;
}

export function createVocabDeckRenderer({
  state,
  refs,
  helpers,
  vocabBackendBlocked = () => false,
  vocabBackendUnavailableMessage = () => "",
  normalizePracticeLineNote = defaultNormalizePracticeLineNote,
  renderMarkdownPreview = defaultRenderMarkdownPreview,
  sourceInLibrary = () => false,
  openSource = async () => {},
  onRender = () => {},
  root = document,
} = {}) {
  const deckHelpers = helpers || createVocabDeckHelpers({
    normalizePracticeLineNote,
    root,
  });
  const {
    VOCAB_BUCKET_LABELS: bucketLabels = VOCAB_BUCKET_LABELS,
    formatVocabDueLabel,
    formatVocabContextMeta,
    firstVocabMarkdownMeaningContext,
    visibleVocabContexts = (contexts) => (Array.isArray(contexts)
      ? contexts.filter((context) => !context.context_hidden)
      : []),
    vocabContextSentenceText = (context) => (
      !context || context.context_hidden ? "" : String(context.context || "").trim()
    ),
    vocabCardSentenceText,
    createVocabReviewSection,
  } = deckHelpers;
  const {
    vocabDeckPanel,
    vocabDeckStatus,
    vocabStartReviewButton,
    vocabAddButton,
    vocabSummaryGrid,
    vocabTotalValue,
    vocabDueValue,
    vocabNewValue,
    vocabLearningValue,
    vocabReviewValue,
    vocabReviewPanel,
    vocabReviewHeading,
    vocabReviewMeta,
    vocabReviewProgress,
    vocabReviewProgressCount,
    vocabReviewProgressFill,
    vocabReviewNextDue,
    vocabReviewCard,
    vocabReviewCardContent,
    vocabRevealButton,
    vocabUndoButton,
    vocabReviewAudioButton,
    vocabRatingButtons,
    vocabEndReviewButton,
    vocabBrowserPanel,
    vocabBrowseMeta,
    vocabBrowserControls,
    vocabSearchInput,
    vocabCardList,
    vocabEmptyState,
    vocabEmptyHeading,
    vocabEmptyText,
    vocabEmptyAddButton,
    vocabClearFiltersButton,
    vocabFilterButtons,
    vocabRatingButtonList,
    vocabCardDialogContent,
    vocabCardAudioButton,
    vocabCardAutoplayButton,
  } = refs;

  let noMatches = false;

  function setStatus(text, tone = "") {
    const message = String(text || "").trim();
    vocabDeckStatus.hidden = !message;
    vocabDeckStatus.textContent = message;
    if (tone) {
      vocabDeckStatus.dataset.tone = tone;
    } else {
      delete vocabDeckStatus.dataset.tone;
    }
  }

  function currentReviewCard() {
    if (!state.vocabDeck.review.active) {
      return null;
    }
    return state.vocabDeck.review.cards[state.vocabDeck.review.currentIndex] || null;
  }

  function reviewCardDisplayWord(card) {
    return String(card?.word || card?.surface_word || "").trim();
  }

  function reviewCardSurfaceCueText(card) {
    const surfaceWord = vocabCardSeenAsWord(card);
    return surfaceWord ? `Seen as ${surfaceWord}` : "";
  }

  function endReviewSession({ cancelPending = false } = {}) {
    if (cancelPending) {
      state.vocabDeck.review.requestId += 1;
    }
    state.vocabDeck.review.active = false;
    state.vocabDeck.review.loading = false;
    state.vocabDeck.review.error = "";
    state.vocabDeck.review.cards = [];
    state.vocabDeck.review.currentIndex = 0;
    state.vocabDeck.review.revealed = false;
    state.vocabDeck.review.lastRating = null;
    state.vocabDeck.review.ratings = [];
    state.vocabDeck.review.sessionTotal = 0;
  }

  function syncFilterUi() {
    const summary = state.vocabDeck.summary;
    const countByBucket = {
      all: summary.total,
      due: summary.due,
      new: summary.new,
      learning: summary.learning,
      review: summary.review,
    };

    for (const button of vocabFilterButtons) {
      const bucket = button.dataset.vocabBucket;
      const active = bucket === state.vocabDeck.bucket;
      const label = bucketLabels[bucket] || button.textContent.trim() || "Filter";
      const count = Math.max(0, Number(countByBucket[bucket]) || 0);

      button.replaceChildren();

      const labelNode = root.createElement("span");
      labelNode.className = "vocab-filter-label";
      labelNode.textContent = label;

      const countNode = root.createElement("span");
      countNode.className = "vocab-filter-count";
      countNode.textContent = String(count);

      button.append(labelNode, countNode);
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.setAttribute("aria-label", `${label}: ${count} card${count === 1 ? "" : "s"}`);
    }
  }

  function renderSummary() {
    const summary = state.vocabDeck.summary;
    if (vocabTotalValue instanceof HTMLElement) {
      vocabTotalValue.textContent = String(summary.total);
    }
    if (vocabDueValue instanceof HTMLElement) {
      vocabDueValue.textContent = String(summary.due);
    }
    if (vocabNewValue instanceof HTMLElement) {
      vocabNewValue.textContent = String(summary.new);
    }
    if (vocabLearningValue instanceof HTMLElement) {
      vocabLearningValue.textContent = String(summary.learning);
    }
    if (vocabReviewValue instanceof HTMLElement) {
      vocabReviewValue.textContent = String(summary.review);
    }
  }

  function setBrowseMeta(text) {
    if (vocabBrowseMeta instanceof HTMLElement) {
      vocabBrowseMeta.textContent = text;
    }
  }

  function reviewMeaningMarkdown(context) {
    const source = normalizePracticeLineNote(context?.meaning_markdown);
    const parsed = manualVocabContentFromMarkdown(source);
    const storedContext = context?.context_hidden
      ? ""
      : String(context?.context || "").trim();
    const markdown = !storedContext && parsed.exampleSentence
      ? parsed.meaningMarkdown
      : source;
    return shownMeaning(
      normalizePracticeLineNote(markdown)
        .split(/\r?\n/u)
        .filter((line) => !/^\s*(?:[-*]\s*)?\*\*Dictionary form:\*\*/iu.test(line))
        .join("\n"),
    ).trim();
  }

  function appendVocabContextSourceMeta(container, context) {
    const normalizedSource = formatVocabContextMeta(context);
    if (!normalizedSource) {
      return false;
    }

    const source = root.createElement("p");
    source.className = "vocab-review-context-meta vocab-review-context-source";
    if (sourceInLibrary(context)) {
      const link = root.createElement("button");
      link.type = "button";
      link.className = "vocab-source-link";
      link.title = "Open this sentence in Practice";
      link.textContent = normalizedSource;
      link.addEventListener("click", () => {
        void openSource(context);
      });
      source.append("Source: ", link);
    } else {
      source.textContent = `Source: ${normalizedSource}`;
    }
    container.append(source);
    return true;
  }

  function createVocabDeleteIcon() {
    const svg = root.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");

    // The same trash can as the basket's remove button.
    const paths = [
      "M4 7h16",
      "M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2",
      "M6.5 7l.8 12a2 2 0 0 0 2 1.9h5.4a2 2 0 0 0 2-1.9l.8-12",
      "M10 11v6",
      "M14 11v6",
    ];

    for (const d of paths) {
      const path = root.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", d);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      path.setAttribute("stroke-width", "1.8");
      svg.append(path);
    }

    return svg;
  }

  function createVocabPlaybackIcon(mode = "play") {
    if (typeof root.createElementNS !== "function") {
      const fallback = root.createElement("span");
      fallback.setAttribute("aria-hidden", "true");
      return fallback;
    }

    const svg = root.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");

    const path = root.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute(
      "d",
      mode === "stop"
        ? "M7 7h10v10H7z"
        : "M8 5v14l11-7z",
    );
    path.setAttribute("fill", "currentColor");
    svg.append(path);

    if (mode === "speaker") {
      // The same speaker as in Library and Writing.
      path.setAttribute("d", "M5 9.5v5h3.3l4.2 3.3c.55.43 1.35.04 1.35-.67V6.87c0-.71-.8-1.1-1.35-.67L8.3 9.5H5z");
      const waves = root.createElementNS("http://www.w3.org/2000/svg", "path");
      waves.setAttribute("d", "M16.2 8.3a5 5 0 0 1 0 7.4");
      waves.setAttribute("fill", "none");
      waves.setAttribute("stroke", "currentColor");
      waves.setAttribute("stroke-width", "1.8");
      waves.setAttribute("stroke-linecap", "round");
      svg.append(waves);
    }

    return svg;
  }

  function renderVocabSentenceAudioButton(button, sentenceText, showButton, detailCardKey = "") {
    if (!(button instanceof HTMLButtonElement)) {
      return;
    }

    const audioState = state.vocabDeck.review.audio && typeof state.vocabDeck.review.audio === "object"
      ? state.vocabDeck.review.audio
      : {};
    const normalizedText = String(sentenceText || "").trim();
    const matchesAudio = audioState.text === normalizedText
      && String(audioState.detailCardKey || "") === detailCardKey;
    const loading = Boolean(audioState.loading) && matchesAudio;
    const playing = Boolean(audioState.playing) && matchesAudio;
    button.hidden = !showButton || !normalizedText;
    button.disabled = !showButton || !normalizedText || (loading && !detailCardKey);
    button.dataset.vocabReviewAudio = "sentence";
    button.dataset.vocabReviewAudioText = normalizedText;
    button.dataset.vocabCardAudioKey = detailCardKey;
    const label = loading ? "Loading sentence audio" : playing ? "Stop sentence audio" : "Play sentence audio";
    button.setAttribute("aria-label", label);
    button.setAttribute("aria-busy", loading ? "true" : "false");
    button.title = label;
    button.classList.toggle("is-loading", loading);
    button.classList.toggle("is-playing", playing);
    button.innerHTML = "";
    if (loading) {
      const spinner = root.createElement("span");
      spinner.className = "vocab-loading-spinner";
      spinner.setAttribute("aria-hidden", "true");
      button.append(spinner);
    } else {
      button.append(createVocabPlaybackIcon(playing ? "stop" : "speaker"));
    }
  }

  function vocabCardWordFontSize(value) {
    const text = String(value || "").trim();
    if (!text) {
      return "";
    }

    function visualLengthFor(source) {
      let length = 0;
      for (const character of Array.from(String(source || ""))) {
        if (/\s/u.test(character)) {
          length += 0.45;
        } else if (/[ilI.,;:'|!]/u.test(character)) {
          length += 0.45;
        } else if (/[fjt]/u.test(character)) {
          length += 0.65;
        } else if (/[mwMW]/u.test(character)) {
          length += 1.25;
        } else if (/[A-ZÄÖÜ]/u.test(character)) {
          length += 1.08;
        } else {
          length += 1;
        }
      }
      return length;
    }

    const totalVisualLength = visualLengthFor(text);
    const longestSegmentLength = Math.max(
      ...text.split(/[\s-]+/u).filter(Boolean).map(visualLengthFor),
      0,
    );

    if (totalVisualLength <= 24 && longestSegmentLength <= 13) {
      return "";
    }

    let size = 1.18;
    if (longestSegmentLength > 13) {
      size = Math.min(size, 1.18 - ((longestSegmentLength - 13) * 0.045));
    }
    if (totalVisualLength > 28) {
      size = Math.min(size, 1.18 - ((totalVisualLength - 28) * 0.025));
    }

    return `${String(Math.round(Math.max(0.82, size) * 100) / 100)}rem`;
  }

  function reviewProgressSnapshot(review, card) {
    const completedCount = review.ratings.length;
    const loadedTotal = Array.isArray(review.cards) ? review.cards.length : 0;
    const sessionTotal = Math.max(
      0,
      Number(review.sessionTotal) || 0,
      completedCount + loadedTotal,
    );
    const currentPosition = card
      ? Math.min(sessionTotal || 1, completedCount + 1)
      : Math.min(sessionTotal, completedCount);
    const answeredCount = Math.min(sessionTotal, completedCount);
    const percent = sessionTotal
      ? Math.round((answeredCount / sessionTotal) * 100)
      : 0;

    return {
      currentPosition,
      sessionTotal,
      percent,
    };
  }

  function currentDetailCard() {
    const key = String(state.vocabDeck.detailDialog?.key || "").trim();
    if (!key) {
      return null;
    }
    return state.vocabDeck.cards.find((card) => card.key === key)
      || state.vocabDeck.review.cards.find((card) => card.key === key)
      || null;
  }

  function appendVocabCardDetailContent(container, card) {
    const prompt = root.createElement("div");
    prompt.className = "vocab-review-prompt is-revealed";

    const word = root.createElement("strong");
    word.className = "vocab-review-word";
    word.textContent = card.word || card.surface_word;
    prompt.append(word);

    const seenAs = vocabCardSeenAsWord(card);
    if (seenAs) {
      const surface = root.createElement("p");
      surface.className = "vocab-review-due";
      surface.textContent = `Seen as ${seenAs}`;
      prompt.append(surface);
    }

    container.append(prompt);

    const contexts = visibleVocabContexts(card.contexts);
    const promotedMeaningContext = firstVocabMarkdownMeaningContext(card.contexts) || contexts[0] || null;
    const promotedMeaningMarkdown = reviewMeaningMarkdown(promotedMeaningContext);
    const reviewContexts = promotedMeaningContext
      ? contexts.filter((context) => context !== promotedMeaningContext)
      : contexts;

    const promotedSentenceText = vocabContextSentenceText(promotedMeaningContext);
    let promotedSourceShown = false;
    if (promotedSentenceText) {
      const sentenceSection = createVocabReviewSection("Sentence");
      const sentenceBlock = root.createElement("div");
      sentenceBlock.className = "vocab-review-context";

      const sentence = root.createElement("p");
      sentence.className = "vocab-review-context-text";
      sentence.textContent = promotedSentenceText;
      sentenceBlock.append(sentence);
      promotedSourceShown = appendVocabContextSourceMeta(sentenceBlock, promotedMeaningContext);

      sentenceSection.append(sentenceBlock);
      container.append(sentenceSection);
    }

    if (promotedMeaningMarkdown) {
      const markdownMeaningSection = root.createElement("div");
      markdownMeaningSection.className = promotedSentenceText
        ? "vocab-review-section vocab-review-section-attached"
        : "vocab-review-section";
      const markdownMeaningPreview = root.createElement("div");
      markdownMeaningPreview.className = "notes-preview vocab-review-markdown";
      renderMarkdownPreview(markdownMeaningPreview, promotedMeaningMarkdown, {
        emptyMessage: "No meaning saved for this card.",
      });
      markdownMeaningSection.append(markdownMeaningPreview);
      if (!promotedSourceShown) {
        promotedSourceShown = appendVocabContextSourceMeta(markdownMeaningSection, promotedMeaningContext);
      }
      container.append(markdownMeaningSection);
    }

    for (const context of reviewContexts) {
      const sentenceText = vocabContextSentenceText(context);
      const contextSection = createVocabReviewSection("Sentence");
      const block = root.createElement("div");
      block.className = "vocab-review-context";

      const sentence = root.createElement("p");
      sentence.className = "vocab-review-context-text";
      sentence.textContent = sentenceText;
      block.append(sentence);
      appendVocabContextSourceMeta(block, context);

      const meaningMarkdown = reviewMeaningMarkdown(context);
      if (meaningMarkdown) {
        const contextMeaningBlock = root.createElement("div");
        contextMeaningBlock.className = "vocab-review-context-meaning";
        const contextMeaningPreview = root.createElement("div");
        contextMeaningPreview.className = "notes-preview vocab-review-markdown";
        renderMarkdownPreview(contextMeaningPreview, meaningMarkdown, {
          emptyMessage: "No meaning saved for this context.",
        });
        contextMeaningBlock.append(contextMeaningPreview);
        block.append(contextMeaningBlock);
      }

      contextSection.append(block);
      container.append(contextSection);
    }

    if (!promotedSourceShown && promotedMeaningContext?.source_title) {
      const sourceSection = root.createElement("div");
      sourceSection.className = "vocab-review-section";
      appendVocabContextSourceMeta(sourceSection, promotedMeaningContext);
      container.append(sourceSection);
    }
  }

  function renderVocabCardDialog() {
    if (!(vocabCardDialogContent instanceof HTMLElement)) {
      return;
    }

    vocabCardDialogContent.innerHTML = "";
    const card = currentDetailCard();
    const sentenceText = vocabCardSentenceText(card);
    if (vocabCardAutoplayButton instanceof HTMLButtonElement) {
      const enabled = Boolean(state.vocabDeck.detailDialog?.autoplayEnabled);
      vocabCardAutoplayButton.setAttribute("aria-pressed", enabled ? "true" : "false");
      vocabCardAutoplayButton.title = enabled ? "Audio autoplay on" : "Audio autoplay off";
    }
    renderVocabSentenceAudioButton(
      vocabCardAudioButton,
      sentenceText,
      Boolean(card) && !vocabBackendBlocked(),
      card?.key || "",
    );
    if (!card) {
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "Vocabulary card not found.";
      vocabCardDialogContent.append(copy);
      return;
    }

    appendVocabCardDetailContent(vocabCardDialogContent, card);
    if (state.vocabDeck.detailDialog?.audioError) {
      const error = root.createElement("p");
      error.className = "vocab-deck-status";
      error.dataset.tone = "error";
      error.setAttribute("role", "status");
      error.textContent = state.vocabDeck.detailDialog.audioError;
      vocabCardDialogContent.append(error);
    }
  }

  function renderReviewProgress(review, card) {
    const snapshot = reviewProgressSnapshot(review, card);
    const showProgress = review.active && !review.loading && !review.error && snapshot.sessionTotal > 0;

    if (vocabReviewProgress instanceof HTMLElement) {
      vocabReviewProgress.hidden = !showProgress;
    }
    if (vocabReviewProgressCount instanceof HTMLElement) {
      vocabReviewProgressCount.textContent = `${snapshot.currentPosition} / ${snapshot.sessionTotal}`;
    }
    if (vocabReviewProgressFill instanceof HTMLElement) {
      vocabReviewProgressFill.style.width = `${Math.max(0, Math.min(100, snapshot.percent))}%`;
    }
  }

  function syncRatingButtonLabels(card) {
    for (const button of vocabRatingButtonList) {
      const rating = String(button?.dataset?.vocabRating || "").trim();
      const copy = vocabReviewRatingDelayCopy(card, rating);
      const copyElement = button.querySelector?.(".vocab-rating-copy");
      if (copyElement instanceof HTMLElement) {
        copyElement.textContent = copy;
        copyElement.hidden = !copy;
      }
    }
  }

  let completeCopy = null;

  function renderReviewCard() {
    const review = state.vocabDeck.review;
    const card = currentReviewCard();
    const backendBlocked = vocabBackendBlocked();
    if (vocabUndoButton) {
      vocabUndoButton.hidden = backendBlocked || !review.active || (!review.revealed && !review.lastRating);
      vocabUndoButton.disabled = review.loading;
      vocabUndoButton.textContent = review.revealed ? "Undo reveal" : "Undo rating";
    }
    // Keep the card, scroll position and progress intact during a write.
    const savingRating = Boolean(card && review.revealed && review.loading && !backendBlocked);
    vocabRatingButtons.setAttribute?.("aria-busy", String(savingRating));
    if (savingRating || (review.loading && review.lastRating && !backendBlocked)) {
      vocabRevealButton.disabled = true;
      if (vocabReviewAudioButton) vocabReviewAudioButton.disabled = true;
      for (const button of vocabRatingButtonList) button.disabled = true;
      return;
    }
    const cardContent = vocabReviewCardContent instanceof HTMLElement
      ? vocabReviewCardContent
      : vocabReviewCard;
    const completedCount = review.ratings.length;
    const sessionComplete = review.active && !card && !review.loading && !review.error && completedCount > 0;
    let promptAudioSentenceText = "";

    cardContent.innerHTML = "";
    completeCopy = null;
    vocabReviewCard.classList.toggle("vocab-review-card-empty", !card || review.loading || Boolean(review.error));
    vocabReviewCard.classList.toggle("is-review-complete", sessionComplete);
    vocabReviewCard.classList.toggle(
      "is-review-prompt",
      Boolean(card) && !review.loading && !review.error && !review.revealed,
    );
    vocabReviewCard.classList.toggle(
      "is-revealed",
      Boolean(card) && !review.loading && !review.error && review.revealed,
    );
    if (vocabReviewHeading instanceof HTMLElement) {
      const revealedWord = review.revealed && card ? reviewCardDisplayWord(card) : "";
      vocabReviewHeading.textContent = sessionComplete
        ? uiText("Review complete")
        : (revealedWord || uiText("Review in progress"));
    }
    vocabReviewMeta.hidden = false;
    renderReviewProgress(review, card);
    syncRatingButtonLabels(card);

    if (backendBlocked) {
      vocabReviewMeta.textContent = "Server restart required.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = vocabBackendUnavailableMessage();
      cardContent.append(copy);
    } else if (!review.active) {
      vocabReviewMeta.textContent = state.vocabDeck.summary.due
        ? `${state.vocabDeck.summary.due} due now.`
        : "No cards due right now.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = state.vocabDeck.summary.due
        ? "Start review to begin a focused session. Browse will be hidden until you end the session."
        : "Nothing is due right now. Save more words or come back when review cards are due.";
      cardContent.append(copy);
    } else if (review.loading) {
      vocabReviewMeta.textContent = "Loading review cards…";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "Loading review queue…";
      cardContent.append(copy);
    } else if (review.error) {
      vocabReviewMeta.textContent = "Could not load review cards.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy is-error";
      copy.textContent = review.error;
      cardContent.append(copy);
    } else if (!card) {
      vocabReviewMeta.textContent = sessionComplete
        ? ""
        : (state.vocabDeck.summary.total ? "Nothing is due right now." : "No cards saved yet.");
      vocabReviewMeta.hidden = sessionComplete;
      if (sessionComplete) {
        const complete = root.createElement("div");
        complete.className = "vocab-review-complete";

        const count = root.createElement("strong");
        count.className = "vocab-review-complete-count";
        count.textContent = `${completedCount} card${completedCount === 1 ? "" : "s"} reviewed`;

        const copy = root.createElement("p");
        copy.className = "vocab-empty-copy vocab-review-complete-copy";
        completeCopy = copy;
        renderCompleteCopy();

        const tiles = root.createElement("ul");
        tiles.className = "vocab-review-tiles";
        for (const [rating, title] of Object.entries(VOCAB_REVIEW_RATING_TITLES)) {
          const tile = root.createElement("li");
          const amount = root.createElement("strong");
          const label = root.createElement("span");
          const given = review.ratings.filter((entry) => entry === rating).length;
          tile.dataset.rating = rating;
          tile.classList.toggle("is-zero", !given);
          amount.textContent = String(given);
          label.textContent = title;
          tile.append(amount, label);
          tiles.append(tile);
        }

        complete.append(count, copy, tiles);
        cardContent.append(complete);
      } else {
        const copy = root.createElement("p");
        copy.className = "vocab-empty-copy";
        copy.textContent = state.vocabDeck.summary.total
          ? "You are caught up. Save more words or come back when cards are due."
          : "Save a few words in Practice to start your review deck.";
        cardContent.append(copy);
      }
    } else {
      vocabReviewMeta.textContent = "";
      vocabReviewMeta.hidden = true;

      const prompt = root.createElement("div");
      prompt.className = "vocab-review-prompt";

      const word = root.createElement("strong");
      word.className = "vocab-review-word";
      word.textContent = reviewCardDisplayWord(card);

      prompt.append(word);
      const surfaceCueText = reviewCardSurfaceCueText(card);
      if (surfaceCueText) {
        const surface = root.createElement("p");
        surface.className = "vocab-review-due";
        surface.textContent = surfaceCueText;
        prompt.append(surface);
      }

      if (!review.revealed) {
        const visibleContexts = visibleVocabContexts(card.contexts);
        const promptContext = firstVocabMarkdownMeaningContext(visibleContexts)
          || visibleContexts[0]
          || firstVocabMarkdownMeaningContext(card.contexts);
        const promptSentenceText = vocabContextSentenceText(promptContext);
        if (promptSentenceText) {
          promptAudioSentenceText = promptSentenceText;
          const promptSentence = root.createElement("p");
          const sentenceLength = Array.from(promptSentenceText).length;
          const sentenceLengthClass = sentenceLength > 240
            ? " is-very-long"
            : sentenceLength > 140
              ? " is-long"
              : "";
          promptSentence.className = `vocab-review-prompt-sentence${sentenceLengthClass}`;
          promptSentence.textContent = promptSentenceText;
          prompt.append(promptSentence);
        }

        cardContent.append(prompt);
      } else {
        if (surfaceCueText) {
          const surface = root.createElement("p");
          surface.className = "vocab-review-due vocab-review-surface-cue";
          surface.textContent = surfaceCueText;
          cardContent.append(surface);
        }

        const contexts = visibleVocabContexts(card.contexts).slice(0, 2);
        const promotedMeaningContext = firstVocabMarkdownMeaningContext(card.contexts);
        const promotedMeaningMarkdown = reviewMeaningMarkdown(promotedMeaningContext);
        const reviewContexts = promotedMeaningContext
          ? contexts.filter((context) => context !== promotedMeaningContext)
          : contexts;

        const promotedSentenceText = vocabContextSentenceText(promotedMeaningContext);
        let promotedSourceShown = false;
        if (promotedSentenceText) {
          const sentenceSection = createVocabReviewSection("Sentence");
          const replayButton = root.createElement("button");
          replayButton.type = "button";
          replayButton.className = "vocab-review-audio-button vocab-review-replay-button";
          renderVocabSentenceAudioButton(replayButton, promotedSentenceText, !backendBlocked);
          sentenceSection.querySelector?.(".field-label")?.append(replayButton);
          const sentenceBlock = root.createElement("div");
          sentenceBlock.className = "vocab-review-context";

          const sentence = root.createElement("p");
          sentence.className = "vocab-review-context-text";
          sentence.textContent = promotedSentenceText;
          sentenceBlock.append(sentence);
          promotedSourceShown = appendVocabContextSourceMeta(sentenceBlock, promotedMeaningContext);

          sentenceSection.append(sentenceBlock);
          cardContent.append(sentenceSection);
        }

        if (promotedMeaningMarkdown) {
          const markdownMeaningSection = root.createElement("div");
          markdownMeaningSection.className = promotedSentenceText
            ? "vocab-review-section vocab-review-section-attached"
            : "vocab-review-section";
          const markdownMeaningPreview = root.createElement("div");
          markdownMeaningPreview.className = "notes-preview vocab-review-markdown";
          renderMarkdownPreview(markdownMeaningPreview, promotedMeaningMarkdown, {
            emptyMessage: "No meaning saved for this card.",
          });
          markdownMeaningSection.append(markdownMeaningPreview);
          if (!promotedSourceShown) {
            promotedSourceShown = appendVocabContextSourceMeta(markdownMeaningSection, promotedMeaningContext);
          }
          cardContent.append(markdownMeaningSection);
        }

        if (reviewContexts.length) {
          const contextSection = createVocabReviewSection("Sentence");

          for (const context of reviewContexts) {
            const block = root.createElement("div");
            block.className = "vocab-review-context";

            const sentence = root.createElement("p");
            sentence.className = "vocab-review-context-text";
            sentence.textContent = context.context;

            const meaningMarkdown = reviewMeaningMarkdown(context);
            const contextMeaningBlock = root.createElement("div");
            contextMeaningBlock.className = "vocab-review-context-meaning";

            block.append(sentence);
            appendVocabContextSourceMeta(block, context);
            if (meaningMarkdown) {
              const contextMeaningPreview = root.createElement("div");
              contextMeaningPreview.className = "notes-preview vocab-review-markdown";
              renderMarkdownPreview(contextMeaningPreview, meaningMarkdown, {
                emptyMessage: "No meaning saved for this context.",
              });
              contextMeaningBlock.append(contextMeaningPreview);
              block.append(contextMeaningBlock);
            }
            contextSection.append(block);
          }

          cardContent.append(contextSection);
        }

        if (!promotedSourceShown && promotedMeaningContext?.source_title) {
          const sourceSection = root.createElement("div");
          sourceSection.className = "vocab-review-section";
          appendVocabContextSourceMeta(sourceSection, promotedMeaningContext);
          cardContent.append(sourceSection);
        }
      }
    }

    vocabRevealButton.hidden = backendBlocked || !review.active || !card || review.loading || review.revealed;
    vocabRevealButton.disabled = backendBlocked || !review.active || !card || review.loading || review.revealed;
    renderVocabSentenceAudioButton(
      vocabReviewAudioButton,
      promptAudioSentenceText,
      !backendBlocked && review.active && Boolean(card) && !review.loading && !review.revealed,
    );
    vocabRatingButtons.hidden = backendBlocked || !review.active || !card || !review.revealed;
    for (const button of vocabRatingButtonList) {
      button.disabled = backendBlocked || !review.active || !card || review.loading || !review.revealed;
    }
    vocabEndReviewButton.hidden = !review.active;
    vocabEndReviewButton.disabled = backendBlocked || !review.active;
    vocabEndReviewButton.textContent = sessionComplete ? "End review" : "Exit review";
    vocabStartReviewButton.disabled = backendBlocked || review.loading || review.active || state.vocabDeck.summary.due === 0;
    renderNextDue();
  }

  // The Due filter with nothing due and no search: the empty state says so instead of the list.
  function caughtUp() {
    const { summary, summaryDay, review, bucket, query, error } = state.vocabDeck;
    return !vocabBackendBlocked() && !review.active && !error && Boolean(summaryDay)
      && summary.total > 0 && summary.due === 0 && bucket === "due" && !query;
  }

  // Stays at "1 min" once the time has passed, until the deck read that brings back Start review.
  function nextDueDelay(now) {
    return formatVocabReviewDelay(Math.max(1, (Date.parse(state.vocabDeck.summary.next_due_at) - now) / 1000));
  }

  // On the finished session: when to come back.
  function renderCompleteCopy(now = Date.now()) {
    const { due } = state.vocabDeck.summary;
    const delay = nextDueDelay(now);
    completeCopy.textContent = due
      ? `${plural(due, "card")} due now`
      : (delay ? `Next review in ${delay}` : "You are caught up for this session.");
  }

  // Takes the place of Start review while nothing is due: when the next card is.
  function renderNextDue(now = Date.now()) {
    if (completeCopy) renderCompleteCopy(now);
    if (!(vocabReviewNextDue instanceof HTMLElement)) {
      return;
    }
    const summary = state.vocabDeck.summary;
    const show = !vocabBackendBlocked() && !state.vocabDeck.review.active
      && Boolean(state.vocabDeck.summaryDay) && summary.total > 0 && summary.due === 0;
    const delay = nextDueDelay(now);
    vocabReviewNextDue.textContent = show
      ? (delay ? `Next review in ${delay}` : "All caught up")
      : "";
    vocabReviewNextDue.hidden = !show;
    if (vocabStartReviewButton instanceof HTMLElement) {
      vocabStartReviewButton.hidden = show;
    }
    if (caughtUp() && vocabEmptyText instanceof HTMLElement) {
      vocabEmptyText.textContent = delay ? `Your next card is due in ${delay}.` : "No cards are due right now.";
    }
  }

  // Keeps the listed cards in step with the countdown above them.
  function renderDueLabels() {
    for (const label of vocabCardList.querySelectorAll(".vocab-card-due-label")) {
      const text = formatVocabDueLabel(label.dataset.dueAt);
      if (label.textContent !== text) label.textContent = text;
    }
  }

  function renderCardList() {
    vocabCardList.innerHTML = "";
    if (refs.vocabTabPanel?.hidden === true) return;
    const cards = state.vocabDeck.cards;
    const backendBlocked = vocabBackendBlocked();
    const reviewActive = state.vocabDeck.review.active;

    if (reviewActive) {
      setBrowseMeta("Browse is hidden during review.");
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "End the current review session to browse saved cards again.";
      vocabCardList.append(copy);
      return;
    }

    if (backendBlocked) {
      setBrowseMeta("Server restart required.");
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = vocabBackendUnavailableMessage();
      vocabCardList.append(copy);
      return;
    }

    if (state.vocabDeck.loading) {
      setBrowseMeta("Loading saved cards…");
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "Loading vocabulary…";
      vocabCardList.append(copy);
      return;
    }

    if (state.vocabDeck.error) {
      setBrowseMeta("Could not load saved cards.");
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy is-error";
      copy.textContent = state.vocabDeck.error;
      vocabCardList.append(copy);
      return;
    }

    const bucketLabel = bucketLabels[state.vocabDeck.bucket] || "All";
    setBrowseMeta(`${cards.length} ${bucketLabel.toLowerCase()} card${cards.length === 1 ? "" : "s"} shown • ${state.vocabDeck.summary.due} due now`);

    for (const card of cards) {
      const item = root.createElement("article");
      item.className = "vocab-card-item";
      if (card.is_due) {
        item.classList.add("is-due");
      }

      const detailButton = root.createElement("button");
      detailButton.className = "vocab-card-detail-button";
      detailButton.type = "button";
      detailButton.dataset.vocabCardKey = card.key;
      const displayWord = card.word || card.surface_word || "";
      detailButton.setAttribute("aria-label", `Open ${displayWord || "vocabulary card"}`);

      const title = root.createElement("strong");
      title.className = "vocab-card-word";
      title.textContent = displayWord;
      if (displayWord) {
        title.title = displayWord;
      }
      const fittedFontSize = vocabCardWordFontSize(displayWord);
      if (fittedFontSize) {
        title.style.fontSize = fittedFontSize;
      }
      detailButton.append(title);

      const dueLabel = formatVocabDueLabel(card.srs.due_at);
      if (dueLabel) {
        const due = root.createElement("span");
        due.className = "vocab-card-due-label";
        due.dataset.dueAt = card.srs.due_at;
        due.textContent = dueLabel;
        detailButton.append(due);
      }

      const deleteButton = root.createElement("button");
      deleteButton.className = "vocab-card-delete-button";
      deleteButton.type = "button";
      deleteButton.title = "Delete vocabulary card";
      deleteButton.setAttribute("aria-label", `Delete ${card.word || card.surface_word || "vocabulary card"}`);
      deleteButton.dataset.vocabDeleteKey = card.key;
      deleteButton.dataset.vocabDeleteWord = card.word || card.surface_word || "";
      deleteButton.disabled = Boolean(state.vocabDeck.deleteDialog?.pending);
      deleteButton.append(createVocabDeleteIcon());

      item.append(detailButton, deleteButton);

      vocabCardList.append(item);
    }
  }

  function render() {
    const backendBlocked = vocabBackendBlocked();
    const reviewActive = state.vocabDeck.review.active;
    if (vocabDeckPanel instanceof HTMLElement) {
      vocabDeckPanel.classList.toggle("is-review-active", reviewActive);
    }
    if (vocabSummaryGrid instanceof HTMLElement) {
      vocabSummaryGrid.hidden = reviewActive;
    }
    if (vocabReviewPanel instanceof HTMLElement) {
      vocabReviewPanel.hidden = !reviewActive;
    }
    if (vocabBrowserPanel instanceof HTMLElement) {
      vocabBrowserPanel.hidden = reviewActive;
    }
    renderSummary();
    syncFilterUi();
    renderReviewCard();
    renderCardList();
    renderVocabCardDialog();
    if (vocabAddButton instanceof HTMLButtonElement) {
      vocabAddButton.disabled = backendBlocked || reviewActive;
    }
    // A deck with no cards at all gets the shared empty state in place of search and filters.
    const deckEmpty = !reviewActive && !backendBlocked && !state.vocabDeck.error
      && Boolean(state.vocabDeck.summaryDay) && !state.vocabDeck.summary.total;
    vocabBrowserControls.hidden = reviewActive || deckEmpty;
    if (reviewActive || backendBlocked || state.vocabDeck.error || deckEmpty || caughtUp()) {
      noMatches = false;
    } else if (!state.vocabDeck.loading && !state.vocabDeck.needsRefresh) {
      // Until a new search is answered, the last answer stays instead of flashing the loading line.
      noMatches = !state.vocabDeck.cards.length;
    }
    const showEmptyState = deckEmpty || caughtUp() || noMatches;
    vocabCardList.hidden = showEmptyState;
    if (vocabEmptyState instanceof HTMLElement) {
      vocabEmptyState.hidden = !showEmptyState;
    }
    if (deckEmpty) {
      vocabEmptyHeading.textContent = "No cards yet";
      vocabEmptyText.textContent = state.serverStatus?.phone_connection
        ? "Save words in Sprechly on your computer. Then review them here."
        : "Save words while you practice, or add one yourself.";
    } else if (noMatches) {
      vocabEmptyHeading.textContent = "No matching cards";
      if (!state.vocabDeck.loading && !state.vocabDeck.needsRefresh) {
        vocabEmptyText.textContent = noMatchesText(
          "cards match", state.vocabDeck.query, state.vocabDeck.bucket !== "all");
      }
    } else if (showEmptyState) {
      vocabEmptyHeading.textContent = "You’re all caught up";
    }
    if (vocabClearFiltersButton instanceof HTMLElement) {
      vocabClearFiltersButton.hidden = !noMatches;
      vocabEmptyAddButton.hidden = noMatches;
    }
    vocabSearchInput.disabled = backendBlocked || reviewActive;
    for (const button of vocabFilterButtons) {
      button.disabled = backendBlocked || reviewActive;
    }
    onRender();
  }

  return {
    setStatus,
    currentReviewCard,
    endReviewSession,
    syncFilterUi,
    renderSummary,
    renderReviewCard,
    renderNextDue,
    renderDueLabels,
    renderCardList,
    renderVocabCardDialog,
    render,
  };
}

// Number keys for the rating buttons, in their on-screen order.
const REVIEW_KEY_RATINGS = { 1: "again", 2: "hard", 3: "good", 4: "easy" };

export function createVocabDeckController({
  state,
  api,
  refs = {},
  helpers,
  renderer,
  vocabBackendBlocked = () => false,
  vocabBackendUnavailableMessage = () => "",
  onCardDeleted = () => {},
  onCardSaved = () => {},
  playEffect = () => {},
  onReviewComplete = () => {},
  onReviewEnd = () => {},
  // Removes the basket items created cards came from (resolves false when
  // that fails).
  onBasketItemsCarded = () => {},
  vocabReviewAudioAutoplayEnabled = () => true,
  vocabCardOpenAiVoice = () => "",
  vocabCardLocalVoice = () => "",
  normalizePracticeLineNote = defaultNormalizePracticeLineNote,
  renderMarkdownPreview = defaultRenderMarkdownPreview,
  writeClipboardText = async () => {},
  onRender = () => {},
  root = document,
  windowRef = window,
} = {}) {
  const deckHelpers = helpers || createVocabDeckHelpers({
    normalizePracticeLineNote,
    root,
  });
  const deckRenderer = renderer || createVocabDeckRenderer({
    state,
    refs,
    helpers: deckHelpers,
    vocabBackendBlocked,
    vocabBackendUnavailableMessage,
    normalizePracticeLineNote,
    renderMarkdownPreview,
    onRender,
    root,
  });
  const {
    normalizeVocabSummary,
    normalizeSavedVocabCard,
    firstVocabMarkdownMeaningContext = (contexts) => (
      Array.isArray(contexts)
        ? contexts.find((item) => normalizePracticeLineNote(item?.meaning_markdown)) || null
        : null
    ),
    visibleVocabContexts = (contexts) => (Array.isArray(contexts)
      ? contexts.filter((context) => !context.context_hidden)
      : []),
    vocabContextSentenceText = (context) => (
      !context || context.context_hidden ? "" : String(context.context || "").trim()
    ),
    vocabCardSentenceText,
  } = deckHelpers;
  const {
    vocabStartReviewButton,
    vocabAddButton,
    vocabRevealButton,
    vocabUndoButton,
    vocabReviewCardContent,
    vocabReviewAudioButton,
    vocabEndReviewButton,
    vocabRatingButtons,
    vocabRatingButtonList,
    vocabSearchInput,
    vocabSearchClearButton,
    vocabCardList,
    vocabEmptyAddButton,
    vocabClearFiltersButton,
    vocabFilterButtons,
    deleteVocabDialog,
    deleteVocabDialogTitle,
    deleteVocabDialogText,
    deleteVocabDialogStatus,
    cancelDeleteVocabButton,
    confirmDeleteVocabButton,
    addVocabDialog,
    addVocabForm,
    addVocabWordInput,
    addVocabWordLabel,
    addVocabLanguageButton,
    addVocabWordClearButton,
    addVocabSentenceField,
    addVocabSentenceInput,
    addVocabMeaningInput,
    addVocabMeaningPreview,
    addVocabCopyPromptButton,
    addVocabModeAiButton,
    addVocabModeWriteButton,
    addVocabWriteButton,
    addVocabRegenerateButton,
    addVocabGeneratePane,
    addVocabGenerateHint,
    addVocabAskAiButton,
    addVocabAskAiLabel,
    addVocabPreviewButton,
    addVocabDialogStatus,
    addVocabAnnouncer,
    cancelAddVocabButton,
    closeAddVocabButton,
    confirmAddVocabButton,
    vocabCardDialog,
    vocabCardAudioButton,
    vocabCardAutoplayButton,
  } = refs;
  let searchDebounceTimer = null;
  let pendingDeck = null;
  let latestSummaryId = 0;
  let browseUpdatedAt;
  let eventsBound = false;
  let lastAutoPlayedReviewAudioKey = "";
  let reviewAudioAutoplayTimer = null;

  function reviewAudioState() {
    if (!state.vocabDeck.review.audio || typeof state.vocabDeck.review.audio !== "object") {
      state.vocabDeck.review.audio = {
        loading: false,
        playing: false,
        text: "",
        objectUrl: "",
        requestId: 0,
      };
    }
    if (!Number.isFinite(Number(state.vocabDeck.review.audio.requestId))) {
      state.vocabDeck.review.audio.requestId = 0;
    }
    return state.vocabDeck.review.audio;
  }

  function nextReviewAudioRequestId(audio = reviewAudioState()) {
    const requestId = (Number(audio.requestId) || 0) + 1;
    audio.requestId = requestId;
    return requestId;
  }

  function clearReviewAudioAutoplayTimer() {
    if (reviewAudioAutoplayTimer === null) {
      return;
    }
    const clearTimeoutFn = typeof windowRef.clearTimeout === "function"
      ? windowRef.clearTimeout.bind(windowRef)
      : globalThis.clearTimeout;
    if (typeof clearTimeoutFn === "function") {
      clearTimeoutFn(reviewAudioAutoplayTimer);
    }
    reviewAudioAutoplayTimer = null;
  }

  function revokeReviewAudioUrl() {
    const audio = reviewAudioState();
    if (audio.element && typeof audio.element.pause === "function") {
      audio.element.pause();
    }
    if (audio.objectUrl && windowRef.URL && typeof windowRef.URL.revokeObjectURL === "function") {
      windowRef.URL.revokeObjectURL(audio.objectUrl);
    }
    audio.objectUrl = "";
    audio.element = null;
  }

  function resetReviewAudioState() {
    clearReviewAudioAutoplayTimer();
    lastAutoPlayedReviewAudioKey = "";
    const audio = reviewAudioState();
    nextReviewAudioRequestId(audio);
    revokeReviewAudioUrl();
    audio.loading = false;
    audio.playing = false;
    audio.text = "";
    audio.detailCardKey = "";
  }

  function renderSentenceAudio() {
    if (state.vocabDeck.detailDialog?.open) deckRenderer.renderVocabCardDialog();
    else render();
  }

  function stopReviewSentenceAudio({ renderAfter = true } = {}) {
    clearReviewAudioAutoplayTimer();
    const audio = reviewAudioState();
    nextReviewAudioRequestId(audio);
    revokeReviewAudioUrl();
    audio.loading = false;
    audio.playing = false;
    audio.text = "";
    audio.detailCardKey = "";
    if (renderAfter) {
      renderSentenceAudio();
    }
  }

  // Each message has its own identity so a late reply can only clear the one it saw.
  let deckStatus = {};

  function setStatus(text, tone = "", { fromAddVocab = false, basketIds = null } = {}) {
    deckStatus = { fromAddVocab, basketIds };
    deckRenderer.setStatus(text, tone);
  }

  function currentReviewCard() {
    return deckRenderer.currentReviewCard();
  }

  function reviewPromptSentenceText(card) {
    const contexts = visibleVocabContexts(card?.contexts);
    const promptContext = firstVocabMarkdownMeaningContext(contexts)
      || contexts[0]
      || firstVocabMarkdownMeaningContext(card?.contexts)
      || null;
    return vocabContextSentenceText(promptContext);
  }

  function reviewAudioAutoplayTarget() {
    const review = state.vocabDeck.review;
    if (!review.active || review.loading || review.error || review.revealed) {
      return null;
    }
    const card = currentReviewCard();
    if (!card) {
      return null;
    }
    const text = reviewPromptSentenceText(card);
    if (!text) {
      return null;
    }
    const completedCount = review.ratings.length;
    const currentIndex = Math.max(0, Number(review.currentIndex) || 0);
    const cardKey = String(card.key || "").trim();
    return {
      text,
      key: `${completedCount}\n${currentIndex}\n${cardKey}\n${text}`,
    };
  }

  function scheduleReviewSentenceAudioAutoplay(target) {
    clearReviewAudioAutoplayTimer();
    lastAutoPlayedReviewAudioKey = target.key;

    const setTimeoutFn = typeof windowRef.setTimeout === "function"
      ? windowRef.setTimeout.bind(windowRef)
      : globalThis.setTimeout;
    if (typeof setTimeoutFn !== "function") {
      void playReviewSentenceAudio(target.text, { autoplay: true });
      return;
    }

    reviewAudioAutoplayTimer = setTimeoutFn(() => {
      reviewAudioAutoplayTimer = null;
      if (typeof vocabReviewAudioAutoplayEnabled === "function" && !vocabReviewAudioAutoplayEnabled()) {
        return;
      }

      const currentTarget = reviewAudioAutoplayTarget();
      if (!currentTarget || currentTarget.key !== target.key) {
        return;
      }

      const audioState = reviewAudioState();
      if ((audioState.loading || audioState.playing) && audioState.text === target.text) {
        return;
      }

      void playReviewSentenceAudio(target.text, { autoplay: true });
    }, VOCAB_REVIEW_AUDIO_AUTOPLAY_DELAY_MS);
  }

  function maybeAutoPlayReviewSentenceAudio() {
    if (typeof vocabReviewAudioAutoplayEnabled === "function" && !vocabReviewAudioAutoplayEnabled()) {
      return;
    }

    const target = reviewAudioAutoplayTarget();
    if (!target || target.key === lastAutoPlayedReviewAudioKey) {
      return;
    }
    if (vocabBackendBlocked() || !api || typeof api.getVocabReviewAudio !== "function") {
      return;
    }

    const audioState = reviewAudioState();
    if ((audioState.loading || audioState.playing) && audioState.text === target.text) {
      lastAutoPlayedReviewAudioKey = target.key;
      return;
    }

    scheduleReviewSentenceAudioAutoplay(target);
  }

  function reviewAudioRequestIsCurrent(audioState, requestId, text, cardKey, detailCardKey = "") {
    if (audioState.requestId !== requestId || audioState.text !== text) {
      return false;
    }
    if (detailCardKey) {
      const dialogState = vocabCardDetailDialogState();
      return dialogState.open && dialogState.key === detailCardKey;
    }
    // Revealing starts a new request ID, so a request from the front ends there.
    if (!state.vocabDeck.review.active) {
      return false;
    }
    const card = currentReviewCard();
    if (!card) {
      return false;
    }
    const currentCardKey = String(card.key || "").trim();
    return !cardKey || currentCardKey === cardKey;
  }

  function endReviewSession(options) {
    resetReviewAudioState();
    deckRenderer.endReviewSession(options);
    onReviewEnd();
    if (state.vocabDeck.needsRefresh) {
      return loadDeck({ silent: true });
    }
    render();
  }

  function syncFilterUi() {
    deckRenderer.syncFilterUi();
  }

  function render() {
    deckRenderer.render();
    renderAddVocabDialog();
    renderDeleteVocabDialog();
  }

  function supportsAddVocabDialogElement() {
    const DialogElement = windowRef.HTMLDialogElement;
    return typeof DialogElement !== "undefined" && addVocabDialog instanceof DialogElement;
  }

  function supportsDeleteVocabDialogElement() {
    const DialogElement = windowRef.HTMLDialogElement;
    return typeof DialogElement !== "undefined" && deleteVocabDialog instanceof DialogElement;
  }

  function supportsVocabCardDialogElement() {
    const DialogElement = windowRef.HTMLDialogElement;
    return typeof DialogElement !== "undefined" && vocabCardDialog instanceof DialogElement;
  }

  function vocabCardDetailDialogState() {
    if (!state.vocabDeck.detailDialog) {
      state.vocabDeck.detailDialog = {
        open: false,
        key: "",
        returnFocus: null,
        autoplayEnabled: false,
      };
    }
    return state.vocabDeck.detailDialog;
  }

  function addVocabDialogState() {
    if (!state.vocabDeck.addDialog) {
      state.vocabDeck.addDialog = {
        open: false,
        pending: false,
        asking: false,
        resumeOnOpen: false,
        mode: "write",
        wordLanguage: "de",
        generatePrompt: false,
        previewMode: false,
        status: "",
        statusFailed: false,
        jobFailed: false,
        returnFocus: null,
        batchTotalEntries: 0,
        batchSavedEntryCount: 0,
        batchSavedKeys: [],
        sentenceWordKey: "",
        sentenceWasUnavailable: false,
        sentenceConflictConfirmed: false,
        basketItems: [],
      };
    }
    return state.vocabDeck.addDialog;
  }

  function deleteVocabDialogState() {
    if (!state.vocabDeck.deleteDialog) {
      state.vocabDeck.deleteDialog = {
        open: false,
        pending: false,
        key: "",
        word: "",
        status: "",
        returnFocus: null,
      };
    }
    return state.vocabDeck.deleteDialog;
  }

  // A failed job (generating or saving) is reported in the deck while the dialog
  // is closed; other messages, errors included, only matter in the open dialog.
  // `jobFailed` outlasts the message: the job is kept until it runs again or is
  // cancelled, whatever the status says meanwhile.
  function setAddVocabStatus(text, { failed = false, error = failed } = {}) {
    const dialogState = addVocabDialogState();
    dialogState.status = text;
    dialogState.statusFailed = failed;
    dialogState.statusError = error;
    dialogState.jobFailed = Boolean(dialogState.jobFailed || failed);
  }

  // Counts the jobs and dialog sessions, so a slow prompt copy cannot report
  // into a later one.
  let addVocabStep = 0;
  let addVocabCloseGraceTimer = null;

  function endAddVocabCloseGrace() {
    if (addVocabCloseGraceTimer !== null) {
      windowRef.clearTimeout?.(addVocabCloseGraceTimer);
      addVocabCloseGraceTimer = null;
    }
    addVocabDialogState().closeGrace = false;
  }

  function startAddVocabCloseGrace() {
    endAddVocabCloseGrace();
    if (!addVocabDialogState().open || typeof windowRef.setTimeout !== "function") {
      return;
    }
    addVocabDialogState().closeGrace = true;
    addVocabCloseGraceTimer = windowRef.setTimeout(() => {
      endAddVocabCloseGrace();
      renderAddVocabDialog();
    }, ADD_VOCAB_CLOSE_GRACE_MS);
  }

  let addVocabPromptCopiedTimer = null;
  let addVocabAnnounceTimer = null;

  // For screen readers only; cleared first so a repeated message is read again.
  function announceAddVocab(message) {
    if (addVocabAnnounceTimer !== null) {
      windowRef.clearTimeout?.(addVocabAnnounceTimer);
      addVocabAnnounceTimer = null;
    }
    if (!(addVocabAnnouncer instanceof HTMLElement)) {
      return;
    }
    addVocabAnnouncer.textContent = "";
    if (message && typeof windowRef.setTimeout === "function") {
      addVocabAnnounceTimer = windowRef.setTimeout(() => {
        addVocabAnnounceTimer = null;
        addVocabAnnouncer.textContent = message;
      }, 100);
    }
  }

  function renderAddVocabCopyPromptButton() {
    if (!(addVocabCopyPromptButton instanceof HTMLButtonElement)) {
      return;
    }
    const copied = Boolean(addVocabDialogState().promptCopied);
    const label = copied ? "Prompt copied" : "Copy meaning prompt";
    addVocabCopyPromptButton.classList.toggle("is-copied", copied);
    addVocabCopyPromptButton.setAttribute("aria-label", label);
    addVocabCopyPromptButton.title = label;
  }

  function clearAddVocabPromptCopied() {
    if (addVocabPromptCopiedTimer !== null) {
      windowRef.clearTimeout?.(addVocabPromptCopiedTimer);
      addVocabPromptCopiedTimer = null;
    }
    addVocabDialogState().promptCopied = false;
    announceAddVocab("");
  }

  // The copy button shows a tick, then goes back without redrawing the dialog.
  function showAddVocabPromptCopied() {
    clearAddVocabPromptCopied();
    if (typeof windowRef.setTimeout !== "function") {
      return;
    }
    addVocabDialogState().promptCopied = true;
    announceAddVocab("Prompt copied");
    addVocabPromptCopiedTimer = windowRef.setTimeout(() => {
      clearAddVocabPromptCopied();
      renderAddVocabCopyPromptButton();
    }, ADD_VOCAB_PROMPT_COPIED_MS);
  }

  function addVocabMeaningText() {
    return normalizePracticeLineNote(addVocabMeaningInput?.value || "");
  }

  // "Ask AI" offers to generate only while there is no meaning. `generatePrompt`
  // keeps the editor in place when the learner empties it by hand.
  function addVocabGenerateVisible() {
    const dialogState = addVocabDialogState();
    return dialogState.mode === "ai" && Boolean(dialogState.generatePrompt) && !addVocabMeaningText();
  }

  function renderAddVocabDialog() {
    renderAddVocabDraftBadge();
    const dialogState = addVocabDialogState();
    const aiMode = dialogState.mode === "ai";
    const generateVisible = addVocabGenerateVisible();
    const previewMode = Boolean(dialogState.previewMode) && !generateVisible;
    const words = parseManualVocabWords(addVocabWordInput?.value);

    const english = addVocabEnglish();
    const language = ADD_VOCAB_WORD_LANGUAGES[english ? "en" : "de"];
    if (addVocabWordInput instanceof HTMLElement) {
      addVocabWordInput.disabled = dialogState.pending;
      addVocabWordInput.placeholder = language.placeholder;
      addVocabWordInput.setAttribute("lang", english ? "en" : "de");
    }
    if (addVocabWordLabel instanceof HTMLElement) {
      addVocabWordLabel.textContent = language.label;
    }
    if (addVocabLanguageButton instanceof HTMLButtonElement) {
      addVocabLanguageButton.disabled = dialogState.pending;
      addVocabLanguageButton.textContent = language.badge;
      addVocabLanguageButton.setAttribute("aria-label", language.buttonLabel);
      addVocabLanguageButton.title = language.buttonTitle;
      addVocabLanguageButton.classList.toggle("is-english", english);
    }
    syncAddVocabSentenceWord();
    const sentenceUnavailable = addVocabSentenceUnavailable();
    if (addVocabSentenceField instanceof HTMLElement) {
      addVocabSentenceField.classList.toggle("is-disabled", sentenceUnavailable);
      addVocabSentenceField.title = sentenceUnavailable
        ? ADD_VOCAB_SENTENCE_UNAVAILABLE_PLACEHOLDER
        : "";
    }
    if (addVocabSentenceInput instanceof HTMLElement) {
      addVocabSentenceInput.disabled = dialogState.pending || sentenceUnavailable;
      addVocabSentenceInput.placeholder = sentenceUnavailable
        ? ADD_VOCAB_SENTENCE_UNAVAILABLE_PLACEHOLDER
        : english ? ADD_VOCAB_ENGLISH_SENTENCE_PLACEHOLDER : ADD_VOCAB_SENTENCE_PLACEHOLDER;
      addVocabSentenceInput.setAttribute("lang", english ? "" : "de");
    }
    if (addVocabMeaningInput instanceof HTMLElement) {
      addVocabMeaningInput.disabled = dialogState.pending;
      addVocabMeaningInput.hidden = previewMode || generateVisible;
    }
    if (addVocabMeaningPreview instanceof HTMLElement) {
      addVocabMeaningPreview.hidden = !previewMode;
      if (previewMode) {
        renderMarkdownPreview(
          addVocabMeaningPreview,
          shownMeaning(addVocabMeaningInput instanceof HTMLElement ? addVocabMeaningInput.value : ""),
          { emptyMessage: "Nothing to preview yet." },
        );
      }
    }
    for (const [button, selected] of [[addVocabModeAiButton, aiMode], [addVocabModeWriteButton, !aiMode]]) {
      if (button instanceof HTMLButtonElement) {
        button.disabled = dialogState.pending;
        button.setAttribute("aria-pressed", selected ? "true" : "false");
      }
    }
    // An English word has no German word to save a hand-written meaning under.
    if (addVocabModeWriteButton instanceof HTMLButtonElement) {
      addVocabModeWriteButton.disabled = dialogState.pending || english;
      addVocabModeWriteButton.title = english ? ADD_VOCAB_ENGLISH_WRITE_TITLE : "";
    }
    if (addVocabWriteButton instanceof HTMLButtonElement) {
      addVocabWriteButton.disabled = dialogState.pending;
      addVocabWriteButton.setAttribute("aria-pressed", previewMode || generateVisible ? "false" : "true");
      // Edit | Preview shows once there is a meaning to preview.
      const viewGroup = addVocabWriteButton.parentElement;
      if (viewGroup instanceof HTMLElement) {
        viewGroup.hidden = !previewMode && !String(addVocabMeaningInput?.value || "").trim();
      }
    }
    if (addVocabPreviewButton instanceof HTMLButtonElement) {
      addVocabPreviewButton.disabled = dialogState.pending || generateVisible;
      addVocabPreviewButton.setAttribute("aria-pressed", previewMode ? "true" : "false");
    }
    const hasWords = words.length > 0;
    if (addVocabCopyPromptButton instanceof HTMLButtonElement) {
      addVocabCopyPromptButton.disabled = dialogState.pending || !hasWords;
    }
    renderAddVocabCopyPromptButton();
    const aiReady = Boolean(state.serverStatus?.ai_ready);
    const asking = Boolean(dialogState.asking);
    if (addVocabGeneratePane instanceof HTMLElement) {
      addVocabGeneratePane.hidden = !generateVisible;
    }
    if (addVocabGenerateHint instanceof HTMLElement) {
      let hint = words.length > 1
        ? "AI will write the meaning, word details and a few examples for each word."
        : "AI will write the meaning, word details and a few examples using your word and sentence.";
      if (english) {
        hint = words.length > 1
          ? "AI will find the German word for each and write its meaning, word details and a few examples."
          : "AI will find the German word and write its meaning, word details and a few examples.";
      }
      if (asking) {
        hint = "You can close this window. The meaning will be kept as a draft.";
      } else if (!aiReady) {
        hint = ADD_VOCAB_AI_UNAVAILABLE_MESSAGE;
      } else if (keyBiller(state.serverStatus.ai_provider)) {
        hint += ` ${aiUsageText(state.serverStatus.ai_provider)}`;
      }
      setTextWithSettingsLink(addVocabGenerateHint, hint);
    }
    // Without ChatGPT the buttons stay clickable to explain how to connect it.
    const askDisabled = dialogState.pending || !hasWords || vocabBackendBlocked();
    const askTitle = aiReady ? aiUsageText(state.serverStatus.ai_provider) : ADD_VOCAB_AI_UNAVAILABLE_MESSAGE;
    if (addVocabAskAiButton instanceof HTMLButtonElement) {
      addVocabAskAiButton.disabled = askDisabled;
      addVocabAskAiButton.classList.toggle("button-loading", asking);
      addVocabAskAiButton.title = askTitle;
    }
    if (addVocabAskAiLabel instanceof HTMLElement) {
      addVocabAskAiLabel.textContent = asking
        ? "Generating"
        : words.length > 1 ? "Generate meanings" : "Generate meaning";
    }
    if (addVocabRegenerateButton instanceof HTMLButtonElement) {
      addVocabRegenerateButton.hidden = !aiMode || generateVisible;
      addVocabRegenerateButton.disabled = askDisabled;
      addVocabRegenerateButton.classList.toggle("button-loading", asking);
      addVocabRegenerateButton.title = askTitle;
      addVocabRegenerateButton.textContent = asking
        ? "Generating"
        : dialogState.aiDraft ? "Regenerate" : "Generate";
    }
    if (addVocabDialogStatus instanceof HTMLElement) {
      // The connect message is settled once ChatGPT is ready, and the hint
      // already says it while the generate pane shows.
      if (aiReady && dialogState.status === ADD_VOCAB_AI_UNAVAILABLE_MESSAGE) {
        setAddVocabStatus("");
      }
      const status = generateVisible && dialogState.status === ADD_VOCAB_AI_UNAVAILABLE_MESSAGE
        ? ""
        : String(dialogState.status || "").trim();
      setTextWithSettingsLink(addVocabDialogStatus, status);
      addVocabDialogStatus.hidden = !status;
      addVocabDialogStatus.classList.toggle("is-note", !dialogState.statusError);
    }
    if (cancelAddVocabButton instanceof HTMLButtonElement) {
      cancelAddVocabButton.disabled = false;
      cancelAddVocabButton.textContent = dialogState.pending || dialogState.closeGrace ? "Close" : "Cancel";
      cancelAddVocabButton.title = !dialogState.pending
        ? ""
        : asking ? "The meaning will be kept as a draft" : "Card creation will continue in the background";
    }
    if (confirmAddVocabButton instanceof HTMLButtonElement) {
      confirmAddVocabButton.disabled = dialogState.pending || !hasWords || !addVocabMeaningText();
      const saving = dialogState.pending && !asking;
      confirmAddVocabButton.classList.toggle("button-loading", saving);
      confirmAddVocabButton.textContent = saving ? "Saving" : addVocabSaveLabel(words.length);
    }
  }

  function renderAddVocabDraftBadge() {
    if (!(vocabAddButton instanceof HTMLButtonElement)) {
      return;
    }
    const dialogState = addVocabDialogState();
    const waiting = !dialogState.open && !dialogState.pending && Boolean(dialogState.resumeOnOpen);
    const title = waiting ? ADD_VOCAB_DRAFT_BUTTON_TITLE : ADD_VOCAB_BUTTON_TITLE;
    vocabAddButton.classList.toggle("has-draft", waiting);
    vocabAddButton.setAttribute("aria-label", title);
    vocabAddButton.title = title;
  }

  function addVocabSaveLabel(wordCount) {
    return wordCount > 1 ? `Save ${wordCount} cards` : "Save card";
  }

  // While the dialog is closed, a running or failed job reports in the deck
  // status; a draft that only waits shows as a dot on the add button (see
  // renderAddVocabDraftBadge). This runs only when the job changes (closing,
  // finishing a step), so rendering never overwrites another deck message.
  function postAddVocabBackgroundStatus() {
    const dialogState = addVocabDialogState();
    if (dialogState.open || !dialogState.resumeOnOpen) {
      return;
    }
    let text = dialogState.asking
      ? ADD_VOCAB_BACKGROUND_GENERATING_MESSAGE
      : ADD_VOCAB_BACKGROUND_PROGRESS_MESSAGE;
    let tone = "";
    if (!dialogState.pending && !dialogState.statusFailed) {
      clearAddVocabBackgroundStatus();
      return;
    }
    if (!dialogState.pending) {
      // The dialog's own retry sentence gives way to the reopen hint.
      const status = String(dialogState.status || "").trim();
      const retryNote = String(dialogState.statusRetryNote || "");
      const base = retryNote && status.endsWith(retryNote)
        ? status.slice(0, -retryNote.length).trim()
        : status;
      text = `${base} ${ADD_VOCAB_REOPEN_HINT}`;
      tone = "error";
    }
    setStatus(text, tone, { fromAddVocab: true });
  }

  function clearAddVocabBackgroundStatus() {
    if (deckStatus.fromAddVocab && !deckStatus.basketIds) {
      setStatus("");
    }
  }

  // Renders the dialog after a job step and, when it is closed, reports it.
  function renderAddVocabJob() {
    renderAddVocabDialog();
    postAddVocabBackgroundStatus();
  }

  function resetAddVocabFields() {
    for (const input of [addVocabWordInput, addVocabSentenceInput, addVocabMeaningInput]) {
      if (input instanceof HTMLElement) {
        input.value = "";
      }
    }
  }

  function addVocabSentenceUnavailable() {
    return String(addVocabWordInput?.value || "").includes(",");
  }

  function addVocabSentenceValue(words) {
    if (
      words.length !== 1
      || addVocabSentenceUnavailable()
      || !(addVocabSentenceInput instanceof HTMLElement)
    ) {
      return "";
    }
    return normalizeVocabSentence(addVocabSentenceInput.value);
  }

  // The sentence belongs to the single word it was written for. While the field is
  // enabled it follows edits to that word; if the word changes while the field is
  // disabled (several words entered), the sentence is replaced when it re-enables:
  // by that word's saved basket sentence, or else emptied.
  function syncAddVocabSentenceWord() {
    const dialogState = addVocabDialogState();
    const unavailable = addVocabSentenceUnavailable();
    if (!unavailable) {
      const words = parseManualVocabWords(addVocabWordInput?.value);
      const wordKey = words.length === 1 ? words[0].toLocaleLowerCase() : "";
      if (
        dialogState.sentenceWasUnavailable
        && wordKey !== dialogState.sentenceWordKey
        && addVocabSentenceInput instanceof HTMLElement
      ) {
        addVocabSentenceInput.value = wordKey ? basketSentenceFor(wordKey) : "";
      }
      dialogState.sentenceWordKey = wordKey;
    }
    dialogState.sentenceWasUnavailable = unavailable;
  }

  function focusAddVocabWordInput() {
    windowRef.requestAnimationFrame(() => {
      if (addVocabWordInput instanceof HTMLElement && !addVocabWordInput.disabled) {
        addVocabWordInput.focus();
      }
    });
  }

  // Focuses `target`, or the next step: generating a missing meaning, else saving.
  // `unlessClosing` leaves the focus on Close, so Enter meant for it still closes.
  function focusAddVocabAction(target = null, { unlessClosing = false } = {}) {
    windowRef.requestAnimationFrame(() => {
      if (!addVocabDialogState().open) {
        return;
      }
      if (unlessClosing && cancelAddVocabButton && root?.activeElement === cancelAddVocabButton) {
        return;
      }
      const next = target || (addVocabGenerateVisible() ? addVocabAskAiButton : confirmAddVocabButton);
      if (next instanceof HTMLElement && !next.disabled) {
        next.focus();
      }
    });
  }

  // `basketItems` ({ id, word, sentence }) prefill the dialog from the basket:
  // one item fills the word and sentence, several fill the words and keep each
  // word's sentence for the prompt and its card.
  // Returns whether the dialog opened.
  function openAddVocabDialog({ basketItems = [] } = {}) {
    if (vocabBackendBlocked()) {
      setStatus(vocabBackendUnavailableMessage(), "error");
      render();
      return false;
    }

    const dialogState = addVocabDialogState();
    addVocabStep += 1;
    endAddVocabCloseGrace();
    clearAddVocabPromptCopied();
    if (dialogState.pending || dialogState.resumeOnOpen) {
      // A basket selection must not replace the job or its unsaved result
      // (see addVocabBusyMessage).
      if (basketItems.length) {
        return false;
      }
      dialogState.open = true;
      clearAddVocabBackgroundStatus();
      renderAddVocabDialog();
      if (supportsAddVocabDialogElement() && !addVocabDialog.open) {
        addVocabDialog.showModal();
      }
      // A running job can only be closed; a waiting one is saved or retried,
      // never discarded by a stray key press on Cancel.
      focusAddVocabAction(dialogState.pending ? cancelAddVocabButton : addVocabMissingField());
      return true;
    }
    dialogState.open = true;
    dialogState.pending = false;
    dialogState.asking = false;
    dialogState.resumeOnOpen = false;
    dialogState.mode = state.serverStatus?.ai_ready ? "ai" : "write";
    dialogState.wordLanguage = "de";
    dialogState.generatePrompt = dialogState.mode === "ai";
    dialogState.previewMode = false;
    setAddVocabStatus("");
    dialogState.jobFailed = false;
    dialogState.returnFocus = vocabAddButton instanceof HTMLElement ? vocabAddButton : null;
    dialogState.batchTotalEntries = 0;
    dialogState.batchSavedEntryCount = 0;
    dialogState.batchSavedKeys = [];
    dialogState.sentenceWordKey = "";
    dialogState.sentenceWasUnavailable = false;
    dialogState.sentenceConflictConfirmed = false;
    dialogState.aiDraft = "";
    dialogState.aiRequest = "";
    dialogState.aiReplaced = false;
    dialogState.aiReplacedText = "";
    dialogState.aiReplaceConfirmedFor = "";
    dialogState.basketItems = normalizeVocabBasketItems(basketItems)
      .map(({ id, word, sentence }) => ({ id, word, sentence: normalizeVocabSentence(sentence) }));
    resetAddVocabFields();
    if (addVocabWordInput instanceof HTMLElement) {
      addVocabWordInput.value = dialogState.basketItems.map((item) => item.word).join(", ");
    }
    if (addVocabSentenceInput instanceof HTMLElement && dialogState.basketItems.length === 1) {
      addVocabSentenceInput.value = dialogState.basketItems[0].sentence;
    }
    renderAddVocabDialog();

    if (supportsAddVocabDialogElement() && !addVocabDialog.open) {
      addVocabDialog.showModal();
    }
    if (dialogState.basketItems.length) {
      // The word is already there; the meaning is what is missing.
      focusAddVocabAction(addVocabGenerateVisible() ? addVocabAskAiButton : addVocabMeaningInput);
    } else {
      focusAddVocabWordInput();
    }
    return true;
  }

  // The field an unfinished draft still needs, or null when the next step is a button.
  function addVocabMissingField() {
    if (!parseManualVocabWords(addVocabWordInput?.value).length) {
      return addVocabWordInput;
    }
    return addVocabMeaningText() || addVocabGenerateVisible() ? null : addVocabMeaningInput;
  }

  // Why basket words cannot open the dialog right now ("" when they can).
  function addVocabBusyMessage() {
    if (vocabBackendBlocked()) {
      return vocabBackendUnavailableMessage();
    }
    const dialogState = addVocabDialogState();
    if (dialogState.asking) {
      return "A meaning is still being generated. Try again when it is done.";
    }
    if (dialogState.pending) {
      return "Vocabulary cards are still being created. Try again when they are done.";
    }
    if (dialogState.resumeOnOpen) {
      return addVocabMeaningText()
        ? "An unsaved card draft is waiting. Open Add vocabulary card to save or cancel it first."
        : dialogState.jobFailed
          ? "A card is waiting for its meaning. Open Add vocabulary card to retry or cancel it first."
          : "An unfinished card is waiting. Open Add vocabulary card to finish or cancel it first.";
    }
    return "";
  }

  // Whether the dialog holds something to lose: a meaning, or words or a
  // sentence that differ from what the basket filled in (the basket keeps those).
  function addVocabHasDraft() {
    if (addVocabMeaningText()) {
      return true;
    }
    const items = addVocabDialogState().basketItems || [];
    const words = String(addVocabWordInput?.value || "").trim();
    const sentence = normalizeVocabSentence(addVocabSentenceInput?.value || "");
    return Boolean(words && words !== items.map((item) => item.word).join(", "))
      || Boolean(sentence && sentence !== (items.length === 1 ? items[0].sentence : ""));
  }

  // `discard` (the Cancel button) drops an unsaved job or draft; the close
  // button, Escape and clicks outside only hide it, and reopening resumes it.
  // `force` resets regardless, after the job has saved.
  function closeAddVocabDialog({ restoreFocus = true, force = false, discard = false } = {}) {
    const dialogState = addVocabDialogState();
    const returnFocusTarget = restoreFocus && dialogState.open ? dialogState.returnFocus : null;
    const hasWords = parseManualVocabWords(addVocabWordInput?.value).length > 0;
    const keepJob = !force && (
      dialogState.pending
      || (!discard && (addVocabHasDraft() || (dialogState.jobFailed && hasWords)))
    );
    dialogState.open = false;
    addVocabStep += 1;
    endAddVocabCloseGrace();
    clearAddVocabPromptCopied();
    if (keepJob) {
      // Hide the modal without changing the inputs and basket context used by
      // the in-flight request. Reopening resumes this job, including failures.
      dialogState.resumeOnOpen = true;
      if (!dialogState.statusFailed) {
        setAddVocabStatus("");
      }
      if (!dialogState.pending) {
        // Their questions are no longer on screen when the dialog reopens.
        dialogState.sentenceConflictConfirmed = false;
        dialogState.aiReplaceConfirmedFor = "";
      }
      postAddVocabBackgroundStatus();
    } else {
      clearAddVocabBackgroundStatus();
      dialogState.pending = false;
      dialogState.asking = false;
      dialogState.resumeOnOpen = false;
      dialogState.mode = "write";
      dialogState.wordLanguage = "de";
      dialogState.generatePrompt = false;
      dialogState.previewMode = false;
      setAddVocabStatus("");
      dialogState.jobFailed = false;
      dialogState.statusRetryNote = "";
      dialogState.returnFocus = null;
      dialogState.batchTotalEntries = 0;
      dialogState.batchSavedEntryCount = 0;
      dialogState.batchSavedKeys = [];
      dialogState.sentenceWordKey = "";
      dialogState.sentenceWasUnavailable = false;
      dialogState.sentenceConflictConfirmed = false;
      dialogState.aiDraft = "";
      dialogState.aiRequest = "";
      dialogState.aiReplaced = false;
      dialogState.aiReplacedText = "";
      dialogState.aiReplaceConfirmedFor = "";
      dialogState.basketItems = [];
      resetAddVocabFields();
    }
    renderAddVocabDialog();

    if (supportsAddVocabDialogElement() && addVocabDialog.open) {
      addVocabDialog.close();
    }

    if (!(returnFocusTarget instanceof HTMLElement)) {
      return;
    }
    windowRef.requestAnimationFrame(() => {
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden || returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function setAddVocabPreview(previewMode) {
    const dialogState = addVocabDialogState();
    if (dialogState.pending || (previewMode && addVocabGenerateVisible())) {
      return;
    }
    if (!previewMode) {
      // "Write" opens the editor in place of the Generate pane.
      dialogState.generatePrompt = false;
    }
    // Keep the preview at the editor's height (even after a manual resize) so
    // switching views does not make the dialog jump.
    if (
      previewMode
      && addVocabMeaningInput instanceof HTMLElement
      && addVocabMeaningPreview instanceof HTMLElement
      && !addVocabMeaningInput.hidden
      && addVocabMeaningInput.offsetHeight > 0
    ) {
      addVocabMeaningPreview.style.height = `${addVocabMeaningInput.offsetHeight}px`;
    }
    dialogState.previewMode = previewMode;
    renderAddVocabDialog();
    if (!previewMode) {
      focusAddVocabAction(addVocabMeaningInput);
    }
  }

  function toggleAddVocabPreview() {
    setAddVocabPreview(!addVocabDialogState().previewMode);
  }

  function addVocabEnglish() {
    return addVocabDialogState().wordLanguage === "en";
  }

  // EN takes English words and lets the AI pick the German word, so it
  // always asks the AI. The entered words and meaning are kept.
  function toggleAddVocabLanguage() {
    const dialogState = addVocabDialogState();
    if (dialogState.pending) {
      return;
    }
    dialogState.wordLanguage = addVocabEnglish() ? "de" : "en";
    dialogState.sentenceConflictConfirmed = false;
    if (dialogState.statusError && !dialogState.statusFailed) {
      setAddVocabStatus("");
    }
    if (addVocabEnglish() && dialogState.mode !== "ai") {
      setAddVocabMode("ai");
    } else {
      renderAddVocabDialog();
    }
    focusAddVocabWordInput();
  }

  // Puts German cards made from English entries in the dialog: their German
  // words in the word field (now DE) for the learner to check, and a draft
  // that saves under them.
  function applyGermanCardsFromEnglish(germanCards, { fromAi = false } = {}) {
    const dialogState = addVocabDialogState();
    const englishWords = parseManualVocabWords(addVocabWordInput?.value);
    const germanWords = germanCards.map((card) => card.word);
    const draft = manualVocabDraftFromCards(germanCards);
    // Basket items follow their entries to the German words (in the dialog
    // only), so saving the cards still takes them out of the basket.
    const items = basketItemsFor(englishWords);
    const germanById = new Map();
    for (const card of germanCards) {
      const item = items[englishWords.findIndex((word) => (
        word.toLocaleLowerCase() === String(card.englishWord || "").toLocaleLowerCase()
      ))];
      if (item) {
        germanById.set(item.id, card.word);
      }
    }
    dialogState.basketItems = (dialogState.basketItems || []).map((item) => (
      germanById.has(item.id) ? { ...item, word: germanById.get(item.id) } : item
    ));
    const ownSentence = englishWords.length === 1 ? addVocabSentenceValue(englishWords) : "";
    dialogState.wordLanguage = "de";
    addVocabWordInput.value = germanWords.join(", ");
    // A single card takes its German example sentence, which the AI copies
    // from the learner's sentence when that is German and translates
    // otherwise. Without one, the learner's sentence stays unless it is English.
    const sentence = germanCards.length === 1 ? germanExampleForEnglishCard(germanCards[0], ownSentence) : "";
    if (addVocabSentenceInput instanceof HTMLElement) {
      addVocabSentenceInput.value = sentence;
    }
    addVocabMeaningInput.value = draft;
    if (fromAi) {
      dialogState.aiDraft = normalizePracticeLineNote(draft);
      dialogState.aiRequest = addVocabRequestKey(germanWords, sentence);
    } else {
      // A pasted answer is the learner's, whatever an earlier AI answer was for.
      dialogState.aiDraft = "";
      dialogState.aiRequest = "";
    }
    dialogState.aiReplaced = false;
    dialogState.aiReplacedText = "";
    // The field now holds the German word(s) and the sentence written for them.
    dialogState.sentenceWordKey = germanWords.length === 1 ? germanWords[0].toLocaleLowerCase() : "";
    dialogState.sentenceWasUnavailable = germanWords.length > 1;
    const quoted = germanWords.map((word) => `"${word}"`).join(", ");
    const replacedSentence = ownSentence && sentence && !sameSentence(ownSentence, sentence)
      ? " Your sentence was replaced with a German one."
      : "";
    return germanWords.length > 1
      ? `AI chose the German words ${quoted}. Check them, then save.`
      : `AI chose the German word ${quoted}.${replacedSentence} Check it, then save.`;
  }

  // Switching only changes how the meaning is made; an entered one is kept.
  function setAddVocabMode(mode) {
    const dialogState = addVocabDialogState();
    if (dialogState.pending || (mode !== "ai" && addVocabEnglish())) {
      return;
    }
    dialogState.mode = mode === "ai" ? "ai" : "write";
    dialogState.generatePrompt = dialogState.mode === "ai" && !addVocabMeaningText();
    if (dialogState.mode === "write") {
      dialogState.previewMode = false;
    }
    renderAddVocabDialog();
    if (dialogState.mode === "write") {
      focusAddVocabAction(addVocabMeaningInput);
    }
  }

  async function copyAddVocabPrompt() {
    const dialogState = addVocabDialogState();
    if (dialogState.pending) {
      return;
    }

    const words = parseManualVocabWords(addVocabWordInput?.value);
    if (!words.length) {
      setAddVocabStatus("Enter at least one German word.", { error: true });
      renderAddVocabDialog();
      focusInvalidAddVocabField(addVocabWordInput);
      return;
    }

    const step = addVocabStep;
    let copyError = null;
    try {
      await writeClipboardText(buildManualVocabPrompt(words.join(", "), {
        context: addVocabSentenceValue(words),
        contexts: words.length > 1 ? basketSentencesFor(words) : [],
        english: addVocabEnglish(),
      }));
    } catch (error) {
      copyError = error || new Error();
    }
    if (step !== addVocabStep) {
      return;
    }
    if (copyError) {
      clearAddVocabPromptCopied();
      setAddVocabStatus(copyError.message || "Could not copy prompt.", { error: true });
    } else {
      // The button's tick and tooltip report it. An earlier input or copy error
      // is settled; a failed job or an open question stays.
      showAddVocabPromptCopied();
      if (dialogState.statusError && !dialogState.statusFailed) {
        setAddVocabStatus("");
      }
    }
    renderAddVocabDialog();
  }

  async function askAddVocabAi() {
    const dialogState = addVocabDialogState();
    if (!dialogState.open || dialogState.pending) {
      return;
    }
    if (vocabBackendBlocked() || !state.serverStatus?.ai_ready) {
      // The generate pane's hint already says how to connect ChatGPT.
      if (vocabBackendBlocked() || !addVocabGenerateVisible()) {
        setAddVocabStatus(
          vocabBackendBlocked() ? vocabBackendUnavailableMessage() : ADD_VOCAB_AI_UNAVAILABLE_MESSAGE,
          { error: true },
        );
      }
      renderAddVocabDialog();
      return;
    }

    const words = parseManualVocabWords(addVocabWordInput?.value);
    if (!words.length) {
      setAddVocabStatus("Enter at least one German word.", { error: true });
      renderAddVocabDialog();
      focusInvalidAddVocabField(addVocabWordInput);
      return;
    }
    if (typeof api?.getVocabMeaning !== "function") {
      setAddVocabStatus("AI meanings are unavailable right now.", { error: true });
      renderAddVocabDialog();
      return;
    }

    // The AI answer replaces the meaning field: ask once before discarding
    // text the user wrote or pasted (an earlier AI answer is not asked about).
    const existingDraft = normalizePracticeLineNote(addVocabMeaningInput?.value || "");
    if (
      existingDraft
      && existingDraft !== dialogState.aiDraft
      && existingDraft !== dialogState.aiReplaceConfirmedFor
    ) {
      dialogState.aiReplaceConfirmedFor = existingDraft;
      setAddVocabStatus("AI will replace the meaning you entered. Generate again to replace it.");
      renderAddVocabDialog();
      return;
    }

    const targetWords = words.join(", ");
    const sentence = addVocabSentenceValue(words);
    const english = addVocabEnglish();
    addVocabStep += 1;
    endAddVocabCloseGrace();
    dialogState.pending = true;
    dialogState.asking = true;
    dialogState.jobFailed = false;
    setAddVocabStatus("");
    dialogState.sentenceConflictConfirmed = false;
    renderAddVocabDialog();

    let nextFocus = null;
    try {
      const payload = await api.getVocabMeaning({
        word: targetWords,
        surface_word: targetWords,
        // The endpoint requires context; the prompt asks for an example when
        // no sentence was supplied and includes each basket word's sentence.
        context: sentence || targetWords,
        prompt: buildManualVocabPrompt(targetWords, {
          context: sentence,
          contexts: words.length > 1 ? basketSentencesFor(words) : [],
          english,
        }),
      });
      const markdown = normalizePracticeLineNote(payload?.meaning_markdown);
      if (!markdown) {
        throw new Error("AI returned an empty meaning. Try again.");
      }
      if (english) {
        const germanCards = germanCardsFromEnglishAnswer(markdown, targetWords);
        if (!germanCards.length) {
          throw new Error(words.length > 1
            ? "The AI answer is missing a German word for some entries. Generate it again."
            : "The AI answer has no German word to save. Generate it again.");
        }
        if (words.length === 1 && sentence && !germanExampleForEnglishCard(germanCards[0], sentence)) {
          throw new Error("The AI answer has no German example sentence. Generate it again.");
        }
        const note = applyGermanCardsFromEnglish(germanCards, { fromAi: true });
        dialogState.generatePrompt = false;
        dialogState.previewMode = true;
        setAddVocabStatus(note);
        announceAddVocab(note);
        nextFocus = addVocabWordInput;
      } else {
        // A German sentence line means the learner's sentence was not German:
        // the card gets the AI's translation. It replaces the learner's only
        // once the answer is complete; an incomplete one keeps the line.
        const translated = words.length === 1 && sentence ? germanSentenceFromMeaning(markdown) : null;
        const complete = manualVocabCardsFromMarkdown(translated?.markdown ?? markdown, targetWords).length === words.length;
        const answer = complete && translated ? translated.markdown : markdown;
        const translatedSentence = complete && Boolean(translated?.sentence) && !sameSentence(translated.sentence, sentence);
        const answerSentence = translatedSentence ? translated.sentence : sentence;
        if (complete && isEnglishSentence(answerSentence, sentenceTranslationFromMeaning(answer))) {
          throw new Error("The AI answer has no German sentence. Generate it again.");
        }
        if (translatedSentence && addVocabSentenceInput instanceof HTMLElement) {
          addVocabSentenceInput.value = answerSentence;
        }
        addVocabMeaningInput.value = answer;
        dialogState.aiDraft = answer;
        dialogState.aiRequest = addVocabRequestKey(words, answerSentence);
        dialogState.aiReplaced = false;
        dialogState.aiReplacedText = "";
        dialogState.generatePrompt = false;
        dialogState.previewMode = true;
        const note = translatedSentence ? "Your sentence was translated into German. Check it, then save." : "";
        setAddVocabStatus(note);
        if (note) {
          announceAddVocab(note);
        }
        if (!complete) {
          dialogState.previewMode = false;
          nextFocus = addVocabMeaningInput;
          setAddVocabStatus(addVocabIncompleteAnswerMessage(words), { failed: true });
        }
      }
    } catch (error) {
      // Any earlier meaning is still there; the next step is to try again.
      nextFocus = addVocabGenerateVisible() ? addVocabAskAiButton : addVocabRegenerateButton;
      setAddVocabStatus(error?.message || "Could not generate vocabulary meanings. Try again.", { failed: true });
    } finally {
      dialogState.pending = false;
      dialogState.asking = false;
      startAddVocabCloseGrace();
      // Saving stays with the learner; a closed dialog keeps the answer as a draft.
      renderAddVocabJob();
    }
    if (dialogState.open && dialogState.previewMode && !dialogState.jobFailed) {
      revealMeaning(addVocabMeaningPreview);
    }
    focusAddVocabAction(nextFocus, { unlessClosing: true });
  }

  function addVocabIncompleteAnswerMessage(words) {
    return words.length > 1
      ? "The AI answer is missing a complete card for some words. Generate it again or edit the meaning."
      : "The AI answer has no usable meaning. Generate it again or edit the meaning.";
  }

  // What an AI answer was written for, to notice edits made after it.
  // Editing the answer does not change what it was written for. The words keep
  // their case, which tells "essen" from "Essen".
  function addVocabRequestKey(words, sentence) {
    return [...words, String(sentence || "").toLocaleLowerCase()].join("\n");
  }

  // An edited AI answer is still the AI's; one that was emptied or replaced as
  // a whole is the learner's own text.
  function addVocabMeaningFromAi() {
    const dialogState = addVocabDialogState();
    return Boolean(dialogState.aiRequest) && !dialogState.aiReplaced;
  }

  // The meaning before the edit in progress, when that edit replaces all of it.
  let addVocabMeaningReplacing = "";
  let addVocabMeaningBeforeInput = "";

  function noteAddVocabMeaningBeforeInput(event) {
    const value = String(addVocabMeaningInput.value || "");
    const start = addVocabMeaningInput.selectionStart ?? value.length;
    const end = addVocabMeaningInput.selectionEnd ?? start;
    const replacesAll = String(event?.inputType || "").startsWith("insert")
      && !value.slice(0, start).trim()
      && !value.slice(end).trim();
    addVocabMeaningBeforeInput = value;
    addVocabMeaningReplacing = replacesAll ? value.trim() : "";
  }

  function syncAddVocabMeaningSource() {
    const dialogState = addVocabDialogState();
    const meaning = addVocabMeaningText();
    const before = normalizePracticeLineNote(addVocabMeaningBeforeInput);
    const replaced = Boolean(addVocabMeaningReplacing) || !meaning;
    addVocabMeaningBeforeInput = "";
    addVocabMeaningReplacing = "";
    if (!dialogState.aiRequest) {
      return;
    }
    if (meaning && (meaning === dialogState.aiDraft || meaning === dialogState.aiReplacedText)) {
      // Undone.
      dialogState.aiReplaced = false;
      dialogState.aiReplacedText = "";
    } else if (replaced && !dialogState.aiReplaced) {
      dialogState.aiReplaced = true;
      dialogState.aiReplacedText = before;
    }
  }

  function basketItemForWord(word) {
    const key = String(word || "").toLocaleLowerCase();
    return (addVocabDialogState().basketItems || []).find((item) => item.word.toLocaleLowerCase() === key) || null;
  }

  function basketSentenceFor(word) {
    return basketItemForWord(word)?.sentence || "";
  }

  // Each word's basket item. A word edited in the dialog (e.g. a typo fixed)
  // belongs to the item in its place, as long as the number of words is
  // unchanged and that item's word is not still there.
  function basketItemsFor(words) {
    const items = addVocabDialogState().basketItems || [];
    const keys = new Set(words.map((word) => word.toLocaleLowerCase()));
    return words.map((word, index) => {
      const exact = basketItemForWord(word);
      const inPlace = words.length === items.length ? items[index] : null;
      if (exact || !inPlace || keys.has(inPlace.word.toLocaleLowerCase())) {
        return exact;
      }
      return inPlace;
    });
  }

  function basketSentencesFor(words) {
    return basketItemsFor(words).map((item) => item?.sentence || "");
  }

  // Created cards take their basket items out in one write. The basket dialog
  // is closed by then, so a failure shows in the deck status.
  function removeCardedBasketItems(items) {
    if (!items.length) {
      return;
    }
    const basketIds = items.map((item) => item.id);
    void Promise.resolve(onBasketItemsCarded(basketIds)).then((removed) => {
      if (removed === false) {
        setStatus("The cards were saved, but their words could not be removed from the basket. Remove them there.",
          "error", { fromAddVocab: true, basketIds });
        render();
      }
    });
  }

  function syncBasketWarning(currentIds) {
    if (deckStatus.basketIds && !deckStatus.basketIds.some((id) => currentIds.has(id))) {
      setStatus("");
    }
  }

  // Takes the saved cards' basket items (see basketItemsFor) out of the dialog
  // and returns them.
  function takeCardedBasketItems(cardItems) {
    const dialogState = addVocabDialogState();
    const cardedIds = new Set(cardItems.filter(Boolean).map((item) => item.id));
    const items = dialogState.basketItems || [];
    const carded = items.filter((item) => cardedIds.has(item.id));
    dialogState.basketItems = items.filter((item) => !cardedIds.has(item.id));
    return carded;
  }

  function focusInvalidAddVocabField(field) {
    if (!addVocabDialogState().open || !(field instanceof HTMLElement)) {
      return;
    }
    if (field === addVocabMeaningInput && addVocabDialogState().previewMode) {
      addVocabDialogState().previewMode = false;
      renderAddVocabDialog();
    }
    field.focus();
  }

  async function submitAddVocabCard() {
    const dialogState = addVocabDialogState();
    if (dialogState.pending) {
      return;
    }
    if (vocabBackendBlocked()) {
      setAddVocabStatus(vocabBackendUnavailableMessage(), { error: true });
      renderAddVocabJob();
      return;
    }

    const words = parseManualVocabWords(addVocabWordInput?.value);
    let draftMarkdown = normalizePracticeLineNote(addVocabMeaningInput?.value || "");
    if (!words.length) {
      setAddVocabStatus("Enter at least one German word.", { error: true });
      renderAddVocabJob();
      focusInvalidAddVocabField(addVocabWordInput);
      return;
    }
    if (!draftMarkdown) {
      setAddVocabStatus("Add a meaning or translation.", { error: true });
      renderAddVocabJob();
      focusInvalidAddVocabField(addVocabMeaningInput);
      return;
    }
    if (!api || typeof api.saveVocabCard !== "function") {
      setAddVocabStatus("Vocabulary cards cannot be saved right now.", { error: true });
      renderAddVocabJob();
      return;
    }

    if (addVocabEnglish()) {
      // A pasted answer to the copied English prompt: fill in its German
      // words first, so the learner sees what will be saved.
      const germanCards = germanCardsFromEnglishAnswer(draftMarkdown, words.join(", "));
      if (!germanCards.length) {
        setAddVocabStatus(
          "Generate the meaning with AI so it can fill in the German word, or switch the word to DE.",
          { error: true },
        );
        renderAddVocabJob();
        return;
      }
      const ownSentence = addVocabSentenceValue(words);
      if (germanCards.length === 1 && ownSentence && !germanExampleForEnglishCard(germanCards[0], ownSentence)) {
        setAddVocabStatus(
          "This answer has no German example sentence. Paste one that has, or generate the meaning with AI.",
          { error: true },
        );
        renderAddVocabJob();
        focusInvalidAddVocabField(addVocabMeaningInput);
        return;
      }
      setAddVocabStatus(applyGermanCardsFromEnglish(germanCards, {
        fromAi: draftMarkdown === dialogState.aiDraft,
      }));
      renderAddVocabJob();
      focusAddVocabWordInput();
      return;
    }

    // A pasted answer that translated the learner's sentence: fill in the
    // German sentence first, so the learner sees what will be saved.
    // A line that only repeats the sentence is dropped.
    const ownSentence = addVocabSentenceValue(words);
    const pastedTranslation = words.length === 1 && ownSentence ? germanSentenceFromMeaning(draftMarkdown) : null;
    if (pastedTranslation && pastedTranslation.markdown !== draftMarkdown) {
      addVocabMeaningInput.value = pastedTranslation.markdown;
      draftMarkdown = pastedTranslation.markdown;
      if (pastedTranslation.sentence && !sameSentence(pastedTranslation.sentence, ownSentence)
        && addVocabSentenceInput instanceof HTMLElement) {
        addVocabSentenceInput.value = pastedTranslation.sentence;
        dialogState.aiDraft = "";
        dialogState.aiRequest = "";
        dialogState.sentenceConflictConfirmed = false;
        setAddVocabStatus("Your sentence was translated into German. Check it, then save.");
        renderAddVocabJob();
        focusAddVocabAction(addVocabSentenceInput);
        return;
      }
    }

    const sentence = addVocabSentenceValue(words);
    const parsedCards = manualVocabCardsFromMarkdown(draftMarkdown, words.join(", "));
    if (parsedCards.length !== words.length) {
      const fromAi = draftMarkdown === dialogState.aiDraft;
      if (fromAi) {
        setAddVocabStatus(addVocabIncompleteAnswerMessage(words), { failed: true });
      } else {
        setAddVocabStatus(words.length > 1
          ? "Paste one complete AI card section for each German word."
          : "Add a meaning or translation.", { error: true });
      }
      renderAddVocabJob();
      focusInvalidAddVocabField(addVocabMeaningInput);
      return;
    }
    if (words.length === 1 && isEnglishSentence(sentence, sentenceTranslationFromMeaning(parsedCards[0].meaningMarkdown))) {
      setAddVocabStatus("Write the sentence in German, or use Ask AI to translate it.", { error: true });
      renderAddVocabJob();
      focusInvalidAddVocabField(addVocabSentenceInput);
      return;
    }
    const saveLabel = addVocabSaveLabel(words.length);
    if (
      addVocabMeaningFromAi()
      && dialogState.aiRequest !== addVocabRequestKey(words, sentence)
      && !dialogState.sentenceConflictConfirmed
    ) {
      dialogState.sentenceConflictConfirmed = true;
      setAddVocabStatus([
        "The word or sentence changed after this meaning was generated.",
        `Generate it again, or press ${saveLabel} again to save it anyway.`,
      ].join(" "));
      renderAddVocabJob();
      return;
    }
    const pastedSentence = normalizeVocabSentence(parsedCards[0]?.exampleSentence);
    // The AI was given the sentence; only a pasted meaning can explain another one.
    // Either way the card is saved with the user's sentence (see below).
    if (
      sentence
      && pastedSentence
      && !addVocabMeaningFromAi()
      && pastedSentence.toLocaleLowerCase() !== sentence.toLocaleLowerCase()
      && !dialogState.sentenceConflictConfirmed
    ) {
      dialogState.sentenceConflictConfirmed = true;
      setAddVocabStatus([
        "The meaning explains a different example sentence.",
        `Copy the prompt again to explain your sentence, or press ${saveLabel} again to save it anyway.`,
      ].join(" "));
      renderAddVocabJob();
      return;
    }
    // Each card's basket item: by its word, else (with several words, as in the
    // copied prompt) the item of the word in its place.
    const wordItems = words.length > 1 ? basketItemsFor(words) : [];
    const cardItems = parsedCards.map((card, index) => (
      basketItemForWord(card.word) || wordItems[index] || null
    ));
    // A sentence the user wrote or heard (the field, or a basket word's saved
    // sentence) wins over one the AI made up.
    const cards = parsedCards.map((card, index) => {
      const ownSentence = sentence || (words.length > 1 ? cardItems[index]?.sentence || "" : "");
      return ownSentence ? { ...card, exampleSentence: ownSentence } : card;
    });

    addVocabStep += 1;
    endAddVocabCloseGrace();
    dialogState.pending = true;
    dialogState.jobFailed = false;
    setAddVocabStatus("");
    renderAddVocabJob();

    const priorSavedEntryCount = Math.max(0, Number(dialogState.batchSavedEntryCount) || 0);
    const batchTotalEntries = Math.max(
      cards.length,
      Number(dialogState.batchTotalEntries) || 0,
    );
    const savedCardKeys = new Set(
      Array.isArray(dialogState.batchSavedKeys) ? dialogState.batchSavedKeys : [],
    );
    const payloads = [];
    try {
      for (const card of cards) {
        payloads.push(await api.saveVocabCard({
          word: card.word,
          surface_word: card.word,
          context: card.exampleSentence,
          context_hidden: !card.exampleSentence,
          source_title: "",
          meaning_markdown: card.meaningMarkdown,
        }));
      }
    } catch (error) {
      dialogState.pending = false;
      startAddVocabCloseGrace();
      const errorMessage = error?.message || "Could not create vocabulary card.";
      if (payloads.length) {
        addSavedVocabCardIdentities(savedCardKeys, payloads, priorSavedEntryCount);
        for (const payload of payloads) {
          onCardSaved(payload?.card, payload?.summary);
        }
        const remainingCards = cards.slice(payloads.length);
        const savedEntryCount = priorSavedEntryCount + payloads.length;
        removeCardedBasketItems(takeCardedBasketItems(cardItems.slice(0, payloads.length)));
        // The retry may be down to one word, where only exact matches count: give the
        // remaining items the words their cards use (in the dialog only, not the basket).
        const retryWords = new Map();
        cardItems.slice(payloads.length).forEach((item, index) => {
          if (item) {
            retryWords.set(item.id, remainingCards[index].word);
          }
        });
        dialogState.basketItems = (dialogState.basketItems || []).map((item) => (
          retryWords.has(item.id) ? { ...item, word: retryWords.get(item.id) } : item
        ));
        if (addVocabWordInput instanceof HTMLElement) {
          addVocabWordInput.value = remainingCards.map((card) => card.word).join(", ");
        }
        if (addVocabMeaningInput instanceof HTMLElement) {
          addVocabMeaningInput.value = manualVocabDraftFromCards(remainingCards);
          // The rest of an AI answer is still the AI's.
          if (draftMarkdown === dialogState.aiDraft) {
            dialogState.aiDraft = normalizePracticeLineNote(addVocabMeaningInput.value);
          }
        }
        state.vocabDeck.needsRefresh = true;
        dialogState.batchTotalEntries = batchTotalEntries;
        dialogState.batchSavedEntryCount = savedEntryCount;
        dialogState.batchSavedKeys = Array.from(savedCardKeys);
        dialogState.statusRetryNote = addVocabRetryRemainingMessage(remainingCards.length);
        setAddVocabStatus([
          `Saved ${savedEntryCount} of ${batchTotalEntries} entries.`,
          errorMessage,
          dialogState.statusRetryNote,
        ].join(" "), { failed: true });
        renderAddVocabJob();
        // Rendering put the remaining word's own sentence back.
        if (dialogState.aiRequest) {
          const remainingWords = remainingCards.map((card) => card.word);
          dialogState.aiRequest = addVocabRequestKey(remainingWords, addVocabSentenceValue(remainingWords));
        }
        void loadDeck({ silent: true });
        return;
      }
      setAddVocabStatus(errorMessage, { failed: true });
      renderAddVocabJob();
      return;
    }

    dialogState.pending = false;
    addSavedVocabCardIdentities(savedCardKeys, payloads, priorSavedEntryCount);
    playEffect("save");
    const completedEntryCount = priorSavedEntryCount + payloads.length;
    for (const payload of payloads) {
      onCardSaved(payload?.card, payload?.summary);
    }
    const cardedBasketItems = takeCardedBasketItems(cardItems);
    state.vocabDeck.needsRefresh = true;
    closeAddVocabDialog({ restoreFocus: true, force: true });
    setStatus(manualVocabBatchSuccessMessage(
      completedEntryCount,
      savedCardKeys.size,
      words,
    ));
    render();
    removeCardedBasketItems(cardedBasketItems);
    void loadDeck({ silent: true });
  }

  function renderDeleteVocabDialog() {
    const dialogState = deleteVocabDialogState();
    const word = String(dialogState.word || "").trim();

    if (deleteVocabDialogTitle instanceof HTMLElement) {
      deleteVocabDialogTitle.textContent = word
        ? `Delete "${word}"?`
        : "Delete this vocabulary card?";
    }
    if (deleteVocabDialogText instanceof HTMLElement) {
      deleteVocabDialogText.textContent = word
        ? `This will permanently remove "${word}" from your vocabulary deck.`
        : "This will permanently remove the vocabulary card from your deck.";
    }
    if (deleteVocabDialogStatus instanceof HTMLElement) {
      const status = String(dialogState.status || "").trim();
      deleteVocabDialogStatus.textContent = status;
      deleteVocabDialogStatus.hidden = !status;
    }
    if (cancelDeleteVocabButton instanceof HTMLButtonElement) {
      cancelDeleteVocabButton.disabled = dialogState.pending;
    }
    if (confirmDeleteVocabButton instanceof HTMLButtonElement) {
      confirmDeleteVocabButton.disabled = dialogState.pending || !dialogState.key;
      confirmDeleteVocabButton.classList.toggle("button-loading", dialogState.pending);
      confirmDeleteVocabButton.textContent = dialogState.pending ? "Deleting" : "Delete";
    }
  }

  function focusDeleteVocabDialogPrimaryAction() {
    windowRef.requestAnimationFrame(() => {
      if (cancelDeleteVocabButton instanceof HTMLButtonElement && !cancelDeleteVocabButton.disabled) {
        cancelDeleteVocabButton.focus();
      }
    });
  }

  function closeDeleteVocabDialog({ restoreFocus = true } = {}) {
    const dialogState = deleteVocabDialogState();
    const returnFocusTarget = restoreFocus ? dialogState.returnFocus : null;
    dialogState.open = false;
    dialogState.pending = false;
    dialogState.key = "";
    dialogState.word = "";
    dialogState.status = "";
    dialogState.returnFocus = null;
    renderDeleteVocabDialog();

    if (supportsDeleteVocabDialogElement() && deleteVocabDialog.open) {
      deleteVocabDialog.close();
    }

    if (!(returnFocusTarget instanceof HTMLElement)) {
      return;
    }

    windowRef.requestAnimationFrame(() => {
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden) {
        return;
      }
      if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function closeVocabCardDialog({ restoreFocus = true } = {}) {
    const dialogState = vocabCardDetailDialogState();
    const returnFocusKey = restoreFocus ? String(dialogState.key || "").trim() : "";
    const fallbackFocusTarget = restoreFocus ? dialogState.returnFocus : null;
    dialogState.open = false;
    dialogState.key = "";
    dialogState.returnFocus = null;
    dialogState.audioError = "";
    resetReviewAudioState();

    if (supportsVocabCardDialogElement() && vocabCardDialog.open) {
      vocabCardDialog.close();
    }

    deckRenderer.renderVocabCardDialog();

    windowRef.requestAnimationFrame(() => {
      const rebuiltFocusTarget = returnFocusKey && vocabCardList instanceof HTMLElement
        ? Array.from(vocabCardList.querySelectorAll("[data-vocab-card-key]"))
          .find((element) => element instanceof HTMLElement && element.dataset.vocabCardKey === returnFocusKey)
        : null;
      const returnFocusTarget = rebuiltFocusTarget
        || (fallbackFocusTarget instanceof HTMLElement && root.contains(fallbackFocusTarget) ? fallbackFocusTarget : null)
        || (vocabSearchInput instanceof HTMLElement ? vocabSearchInput : null);
      if (!(returnFocusTarget instanceof HTMLElement)) {
        return;
      }
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden) {
        return;
      }
      if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function openVocabCardDialog(cardElement) {
    const key = String(cardElement?.dataset?.vocabCardKey || "").trim();
    if (!key || vocabBackendBlocked()) {
      return;
    }

    const dialogState = vocabCardDetailDialogState();
    resetReviewAudioState();
    dialogState.open = true;
    dialogState.key = key;
    dialogState.returnFocus = cardElement instanceof HTMLElement ? cardElement : vocabSearchInput;
    dialogState.audioError = "";
    // Not render(): rebuilding a long list behind the dialog delays it.
    deckRenderer.renderVocabCardDialog();

    if (!supportsVocabCardDialogElement()) {
      return;
    }

    if (!vocabCardDialog.open) {
      vocabCardDialog.showModal();
    }
    windowRef.requestAnimationFrame(() => {
      if (vocabCardAudioButton instanceof HTMLButtonElement && !vocabCardAudioButton.hidden) {
        vocabCardAudioButton.focus();
      }
    });
    autoplayVocabCardSentenceAudio();
  }

  function autoplayVocabCardSentenceAudio() {
    clearReviewAudioAutoplayTimer();
    const dialogState = vocabCardDetailDialogState();
    if (!dialogState.open || !dialogState.autoplayEnabled || vocabBackendBlocked()) {
      return;
    }
    const card = state.vocabDeck.cards.find((item) => item.key === dialogState.key)
      || state.vocabDeck.review.cards.find((item) => item.key === dialogState.key);
    const text = vocabCardSentenceText(card);
    if (!text) {
      return;
    }
    const audio = reviewAudioState();
    if ((audio.loading || audio.playing) && audio.text === text && audio.detailCardKey === dialogState.key) {
      return;
    }
    const cardKey = dialogState.key;
    const setTimeoutFn = typeof windowRef.setTimeout === "function"
      ? windowRef.setTimeout.bind(windowRef)
      : globalThis.setTimeout;
    reviewAudioAutoplayTimer = setTimeoutFn(() => {
      reviewAudioAutoplayTimer = null;
      const currentDialog = vocabCardDetailDialogState();
      if (!currentDialog.open || !currentDialog.autoplayEnabled || currentDialog.key !== cardKey) {
        return;
      }
      const currentAudio = reviewAudioState();
      if ((currentAudio.loading || currentAudio.playing) && currentAudio.text === text && currentAudio.detailCardKey === cardKey) {
        return;
      }
      void playReviewSentenceAudio(text, { autoplay: true, detailCardKey: cardKey });
    }, VOCAB_CARD_AUDIO_AUTOPLAY_DELAY_MS);
  }

  function openDeleteVocabDialog(button) {
    const key = String(button?.dataset?.vocabDeleteKey || "").trim();
    if (!key || vocabBackendBlocked()) {
      return;
    }

    const matchingCard = state.vocabDeck.cards.find((card) => card.key === key);
    const word = matchingCard?.word || matchingCard?.surface_word || button.dataset.vocabDeleteWord || "";
    const dialogState = deleteVocabDialogState();
    if (dialogState.pending) {
      return;
    }

    dialogState.open = true;
    dialogState.pending = false;
    dialogState.key = key;
    dialogState.word = word;
    dialogState.status = "";
    dialogState.returnFocus = button instanceof HTMLElement ? button : vocabSearchInput;

    if (!supportsDeleteVocabDialogElement()) {
      const confirmed = windowRef.confirm(
        word
          ? `Delete "${word}" from your vocabulary deck?`
          : "Delete this vocabulary card from your deck?",
      );
      if (!confirmed) {
        closeDeleteVocabDialog();
        return;
      }
      void confirmDeleteVocabCard();
      return;
    }

    renderDeleteVocabDialog();

    if (!deleteVocabDialog.open) {
      deleteVocabDialog.showModal();
    }
    focusDeleteVocabDialogPrimaryAction();
  }

  async function confirmDeleteVocabCard() {
    const dialogState = deleteVocabDialogState();
    const key = String(dialogState.key || "").trim();
    if (!key || dialogState.pending) {
      return;
    }

    const deletedWord = String(dialogState.word || "").trim() || "Vocabulary card";
    dialogState.pending = true;
    dialogState.status = "";
    renderDeleteVocabDialog();
    render();

    let payload;
    try {
      payload = await api.deleteVocabCard(key);
    } catch (error) {
      dialogState.pending = false;
      dialogState.status = error?.message || String(error);
      renderDeleteVocabDialog();
      render();
      return;
    }

    const deck = state.vocabDeck;
    const deletedCard = deck.cards.find((card) => card.key === key)
      || deck.review.cards.find((card) => card.key === key)
      || payload.card
      || null;

    setDeckSummary(payload.summary);
    deck.cards = deck.summary.total ? deck.cards.filter((card) => card.key !== key) : [];
    deck.review.cards = deck.summary.total ? deck.review.cards.filter((card) => card.key !== key) : [];
    if (deck.review.currentIndex >= deck.review.cards.length) {
      deck.review.currentIndex = Math.max(0, deck.review.cards.length - 1);
    }
    onCardDeleted(deletedCard || { key, word: deletedWord });

    closeDeleteVocabDialog({ restoreFocus: false });
    if (!deck.summary.total) return render();

    // Another tab may have changed the remaining cards. Only show local rows that fit the count.
    const count = deck.bucket === "all" ? deck.summary.total : deck.summary[deck.bucket];
    const keepRows = deck.query ? deck.cards.length <= count : deck.cards.length === count;
    if (keepRows) render();
    deck.needsRefresh = true;
    return loadDeck({ silent: true, keepRows });
  }

  // Browsing and review share counts. A successful write also supersedes
  // any reads that started before the write finished.
  function setDeckSummary(summary, requestId = ++state.vocabDeck.requestId) {
    if (requestId < latestSummaryId) return false;
    latestSummaryId = requestId;
    const normalizedSummary = normalizeVocabSummary(summary);
    state.vocabDeck.summary = normalizedSummary;
    state.vocabDeck.summaryDay = normalizedSummary.counted_on;
    return true;
  }

  async function loadDeck({ silent = false, force = false, summaryOnly = false, keepRows = false } = {}) {
    if (vocabBackendBlocked()) {
      state.vocabDeck.loading = false;
      state.vocabDeck.error = "";
      state.vocabDeck.cards = [];
      if (!silent) {
        setStatus(vocabBackendUnavailableMessage(), "error");
      }
      render();
      return;
    }

    const { query, bucket } = state.vocabDeck;
    if (!force && pendingDeck && pendingDeck.id > latestSummaryId
        && (summaryOnly || (!pendingDeck.summaryOnly && pendingDeck.query === query && pendingDeck.bucket === bucket))) {
      if (!silent) pendingDeck.silent = false;
      render();
      return pendingDeck.promise;
    }

    const request = { id: ++state.vocabDeck.requestId, query, bucket, silent, summaryOnly };
    pendingDeck = request;
    try {
      request.promise = fetchDeck(request, keepRows);
      return await request.promise;
    } finally {
      if (pendingDeck === request) pendingDeck = null;
    }
  }

  async function fetchDeck(request, keepRows) {
    if (request.summaryOnly) state.vocabDeck.needsRefresh = true;
    state.vocabDeck.loading = true;
    state.vocabDeck.error = "";
    if (!request.silent && !deckStatus.fromAddVocab) {
      setStatus("Loading saved vocabulary…");
    }
    const statusAtStart = deckStatus;
    if (!keepRows) render();

    try {
      const payload = await api.getVocabDeck({
        query: request.query,
        bucket: request.bucket,
        reviewDelays: false,
        summaryOnly: request.summaryOnly,
      });
      if (pendingDeck !== request) return;
      if (!setDeckSummary(payload.summary, request.id)) {
        // A newer review result also makes the old rows' due labels unreliable.
        return loadDeck({ silent: request.silent, summaryOnly: request.summaryOnly });
      }

      if (!request.summaryOnly) {
        state.vocabDeck.cards = Array.isArray(payload.cards)
          ? payload.cards.map((card) => normalizeSavedVocabCard(card))
          : [];
        browseUpdatedAt = payload.updated_at;
      }
      state.vocabDeck.error = "";
      state.vocabDeck.loading = false;
      // An earlier read can finish after Start review has deferred a new search.
      state.vocabDeck.needsRefresh = request.summaryOnly || request.query !== state.vocabDeck.query
        || request.bucket !== state.vocabDeck.bucket;
      if (
        deckStatus === statusAtStart
        && !deckStatus.fromAddVocab
        && !state.vocabDeck.review.loading
        && !state.vocabDeck.review.error
      ) {
        setStatus("");
      }
    } catch (error) {
      if (pendingDeck !== request) return;
      state.vocabDeck.loading = false;
      state.vocabDeck.error = error?.message || "Could not load saved cards.";
      if (!request.silent) {
        setStatus(state.vocabDeck.error, "error");
      }
    }

    render();
  }

  function refreshIfDue(now = new Date()) {
    deckRenderer.renderNextDue?.(now.getTime());
    const deck = state.vocabDeck;
    if (!deck.summaryDay || deck.loading || deck.review.loading || vocabBackendBlocked()) {
      return;
    }
    if (deck.summaryDay !== vocabLocalDayKey(now) || Date.parse(deck.summary.next_due_at) <= now.getTime()) {
      // Start review fetches its own queue. A clock tick must leave the current session alone.
      return loadDeck({ silent: true, summaryOnly: refs.vocabTabPanel?.hidden === true });
    }
    if (!refs.vocabTabPanel?.hidden) deckRenderer.renderDueLabels?.();
  }

  async function loadReviewQueue({ silent = false } = {}) {
    clearSearchDebounce();
    state.vocabDeck.review.lastRating = null;
    resetReviewAudioState();
    if (vocabBackendBlocked()) {
      state.vocabDeck.review.loading = false;
      state.vocabDeck.review.error = "";
      state.vocabDeck.review.cards = [];
      state.vocabDeck.review.currentIndex = 0;
      state.vocabDeck.review.revealed = false;
      state.vocabDeck.review.ratings = [];
      state.vocabDeck.review.sessionTotal = 0;
      if (!silent) {
        setStatus(vocabBackendUnavailableMessage(), "error");
      }
      render();
      return;
    }

    const requestId = ++state.vocabDeck.review.requestId;
    const summaryId = ++state.vocabDeck.requestId;
    const statusAtStart = deckStatus;
    state.vocabDeck.review.loading = true;
    state.vocabDeck.review.error = "";
    render();

    try {
      const payload = await api.getVocabReview({ limit: "all" });
      if (requestId !== state.vocabDeck.review.requestId) {
        return;
      }

      const previous = state.vocabDeck.summary;
      if (!setDeckSummary(payload.summary, summaryId)) {
        return loadReviewQueue({ silent });
      }
      // Another tab can change which cards are due without changing the count.
      if (browseUpdatedAt !== payload.updated_at || previous.due !== state.vocabDeck.summary.due
          || previous.total !== state.vocabDeck.summary.total) {
        state.vocabDeck.needsRefresh = true;
      }
      const reviewCards = Array.isArray(payload.cards)
        ? payload.cards.map((card) => normalizeSavedVocabCard(card))
        : [];
      state.vocabDeck.review.cards = reviewCards;
      state.vocabDeck.review.currentIndex = 0;
      state.vocabDeck.review.revealed = false;
      state.vocabDeck.review.ratings = [];
      state.vocabDeck.review.sessionTotal = reviewCards.length;
      state.vocabDeck.review.error = "";
      state.vocabDeck.review.loading = false;
      if (!state.vocabDeck.loading && deckStatus === statusAtStart && !deckStatus.fromAddVocab) {
        setStatus("");
      }
      if (state.vocabDeck.review.active && !state.vocabDeck.review.cards.length) {
        return endReviewSession({ cancelPending: false });
      }
    } catch (error) {
      if (requestId !== state.vocabDeck.review.requestId) {
        return;
      }
      state.vocabDeck.review.loading = false;
      state.vocabDeck.review.error = error?.message || "Could not load review cards.";
      if (!silent) {
        setStatus(state.vocabDeck.review.error, "error");
      }
    }

    render();
    maybeAutoPlayReviewSentenceAudio();
  }

  async function refreshData({ silent = false } = {}) {
    if (vocabBackendBlocked()) {
      if (!silent) {
        setStatus(vocabBackendUnavailableMessage(), "error");
      }
      state.vocabDeck.needsRefresh = true;
      render();
      return;
    }

    // Returning to Vocab must not let a deferred search restart the pending queue.
    if (state.vocabDeck.review.active && state.vocabDeck.review.loading) return;
    return loadDeck({ silent });
  }

  async function playReviewSentenceAudio(sentenceText, { autoplay = false, detailCardKey = "" } = {}) {
    if (!autoplay) {
      clearReviewAudioAutoplayTimer();
    }

    const text = String(sentenceText || "").trim();
    if (!text) {
      return;
    }
    const dialogState = vocabCardDetailDialogState();
    const card = detailCardKey
      ? state.vocabDeck.cards.find((item) => item.key === detailCardKey)
        || state.vocabDeck.review.cards.find((item) => item.key === detailCardKey)
      : currentReviewCard();
    // Autoplay is for the card's front; a click also replays it after reveal.
    if (!card || (detailCardKey
      ? !dialogState.open || dialogState.key !== detailCardKey
      : autoplay && state.vocabDeck.review.revealed)) {
      return;
    }
    const cardKey = String(card.key || "").trim();
    const showError = (message) => {
      if (detailCardKey) {
        dialogState.audioError = message;
      }
      setStatus(message, "error");
      renderSentenceAudio();
    };
    if (vocabBackendBlocked()) {
      showError(vocabBackendUnavailableMessage());
      return;
    }
    if (!api || typeof api.getVocabReviewAudio !== "function") {
      showError("Sentence audio is unavailable.");
      return;
    }

    const audioState = reviewAudioState();
    if (audioState.playing && audioState.text === text && String(audioState.detailCardKey || "") === detailCardKey) {
      stopReviewSentenceAudio();
      return;
    }
    if (audioState.loading && audioState.text === text) {
      return;
    }

    revokeReviewAudioUrl();
    const requestId = nextReviewAudioRequestId(audioState);
    audioState.loading = true;
    audioState.playing = false;
    audioState.text = text;
    audioState.detailCardKey = detailCardKey;
    dialogState.audioError = "";
    renderSentenceAudio();

    let audioUrl = "";
    let audio = null;
    const requestIsCurrent = () => reviewAudioRequestIsCurrent(audioState, requestId, text, cardKey, detailCardKey);

    try {
      const openaiVoice = vocabCardOpenAiVoice();
      const localVoice = vocabCardLocalVoice();
      const blob = await api.getVocabReviewAudio({
        text,
        ...(openaiVoice && { openai_voice: openaiVoice }),
        ...(localVoice && { voice: localVoice }),
      });
      if (!requestIsCurrent()) {
        return;
      }
      const URLApi = windowRef.URL || globalThis.URL;
      if (!URLApi || typeof URLApi.createObjectURL !== "function") {
        throw new Error("Sentence audio playback is unavailable.");
      }
      audioUrl = URLApi.createObjectURL(blob);
      audioState.objectUrl = audioUrl;

      const AudioClass = windowRef.Audio || globalThis.Audio;
      if (typeof AudioClass !== "function") {
        throw new Error("Sentence audio playback is unavailable.");
      }
      audio = new AudioClass(audioUrl);
      audio.playbackRate = 0.8;
      audioState.element = audio;
      if (typeof audio.addEventListener === "function") {
        audio.addEventListener("ended", () => {
          if (audioState.objectUrl === audioUrl && audioState.element === audio) {
            revokeReviewAudioUrl();
            audioState.loading = false;
            audioState.playing = false;
            audioState.text = "";
            renderSentenceAudio();
          }
        }, { once: true });
      }
      if (typeof audio.play === "function") {
        await audio.play();
      }
      if (!requestIsCurrent() || audioState.objectUrl !== audioUrl || audioState.element !== audio) {
        if (typeof audio.pause === "function") {
          audio.pause();
        }
        if (audioState.objectUrl === audioUrl && audioState.element === audio) {
          revokeReviewAudioUrl();
          audioState.loading = false;
          audioState.playing = false;
          audioState.text = "";
          renderSentenceAudio();
        }
        return;
      }
      audioState.loading = false;
      audioState.playing = true;
      audioState.text = text;
      if (!deckStatus.fromAddVocab) setStatus("");
      renderSentenceAudio();
    } catch (error) {
      if (!requestIsCurrent()) {
        if (audioUrl && audioState.objectUrl === audioUrl && audioState.element === audio) {
          revokeReviewAudioUrl();
          audioState.loading = false;
          audioState.playing = false;
          audioState.text = "";
          renderSentenceAudio();
        }
        return;
      }
      revokeReviewAudioUrl();
      audioState.loading = false;
      audioState.playing = false;
      audioState.text = "";
      showError(error?.message || "Could not play sentence audio.");
    }
  }

  async function submitReview(rating) {
    const review = state.vocabDeck.review;
    const card = currentReviewCard();
    const undo = rating === "undo";
    if (!review.active || review.loading || (undo ? !review.lastRating : !card)) {
      return;
    }

    if (vocabBackendBlocked()) {
      setStatus(vocabBackendUnavailableMessage(), "error");
      render();
      return;
    }

    const requestId = ++review.requestId;
    const summaryId = ++state.vocabDeck.requestId;
    const isCurrent = () => state.vocabDeck.review === review && review.requestId === requestId && review.active;
    review.loading = true;
    render();

    try {
      const payload = await api.submitVocabReview(undo ? review.lastRating : {
        card_key: card.key, rating, expected_updated_at: card.updated_at,
      });
      if (!isCurrent()) {
        if (state.vocabDeck.review.active) return;
        // Keep the confirmed counts after Exit unless a newer result arrived.
        setDeckSummary(payload.summary, summaryId);
        state.vocabDeck.needsRefresh = true;
        return loadDeck({ silent: true, force: true });
      }
      review.loading = false;
      if (currentReviewCard() !== card) {
        render();
        return;
      }
      setDeckSummary(payload.summary);
      if (undo) {
        review.lastRating = null;
        review.ratings.pop();
        review.cards.splice(review.currentIndex, 0, normalizeSavedVocabCard(payload.card));
      } else {
        review.lastRating = payload.undo_token ? { card_key: card.key, undo_token: payload.undo_token } : null;
        review.ratings.push(rating);
        review.cards.splice(review.currentIndex, 1);
        playEffect(rating);
        if (!review.cards.length && state.activeTab === "vocab") onReviewComplete();
        review.currentIndex = Math.min(review.currentIndex, Math.max(0, review.cards.length - 1));
      }
      review.revealed = undo;
      resetReviewAudioState();
      review.error = "";
      // The rating response has current counts. Refresh browse rows once on exit.
      state.vocabDeck.needsRefresh = true;
      if (!deckStatus.fromAddVocab) setStatus("");
    } catch (error) {
      if (!isCurrent()) {
        return;
      }
      review.loading = false;
      if (error?.status === 409) {
        state.vocabDeck.needsRefresh = true;
        const refresh = endReviewSession();
        setStatus(error.message, "error");
        return refresh;
      }
      setStatus(error?.message || (undo ? "Could not undo rating." : "Could not save review rating."), "error");
    }

    if (!isCurrent()) return;
    render();
    if (undo && review.revealed && state.activeTab === "vocab") vocabRatingButtons?.focus();
    maybeAutoPlayReviewSentenceAudio();
  }

  function clearSearchDebounce() {
    if (searchDebounceTimer) {
      windowRef.clearTimeout(searchDebounceTimer);
      searchDebounceTimer = null;
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;
    vocabCardDetailDialogState().autoplayEnabled = storedBooleanPreference(VOCAB_CARD_AUDIO_AUTOPLAY_STORAGE_KEY, false);

    vocabStartReviewButton.addEventListener("click", async () => {
      state.vocabDeck.review.active = true;
      state.vocabDeck.review.revealed = false;
      await loadReviewQueue({ silent: false });
    });

    if (vocabAddButton instanceof HTMLButtonElement) {
      vocabAddButton.addEventListener("click", () => {
        openAddVocabDialog();
      });
    }

    vocabEmptyAddButton?.addEventListener("click", () => {
      openAddVocabDialog();
    });

    vocabClearFiltersButton?.addEventListener("click", () => {
      clearSearchDebounce();
      vocabSearchInput.value = state.vocabDeck.query = "";
      state.vocabDeck.bucket = "all";
      state.vocabDeck.needsRefresh = true;
      vocabSearchInput.focus();
      void loadDeck({ silent: true });
    });

    vocabRevealButton.addEventListener("click", () => {
      if (!currentReviewCard()) {
        return;
      }
      state.vocabDeck.review.revealed = true;
      resetReviewAudioState();
      render();
      // The reveal button hides itself, so keep the keyboard on the ratings.
      // Focus the row, not a button: a held or repeated Space or Enter would
      // otherwise press that button and rate the card unread.
      vocabRatingButtons?.focus();
    });

    vocabUndoButton?.addEventListener("click", () => {
      const review = state.vocabDeck.review;
      if (review.loading || !review.active) return;
      if (!review.revealed) return submitReview("undo");
      review.revealed = false;
      resetReviewAudioState();
      render();
      vocabRevealButton.focus();
      maybeAutoPlayReviewSentenceAudio();
    });

    vocabEndReviewButton.addEventListener("click", () => {
      endReviewSession({ cancelPending: true });
    });

    vocabReviewCardContent?.addEventListener?.("click", (event) => {
      const replay = event.target?.closest?.(".vocab-review-replay-button");
      if (!(replay instanceof HTMLButtonElement)) {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      void playReviewSentenceAudio(replay.dataset.vocabReviewAudioText || "");
    });

    if (vocabReviewAudioButton instanceof HTMLButtonElement) {
      vocabReviewAudioButton.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        void playReviewSentenceAudio(vocabReviewAudioButton.dataset.vocabReviewAudioText || "");
      });
    }

    if (vocabCardAudioButton instanceof HTMLButtonElement) {
      vocabCardAudioButton.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        void playReviewSentenceAudio(vocabCardAudioButton.dataset.vocabReviewAudioText || "", {
          detailCardKey: vocabCardAudioButton.dataset.vocabCardAudioKey || "",
        });
      });
    }

    if (vocabCardAutoplayButton instanceof HTMLButtonElement) {
      vocabCardAutoplayButton.addEventListener("click", (event) => {
        event.preventDefault();
        event.stopPropagation();
        const dialogState = vocabCardDetailDialogState();
        dialogState.autoplayEnabled = !dialogState.autoplayEnabled;
        persistBooleanPreference(VOCAB_CARD_AUDIO_AUTOPLAY_STORAGE_KEY, dialogState.autoplayEnabled);
        if (!dialogState.autoplayEnabled && dialogState.open && reviewAudioState().detailCardKey === dialogState.key) {
          stopReviewSentenceAudio({ renderAfter: false });
        }
        deckRenderer.renderVocabCardDialog();
        autoplayVocabCardSentenceAudio();
      });
    }

    if (vocabCardList instanceof HTMLElement) {
      vocabCardList.addEventListener("click", (event) => {
        const deleteButton = event.target?.closest?.("[data-vocab-delete-key]");
        if (deleteButton instanceof HTMLButtonElement) {
          event.preventDefault();
          event.stopPropagation();
          openDeleteVocabDialog(deleteButton);
          return;
        }

        const cardElement = event.target?.closest?.("[data-vocab-card-key]");
        if (!(cardElement instanceof HTMLElement)) {
          return;
        }
        event.preventDefault();
        openVocabCardDialog(cardElement);
      });
    }

    for (const button of vocabRatingButtonList) {
      button.addEventListener("click", async () => {
        const rating = button.dataset.vocabRating;
        if (!rating) {
          return;
        }
        animateFeedback(button, [{ scale: "0.96" }, { scale: "1" }], 110);
        await submitReview(rating);
      });
    }

    vocabSearchInput.addEventListener("input", () => {
      state.vocabDeck.query = vocabSearchInput.value.trim();
      state.vocabDeck.needsRefresh = true;
      clearSearchDebounce();
      searchDebounceTimer = windowRef.setTimeout(() => {
        searchDebounceTimer = null;
        void loadDeck({ silent: true });
      }, 180);
    });

    if (vocabSearchClearButton instanceof HTMLButtonElement) {
      vocabSearchClearButton.addEventListener("click", () => {
        vocabSearchInput.value = "";
        vocabSearchInput.dispatchEvent(new Event("input", { bubbles: true }));
        vocabSearchInput.focus();
      });
    }

    for (const button of vocabFilterButtons) {
      button.addEventListener("click", async () => {
        const nextBucket = button.dataset.vocabBucket;
        if (!nextBucket || nextBucket === state.vocabDeck.bucket) {
          return;
        }
        state.vocabDeck.bucket = nextBucket;
        state.vocabDeck.needsRefresh = true;
        syncFilterUi();
        await loadDeck({ silent: true });
      });
    }

    if (cancelDeleteVocabButton instanceof HTMLButtonElement) {
      cancelDeleteVocabButton.addEventListener("click", () => {
        closeDeleteVocabDialog();
      });
    }

    if (confirmDeleteVocabButton instanceof HTMLButtonElement) {
      confirmDeleteVocabButton.addEventListener("click", async () => {
        await confirmDeleteVocabCard();
      });
    }

    if (addVocabForm instanceof HTMLElement) {
      addVocabForm.addEventListener("submit", (event) => {
        event.preventDefault();
        void submitAddVocabCard();
      });
    }

    if (addVocabPreviewButton instanceof HTMLButtonElement) {
      addVocabPreviewButton.addEventListener("click", () => setAddVocabPreview(true));
    }

    if (addVocabCopyPromptButton instanceof HTMLButtonElement) {
      addVocabCopyPromptButton.addEventListener("click", () => {
        void copyAddVocabPrompt();
      });
    }

    if (addVocabAskAiButton instanceof HTMLButtonElement) {
      addVocabAskAiButton.addEventListener("click", () => {
        void askAddVocabAi();
      });
    }

    if (addVocabRegenerateButton instanceof HTMLButtonElement) {
      addVocabRegenerateButton.addEventListener("click", () => {
        void askAddVocabAi();
      });
    }

    for (const [button, mode] of [[addVocabModeAiButton, "ai"], [addVocabModeWriteButton, "write"]]) {
      if (button instanceof HTMLButtonElement) {
        button.addEventListener("click", () => setAddVocabMode(mode));
      }
    }

    if (addVocabWriteButton instanceof HTMLButtonElement) {
      addVocabWriteButton.addEventListener("click", () => setAddVocabPreview(false));
    }

    if (addVocabLanguageButton instanceof HTMLButtonElement) {
      addVocabLanguageButton.addEventListener("click", toggleAddVocabLanguage);
    }

    if (addVocabWordClearButton instanceof HTMLButtonElement) {
      addVocabWordClearButton.addEventListener("click", () => {
        addVocabWordInput.value = "";
        addVocabWordInput.dispatchEvent(new Event("input", { bubbles: true }));
        addVocabWordInput.focus();
      });
    }

    if (addVocabWordInput instanceof HTMLElement) {
      bindVocabWordListPaste(addVocabWordInput, windowRef);
      // A disabled Save button would swallow Enter: do the next step instead.
      addVocabWordInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" || event.isComposing) {
          return;
        }
        event.preventDefault();
        if (event.repeat) {
          // A held key must not answer a question it has just raised.
          return;
        }
        if (addVocabGenerateVisible()) {
          void askAddVocabAi();
        } else {
          void submitAddVocabCard();
        }
      });
    }

    if (cancelAddVocabButton instanceof HTMLButtonElement) {
      cancelAddVocabButton.addEventListener("click", () => {
        // While a job runs, and for a moment after, this button reads "Close"
        // and only hides it.
        closeAddVocabDialog({ discard: !addVocabDialogState().closeGrace });
      });
    }

    for (const input of [addVocabWordInput, addVocabSentenceInput, addVocabMeaningInput]) {
      if (!(input instanceof HTMLElement)) {
        continue;
      }
      input.addEventListener("input", () => {
        const dialogState = addVocabDialogState();
        dialogState.sentenceConflictConfirmed = false;
        if (input === addVocabWordInput && dialogState.batchSavedEntryCount) {
          dialogState.batchTotalEntries = 0;
          dialogState.batchSavedEntryCount = 0;
          dialogState.batchSavedKeys = [];
        }
        if (input === addVocabMeaningInput) {
          syncAddVocabMeaningSource();
        }
        setAddVocabStatus("");
        renderAddVocabDialog();
      });
    }
    if (addVocabMeaningInput instanceof HTMLElement) {
      addVocabMeaningInput.addEventListener("beforeinput", noteAddVocabMeaningBeforeInput);
    }

    if (supportsDeleteVocabDialogElement()) {
      deleteVocabDialog.addEventListener("cancel", (event) => {
        if (deleteVocabDialogState().pending) {
          event.preventDefault();
          return;
        }
        event.preventDefault();
        closeDeleteVocabDialog();
      });
      deleteVocabDialog.addEventListener("click", (event) => {
        if (deleteVocabDialogState().pending || event.target !== deleteVocabDialog) {
          return;
        }
        closeDeleteVocabDialog();
      });
    }

    if (closeAddVocabButton instanceof HTMLButtonElement) {
      closeAddVocabButton.addEventListener("click", () => closeAddVocabDialog());
    }

    if (supportsAddVocabDialogElement()) {
      addVocabDialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        closeAddVocabDialog();
      });
      addVocabDialog.addEventListener("click", (event) => {
        if (event.target !== addVocabDialog) {
          return;
        }
        closeAddVocabDialog();
      });
    }

    if (supportsVocabCardDialogElement()) {
      vocabCardDialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        closeVocabCardDialog();
      });
      vocabCardDialog.addEventListener("click", (event) => {
        if (event.target !== vocabCardDialog) {
          return;
        }
        closeVocabCardDialog();
      });
    }
  }

  function reviewRatingButton(rating) {
    return vocabRatingButtonList.find((button) => button?.dataset?.vocabRating === rating) || null;
  }

  // X (exit) and Z (undo) still work after the last card.
  // A focused button or link keeps Space and Enter for itself.
  function handleReviewKey(event) {
    const review = state.vocabDeck.review;
    const key = event.key.toLowerCase();
    const starts = key === "r" && !review.active;
    if (!starts && (!review.active || (key !== "z" && key !== "x" && !currentReviewCard()))) {
      return false;
    }
    if (event.key === " " || event.key === "Enter") {
      const target = event.target;
      const onControl = target instanceof Element && Boolean(target.closest("button, a, [role='button']"));
      if (review.revealed || onControl || vocabRevealButton.hidden || vocabRevealButton.disabled) {
        return false;
      }
      event.preventDefault();
      vocabRevealButton.click();
      return true;
    }
    const rating = REVIEW_KEY_RATINGS[event.key];
    const button = starts ? vocabStartReviewButton
      : key === "x" ? vocabEndReviewButton
      : key === "z" ? vocabUndoButton
      : key === "r"
      ? (review.revealed ? vocabReviewCardContent?.querySelector(".vocab-review-replay-button") : vocabReviewAudioButton)
      : rating && review.revealed ? reviewRatingButton(rating) : null;
    if (!(button instanceof HTMLButtonElement) || button.disabled || button.hidden) {
      return false;
    }
    event.preventDefault();
    button.click();
    return true;
  }

  return {
    bindEvents,
    clearSearchDebounce,
    currentReviewCard,
    handleReviewKey,
    endReviewSession,
    loadDeck,
    loadReviewQueue,
    refreshData,
    refreshIfDue,
    render,
    renderAddVocabDialog,
    renderDeleteVocabDialog,
    closeAddVocabDialog,
    setDeckSummary,
    syncBasketWarning,
    askAddVocabAi,
    setAddVocabMode,
    copyAddVocabPrompt,
    closeVocabCardDialog,
    openAddVocabDialog,
    addVocabBusyMessage,
    setStatus,
    stopReviewSentenceAudio,
    submitAddVocabCard,
    submitReview,
    syncFilterUi,
    toggleAddVocabPreview,
  };
}
