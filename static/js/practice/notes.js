import { uiIsGerman } from "../i18n/language.js";

function noop() {}

function defaultNormalizeUiText(text) {
  if (!text) {
    return "";
  }

  return String(text)
    .trim()
    .replace(/\.{3,}$/u, "")
    .replace(/\.$/u, "");
}

function defaultRenderMarkdownPreview(container, markdown, { emptyMessage = "" } = {}) {
  if (!(container instanceof HTMLElement)) {
    return;
  }
  container.textContent = normalizePracticeLineNote(markdown) || emptyMessage;
}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

export function normalizePracticeLineNote(value) {
  return String(value || "")
    .replace(/\r\n?/gu, "\n")
    .trim();
}

export function normalizePracticeNoteDraftValue(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

const GERMAN_ANSWER_RULES = [
  "",
  "Write the whole answer in simple German with short sentences and common words, also the section titles and the table headers.",
  "Use these section titles: Verben, Nomen im Satz, Grammatik im Satz, Ähnliche Beispiele, Konjugation.",
  "Use Swiss spelling: always ss, never ß. Do not use any English.",
];

export function buildSentenceNotesPrompt(sentence) {
  const promptSentence = String(sentence || "").trim();
  return [
    "You are a German language tutor helping a learner understand sentences clearly and simply.",
    "",
    "I will give you a German sentence. You have to provide explanation in a beginner friendly way.",
    "",
    "Respond with only the requested analysis.",
    "Do not add praise, greetings, conversational filler, or closing remarks.",
    "Do not say things like \"Great sentence\", \"Let's break it down\", or \"If you want, I can...\".",
    "Start directly with section 1.",
    ...(uiIsGerman() ? GERMAN_ANSWER_RULES : []),
    "",
    "For the given sentence, provide:",
    "",
    "1. **Verb explanation**",
    "   - Identify the verb or verbs in the sentence",
    "   - Give the infinitive form for each verb (not for common verbs such as sein and haben)",
    "   - Explain the tense and form briefly if useful",
    "   - Say whether the verb is separable (trennbar) or reflexive, if applicable",
    "   - Explain how the verb can be used in everyday German by giving 2 example sentences (if applicable)",
    "",
    "2. **Nouns in the sentence**",
    "   - List the nouns used in the sentence",
    "   - Give the article and gender where relevant",
    "   - State the case each noun is in, if applicable",
    "",
    "3. **Grammar of the sentence**",
    "   - Explain the basic sentence structure and case",
    "   - Mention important grammar points such as prepositions, separable verbs, reflexive usage, or clause structure only if they are actually present (mention case of verb and preposition if applicable)",
    "",
    "4. **Similar examples**",
    "   - Give 2-3 similar sentences with slight variations",
    "",
    "5. **Verb conjugation tables**",
    "   - If applicable, add conjugation tables for the main verb or verbs",
    "   - Include useful tenses one after another",
    "   - Format them as actual Markdown tables, not bullet points",
    "   - Do not make any table wider than 3 columns total",
    "   - If more tenses are needed, create another table instead of adding more columns",
    "   - Keep the tables practical and easy to read",
    "",
    "Keep the explanation clear, simple, and practical.",
    "",
    `Sentence: "${promptSentence}"`,
  ].join("\n");
}

export function createPracticeNotesController({
  state,
  refs = {},
  api,
  callbacks = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    clearNoteDialog,
    clearNoteDialogStatus,
    cancelClearNoteButton,
    confirmClearNoteButton,
    copySentenceButton,
    copySentencePromptButton,
    openNotesButton,
    backToControlsButton,
    notesEditModeButton,
    notesPreviewModeButton,
    notesEditorField,
    notesTextarea,
    notesPreviewSection,
    notesPreview,
    notesStatus,
    notesActions,
    saveNoteButton,
    clearNoteButton,
  } = refs;

  const {
    applyUpdatedLineNoteItem = noop,
    clearActiveVocabHelp = noop,
    currentLine = () => null,
    currentLines = () => [],
    normalizeUiText = defaultNormalizeUiText,
    renderMarkdownPreview = defaultRenderMarkdownPreview,
    renderPracticeSidebar = noop,
    setPracticeSidebarMode = noop,
    setSpeechMeaningViewMode = noop,
    vocabMeaningActive = () => false,
    speechMeaningActive = () => false,
    writeClipboardText = async () => {
      throw new Error("Clipboard is unavailable");
    },
  } = callbacks;

  let eventsBound = false;

  function supportsClearNoteDialogElement() {
    return supportsDialogElement(clearNoteDialog);
  }

  function practiceLineById(lineId) {
    const normalizedLineId = Number(lineId) || 0;
    if (!normalizedLineId) {
      return null;
    }
    return currentLines().find((line) => line.id === normalizedLineId) || null;
  }

  function currentLineNoteMarkdown() {
    return normalizePracticeLineNote(currentLine()?.note_markdown);
  }

  function currentLineDisplayNoteMarkdown() {
    const line = currentLine();
    if (!line) {
      return "";
    }
    if (state.notes.draftLineId === line.id) {
      return normalizePracticeLineNote(state.notes.draftMarkdown);
    }
    if (state.notes.lineDrafts.has(line.id)) {
      return normalizePracticeLineNote(state.notes.lineDrafts.get(line.id) || "");
    }
    return normalizePracticeLineNote(line.note_markdown);
  }

  function clearAllNotesDrafts() {
    state.notes.draftLineId = 0;
    state.notes.draftMarkdown = "";
    state.notes.lineDrafts.clear();
  }

  function syncNotesDraftCache(lineId, draftMarkdown) {
    const normalizedLineId = Number(lineId) || 0;
    if (!normalizedLineId) {
      return;
    }

    const line = practiceLineById(normalizedLineId);
    if (!line) {
      state.notes.lineDrafts.delete(normalizedLineId);
      return;
    }

    const normalizedDraftMarkdown = normalizePracticeNoteDraftValue(draftMarkdown);
    const savedNote = normalizePracticeLineNote(line.note_markdown);
    if (normalizePracticeLineNote(normalizedDraftMarkdown) === savedNote) {
      state.notes.lineDrafts.delete(normalizedLineId);
      return;
    }

    state.notes.lineDrafts.set(normalizedLineId, normalizedDraftMarkdown);
  }

  function renderClearNoteDialog() {
    const status = normalizeUiText(state.clearNoteDialog.status);

    if (clearNoteDialogStatus instanceof HTMLElement) {
      clearNoteDialogStatus.textContent = status;
      clearNoteDialogStatus.hidden = !status;
    }

    if (cancelClearNoteButton instanceof HTMLButtonElement) {
      cancelClearNoteButton.disabled = state.clearNoteDialog.pending;
    }

    if (confirmClearNoteButton instanceof HTMLButtonElement) {
      confirmClearNoteButton.disabled = state.clearNoteDialog.pending || !state.clearNoteDialog.lineId;
      confirmClearNoteButton.classList.toggle("button-loading", state.clearNoteDialog.pending);
      confirmClearNoteButton.textContent = state.clearNoteDialog.pending ? "Clearing" : "Clear";
    }
  }

  function focusClearNoteDialogPrimaryAction() {
    viewport.requestAnimationFrame(() => {
      if (cancelClearNoteButton instanceof HTMLButtonElement && !cancelClearNoteButton.disabled) {
        cancelClearNoteButton.focus();
      }
    });
  }

  function closeClearNoteDialog({ restoreFocus = true } = {}) {
    const returnFocusTarget = restoreFocus ? state.clearNoteDialog.returnFocus : null;
    state.clearNoteDialog.open = false;
    state.clearNoteDialog.pending = false;
    state.clearNoteDialog.slug = "";
    state.clearNoteDialog.lineId = 0;
    state.clearNoteDialog.persisted = false;
    state.clearNoteDialog.status = "";
    state.clearNoteDialog.returnFocus = null;
    renderClearNoteDialog();

    if (supportsClearNoteDialogElement() && clearNoteDialog.open) {
      clearNoteDialog.close();
    }

    if (!(returnFocusTarget instanceof HTMLElement)) {
      return;
    }

    viewport.requestAnimationFrame(() => {
      if (!root.contains(returnFocusTarget) || returnFocusTarget.hidden) {
        return;
      }
      if ("disabled" in returnFocusTarget && returnFocusTarget.disabled) {
        return;
      }
      returnFocusTarget.focus();
    });
  }

  function openClearNoteDialog() {
    const line = currentLine();
    const slug = String(state.currentItem?.slug || "").trim();
    const savedNote = currentLineNoteMarkdown();
    const draftNote = normalizePracticeLineNote(state.notes.draftMarkdown);
    const hasAnythingToClear = Boolean(savedNote || draftNote);
    if (!line || !hasAnythingToClear || state.notes.saving) {
      return;
    }

    state.clearNoteDialog.open = true;
    state.clearNoteDialog.pending = false;
    state.clearNoteDialog.slug = slug;
    state.clearNoteDialog.lineId = line.id;
    state.clearNoteDialog.persisted = Boolean(savedNote);
    state.clearNoteDialog.status = "";
    state.clearNoteDialog.returnFocus = clearNoteButton instanceof HTMLButtonElement
      ? clearNoteButton
      : notesTextarea;

    if (!supportsClearNoteDialogElement()) {
      const confirmed = viewport.confirm("Clear this note? This will remove the note for the current line.");
      if (!confirmed) {
        closeClearNoteDialog();
        return;
      }
      void confirmClearNote();
      return;
    }

    renderClearNoteDialog();

    if (!clearNoteDialog.open) {
      clearNoteDialog.showModal();
      focusClearNoteDialogPrimaryAction();
      return;
    }

    focusClearNoteDialogPrimaryAction();
  }

  async function confirmClearNote() {
    const slug = String(state.clearNoteDialog.slug || "").trim();
    const lineId = Number(state.clearNoteDialog.lineId) || 0;
    if (!lineId || state.clearNoteDialog.pending) {
      return;
    }

    if (!state.clearNoteDialog.persisted) {
      state.notes.draftMarkdown = "";
      syncNotesDraftCache(lineId, "");
      state.notes.viewMode = "edit";
      state.notes.status = "";
      state.notes.error = false;
      closeClearNoteDialog({ restoreFocus: false });
      renderPracticeSidebar();
      return;
    }

    state.clearNoteDialog.pending = true;
    state.clearNoteDialog.status = "";
    state.notes.saving = true;
    renderClearNoteDialog();
    renderPracticeNotes();

    try {
      const updatedItem = await api.updateLibraryLineNote({
        slug,
        line_id: lineId,
        note_markdown: "",
      });
      applyUpdatedLineNoteItem(updatedItem);
      state.notes.lineDrafts.delete(lineId);
      closeClearNoteDialog({ restoreFocus: false });
      syncNotesDraftForCurrentLine({
        preserveViewMode: false,
        resetStatus: false,
        persistCurrentDraft: false,
      });
      state.notes.viewMode = "edit";
      state.notes.status = "Note cleared";
      state.notes.error = false;
    } catch (error) {
      state.clearNoteDialog.pending = false;
      state.clearNoteDialog.status = error?.message || "Could not clear note";
      state.notes.error = true;
      renderClearNoteDialog();
      return;
    } finally {
      state.notes.saving = false;
      renderPracticeSidebar();
    }
  }

  function noteDraftDirty() {
    const line = currentLine();
    if (!line || state.notes.draftLineId !== line.id) {
      return false;
    }
    return normalizePracticeLineNote(state.notes.draftMarkdown) !== currentLineNoteMarkdown();
  }

  function syncNotesDraftForCurrentLine({
    preserveViewMode = false,
    resetStatus = true,
    persistCurrentDraft = true,
  } = {}) {
    if (persistCurrentDraft) {
      syncNotesDraftCache(state.notes.draftLineId, state.notes.draftMarkdown);
    }

    const line = currentLine();
    const lineId = line?.id || 0;
    const savedNote = normalizePracticeLineNote(line?.note_markdown);
    const hasCachedDraft = Boolean(lineId) && state.notes.lineDrafts.has(lineId);
    state.notes.draftLineId = lineId;
    state.notes.draftMarkdown = hasCachedDraft
      ? state.notes.lineDrafts.get(lineId) || ""
      : savedNote;
    if (!preserveViewMode) {
      state.notes.viewMode = hasCachedDraft ? "edit" : (savedNote ? "preview" : "edit");
    }
    if (resetStatus) {
      state.notes.status = "";
      state.notes.error = false;
    }
  }

  function renderPracticeNotes() {
    const line = currentLine();
    const hasActiveLine = Boolean(state.currentItem && line);
    const previewMode = state.notes.viewMode === "preview";
    const dirty = noteDraftDirty();
    const savedNote = currentLineNoteMarkdown();
    const draftNote = normalizePracticeLineNote(state.notes.draftMarkdown);
    const requiresClearAction = !draftNote && Boolean(savedNote);

    if (notesTextarea instanceof HTMLTextAreaElement) {
      const nextValue = hasActiveLine ? state.notes.draftMarkdown : "";
      if (notesTextarea.value !== nextValue) {
        notesTextarea.value = nextValue;
      }
      notesTextarea.disabled = !hasActiveLine || state.notes.saving || previewMode;
    }
    if (notesEditModeButton instanceof HTMLButtonElement) {
      notesEditModeButton.classList.toggle("active", !previewMode);
      notesEditModeButton.setAttribute("aria-selected", previewMode ? "false" : "true");
      notesEditModeButton.disabled = !hasActiveLine || state.notes.saving;
    }
    if (notesPreviewModeButton instanceof HTMLButtonElement) {
      notesPreviewModeButton.classList.toggle("active", previewMode);
      notesPreviewModeButton.setAttribute("aria-selected", previewMode ? "true" : "false");
      notesPreviewModeButton.disabled = !hasActiveLine || state.notes.saving;
    }
    if (notesEditorField instanceof HTMLElement) {
      notesEditorField.hidden = previewMode;
    }
    if (notesPreviewSection instanceof HTMLElement) {
      notesPreviewSection.hidden = !previewMode;
    }
    if (notesActions instanceof HTMLElement) {
      notesActions.hidden = previewMode;
    }
    if (saveNoteButton instanceof HTMLButtonElement) {
      saveNoteButton.disabled = !hasActiveLine || state.notes.saving || !dirty || requiresClearAction;
      saveNoteButton.textContent = state.notes.saving
        ? "Saving…"
        : (savedNote ? "Update note" : "Save note");
    }
    if (clearNoteButton instanceof HTMLButtonElement) {
      clearNoteButton.disabled = !hasActiveLine || state.notes.saving || (!draftNote && !savedNote);
    }
    if (notesStatus instanceof HTMLElement) {
      const helperStatus = !state.notes.status
        ? (requiresClearAction ? "Use Clear note to remove this note" : (dirty ? "Unsaved changes" : ""))
        : "";
      notesStatus.textContent = normalizeUiText(state.notes.status || helperStatus);
      notesStatus.classList.toggle("is-error", state.notes.error);
    }

    renderMarkdownPreview(notesPreview, hasActiveLine ? state.notes.draftMarkdown : "", {
      emptyMessage: hasActiveLine
        ? "No note saved for this line yet."
        : "Open or create a practice set first.",
    });
  }

  function setPracticeNotesViewMode(mode) {
    const nextMode = mode === "preview" ? "preview" : "edit";
    if (state.notes.viewMode === nextMode) {
      return;
    }
    state.notes.viewMode = nextMode;
    renderPracticeNotes();
  }

  async function saveCurrentLineNote() {
    const line = currentLine();
    const slug = String(state.currentItem?.slug || "").trim();
    if (!line || !slug) {
      state.notes.status = "Open or create a practice set first";
      state.notes.error = true;
      renderPracticeNotes();
      return;
    }

    state.notes.saving = true;
    state.notes.status = "";
    state.notes.error = false;
    renderPracticeNotes();

    try {
      const updatedItem = await api.updateLibraryLineNote({
        slug,
        line_id: line.id,
        note_markdown: state.notes.draftMarkdown,
      });
      applyUpdatedLineNoteItem(updatedItem);
      state.notes.lineDrafts.delete(line.id);
      syncNotesDraftForCurrentLine({
        preserveViewMode: state.notes.viewMode === "preview",
        resetStatus: false,
        persistCurrentDraft: false,
      });
      state.notes.status = normalizePracticeLineNote(state.notes.draftMarkdown)
        ? "Note saved"
        : "Note cleared";
      state.notes.error = false;
    } catch (error) {
      state.notes.status = error?.message || "Could not save note";
      state.notes.error = true;
    } finally {
      state.notes.saving = false;
      renderPracticeSidebar();
    }
  }

  function clearCurrentLineNoteDraft() {
    openClearNoteDialog();
  }

  async function copyCurrentLineSentence() {
    const line = currentLine();
    if (!line?.german) {
      state.notes.status = "No active sentence to copy";
      state.notes.error = true;
      renderPracticeNotes();
      return;
    }

    try {
      await writeClipboardText(line.german);
      state.notes.status = "Sentence copied";
      state.notes.error = false;
    } catch (error) {
      state.notes.status = error?.message || "Could not copy sentence";
      state.notes.error = true;
    }

    renderPracticeNotes();
  }

  async function copyCurrentLineSentenceWithPrompt() {
    const line = currentLine();
    if (!line?.german) {
      state.notes.status = "No active sentence to copy";
      state.notes.error = true;
      renderPracticeNotes();
      return;
    }

    try {
      await writeClipboardText(buildSentenceNotesPrompt(line.german));
      state.notes.status = "Sentence prompt copied";
      state.notes.error = false;
    } catch (error) {
      state.notes.status = error?.message || "Could not copy sentence prompt";
      state.notes.error = true;
    }

    renderPracticeNotes();
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (cancelClearNoteButton instanceof HTMLButtonElement) {
      cancelClearNoteButton.addEventListener("click", () => {
        closeClearNoteDialog();
      });
    }
    if (confirmClearNoteButton instanceof HTMLButtonElement) {
      confirmClearNoteButton.addEventListener("click", async () => {
        await confirmClearNote();
      });
    }
    if (supportsClearNoteDialogElement()) {
      clearNoteDialog.addEventListener("cancel", (event) => {
        if (state.clearNoteDialog.pending) {
          event.preventDefault();
          return;
        }
        event.preventDefault();
        closeClearNoteDialog();
      });

      clearNoteDialog.addEventListener("click", (event) => {
        if (state.clearNoteDialog.pending || event.target !== clearNoteDialog) {
          return;
        }
        closeClearNoteDialog();
      });
    }
    if (copySentenceButton instanceof HTMLButtonElement) {
      copySentenceButton.addEventListener("click", async () => {
        await copyCurrentLineSentence();
      });
    }
    if (copySentencePromptButton instanceof HTMLButtonElement) {
      copySentencePromptButton.addEventListener("click", async () => {
        await copyCurrentLineSentenceWithPrompt();
      });
    }
    if (openNotesButton instanceof HTMLButtonElement) {
      openNotesButton.addEventListener("click", () => {
        setPracticeSidebarMode("notes");
      });
    }
    if (backToControlsButton instanceof HTMLButtonElement) {
      backToControlsButton.addEventListener("click", () => {
        if (vocabMeaningActive() || speechMeaningActive()) {
          clearActiveVocabHelp();
          return;
        }
        setPracticeSidebarMode("control");
      });
    }
    if (notesEditModeButton instanceof HTMLButtonElement) {
      notesEditModeButton.addEventListener("click", () => {
        if (vocabMeaningActive() || speechMeaningActive()) {
          setSpeechMeaningViewMode("edit");
          return;
        }
        setPracticeNotesViewMode("edit");
      });
    }
    if (notesPreviewModeButton instanceof HTMLButtonElement) {
      notesPreviewModeButton.addEventListener("click", () => {
        if (vocabMeaningActive() || speechMeaningActive()) {
          setSpeechMeaningViewMode("preview");
          return;
        }
        setPracticeNotesViewMode("preview");
      });
    }
    if (notesTextarea instanceof HTMLTextAreaElement) {
      notesTextarea.addEventListener("input", () => {
        state.notes.draftMarkdown = normalizePracticeNoteDraftValue(notesTextarea.value);
        syncNotesDraftCache(state.notes.draftLineId, state.notes.draftMarkdown);
        state.notes.status = "";
        state.notes.error = false;
        renderPracticeNotes();
      });
    }
    if (saveNoteButton instanceof HTMLButtonElement) {
      saveNoteButton.addEventListener("click", async () => {
        await saveCurrentLineNote();
      });
    }
    if (clearNoteButton instanceof HTMLButtonElement) {
      clearNoteButton.addEventListener("click", () => {
        clearCurrentLineNoteDraft();
      });
    }
  }

  return {
    bindEvents,
    clearAllNotesDrafts,
    clearCurrentLineNoteDraft,
    closeClearNoteDialog,
    confirmClearNote,
    copyCurrentLineSentence,
    copyCurrentLineSentenceWithPrompt,
    currentLineDisplayNoteMarkdown,
    currentLineNoteMarkdown,
    noteDraftDirty,
    renderClearNoteDialog,
    renderPracticeNotes,
    saveCurrentLineNote,
    setPracticeNotesViewMode,
    syncNotesDraftCache,
    syncNotesDraftForCurrentLine,
  };
}
