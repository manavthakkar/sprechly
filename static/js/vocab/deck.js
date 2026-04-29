export const VOCAB_BUCKET_LABELS = {
  all: "All",
  due: "Due",
  new: "New",
  learning: "Learning",
  review: "Review",
};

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
      total: Math.max(0, Number(summary?.total) || 0),
      due: Math.max(0, Number(summary?.due) || 0),
      new: Math.max(0, Number(summary?.new) || 0),
      learning: Math.max(0, Number(summary?.learning) || 0),
      review: Math.max(0, Number(summary?.review) || 0),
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
      if (!context) {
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
        meaning_markdown: meaningMarkdown,
        surface_word: surfaceWord,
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

    if (Math.abs(deltaMs) < 60000) {
      return "Due now";
    }
    if (deltaMs < 0) {
      if (absMinutes < 60) {
        return `${absMinutes}m overdue`;
      }
      const overdueHours = Math.round(absMinutes / 60);
      if (overdueHours < 48) {
        return `${overdueHours}h overdue`;
      }
      return `${Math.round(overdueHours / 24)}d overdue`;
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
    const source = normalizePracticeLineNote(markdown);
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
    return `${text.slice(0, Math.max(0, limit - 1)).trim()}...`;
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
    formatVocabMeaningPreview,
    createVocabReviewSection,
  } = deckHelpers;
  const {
    vocabDeckStatus,
    vocabStartReviewButton,
    vocabExportButton,
    vocabRefreshButton,
    vocabTotalValue,
    vocabDueValue,
    vocabNewValue,
    vocabLearningValue,
    vocabReviewValue,
    vocabReviewMeta,
    vocabReviewCard,
    vocabRevealButton,
    vocabRatingButtons,
    vocabEndReviewButton,
    vocabBrowseMeta,
    vocabBrowserControls,
    vocabSearchInput,
    vocabCardList,
    vocabFilterButtons,
    vocabRatingButtonList,
  } = refs;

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
  }

  function syncFilterUi() {
    for (const button of vocabFilterButtons) {
      const active = button.dataset.vocabBucket === state.vocabDeck.bucket;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    }
  }

  function renderSummary() {
    const summary = state.vocabDeck.summary;
    vocabTotalValue.textContent = String(summary.total);
    vocabDueValue.textContent = String(summary.due);
    vocabNewValue.textContent = String(summary.new);
    vocabLearningValue.textContent = String(summary.learning);
    vocabReviewValue.textContent = String(summary.review);
  }

  function renderReviewCard() {
    const review = state.vocabDeck.review;
    const card = currentReviewCard();
    const backendBlocked = vocabBackendBlocked();
    vocabReviewCard.innerHTML = "";
    vocabReviewCard.classList.toggle("vocab-review-card-empty", !card || review.loading || Boolean(review.error));

    if (backendBlocked) {
      vocabReviewMeta.textContent = "Server restart required.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = vocabBackendUnavailableMessage();
      vocabReviewCard.append(copy);
    } else if (!review.active) {
      vocabReviewMeta.textContent = state.vocabDeck.summary.due
        ? `${state.vocabDeck.summary.due} due now.`
        : "No cards due right now.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = state.vocabDeck.summary.due
        ? "Start Review to begin a focused session. Browse will be hidden until you end the session."
        : "Nothing is due right now. Save more words or come back when review cards are due.";
      vocabReviewCard.append(copy);
    } else if (review.loading) {
      vocabReviewMeta.textContent = "Loading due cards...";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "Loading review queue...";
      vocabReviewCard.append(copy);
    } else if (review.error) {
      vocabReviewMeta.textContent = "Could not load review cards.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = review.error;
      vocabReviewCard.append(copy);
    } else if (!card) {
      vocabReviewMeta.textContent = state.vocabDeck.summary.total
        ? "Nothing is due right now."
        : "No cards saved yet.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = state.vocabDeck.summary.total
        ? "You are caught up. Save more words or come back when cards are due."
        : "Save a few words in Practice to start your review deck.";
      vocabReviewCard.append(copy);
    } else {
      vocabReviewMeta.textContent = `${review.currentIndex + 1} of ${review.cards.length} due cards`;

      const eyebrow = root.createElement("span");
      eyebrow.className = "vocab-card-kicker";
      eyebrow.textContent = review.revealed ? "Answer" : "Prompt";

      const word = root.createElement("strong");
      word.className = "vocab-review-word";
      word.textContent = card.word || card.surface_word;

      const due = root.createElement("p");
      due.className = "vocab-review-due";
      due.textContent = card.is_due ? "Due now" : (formatVocabDueLabel(card.srs.due_at) || "Ready");

      vocabReviewCard.append(eyebrow, word);
      if (card.surface_word && card.word && card.surface_word.toLocaleLowerCase() !== card.word.toLocaleLowerCase()) {
        const surface = root.createElement("p");
        surface.className = "vocab-review-due";
        surface.textContent = `Seen as ${card.surface_word}`;
        vocabReviewCard.append(surface);
      }
      vocabReviewCard.append(due);

      if (!review.revealed) {
        const hint = root.createElement("p");
        hint.className = "vocab-review-hint";
        hint.textContent = "Recall the meaning before revealing the answer.";
        vocabReviewCard.append(hint);
      } else {
        const contexts = card.contexts.slice(0, 2);
        const promotedMeaningContext = firstVocabMarkdownMeaningContext(contexts);
        const promotedMeaningMarkdown = normalizePracticeLineNote(promotedMeaningContext?.meaning_markdown);
        const reviewContexts = promotedMeaningContext
          ? contexts.filter((context) => context !== promotedMeaningContext)
          : contexts;

        if (promotedMeaningContext) {
          const sentenceSection = createVocabReviewSection("Sentence");
          const sentenceBlock = root.createElement("div");
          sentenceBlock.className = "vocab-review-context";

          const sentence = root.createElement("p");
          sentence.className = "vocab-review-context-text";
          sentence.textContent = promotedMeaningContext.context;
          sentenceBlock.append(sentence);

          const sourceTitle = formatVocabContextMeta(promotedMeaningContext);
          if (sourceTitle) {
            const sourceBlock = root.createElement("div");
            sourceBlock.className = "vocab-review-context-meaning";
            const sourceLabel = root.createElement("p");
            sourceLabel.className = "field-label vocab-review-context-label";
            sourceLabel.textContent = "Source";
            const sourceText = root.createElement("p");
            sourceText.className = "vocab-review-context-meta";
            sourceText.textContent = sourceTitle;
            sourceBlock.append(sourceLabel, sourceText);
            sentenceBlock.append(sourceBlock);
          }

          sentenceSection.append(sentenceBlock);
          vocabReviewCard.append(sentenceSection);
        }

        if (promotedMeaningMarkdown) {
          const markdownMeaningSection = createVocabReviewSection("Meaning");
          const markdownMeaningPreview = root.createElement("div");
          markdownMeaningPreview.className = "notes-preview vocab-review-markdown";
          renderMarkdownPreview(markdownMeaningPreview, promotedMeaningMarkdown, {
            emptyMessage: "No meaning saved for this card.",
          });
          markdownMeaningSection.append(markdownMeaningPreview);
          vocabReviewCard.append(markdownMeaningSection);
        }

        if (reviewContexts.length) {
          const contextSection = createVocabReviewSection("Contexts");

          for (const context of reviewContexts) {
            const block = root.createElement("div");
            block.className = "vocab-review-context";

            const sentence = root.createElement("p");
            sentence.className = "vocab-review-context-text";
            sentence.textContent = context.context;

            const meaningMarkdown = normalizePracticeLineNote(context.meaning_markdown);
            const contextMeaningBlock = root.createElement("div");
            contextMeaningBlock.className = "vocab-review-context-meaning";
            const contextMeaningLabel = root.createElement("p");
            contextMeaningLabel.className = "field-label vocab-review-context-label";
            contextMeaningLabel.textContent = "Meaning";

            const sourceTitle = formatVocabContextMeta(context);
            const sourceBlock = root.createElement("div");
            sourceBlock.className = "vocab-review-context-meaning";
            const sourceLabel = root.createElement("p");
            sourceLabel.className = "field-label vocab-review-context-label";
            sourceLabel.textContent = "Source";
            const sourceText = root.createElement("p");
            sourceText.className = "vocab-review-context-meta";
            sourceText.textContent = sourceTitle;

            block.append(sentence);
            if (meaningMarkdown) {
              const contextMeaningPreview = root.createElement("div");
              contextMeaningPreview.className = "notes-preview vocab-review-markdown";
              renderMarkdownPreview(contextMeaningPreview, meaningMarkdown, {
                emptyMessage: "No meaning saved for this context.",
              });
              contextMeaningBlock.append(contextMeaningLabel, contextMeaningPreview);
              block.append(contextMeaningBlock);
            }
            if (sourceTitle) {
              sourceBlock.append(sourceLabel, sourceText);
              block.append(sourceBlock);
            }
            contextSection.append(block);
          }

          vocabReviewCard.append(contextSection);
        }
      }
    }

    vocabRevealButton.disabled = backendBlocked || !review.active || !card || review.loading || review.revealed;
    vocabRatingButtons.hidden = backendBlocked || !review.active || !card || !review.revealed;
    for (const button of vocabRatingButtonList) {
      button.disabled = backendBlocked || !review.active || !card || review.loading || !review.revealed;
    }
    vocabEndReviewButton.hidden = !review.active;
    vocabEndReviewButton.disabled = backendBlocked || !review.active;
    vocabStartReviewButton.disabled = backendBlocked || review.loading || review.active || state.vocabDeck.summary.due === 0;
  }

  function renderCardList() {
    vocabCardList.innerHTML = "";
    const cards = state.vocabDeck.cards;
    const backendBlocked = vocabBackendBlocked();
    const reviewActive = state.vocabDeck.review.active;

    if (reviewActive) {
      vocabBrowseMeta.textContent = "Browse is hidden during review.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "End the current review session to browse saved cards again.";
      vocabCardList.append(copy);
      return;
    }

    if (backendBlocked) {
      vocabBrowseMeta.textContent = "Server restart required.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = vocabBackendUnavailableMessage();
      vocabCardList.append(copy);
      return;
    }

    if (state.vocabDeck.loading) {
      vocabBrowseMeta.textContent = "Loading saved cards...";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = "Loading vocabulary...";
      vocabCardList.append(copy);
      return;
    }

    if (state.vocabDeck.error) {
      vocabBrowseMeta.textContent = "Could not load saved cards.";
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = state.vocabDeck.error;
      vocabCardList.append(copy);
      return;
    }

    const bucketLabel = bucketLabels[state.vocabDeck.bucket] || "All";
    vocabBrowseMeta.textContent = `${cards.length} ${bucketLabel.toLowerCase()} card${cards.length === 1 ? "" : "s"} shown • ${state.vocabDeck.summary.due} due now`;

    if (!cards.length) {
      const copy = root.createElement("p");
      copy.className = "vocab-empty-copy";
      copy.textContent = state.vocabDeck.summary.total
        ? "No cards match the current search or filter."
        : "No saved vocabulary yet.";
      vocabCardList.append(copy);
      return;
    }

    for (const card of cards) {
      const item = root.createElement("article");
      item.className = "vocab-card-item";
      if (card.is_due) {
        item.classList.add("is-due");
      }

      const head = root.createElement("div");
      head.className = "vocab-card-head";

      const titleWrap = root.createElement("div");
      const title = root.createElement("strong");
      title.className = "vocab-card-word";
      title.textContent = card.word || card.surface_word;
      titleWrap.append(title);

      const sub = root.createElement("p");
      sub.className = "vocab-card-subtitle";
      sub.textContent = card.is_due ? "Due now" : (formatVocabDueLabel(card.srs.due_at) || "Ready");
      titleWrap.append(sub);

      const badge = root.createElement("span");
      badge.className = "vocab-card-badge";
      badge.textContent = card.is_due ? "Due" : (bucketLabels[card.bucket] || "Card");

      head.append(titleWrap, badge);
      item.append(head);

      const meaningPreview = formatVocabMeaningPreview(card);
      if (meaningPreview) {
        const meaning = root.createElement("p");
        meaning.className = "vocab-card-meaning";
        meaning.textContent = meaningPreview;
        item.append(meaning);
      }

      const metaRow = [];
      if (card.surface_word && card.word && card.surface_word.toLocaleLowerCase() !== card.word.toLocaleLowerCase()) {
        metaRow.push(`Seen as ${card.surface_word}`);
      }
      if (metaRow.length) {
        const meta = root.createElement("p");
        meta.className = "vocab-card-meta";
        meta.textContent = metaRow.join(" • ");
        item.append(meta);
      }

      if (card.contexts.length) {
        const contexts = root.createElement("div");
        contexts.className = "vocab-card-contexts";
        for (const context of card.contexts.slice(0, 2)) {
          const contextBlock = root.createElement("div");
          contextBlock.className = "vocab-card-context";

          const sentence = root.createElement("p");
          sentence.className = "vocab-card-context-text";
          sentence.textContent = context.context;

          const contextMeta = root.createElement("p");
          contextMeta.className = "vocab-card-context-meta";
          contextMeta.textContent = formatVocabContextMeta(context);

          contextBlock.append(sentence);
          if (contextMeta.textContent) {
            contextBlock.append(contextMeta);
          }
          contexts.append(contextBlock);
        }
        item.append(contexts);
      }

      vocabCardList.append(item);
    }
  }

  function render() {
    const backendBlocked = vocabBackendBlocked();
    const reviewActive = state.vocabDeck.review.active;
    renderSummary();
    syncFilterUi();
    renderReviewCard();
    renderCardList();
    vocabRefreshButton.disabled = backendBlocked;
    vocabExportButton.disabled = backendBlocked;
    vocabBrowserControls.hidden = reviewActive;
    vocabSearchInput.disabled = backendBlocked || reviewActive;
    for (const button of vocabFilterButtons) {
      button.disabled = backendBlocked || reviewActive;
    }
  }

  return {
    setStatus,
    currentReviewCard,
    endReviewSession,
    syncFilterUi,
    renderSummary,
    renderReviewCard,
    renderCardList,
    render,
  };
}

export function createVocabDeckController({
  state,
  api,
  refs = {},
  helpers,
  renderer,
  vocabBackendBlocked = () => false,
  vocabBackendUnavailableMessage = () => "",
  normalizePracticeLineNote = defaultNormalizePracticeLineNote,
  renderMarkdownPreview = defaultRenderMarkdownPreview,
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
    root,
  });
  const {
    normalizeVocabSummary,
    normalizeSavedVocabCard,
  } = deckHelpers;
  const {
    vocabStartReviewButton,
    vocabRefreshButton,
    vocabExportButton,
    vocabRevealButton,
    vocabEndReviewButton,
    vocabRatingButtonList,
    vocabSearchInput,
    vocabFilterButtons,
  } = refs;
  let searchDebounceTimer = null;
  let eventsBound = false;

  function setStatus(text, tone = "") {
    deckRenderer.setStatus(text, tone);
  }

  function currentReviewCard() {
    return deckRenderer.currentReviewCard();
  }

  function endReviewSession(options) {
    deckRenderer.endReviewSession(options);
  }

  function syncFilterUi() {
    deckRenderer.syncFilterUi();
  }

  function render() {
    deckRenderer.render();
  }

  async function loadDeck({ silent = false } = {}) {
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

    const requestId = ++state.vocabDeck.requestId;
    state.vocabDeck.loading = true;
    state.vocabDeck.error = "";
    if (!silent) {
      setStatus("Loading saved vocabulary...");
    }
    render();

    try {
      const payload = await api.getVocabDeck({
        query: state.vocabDeck.query,
        bucket: state.vocabDeck.bucket,
      });
      if (requestId !== state.vocabDeck.requestId) {
        return;
      }

      state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
      state.vocabDeck.cards = Array.isArray(payload.cards)
        ? payload.cards.map((card) => normalizeSavedVocabCard(card))
        : [];
      state.vocabDeck.error = "";
      state.vocabDeck.loading = false;
      state.vocabDeck.needsRefresh = false;
      if (!state.vocabDeck.review.loading && !state.vocabDeck.review.error) {
        setStatus("");
      }
    } catch (error) {
      if (requestId !== state.vocabDeck.requestId) {
        return;
      }
      state.vocabDeck.loading = false;
      state.vocabDeck.error = error?.message || "Could not load saved cards.";
      if (!silent) {
        setStatus(state.vocabDeck.error, "error");
      }
    }

    render();
  }

  async function loadReviewQueue({ silent = false } = {}) {
    if (vocabBackendBlocked()) {
      state.vocabDeck.review.loading = false;
      state.vocabDeck.review.error = "";
      state.vocabDeck.review.cards = [];
      state.vocabDeck.review.currentIndex = 0;
      state.vocabDeck.review.revealed = false;
      if (!silent) {
        setStatus(vocabBackendUnavailableMessage(), "error");
      }
      render();
      return;
    }

    const requestId = ++state.vocabDeck.review.requestId;
    state.vocabDeck.review.loading = true;
    state.vocabDeck.review.error = "";
    render();

    try {
      const payload = await api.getVocabReview({ limit: 20 });
      if (requestId !== state.vocabDeck.review.requestId) {
        return;
      }

      state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
      state.vocabDeck.review.cards = Array.isArray(payload.cards)
        ? payload.cards.map((card) => normalizeSavedVocabCard(card))
        : [];
      state.vocabDeck.review.currentIndex = 0;
      state.vocabDeck.review.revealed = false;
      state.vocabDeck.review.error = "";
      state.vocabDeck.review.loading = false;
      state.vocabDeck.needsRefresh = false;
      if (!state.vocabDeck.loading) {
        setStatus("");
      }
      if (state.vocabDeck.review.active && !state.vocabDeck.review.cards.length) {
        endReviewSession({ cancelPending: false });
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

    await Promise.all([
      loadDeck({ silent }),
      loadReviewQueue({ silent }),
    ]);
    state.vocabDeck.needsRefresh = false;
    render();
  }

  async function submitReview(rating) {
    const card = currentReviewCard();
    if (!card) {
      return;
    }

    if (vocabBackendBlocked()) {
      setStatus(vocabBackendUnavailableMessage(), "error");
      render();
      return;
    }

    state.vocabDeck.review.loading = true;
    render();

    try {
      const payload = await api.submitVocabReview({
        card_key: card.key,
        rating,
      });
      state.vocabDeck.summary = normalizeVocabSummary(payload.summary);
      state.vocabDeck.review.cards.splice(state.vocabDeck.review.currentIndex, 1);
      if (state.vocabDeck.review.currentIndex >= state.vocabDeck.review.cards.length) {
        state.vocabDeck.review.currentIndex = Math.max(0, state.vocabDeck.review.cards.length - 1);
      }
      state.vocabDeck.review.revealed = false;
      state.vocabDeck.review.error = "";
      state.vocabDeck.review.loading = false;
      state.vocabDeck.needsRefresh = true;
      await loadDeck({ silent: true });
      if (!state.vocabDeck.review.cards.length) {
        await loadReviewQueue({ silent: true });
      }
    } catch (error) {
      state.vocabDeck.review.loading = false;
      state.vocabDeck.review.error = error?.message || "Could not save review rating.";
      setStatus(state.vocabDeck.review.error, "error");
    }

    render();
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

    vocabStartReviewButton.addEventListener("click", async () => {
      state.vocabDeck.review.active = true;
      state.vocabDeck.review.revealed = false;
      await loadReviewQueue({ silent: false });
    });

    vocabRefreshButton.addEventListener("click", async () => {
      await refreshData({ silent: false });
    });

    vocabExportButton.addEventListener("click", () => {
      windowRef.location.href = api.vocabExportUrl();
    });

    vocabRevealButton.addEventListener("click", () => {
      if (!currentReviewCard()) {
        return;
      }
      state.vocabDeck.review.revealed = true;
      render();
    });

    vocabEndReviewButton.addEventListener("click", () => {
      endReviewSession({ cancelPending: true });
      render();
    });

    for (const button of vocabRatingButtonList) {
      button.addEventListener("click", async () => {
        const rating = button.dataset.vocabRating;
        if (!rating) {
          return;
        }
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
  }

  return {
    bindEvents,
    clearSearchDebounce,
    currentReviewCard,
    endReviewSession,
    loadDeck,
    loadReviewQueue,
    refreshData,
    render,
    setStatus,
    submitReview,
    syncFilterUi,
  };
}

export function installVocabDeckBridge(target = window) {
  target.sprechlyVocabDeck = {
    VOCAB_BUCKET_LABELS,
    createVocabDeckHelpers,
    createVocabDeckController,
    createVocabDeckRenderer,
  };
}
