// Vocabulary basket: words noted in a hurry (e.g. heard in a conversation)
// that wait on disk until there is time to give them a meaning. Items come
// from "Save for later" in the add-card dialog. "Add card" reopens that dialog
// for one word, and "Add selected as cards" for several ticked words at once,
// with the AI prompt already copied; each created card removes its item.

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
  return count ? `Add ${count} as ${count === 1 ? "card" : "cards"}` : "Add selected as cards";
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
    vocabBasketButton,
    vocabBasketCount,
    vocabBasketDialog,
    vocabBasketList,
    vocabBasketDialogStatus,
    closeVocabBasketButton,
    vocabBasketSelectAll,
    vocabBasketAddSelectedButton,
  } = refs;
  const { openAddCards = () => {} } = callbacks;
  const HTMLElementClass = windowRef.HTMLElement || globalThis.HTMLElement;
  let items = [];
  let status = "";
  let loadRequestId = 0;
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
    // A newer load must not overwrite what a write just returned.
    loadRequestId += 1;
    pruneSelection();
  }

  function pruneSelection() {
    const ids = new Set(items.map((item) => item.id));
    for (const id of selectedIds) {
      if (!ids.has(id)) {
        selectedIds.delete(id);
      }
    }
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
    cardButton.className = "primary";
    cardButton.dataset.basketAction = "card";
    cardButton.textContent = "Add card";
    cardButton.disabled = pending;
    const removeButton = doc.createElement("button");
    removeButton.type = "button";
    removeButton.className = "vocab-basket-remove-button";
    removeButton.dataset.basketAction = "remove";
    removeButton.setAttribute("aria-label", `Remove "${item.word}" from the basket`);
    removeButton.title = "Remove from basket";
    removeButton.textContent = "×";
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
        empty.textContent = "Nothing saved yet. Use Save for later in the + dialog to note a word you want to look up.";
        vocabBasketList.replaceChildren(empty);
      }
    }
    if (isHTMLElement(vocabBasketDialogStatus)) {
      vocabBasketDialogStatus.textContent = status;
      vocabBasketDialogStatus.hidden = !status;
    }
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

  function render() {
    renderButton();
    renderDialog();
  }

  async function load() {
    if (!api || typeof api.getVocabBasket !== "function") {
      return;
    }
    const requestId = ++loadRequestId;
    try {
      const payload = await api.getVocabBasket();
      if (requestId !== loadRequestId) {
        return;
      }
      items = normalizeVocabBasketItems(payload?.items);
      status = "";
    } catch (error) {
      if (requestId !== loadRequestId) {
        return;
      }
      status = error?.message || "Could not load the basket.";
    }
    render();
  }

  function queueWrite(write) {
    const result = writeQueue.then(write);
    writeQueue = result.catch(() => {});
    return result;
  }

  // Adds words and returns how many were new. `replaceIds` are the items the
  // add dialog was opened from; the server drops any whose word was edited away
  // in the same write, so a failure surfaces here rather than half-applied.
  // `sentences`, when given, pairs one sentence with each word.
  function add(words, sentence = "", { replaceIds = [], sentences = null } = {}) {
    return queueWrite(async () => {
      const payload = await api.addVocabBasketItems(words, sentence, replaceIds, sentences);
      setItems(payload?.items);
      render();
      return Math.max(0, Number(payload?.added) || 0);
    });
  }

  // Removes one id or several in one request. Resolves whether the request
  // succeeded (ids already gone count as removed).
  function remove(idOrIds) {
    const ids = (Array.isArray(idOrIds) ? idOrIds : [idOrIds])
      .filter((id) => id && !pendingIds.has(id));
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
        status = "";
        return true;
      } catch (error) {
        status = error?.message || "Could not remove the word.";
        return false;
      } finally {
        for (const id of ids) {
          pendingIds.delete(id);
        }
        render();
      }
    });
  }

  function open() {
    status = "";
    render();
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
    if (openAddCards(cardItems.map((item) => ({ ...item }))) === false) {
      status = "Cards cannot be created right now. Try again in a moment.";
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
      void remove(item.id);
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
    vocabBasketButton?.addEventListener("click", open);
    closeVocabBasketButton?.addEventListener("click", close);
    vocabBasketList?.addEventListener("click", handleListClick);
    vocabBasketSelectAll?.addEventListener("change", handleSelectAll);
    vocabBasketAddSelectedButton?.addEventListener("click", () => openCards(selectedItems()));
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
    items: () => items.slice(),
    load,
    open,
    openCards,
    remove,
    render,
    selectedIds: () => Array.from(selectedIds),
  };
}
