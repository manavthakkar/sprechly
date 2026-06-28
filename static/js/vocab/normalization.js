const VOCAB_LEMMA_EDGE_CHARS_RE = /^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu;
const VOCAB_COMPACT_ARTICLE_PAIR_RE = /^(der|die|das)\s*\/\s*(der|die|das)\s+(.+?)$/iu;

function cleanText(value) {
  return String(value || "").replace(/\s+/gu, " ").trim();
}

function stripVocabLemmaEdgeChars(value) {
  return cleanText(value).replace(VOCAB_LEMMA_EDGE_CHARS_RE, "").trim();
}

function normalizeVocabArticlePairLemma(value) {
  const cleaned = cleanText(value);
  if (!cleaned) {
    return "";
  }

  const candidate = stripVocabLemmaEdgeChars(cleaned.split(/\s+[–—-]\s+|[;,|]/u)[0]);
  if (!candidate) {
    return "";
  }

  const match = candidate.match(VOCAB_COMPACT_ARTICLE_PAIR_RE);
  if (!match) {
    return "";
  }

  const noun = stripVocabLemmaEdgeChars(match[3]);
  if (!noun) {
    return "";
  }

  return cleanText(`${match[1].toLowerCase()} / ${match[2].toLowerCase()} ${noun}`);
}

export function normalizeVocabLemma(value) {
  const withoutNotes = String(value || "").replace(/\([^)]*\)|\[[^\]]*\]/gu, "");
  const articlePair = normalizeVocabArticlePairLemma(withoutNotes);
  if (articlePair) {
    return articlePair;
  }

  const cleaned = stripVocabLemmaEdgeChars(withoutNotes.split(/\s+[–—-]\s+|[;,|\/]/u)[0]);
  if (!cleaned || !/[\p{L}]/u.test(cleaned)) {
    return "";
  }
  return cleaned;
}
