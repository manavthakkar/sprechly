export function buildSpeechMeaningPrompt({ word = "", surfaceWord = "", context = "" } = {}) {
  const displayWord = String(surfaceWord || word || "").trim();
  const normalizedWord = String(word || displayWord).trim();
  const sentence = String(context || "").trim();
  return [
    "You are a German tutor helping an English-speaking learner create a useful vocabulary flash card.",
    "",
    "Respond with Markdown only.",
    "Do not add greetings, praise, conversational filler, or closing remarks.",
    "Do not wrap the response in markdown code fences.",
    "Focus on the target German word as it is used in the sentence.",
    "Keep the explanation clear, simple, practical, and suitable for later flash-card review.",
    "The flash card will be saved under the dictionary form, not necessarily the shown form.",
    "",
    "Use this exact structure:",
    "",
    "**Dictionary form:** <the dictionary form of the target German word>",
    "",
    "## Meaning in this sentence",
    "Give a concise English meaning of the target word as used in this exact sentence.",
    "",
    "## Word details",
    "State the part of speech. If the target word is a noun as used here, include lemma, article, gender, and plural. If it is a verb, include the infinitive and a brief note on tense/form, separable/reflexive behavior, and useful auxiliary if applicable. For adjectives, include the positive base form. For other word types, include only practical details that matter in this sentence.",
    "",
    "## Useful notes",
    "Explain grammar or usage that matters here, including case, prepositions, word order, separable verbs, reflexive usage, or common learner traps only when relevant.",
    "",
    "## Other common meanings",
    "List other common English meanings of the target word if they exist. If none are important, write \"None important here.\"",
    "",
    "## Examples",
    "Give up to 5 distinct German example sentences using the target word, each with an English translation and a short tense or usage label.",
    "Use different tenses where natural. Each example must describe a clearly different real-world situation.",
    "Do not merely rewrite the same sentence idea in different tenses. Vary the subject, setting, nouns, verbs, and sentence structure.",
    "Avoid reusing the same non-target noun or scenario across most examples.",
    "Use exactly this format for every example item:",
    "1. **<German example sentence>**",
    "   <English translation>. *(<tense or usage label>*)",
    "Keep the numbering consecutive.",
    "",
    "Dictionary form rules:",
    "- For a verb form such as \"gesagt\", write \"sagen\".",
    "- For a verb form such as \"läuft\", write \"laufen\".",
    "- For an adjective form such as \"kleinen\", write \"klein\".",
    "- For a noun form such as \"Häusern\", write \"Haus\" and put the article/gender under Word details.",
    "- For reflexive verbs, include \"sich\" when it belongs to the dictionary form, for example \"sich erinnern\".",
    "- Do not include the article in the Dictionary form line.",
    "",
    `Target word as shown: "${displayWord}"`,
    `Normalized word: "${normalizedWord}"`,
    `Sentence: "${sentence}"`,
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
      && normalizedSpeechMeaningContext(sourceLineItem?.german).includes(normalizedContext)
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

  function normalizePracticeLineSpeechMeanings(items) {
    if (!Array.isArray(items)) {
      return [];
    }

    const meanings = [];
    const seen = new Set();
    for (const item of items) {
      if (!item || typeof item !== "object") {
        continue;
      }
      const key = String(item.key || "").trim();
      const meaningMarkdown = normalizePracticeLineNote(item.meaning_markdown);
      const context = String(item.context || "").trim();
      if (!key || !meaningMarkdown || !context) {
        continue;
      }
      const dedupeKey = key.toLocaleLowerCase();
      if (seen.has(dedupeKey)) {
        continue;
      }
      seen.add(dedupeKey);
      meanings.push({
        key,
        token_index: normalizeSpeechMeaningTokenIndex(item.token_index),
        occurrence_index: normalizeSpeechMeaningOccurrenceIndex(item.occurrence_index),
        word: String(item.word || "").trim(),
        surface_word: String(item.surface_word || item.word || "").trim(),
        context,
        lemma: normalizeVocabLemma(item.lemma) || lemmaFromMeaningMarkdown(meaningMarkdown),
        meaning_markdown: meaningMarkdown,
        updated_at: String(item.updated_at || "").trim(),
      });
    }

    meanings.sort((left, right) => {
      const updatedComparison = right.updated_at.localeCompare(left.updated_at);
      if (updatedComparison !== 0) {
        return updatedComparison;
      }
      return right.key.localeCompare(left.key);
    });
    return meanings;
  }

  function createSpeechMeaningRenderLookup(line, german, tokenized) {
    const wordMetaByIndex = new Map();
    const occurrenceCounts = new Map();
    const exactKeys = new Set();
    const meaningsByContextSurface = new Map();
    const sourceLineIdByContext = new Map();
    let previousRange = null;

    const speechMeanings = Array.isArray(line?.speech_meanings) ? line.speech_meanings : [];
    for (const meaning of speechMeanings) {
      const key = String(meaning?.key || "").trim();
      if (key) {
        exactKeys.add(key);
      }

      const normalizedContext = normalizedSpeechMeaningContext(meaning?.context);
      const surface = normalizeSpeechMeaningSurface(meaning?.surface_word || meaning?.word);
      if (!normalizedContext || !surface) {
        continue;
      }

      const lookupKey = speechMeaningRenderLookupKey(normalizedContext, surface);
      if (!meaningsByContextSurface.has(lookupKey)) {
        meaningsByContextSurface.set(lookupKey, []);
      }
      meaningsByContextSurface.get(lookupKey).push({
        occurrenceIndex: normalizeSpeechMeaningOccurrenceIndex(meaning?.occurrence_index),
        tokenIndex: normalizeSpeechMeaningTokenIndex(meaning?.token_index),
      });
    }

    const contextForSegment = (segment) => {
      if (
        previousRange
        && segment.start >= previousRange.start
        && segment.end <= previousRange.end
      ) {
        return previousRange.context;
      }

      previousRange = sentenceContextRangeForSegment(german, segment);
      return previousRange.context;
    };

    for (const segment of tokenized.segments) {
      if (segment.kind !== "word") {
        continue;
      }

      const context = contextForSegment(segment);
      const normalizedContext = normalizedSpeechMeaningContext(context);
      const surface = normalizeSpeechMeaningSurface(segment.text);
      const occurrenceKey = speechMeaningRenderLookupKey(normalizedContext, surface);
      const occurrenceIndex = occurrenceCounts.get(occurrenceKey) || 0;
      occurrenceCounts.set(occurrenceKey, occurrenceIndex + 1);
      wordMetaByIndex.set(segment.wordIndex, {
        context,
        normalizedContext,
        surface,
        occurrenceKey,
        occurrenceIndex: String(occurrenceIndex),
      });
    }

    for (const meta of wordMetaByIndex.values()) {
      meta.occurrenceCount = occurrenceCounts.get(meta.occurrenceKey) || 0;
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
      contextForSegment(segment) {
        return wordMetaByIndex.get(segment.wordIndex)?.context || contextForSegment(segment);
      },
      hasMeaningForSegment(segment) {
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
        if (exactKeys.has(exactKey)) {
          return true;
        }

        const matches = meaningsByContextSurface.get(
          speechMeaningRenderLookupKey(meta.normalizedContext, meta.surface),
        ) || [];
        if (!matches.length) {
          return false;
        }

        const occurrenceMatch = matches.some((meaning) => (
          meaning.occurrenceIndex
          && meaning.occurrenceIndex === meta.occurrenceIndex
        ));
        if (occurrenceMatch) {
          return true;
        }

        const tokenIndex = normalizeSpeechMeaningTokenIndex(segment.wordIndex);
        const tokenMatch = tokenIndex && matches.some((meaning) => meaning.tokenIndex === tokenIndex);
        if (tokenMatch) {
          return true;
        }

        return meta.occurrenceCount === 1 && matches.length === 1;
      },
    };
  }

  return {
    buildSpeechMeaningPrompt,
    createSpeechMeaningRenderLookup,
    lemmaFromMeaningMarkdown,
    normalizePracticeLineSpeechMeanings,
    normalizeSpeechMeaningOccurrenceIndex,
    normalizeSpeechMeaningSurface,
    normalizeSpeechMeaningTokenIndex,
    normalizedSpeechMeaningContext,
    speechMeaningOccurrenceStatsForLine,
    speechMeaningPersistenceKey,
    speechMeaningRenderLookupKey,
    speechMeaningRequestKey,
    speechMeaningSourceLineIdForLineContext,
  };
}

export function installSpeechMeaningsBridge(target = window) {
  target.sprechlySpeechMeanings = {
    buildSpeechMeaningPrompt,
    createSpeechMeaningHelpers,
  };
}
