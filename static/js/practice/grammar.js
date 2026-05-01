function noop() {}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

export function createPracticeGrammarController({
  state,
  refs = {},
  api,
  callbacks = {},
  preferences = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    grammarLegendButton,
    grammarLegendDialog,
    grammarLegendDialogTitle,
    grammarLegendDialogText,
    grammarDialogStatus,
    grammarImportPanel,
    grammarExistingPanel,
    grammarCopyPromptButton,
    grammarImportTextarea,
    grammarImportButton,
    grammarMainToggleButton,
    grammarTranscriptToggleButton,
    sentenceCard,
  } = refs;

  const {
    applyUpdatedSavedItem = noop,
    currentLine = () => null,
    currentLines = () => [],
    currentSessionIsSpeech = () => false,
    pausePlaybackForGrammarDialog = async () => {},
    refreshTranscriptIfVisible = noop,
    setSentenceCardFromLine = noop,
    tokenizePracticeGerman = () => ({ tokens: [] }),
    writeClipboardText = async () => {
      throw new Error("Clipboard is unavailable");
    },
  } = callbacks;

  const {
    GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main",
    GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript",
    persistBooleanPreference = noop,
  } = preferences;

  let eventsBound = false;

  function lineHasGrammarAnnotations(line) {
    return Boolean(line?.annotations?.highlights?.length);
  }

  function lineHasStoredGrammarAnnotations(line) {
    return Boolean(line?.annotations && Array.isArray(line.annotations.highlights));
  }

  function currentItemHasGrammarAnnotations() {
    return currentLines().some((line) => lineHasGrammarAnnotations(line));
  }

  function currentItemHasStoredGrammarAnnotations() {
    return currentLines().some((line) => lineHasStoredGrammarAnnotations(line));
  }

  function currentItemSupportsGrammarHints() {
    return Boolean(String(state.currentItem?.slug || "").trim() && currentLines().length);
  }

  function currentItemCanImportGrammarAnnotations() {
    return currentItemSupportsGrammarHints();
  }

  function currentItemNeedsGrammarImport() {
    return currentItemCanImportGrammarAnnotations()
      && !currentItemHasStoredGrammarAnnotations();
  }

  function resetGrammarImportState({ clearText = true, invalidatePending = false } = {}) {
    if (clearText) {
      state.grammarImport.text = "";
    }
    if (invalidatePending) {
      state.grammarImport.requestId += 1;
    }
    state.grammarImport.importing = false;
    state.grammarImport.status = "";
    state.grammarImport.error = false;
  }

  function setGrammarImportStatus(text, { error = false } = {}) {
    state.grammarImport.status = String(text || "").trim();
    state.grammarImport.error = error && Boolean(state.grammarImport.status);
  }

  function grammarAnnotationPromptItems(item) {
    if (!Array.isArray(item?.lines)) {
      return [];
    }
    return item.lines.map((line) => ({
      id: Number(line?.id) || 0,
      german: String(line?.german || "").trim(),
      tokens: tokenizePracticeGerman(line?.german || "").tokens,
    })).filter((line) => line.id > 0 && line.german && line.tokens.length);
  }

  function buildGrammarAnnotationPrompt(item) {
    const promptItems = grammarAnnotationPromptItems(item);

    return [
      "You are a German tutor preparing inline grammar hints for a learner.",
      "",
      "Return final JSON only.",
      "Do not output analysis, reasoning, notes, explanations, or status messages.",
      "Do not write prose before or after the JSON.",
      "Do not mention fixes, errors, or line numbers in prose.",
      "Do not wrap the response in markdown code fences.",
      "The first character of your response must be { and the last character must be }.",
      "Your response must be directly parseable by JSON.parse without any cleanup.",
      "Preserve one output item per input item. Do not merge, split, omit, or reorder items.",
      "",
      "Requirements:",
      `- Return exactly ${promptItems.length} annotation items inside {\"annotations\":[...]}.`,
      "- Include every id exactly once.",
      "- Use only the provided token indexes.",
      "- Use noun_gender only for visible noun phrase tokens whose gender is clear in context. Highlight the noun itself and also any article or determiner token in the same phrase that visibly marks the same gender.",
      "- Allowed gender values are masculine, feminine, neuter, and plural.",
      "- For plural noun phrases, use gender plural for the noun itself and any article or determiner token in the same phrase that clearly marks plural. Do not assign masculine, feminine, or neuter to plural noun phrases.",
      "- If a line has no valid noun highlights, return an empty highlights array.",
      "",
      "Output schema example:",
      JSON.stringify(
        {
          annotations: [
            {
              id: 1,
              highlights: [
                {
                  type: "noun_gender",
                  token_index: 0,
                  gender: "plural",
                  surface: "Die",
                },
                {
                  type: "noun_gender",
                  token_index: 1,
                  gender: "plural",
                  surface: "Kinder",
                },
              ],
            },
          ],
        },
        null,
        2,
      ),
      "",
      `Text title: ${String(item?.title || "").trim()}`,
      `Text slug: ${String(item?.slug || "").trim()}`,
      "",
      "Full text:",
      promptItems.map((line) => line.german).join("\n"),
      "",
      "Line items:",
      JSON.stringify({ annotations_request: promptItems }, null, 2),
    ].join("\n");
  }

  function supportsGrammarLegendDialogElement() {
    return supportsDialogElement(grammarLegendDialog);
  }

  function focusGrammarLegendDialogPrimaryAction() {
    viewport.requestAnimationFrame(() => {
      if (
        currentItemCanImportGrammarAnnotations()
        && !currentItemHasGrammarAnnotations()
        && grammarCopyPromptButton instanceof HTMLButtonElement
        && !grammarCopyPromptButton.disabled
      ) {
        grammarCopyPromptButton.focus();
        return;
      }

      if (
        grammarMainToggleButton instanceof HTMLButtonElement
        && !grammarMainToggleButton.disabled
      ) {
        grammarMainToggleButton.focus();
        return;
      }

      if (
        grammarTranscriptToggleButton instanceof HTMLButtonElement
        && !grammarTranscriptToggleButton.disabled
      ) {
        grammarTranscriptToggleButton.focus();
        return;
      }

      if (
        grammarImportButton instanceof HTMLButtonElement
        && !grammarImportButton.disabled
      ) {
        grammarImportButton.focus();
      }
    });
  }

  function renderGrammarHintDialogControls() {
    const hintsAvailable = currentItemHasGrammarAnnotations();
    const speechSession = currentSessionIsSpeech();

    if (grammarMainToggleButton instanceof HTMLButtonElement) {
      const mainSetting = grammarMainToggleButton.closest(".grammar-dialog-setting");
      const mainLabel = mainSetting?.querySelector(".grammar-dialog-setting-label");
      const mainNote = mainSetting?.querySelector(".grammar-dialog-setting-note");
      if (mainLabel instanceof HTMLElement) {
        mainLabel.textContent = speechSession ? "Speech Script" : "Main Text";
      }
      if (mainNote instanceof HTMLElement) {
        mainNote.textContent = speechSession ? "Speech mode text" : "Top German sentence card";
      }
      grammarMainToggleButton.textContent = state.showGrammarHintsMain ? "On" : "Off";
      grammarMainToggleButton.disabled = !hintsAvailable;
      grammarMainToggleButton.title = hintsAvailable
        ? (speechSession ? "Show grammar hints in the speech script." : "Show grammar hints in the main text.")
        : "Grammar hints not available for this text";
      grammarMainToggleButton.setAttribute(
        "aria-label",
        speechSession ? "Speech script grammar hints" : "Main text grammar hints",
      );
      grammarMainToggleButton.setAttribute("aria-pressed", state.showGrammarHintsMain ? "true" : "false");
    }

    if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
      const transcriptSetting = grammarTranscriptToggleButton.closest(".grammar-dialog-setting");
      if (transcriptSetting instanceof HTMLElement) {
        transcriptSetting.hidden = speechSession;
      }
      grammarTranscriptToggleButton.textContent = state.showGrammarHintsTranscript ? "On" : "Off";
      grammarTranscriptToggleButton.disabled = speechSession || !hintsAvailable;
      grammarTranscriptToggleButton.title = hintsAvailable
        ? "Show grammar hints in the context and script transcript."
        : "Grammar hints not available for this text";
      grammarTranscriptToggleButton.setAttribute("aria-label", "Context and script grammar hints");
      grammarTranscriptToggleButton.setAttribute("aria-pressed", state.showGrammarHintsTranscript ? "true" : "false");
    }
  }

  function renderGrammarLegendDialog() {
    const hasCurrentItem = currentItemCanImportGrammarAnnotations();
    const needsImport = currentItemNeedsGrammarImport();
    const hasStoredHints = currentItemHasStoredGrammarAnnotations();
    const hasVisibleHints = currentItemHasGrammarAnnotations();
    const speechSession = currentSessionIsSpeech();

    if (grammarLegendDialogTitle instanceof HTMLElement) {
      grammarLegendDialogTitle.textContent = needsImport
        ? "Import grammar hints"
        : (hasVisibleHints ? "Grammar hints and legend" : "Replace grammar hints");
    }

    if (grammarLegendDialogText instanceof HTMLElement) {
      if (!hasCurrentItem) {
        grammarLegendDialogText.textContent = "Open or create a practice set first.";
      } else if (needsImport) {
        grammarLegendDialogText.textContent = "This text has no grammar hints yet. Copy the prompt, ask any LLM, and paste the JSON response here.";
      } else if (hasStoredHints && !hasVisibleHints) {
        grammarLegendDialogText.textContent = "Imported annotations for this text did not produce any inline grammar hints. Paste new JSON below to replace them.";
      } else if (speechSession) {
        grammarLegendDialogText.textContent = "The legend shows what each highlight means. Choose whether grammar hints appear in the speech script, or paste new JSON to replace the current annotations.";
      } else {
        grammarLegendDialogText.textContent = "The legend shows what each highlight means. Choose where grammar hints appear below, or paste new JSON to replace the current annotations.";
      }
    }

    if (grammarImportPanel instanceof HTMLElement) {
      grammarImportPanel.hidden = !hasCurrentItem;
    }
    if (grammarExistingPanel instanceof HTMLElement) {
      grammarExistingPanel.hidden = !hasVisibleHints;
    }

    if (grammarCopyPromptButton instanceof HTMLButtonElement) {
      grammarCopyPromptButton.disabled = !hasCurrentItem || state.grammarImport.importing;
    }
    if (grammarImportTextarea instanceof HTMLTextAreaElement) {
      if (grammarImportTextarea.value !== state.grammarImport.text) {
        grammarImportTextarea.value = state.grammarImport.text;
      }
      grammarImportTextarea.disabled = !hasCurrentItem || state.grammarImport.importing;
    }
    if (grammarImportButton instanceof HTMLButtonElement) {
      grammarImportButton.disabled = !hasCurrentItem
        || state.grammarImport.importing
        || !state.grammarImport.text.trim();
      grammarImportButton.classList.toggle("button-loading", state.grammarImport.importing);
      grammarImportButton.textContent = state.grammarImport.importing
        ? "Importing..."
        : (hasStoredHints ? "Replace Annotations" : "Import Annotations");
    }
    if (grammarDialogStatus instanceof HTMLElement) {
      const status = String(state.grammarImport.status || "").trim();
      grammarDialogStatus.textContent = status;
      grammarDialogStatus.hidden = !status;
      grammarDialogStatus.classList.toggle("is-success", Boolean(status) && !state.grammarImport.error);
    }

    renderGrammarHintDialogControls();
  }

  async function copyGrammarAnnotationPrompt() {
    const item = state.currentItem;
    if (!currentItemSupportsGrammarHints() || !item) {
      setGrammarImportStatus("Open or create a practice set first.", { error: true });
      renderGrammarLegendDialog();
      return;
    }

    try {
      await writeClipboardText(buildGrammarAnnotationPrompt(item));
      setGrammarImportStatus("Grammar prompt copied");
    } catch (error) {
      setGrammarImportStatus(error?.message || "Could not copy grammar prompt.", { error: true });
    }

    renderGrammarLegendDialog();
  }

  async function importGrammarAnnotations() {
    const slug = String(state.currentItem?.slug || "").trim();
    if (!currentItemCanImportGrammarAnnotations() || !slug) {
      setGrammarImportStatus("Open a saved text with lines first.", { error: true });
      renderGrammarLegendDialog();
      return;
    }

    if (!state.grammarImport.text.trim()) {
      setGrammarImportStatus("Paste the annotation JSON first.", { error: true });
      renderGrammarLegendDialog();
      return;
    }

    const annotationText = state.grammarImport.text;
    const replacingExistingAnnotations = currentItemHasStoredGrammarAnnotations();
    const requestId = state.grammarImport.requestId + 1;
    state.grammarImport.requestId = requestId;
    state.grammarImport.importing = true;
    setGrammarImportStatus("");
    renderGrammarLegendDialog();

    try {
      const updatedItem = await api.importLibraryAnnotations({
        slug,
        annotation_text: annotationText,
        speech_mode: currentSessionIsSpeech(),
      });
      if (
        requestId !== state.grammarImport.requestId
        || String(state.currentItem?.slug || "").trim() !== slug
      ) {
        return;
      }
      applyUpdatedSavedItem(updatedItem, { rerenderPractice: true });
      state.grammarImport.text = "";
      setGrammarImportStatus(replacingExistingAnnotations ? "Grammar hints replaced." : "Grammar hints imported.");
    } catch (error) {
      if (
        requestId !== state.grammarImport.requestId
        || String(state.currentItem?.slug || "").trim() !== slug
      ) {
        return;
      }
      setGrammarImportStatus(error?.message || "Could not import grammar hints.", { error: true });
    } finally {
      if (
        requestId !== state.grammarImport.requestId
        || String(state.currentItem?.slug || "").trim() !== slug
      ) {
        return;
      }
      state.grammarImport.importing = false;
      renderGrammarLegendDialog();
    }
  }

  function closeGrammarLegendDialog({ restoreFocus = true } = {}) {
    if (supportsGrammarLegendDialogElement() && grammarLegendDialog.open) {
      grammarLegendDialog.close();
    }

    if (!state.grammarImport.importing) {
      setGrammarImportStatus("");
      if (!currentItemCanImportGrammarAnnotations()) {
        state.grammarImport.text = "";
      }
    }

    if (
      !restoreFocus
      || !(grammarLegendButton instanceof HTMLButtonElement)
      || grammarLegendButton.hidden
      || grammarLegendButton.disabled
    ) {
      return;
    }

    viewport.requestAnimationFrame(() => {
      if (!root.contains(grammarLegendButton)) {
        return;
      }
      grammarLegendButton.focus();
    });
  }

  function openGrammarLegendDialog() {
    if (
      !(grammarLegendButton instanceof HTMLButtonElement)
      || grammarLegendButton.hidden
      || grammarLegendButton.disabled
    ) {
      return;
    }

    if (!supportsGrammarLegendDialogElement()) {
      viewport.alert(
        currentItemCanImportGrammarAnnotations() && !currentItemHasGrammarAnnotations()
          ? "This text has no visible grammar hints yet. Open Sprechly in a browser with dialog support to copy a prompt, paste JSON from an LLM, and import or replace annotations."
          : "Masculine: solid blue underline\n"
            + "Feminine: dotted pink underline\n"
            + "Neuter: solid green underline\n"
            + "Plural: dashed amber underline",
      );
      return;
    }

    renderGrammarLegendDialog();
    if (!grammarLegendDialog.open) {
      grammarLegendDialog.showModal();
    }
    focusGrammarLegendDialogPrimaryAction();
  }

  function renderGrammarLegendButton(_line, muted = false) {
    if (!(grammarLegendButton instanceof HTMLButtonElement)) {
      return;
    }

    const visible = currentItemSupportsGrammarHints();
    grammarLegendButton.hidden = !visible;
    grammarLegendButton.disabled = !visible;
    grammarLegendButton.title = currentItemHasGrammarAnnotations()
      ? "Grammar hints settings"
      : (currentItemHasStoredGrammarAnnotations() ? "Replace grammar hints" : "Import grammar hints");
    grammarLegendButton.setAttribute(
      "aria-label",
      currentItemHasGrammarAnnotations()
        ? "Grammar hints settings"
        : (currentItemHasStoredGrammarAnnotations() ? "Replace grammar hints" : "Import grammar hints"),
    );

    if (!visible) {
      closeGrammarLegendDialog({ restoreFocus: false });
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (supportsGrammarLegendDialogElement()) {
      grammarLegendDialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        closeGrammarLegendDialog();
      });

      grammarLegendDialog.addEventListener("click", (event) => {
        if (event.target !== grammarLegendDialog) {
          return;
        }
        closeGrammarLegendDialog();
      });
    }
    if (grammarLegendButton instanceof HTMLButtonElement) {
      grammarLegendButton.addEventListener("click", async () => {
        await pausePlaybackForGrammarDialog();
        openGrammarLegendDialog();
      });
    }
    if (grammarCopyPromptButton instanceof HTMLButtonElement) {
      grammarCopyPromptButton.addEventListener("click", async () => {
        await copyGrammarAnnotationPrompt();
      });
    }
    if (grammarImportTextarea instanceof HTMLTextAreaElement) {
      grammarImportTextarea.addEventListener("input", () => {
        state.grammarImport.text = grammarImportTextarea.value;
        if (state.grammarImport.error && state.grammarImport.status) {
          setGrammarImportStatus("");
        }
        renderGrammarLegendDialog();
      });
    }
    if (grammarImportButton instanceof HTMLButtonElement) {
      grammarImportButton.addEventListener("click", async () => {
        await importGrammarAnnotations();
      });
    }
    if (grammarMainToggleButton instanceof HTMLButtonElement) {
      grammarMainToggleButton.addEventListener("click", () => {
        if (!currentItemHasGrammarAnnotations()) {
          return;
        }

        state.showGrammarHintsMain = !state.showGrammarHintsMain;
        persistBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, state.showGrammarHintsMain);
        renderGrammarHintDialogControls();

        const line = currentLine();
        if (line && !(sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"))) {
          setSentenceCardFromLine(line, false, { preserveVocabHelp: true });
        } else {
          renderGrammarLegendButton(
            line,
            sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"),
          );
        }
      });
    }
    if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
      grammarTranscriptToggleButton.addEventListener("click", () => {
        if (!currentItemHasGrammarAnnotations()) {
          return;
        }

        state.showGrammarHintsTranscript = !state.showGrammarHintsTranscript;
        persistBooleanPreference(
          GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY,
          state.showGrammarHintsTranscript,
        );
        renderGrammarHintDialogControls();
        refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
      });
    }
  }

  return {
    bindEvents,
    buildGrammarAnnotationPrompt,
    closeGrammarLegendDialog,
    copyGrammarAnnotationPrompt,
    currentItemCanImportGrammarAnnotations,
    currentItemHasGrammarAnnotations,
    currentItemHasStoredGrammarAnnotations,
    currentItemNeedsGrammarImport,
    currentItemSupportsGrammarHints,
    importGrammarAnnotations,
    lineHasGrammarAnnotations,
    lineHasStoredGrammarAnnotations,
    renderGrammarHintDialogControls,
    renderGrammarLegendButton,
    renderGrammarLegendDialog,
    resetGrammarImportState,
    setGrammarImportStatus,
  };
}

export function installPracticeGrammarBridge(target = window) {
  target.sprechlyPracticeGrammar = {
    createPracticeGrammarController,
  };
}
