// Comma-separated German word lists, shared by the add-card dialog and the
// basket's add form.

export function parseManualVocabWords(value) {
  const words = [];
  const seen = new Set();
  for (const item of String(value || "").split(",")) {
    const word = item.trim();
    const key = word.toLocaleLowerCase();
    if (!word || seen.has(key)) {
      continue;
    }
    seen.add(key);
    words.push(word);
  }
  return words;
}

// A sentence as saved with a word: whitespace collapsed and trimmed.
export function normalizeVocabSentence(value) {
  return String(value || "").replace(/\s+/gu, " ").trim();
}

// Text to insert for a pasted one-word-per-line list: comma-separated, and
// separated from any word already before or after the cursor.
export function pastedVocabWordsInsertion(before, pasted, after) {
  const words = String(pasted || "").split(/[\r\n]+/u).map((line) => line.trim()).filter(Boolean).join(", ");
  if (!words) {
    return "";
  }
  return [
    /[^,\s]\s*$/u.test(before) ? ", " : "",
    words,
    /^\s*[^,\s]/u.test(after) ? ", " : "",
  ].join("");
}

// A list pasted from a phone note has one word per line; a single-line field
// would run them together, so lines become comma-separated words.
export function bindVocabWordListPaste(input, windowRef = window) {
  if (!input || typeof input.setRangeText !== "function") {
    return;
  }
  input.addEventListener("paste", (event) => {
    const text = event.clipboardData?.getData("text") || "";
    if (!/[\r\n]/u.test(text)) {
      return;
    }
    event.preventDefault();
    const start = input.selectionStart ?? input.value.length;
    const end = input.selectionEnd ?? start;
    const joined = pastedVocabWordsInsertion(input.value.slice(0, start), text, input.value.slice(end));
    input.setRangeText(joined, start, end, "end");
    input.dispatchEvent(new windowRef.Event("input", { bubbles: true }));
  });
}
