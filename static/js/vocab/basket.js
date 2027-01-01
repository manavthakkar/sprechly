import { animateFeedback } from "../motion.js";
import { abbreviationMatchForPeriod, sentenceContextForSegment } from "../practice/text-context.js";
import { bindVocabWordListPaste, normalizeVocabSentence, parseManualVocabWords } from "./word-list.js";

// Vocabulary basket: words noted in a hurry (e.g. heard in a conversation)
// that wait on disk until there is time to give them a meaning. Items come
// from the basket form or a selection during review. "Create card" on a row
// opens the add-card dialog for that word, and the one in the footer for all
// ticked words at once, with the AI prompt already copied; each created card
// removes its item.

const SAVED_MESSAGE_MS = 2000;
const REVIEW_ERROR_MS = 8000;
const REVIEW_TEXT_SELECTOR = ".vocab-review-markdown, .vocab-review-context-text, .vocab-review-prompt-sentence";
// Brackets stay, as in "(sich) freuen" or "etwas (Akk.)".
const SELECTION_EDGE_RE = /^[\s.,;:!?…"'„“”‚‘’»«›‹–—]+|[\s.,;:!?…"'„“”‚‘’»«›‹–—]+$/gu;

// Markdown line breaks don't appear in Range.toString() or textContent.
function reviewText(fragment) {
  for (const br of fragment.querySelectorAll("br, ul, ol")) br.replaceWith("\n");
  return fragment.textContent;
}

function reviewSentence(range, element, word) {
  const block = element.closest("p, li, td, th, pre, h1, h2, h3, h4");
  if (!block) return "";
  const before = range.cloneRange();
  before.selectNodeContents(block);
  before.setEnd(range.startContainer, range.startOffset);
  const start = reviewText(before.cloneContents()).length + range.toString().search(/[\p{L}\p{N}]/u);
  const text = reviewText(block.cloneNode(true));
  const sentence = sentenceContextForSegment(text, { start, end: start + 1 });
  const context = normalizeVocabSentence(sentence);
  return context.includes(word) ? context : "";
}

export function normalizeVocabBasketItems(value) {
  if (!Array.isArray(value)) {
    return [];
  }
  return value
    .map((item) => ({
      id: String(item?.id || "").trim(),
      word: String(item?.word || "").trim(),
      sentence: String(item?.sentence || "").trim(),
      created_at: String(item?.created_at || "").trim(),
    }))
    .filter((item) => item.id && item.word);
}

export function vocabBasketAddSelectedLabel(count) {
  return count > 1 ? `Create ${count} cards` : "Create card";
}

export function vocabBasketCountLabel(count) {
  return `${count} ${count === 1 ? "word" : "words"}`;
}

// `sentenceUpdated`: a single word already in the basket got a new sentence.
export function vocabBasketSavedMessage(words, added, { sentenceUpdated = false } = {}) {
  const count = Array.isArray(words) ? words.length : 0;
  if (count === 1) {
    if (added) {
      return `Saved "${words[0]}" to the basket.`;
    }
    return sentenceUpdated
      ? `"${words[0]}" was already in the basket; updated its sentence.`
      : `"${words[0]}" is already in the basket.`;
  }
  const already = count - added;
  if (!added) {
    return "Those words are already in the basket.";
  }
  return already > 0
    ? `Saved ${added} of ${count} words to the basket; ${already} were already there.`
    : `Saved ${count} words to the basket.`;
}

export function vocabBasketButtonLabel(count) {
  if (!count) {
    return "Basket: no words saved for later";
  }
  return `Basket: ${count} ${count === 1 ? "word" : "words"} saved for later`;
}

export function createVocabBasketController({
  api,
  refs = {},
  callbacks = {},
  windowRef = window,
} = {}) {
  const {
    vocabReviewCardContent,
    vocabReviewBasketHint,
    vocabReviewBasketStatus,
    vocabBasketButton,
    vocabBasketCount,
    vocabBasketDialog,
    vocabBasketList,
    vocabBasketDialogStatus,
    vocabBasketUndo,
    vocabBasketDialogCount,
    vocabBasketAddForm,
    vocabBasketWordInput,
    vocabBasketSentenceInput,
    vocabBasketAddButton,
    closeVocabBasketButton,
    vocabBasketSelectAll,
    vocabBasketAddSelectedButton,
  } = refs;
  const { openAddCards = () => ({ opened: true }) } = callbacks;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  let items = [];
  let status = "";
  // Whether `status` came from the add form (typing there clears only those),
  // and whether it reports a success rather than an error.
  let statusFromForm = false;
  let statusIsSuccess = false;
  let statusTimer = 0;
  let reviewStatusTimer = 0;
  let reviewSession = 0;
  let loadRequestId = 0;
  // The latest load, which a save waits for so it compares against fresh items.
  let loading = Promise.resolve();
  let adding = false;
  // The single word the sentence field was written for, and whether the field
  // was greyed out (several words) at the last word edit.
  let sentenceWordKey = "";
  let sentenceWasUnavailable = false;
  const pendingIds = new Set();
  // Saves and deletes run one at a time: each reply carries the whole basket,
  // so overlapping replies could otherwise bring back removed items or drop
  // just-saved ones.
  let writeQueue = Promise.resolve();
  // Ticked items, dropped as soon as they leave the basket.
  const selectedIds = new Set();

  function isHTMLElement(value) {
    return typeof HTMLElementClass === "function" && value instanceof HTMLElementClass;
  }

  function dialogSupported() {
    const DialogElement = windowRef.HTMLDialogElement;
    return typeof DialogElement !== "undefined" && vocabBasketDialog instanceof DialogElement;
  }

  function setItems(nextItems) {
    items = normalizeVocabBasketItems(nextItems);
    // Ignore any read started before this reply.
    loadRequestId += 1;
    const ids = new Set(items.map((item) => item.id));
    for (const id of selectedIds) {
      if (!ids.has(id)) {
        selectedIds.delete(id);
      }
    }
    if (Array.isArray(nextItems)) callbacks.onItemIdsChanged?.(ids);
  }

  function selectedItems() {
    return items.filter((item) => selectedIds.has(item.id));
  }

  function renderButton() {
    if (isHTMLElement(vocabBasketCount)) {
      vocabBasketCount.textContent = String(items.length);
      vocabBasketCount.hidden = !items.length;
    }
    if (isHTMLElement(vocabBasketButton)) {
      const label = vocabBasketButtonLabel(items.length);
      vocabBasketButton.setAttribute("aria-label", label);
      vocabBasketButton.title = label;
    }
  }

  function trashIcon() {
    const doc = windowRef.document;
    if (typeof doc.createElementNS !== "function") {
      return null;
    }
    const svgNs = "http://www.w3.org/2000/svg";
    const svg = doc.createElementNS(svgNs, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    for (const d of [
      "M4 7h16",
      "M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2",
      "M6.5 7l.8 12a2 2 0 0 0 2 1.9h5.4a2 2 0 0 0 2-1.9l.8-12",
      "M10 11v6",
      "M14 11v6",
    ]) {
      const path = doc.createElementNS(svgNs, "path");
      path.setAttribute("d", d);
      svg.append(path);
    }
    return svg;
  }

  function itemElement(item) {
    const doc = windowRef.document;
    const row = doc.createElement("li");
    row.className = "vocab-basket-item";
    row.dataset.basketId = item.id;

    const checkbox = doc.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "vocab-basket-select";
    checkbox.dataset.basketAction = "select";
    checkbox.checked = selectedIds.has(item.id);
    checkbox.disabled = pendingIds.has(item.id);
    checkbox.setAttribute("aria-label", `Select "${item.word}"`);

    const text = doc.createElement("div");
    text.className = "vocab-basket-item-text";
    const word = doc.createElement("span");
    word.className = "vocab-basket-word";
    word.lang = "de";
    word.textContent = item.word;
    text.append(word);
    if (item.sentence) {
      const sentence = doc.createElement("span");
      sentence.className = "vocab-basket-sentence";
      sentence.lang = "de";
      sentence.textContent = item.sentence;
      text.append(sentence);
    }

    const actions = doc.createElement("div");
    actions.className = "vocab-basket-item-actions";
    const pending = pendingIds.has(item.id);
    const cardButton = doc.createElement("button");
    cardButton.type = "button";
    cardButton.className = "vocab-basket-card-button";
    cardButton.dataset.basketAction = "card";
    cardButton.textContent = "Create card";
    cardButton.disabled = pending;
    const removeButton = doc.createElement("button");
    removeButton.type = "button";
    removeButton.className = "vocab-basket-remove-button";
    removeButton.dataset.basketAction = "remove";
    removeButton.setAttribute("aria-label", `Remove "${item.word}" from the basket`);
    removeButton.title = "Remove from basket";
    const icon = trashIcon();
    if (icon) {
      removeButton.append(icon);
    } else {
      removeButton.textContent = "×";
    }
    removeButton.disabled = pending;
    actions.append(cardButton, removeButton);

    row.append(checkbox, text, actions);
    return row;
  }

  function renderDialog() {
    if (isHTMLElement(vocabBasketList)) {
      if (items.length) {
        vocabBasketList.replaceChildren(...items.map(itemElement));
      } else {
        const empty = windowRef.document.createElement("li");
        empty.className = "vocab-basket-empty";
        empty.textContent = "Nothing parked yet. Add a word above to look it up later.";
        vocabBasketList.replaceChildren(empty);
      }
    }
    if (isHTMLElement(vocabBasketDialogCount)) {
      vocabBasketDialogCount.textContent = vocabBasketCountLabel(items.length);
      vocabBasketDialogCount.hidden = !items.length;
    }
    renderStatus();
    renderAddForm();
    const selectedCount = selectedItems().length;
    if (isHTMLElement(vocabBasketSelectAll)) {
      vocabBasketSelectAll.disabled = !items.length;
      vocabBasketSelectAll.checked = Boolean(items.length) && selectedCount === items.length;
      vocabBasketSelectAll.indeterminate = selectedCount > 0 && selectedCount < items.length;
    }
    if (isHTMLElement(vocabBasketAddSelectedButton)) {
      vocabBasketAddSelectedButton.disabled = !selectedCount;
      vocabBasketAddSelectedButton.textContent = vocabBasketAddSelectedLabel(selectedCount);
    }
  }

  // The word last removed with its trash button, offered back beside the
  // "Saved for later" label until the next change.
  let undoItem = null;

  function setStatus(text, { fromForm = false, success = false, keep = false } = {}) {
    status = text;
    statusFromForm = fromForm;
    statusIsSuccess = success;
    windowRef.clearTimeout?.(statusTimer);
    // Errors and `keep` messages stay until the next change.
    if (success && !keep) {
      statusTimer = windowRef.setTimeout?.(() => {
        setStatus("");
        renderStatus();
      }, SAVED_MESSAGE_MS);
    }
  }

  function renderStatus() {
    if (isHTMLElement(vocabBasketDialogStatus)) {
      vocabBasketDialogStatus.textContent = status;
      vocabBasketDialogStatus.hidden = !status;
      vocabBasketDialogStatus.classList?.toggle("is-success", Boolean(status) && statusIsSuccess);
    }
    if (isHTMLElement(vocabBasketUndo)) {
      vocabBasketUndo.textContent = undoItem ? `Removed “${undoItem.word}”.` : "";
      if (undoItem && typeof windowRef.document?.createElement === "function") {
        const undoButton = windowRef.document.createElement("button");
        undoButton.type = "button";
        undoButton.className = "vocab-basket-undo-button";
        undoButton.dataset.basketUndo = "true";
        undoButton.textContent = "Undo";
        vocabBasketUndo.append(undoButton);
      }
      vocabBasketUndo.hidden = !undoItem;
    }
  }

  // Puts the removed word and its sentence back; it returns at the top, as
  // the newest word.
  function undoRemove() {
    const item = undoItem;
    if (!item) {
      return Promise.resolve(false);
    }
    undoItem = null;
    setStatus("");
    render();
    return queueWrite(async () => {
      try {
        const payload = await api.addVocabBasketItems([item.word], item.sentence || "");
        setItems(payload?.items);
        return true;
      } catch (error) {
        setStatus(error?.message || "Could not put the word back.");
        return false;
      } finally {
        render();
      }
    });
  }

  function sentenceUnavailable() {
    return parseManualVocabWords(vocabBasketWordInput?.value).length > 1;
  }

  // As in the add-card dialog, the sentence belongs to the single word it was
  // written for: it follows edits to that word while the field is enabled, and
  // is emptied if the field comes back on for a different word.
  // Starts tracking afresh from whatever the fields hold now.
  function resetSentenceTracking() {
    const words = parseManualVocabWords(vocabBasketWordInput?.value);
    sentenceWordKey = words.length === 1 ? words[0].toLocaleLowerCase() : "";
    sentenceWasUnavailable = words.length > 1;
  }

  function syncSentenceWord() {
    const unavailable = sentenceUnavailable();
    if (!unavailable) {
      const words = parseManualVocabWords(vocabBasketWordInput?.value);
      const wordKey = words.length === 1 ? words[0].toLocaleLowerCase() : "";
      if (sentenceWasUnavailable && wordKey !== sentenceWordKey && isHTMLElement(vocabBasketSentenceInput)) {
        vocabBasketSentenceInput.value = "";
      }
      sentenceWordKey = wordKey;
    }
    sentenceWasUnavailable = unavailable;
  }

  // The fields stay editable while saving, so focus and typing are kept.
  function renderAddForm() {
    if (isHTMLElement(vocabBasketSentenceInput)) {
      vocabBasketSentenceInput.disabled = sentenceUnavailable();
    }
    if (isHTMLElement(vocabBasketAddButton)) {
      vocabBasketAddButton.disabled = adding;
      vocabBasketAddButton.classList.toggle("button-loading", adding);
      vocabBasketAddButton.textContent = adding ? "Adding" : "Add";
    }
  }

  function render() {
    renderButton();
    if (vocabBasketDialog?.open !== false) renderDialog();
  }

  function load() {
    loading = loadItems();
    return loading;
  }

  async function loadItems() {
    if (!api || typeof api.getVocabBasket !== "function") {
      return;
    }
    const requestId = ++loadRequestId;
    try {
      const payload = await api.getVocabBasket();
      if (requestId !== loadRequestId) {
        return;
      }
      setItems(payload?.items);
      setStatus("");
    } catch (error) {
      if (requestId !== loadRequestId) {
        return;
      }
      setStatus(error?.message || "Could not load the basket.");
    }
    render();
  }

  function queueWrite(write) {
    const result = writeQueue.then(write);
    writeQueue = result.catch(() => {});
    return result;
  }

  // Adds words and returns how many were new. A sentence only goes with a
  // single word; for a word already there it replaces the stored one.
  function add(words, sentence = "") {
    undoItem = null;
    return queueWrite(async () => {
      const payload = await api.addVocabBasketItems(words, sentence);
      setItems(payload?.items);
      render();
      return Math.max(0, Number(payload?.added) || 0);
    });
  }

  function endReview() {
    reviewSession += 1;
    windowRef.clearTimeout(reviewStatusTimer);
    vocabReviewBasketStatus.textContent = "";
  }

  function showReviewStatus(message, duration = SAVED_MESSAGE_MS) {
    windowRef.clearTimeout(reviewStatusTimer);
    vocabReviewBasketStatus.textContent = message;
    reviewStatusTimer = windowRef.setTimeout(() => {
      vocabReviewBasketStatus.textContent = "";
    }, duration);
  }

  function reviewSelection(withSentence = false) {
    const selection = windowRef.getSelection();
    if (!selection || selection.isCollapsed || selection.rangeCount !== 1) return null;
    const range = selection.getRangeAt(0);
    const node = range.startContainer;
    const element = isHTMLElement(node) ? node : node.parentElement;
    const block = element?.closest(REVIEW_TEXT_SELECTOR);
    if (!block || !vocabReviewCardContent.contains(block)) return null;
    const word = normalizeVocabSentence(selection.toString()).replace(SELECTION_EDGE_RE, (edge, offset, text) =>
      edge.startsWith(".") && abbreviationMatchForPeriod(text, offset) ? "." : "");
    if (!/[\p{L}\p{N}]/u.test(word)) return null;
    // A triple-click can end in the element after the block, with only the block's text selected.
    // textContent has no spaces between lines or items, so compare without any.
    if (!block.contains(range.endContainer)
      && !block.textContent.replace(/\s+/gu, "").includes(word.replace(/\s+/gu, ""))) return null;
    return { word, sentence: withSentence ? reviewSentence(range, element, word) : "" };
  }

  async function addReviewSelection(withSentence) {
    const selection = reviewSelection(withSentence);
    if (!selection) {
      showReviewStatus("Select a word or phrase first.");
      return;
    }
    const { word, sentence } = selection;
    if (word.includes(",")) {
      showReviewStatus("Select text without a comma.");
      return;
    }
    if (Array.from(word).length > 200) {
      showReviewStatus("Select up to 200 characters.");
      return;
    }
    if (withSentence && !sentence) {
      showReviewStatus("Select text within one sentence.");
      return;
    }
    if (Array.from(sentence).length > 1000) {
      showReviewStatus("This sentence is too long. Try again without Shift to save just the word.", REVIEW_ERROR_MS);
      return;
    }
    const session = reviewSession;
    try {
      const added = await add([word], sentence);
      if (session !== reviewSession) return;
      const message = sentence ? "Saved with sentence" : (added ? "Saved to basket" : "Already in basket");
      showReviewStatus(`${message} · ${word}`);
    } catch (error) {
      const message = `Could not save “${word}” to the basket. ${error?.message || ""}`.trim();
      if (session !== reviewSession) callbacks.setDeckStatus(message, "error");
      else showReviewStatus(message, REVIEW_ERROR_MS);
    }
  }

  // Saves the typed word(s) and clears the form for the next one; a failure
  // keeps what was typed.
  async function submitAddForm() {
    if (adding) {
      return;
    }
    const words = parseManualVocabWords(vocabBasketWordInput?.value);
    if (!words.length) {
      setStatus("Enter at least one German word.", { fromForm: true });
      renderDialog();
      vocabBasketWordInput?.focus();
      return;
    }
    const typedWords = String(vocabBasketWordInput?.value || "");
    const typedSentenceValue = String(vocabBasketSentenceInput?.value || "");
    const typedSentence = normalizeVocabSentence(typedSentenceValue);
    const sentence = words.length === 1 ? typedSentence : "";
    adding = true;
    setStatus("");
    renderDialog();
    try {
      // Known before the save, once the opening load is in: whether a word
      // already there gets a new sentence.
      await loading;
      const existing = words.length === 1
        ? items.find((item) => item.word.toLocaleLowerCase() === words[0].toLocaleLowerCase())
        : null;
      const sentenceUpdated = Boolean(existing && sentence && existing.sentence !== sentence);
      const added = await add(words, sentence);
      const message = vocabBasketSavedMessage(words, added, { sentenceUpdated });
      // A greyed-out sentence was not sent; say so rather than drop it silently.
      const sentenceLeftOut = Boolean(typedSentence && !sentence);
      setStatus(
        sentenceLeftOut
          ? `${message} The sentence was left out: it only goes with a single word.`
          : message,
        { fromForm: true, success: true, keep: sentenceLeftOut },
      );
      // Clear the form for the next word, unless it was edited while saving.
      if (
        String(vocabBasketWordInput?.value || "") === typedWords
        && String(vocabBasketSentenceInput?.value || "") === typedSentenceValue
      ) {
        if (isHTMLElement(vocabBasketWordInput)) {
          vocabBasketWordInput.value = "";
        }
        if (isHTMLElement(vocabBasketSentenceInput)) {
          vocabBasketSentenceInput.value = "";
        }
        resetSentenceTracking();
      }
    } catch (error) {
      setStatus(error?.message || "Could not save to the basket.", { fromForm: true });
    } finally {
      adding = false;
      renderDialog();
    }
  }

  // Removes one id or several in one request. Resolves whether the request
  // succeeded (ids already gone count as removed).
  function remove(idOrIds, { undoable = false } = {}) {
    const ids = (Array.isArray(idOrIds) ? idOrIds : [idOrIds])
      .filter((id) => id && !pendingIds.has(id));
    const removedItem = undoable && ids.length === 1 ? items.find((item) => item.id === ids[0]) : null;
    if (!ids.length) {
      return Promise.resolve(false);
    }
    for (const id of ids) {
      pendingIds.add(id);
    }
    render();
    return queueWrite(async () => {
      try {
        const payload = await api.deleteVocabBasketItems(ids);
        setItems(payload?.items);
        setStatus("");
        undoItem = removedItem ? { word: removedItem.word, sentence: removedItem.sentence || "" } : null;
        return true;
      } catch (error) {
        setStatus(error?.message || "Could not remove the word.");
        return false;
      } finally {
        for (const id of ids) {
          pendingIds.delete(id);
        }
        const rows = removedItem && vocabBasketDialog?.open && !items.some((item) => item.id === removedItem.id)
          ? Array.from(vocabBasketList.children) : [];
        const index = rows.findIndex((row) => row.dataset.basketId === removedItem.id);
        const row = rows[index];
        const height = row?.offsetHeight;
        render();
        if (height) {
          row.inert = true;
          vocabBasketList.insertBefore(row, vocabBasketList.children[index] || null);
          const animation = animateFeedback(row, [
            { height: height + "px", opacity: 1, overflow: "hidden" },
            { height: "0px", paddingBlock: "0px", opacity: 0, overflow: "hidden" },
          ], 180);
          if (animation) animation.finished.then(() => row.remove(), () => row.remove());
          else row.remove();
        }
      }
    });
  }

  function open() {
    setStatus("");
    undoItem = null;
    resetSentenceTracking();
    renderDialog();
    if (dialogSupported() && !vocabBasketDialog.open) {
      vocabBasketDialog.showModal();
    }
    void load();
  }

  function close() {
    if (dialogSupported() && vocabBasketDialog.open) {
      vocabBasketDialog.close();
    }
  }

  // The basket stays open when the card dialog cannot open (e.g. the deck
  // backend is unavailable), so the choice is not lost.
  function openCards(cardItems) {
    if (!cardItems.length) {
      return;
    }
    const { opened = false, reason = "" } = openAddCards(cardItems.map((item) => ({ ...item }))) || {};
    if (!opened) {
      setStatus(reason || "Cards cannot be created right now. Try again in a moment.");
      renderDialog();
      return;
    }
    close();
  }

  function handleListClick(event) {
    const control = event.target instanceof windowRef.Element
      ? event.target.closest("[data-basket-action]")
      : null;
    const row = control?.closest("[data-basket-id]");
    const item = row ? items.find((candidate) => candidate.id === row.dataset.basketId) : null;
    if (!item || control.disabled) {
      return;
    }
    const action = control.dataset.basketAction;
    if (action === "select") {
      if (control.checked) {
        selectedIds.add(item.id);
      } else {
        selectedIds.delete(item.id);
      }
      renderDialog();
      return;
    }
    if (action === "remove") {
      void remove(item.id, { undoable: true });
      return;
    }
    openCards([item]);
  }

  function handleSelectAll() {
    const selectAll = selectedItems().length < items.length;
    selectedIds.clear();
    if (selectAll) {
      for (const item of items) {
        selectedIds.add(item.id);
      }
    }
    renderDialog();
  }

  function bindEvents() {
    if (vocabReviewBasketHint) {
      const syncHint = () => { vocabReviewBasketHint.hidden = !reviewSelection(); };
      windowRef.document.addEventListener("selectionchange", syncHint);
      // Replacing the card drops its selection without a selectionchange.
      new windowRef.MutationObserver(syncHint).observe(vocabReviewCardContent, { childList: true });
    }
    // B saves the selection. It has its own listener, as the app's other letter keys ignore Shift.
    windowRef.document.addEventListener?.("keydown", (event) => {
      if (event.key.toLowerCase() !== "b" || event.repeat || event.ctrlKey || event.altKey || event.metaKey
        || event.target.closest?.("input, textarea, select")
        || windowRef.document.querySelector("dialog[open]")
        || !vocabReviewCardContent?.querySelector(REVIEW_TEXT_SELECTOR)?.checkVisibility()) return;
      event.preventDefault();
      void addReviewSelection(event.shiftKey);
    });
    vocabBasketButton?.addEventListener("click", open);
    closeVocabBasketButton?.addEventListener("click", close);
    vocabBasketList?.addEventListener("click", handleListClick);
    vocabBasketUndo?.addEventListener("click", (event) => {
      if (event.target?.closest?.("[data-basket-undo]")) {
        void undoRemove();
      }
    });
    vocabBasketSelectAll?.addEventListener("change", handleSelectAll);
    vocabBasketAddSelectedButton?.addEventListener("click", () => openCards(selectedItems()));
    vocabBasketAddForm?.addEventListener("submit", (event) => {
      event.preventDefault();
      void submitAddForm();
    });
    vocabBasketWordInput?.addEventListener("input", () => {
      syncSentenceWord();
      if (statusFromForm) {
        setStatus("");
        renderStatus();
      }
      renderAddForm();
    });
    bindVocabWordListPaste(vocabBasketWordInput, windowRef);
    if (dialogSupported()) {
      vocabBasketDialog.addEventListener("click", (event) => {
        if (event.target === vocabBasketDialog) {
          close();
        }
      });
    }
  }

  return {
    add,
    bindEvents,
    close,
    endReview,
    items: () => items.slice(),
    load,
    open,
    openCards,
    remove,
    render,
    submitAddForm,
    selectedIds: () => Array.from(selectedIds),
  };
}
