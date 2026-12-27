// Opens the text a vocabulary card's sentence came from in Speech mode, at the
// card's word. Older cards store only the text's title, not its slug.
import { speechScriptFromSavedItem } from "../library/speech-create.js";
import { tokenizePracticeGerman } from "../practice/text-context.js";

function wordsOf(german) {
  return tokenizePracticeGerman(german).segments
    .filter((segment) => segment.kind === "word")
    .map((segment) => segment.text.toLowerCase());
}

// Index of the card's word among the text's words, or -1 when its sentence is
// not there, for example after the text was edited.
export function sourceWordIndex(item, context) {
  // The saved meaning identifies the exact occurrence even after a transcript correction.
  if (context?.source_meaning_key) {
    for (const [index, key] of Object.entries(item.speech_word_state?.meaning_keys || {})) {
      if (key === context.source_meaning_key) return Number(index);
    }
  }
  const sentence = wordsOf(context?.context);
  if (!sentence.length) return -1;
  const text = wordsOf(speechScriptFromSavedItem(item));
  const start = text.findIndex((_, index) => sentence.every((word, offset) => text[index + offset] === word));
  return start < 0 ? -1 : start + Math.max(0, sentence.indexOf(wordsOf(context.surface_word)[0]));
}

export function createVocabSourceController({
  state,
  api,
  confirmLeavingPractice = async () => true,
  openText = async () => {},
  onError = () => {},
}) {
  let requestId = 0;

  function cancel() {
    requestId += 1;
  }

  function sourceItems(context) {
    const { items } = state.savedLibrary;
    const saved = context?.source_slug && items.find((item) => item.slug === context.source_slug);
    const title = String(context?.source_title || "").trim();
    return saved ? [saved] : items.filter((item) => title && String(item.title || "").trim() === title);
  }

  async function open(context) {
    const id = ++requestId;
    const { detailDialog, review } = state.vocabDeck;
    const detailKey = detailDialog.key;
    const reviewId = review.requestId;
    const isCurrent = () => id === requestId && state.activeTab === "vocab"
      && detailDialog.key === detailKey && review.requestId === reviewId;
    try {
      let found = null;
      // Texts can share a title; without the sentence, the first one opens at its start.
      for (const { slug } of sourceItems(context)) {
        const item = await api.loadLibraryItem(slug);
        if (!isCurrent()) return;
        const wordIndex = sourceWordIndex(item, context);
        if (!found || wordIndex >= 0) {
          found = { item, wordIndex };
        }
        if (wordIndex >= 0) {
          break;
        }
      }
      if (found && await confirmLeavingPractice() && isCurrent()) {
        await openText(found.item, found.wordIndex, isCurrent);
      }
    } catch (error) {
      if (isCurrent()) onError(error);
    }
  }

  return { inLibrary: (context) => sourceItems(context).length > 0, open, cancel };
}
