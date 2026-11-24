export function normalizeSpeechScriptText(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

function speechLineScriptFromSavedItem(item) {
  if (!Array.isArray(item?.lines)) {
    return "";
  }

  return item.lines
    .map((line) => normalizeSpeechScriptText(line?.german || "").trim())
    .filter(Boolean)
    .join("\n");
}

export function speechScriptFromSavedItem(item) {
  const content = normalizeSpeechScriptText(item?.content || "").trim();
  if (item?.conversation_enabled) {
    const scriptFromLines = speechLineScriptFromSavedItem(item);
    if (scriptFromLines) {
      return scriptFromLines;
    }
  }

  return content || speechLineScriptFromSavedItem(item);
}

export function speechAudioGenerationTargetFromItem(item, {
  apiKeyPresent = false,
  localProviderAvailable = false,
  creatingText = false,
  currentSessionIsSpeech = false,
  hasAudio = false,
  setupViewBusy = false,
  speechTakeFinalizing = false,
} = {}) {
  if (
    !currentSessionIsSpeech
    || creatingText
    || setupViewBusy
    || speechTakeFinalizing
    || !(apiKeyPresent || localProviderAvailable)
  ) {
    return null;
  }

  const sourceType = String(item?.source_type || "").trim().toLowerCase();
  const slug = String(item?.slug || "").trim();
  const script = speechScriptFromSavedItem(item);
  if (!slug || sourceType !== "speech" || !script.trim() || hasAudio) {
    return null;
  }
  return item;
}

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

function defaultNormalizeSourceText(source) {
  return String(source || "").trim();
}

export function createLibrarySpeechCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
} = {}) {
  const {
    speechTitleInput,
    speechSourceInput,
    speechConversationToggle,
    speechConversationDetails,
    speechConversationHelpText,
    speechTagsList,
    speechTagSuggestionSelect,
    speechAddSuggestedTagButton,
    speechTagsInput,
    speechAddTagButton,
    speechTextInput,
    startSpeechButton,
    speechStatus,
  } = refs;

  const {
    addSuggestedTagToEditor = noop,
    addTagToEditor = noop,
    currentSessionIsSpeech = () => false,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeSourceText = defaultNormalizeSourceText,
    normalizeUiText = defaultNormalizeUiText,
    refreshLibrary = async () => {},
    removeTagFromEditor = noop,
    renderPracticeSidebar = noop,
    renderSavedLibraryList = noop,
    renderTagEditor = noop,
    resetSpeechPlaybackState = noop,
    setActiveTab = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    setSpeechTags = noop,
    syncSelectAddButtonState = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  const startSpeechButtonLabel = startSpeechButton?.textContent.trim() || "Start Speech";

  function speechConversationEnabled() {
    return speechConversationToggle instanceof HTMLInputElement && speechConversationToggle.checked;
  }

  function setSpeechStatus(text, { error = false } = {}) {
    state.speech.status = normalizeUiText(text);
    state.speech.error = error && Boolean(state.speech.status);
  }

  function setStartSpeechButtonLoading(loading) {
    if (!(startSpeechButton instanceof HTMLButtonElement)) {
      return;
    }

    startSpeechButton.classList.toggle("button-loading", loading);
    startSpeechButton.setAttribute("aria-busy", loading ? "true" : "false");
    startSpeechButton.textContent = loading ? "Saving" : startSpeechButtonLabel;
  }

  function syncSpeechComposer() {
    const loading = state.speech.loading;
    const hasText = Boolean(state.speech.text.trim());
    const hasTitle = Boolean(speechTitleInput?.value?.trim());

    if (speechTitleInput instanceof HTMLInputElement) {
      speechTitleInput.disabled = loading;
    }
    if (speechSourceInput instanceof HTMLInputElement) {
      speechSourceInput.disabled = loading;
    }
    if (speechConversationToggle instanceof HTMLInputElement) {
      speechConversationToggle.disabled = loading;
    }
    if (speechConversationDetails instanceof HTMLElement) {
      speechConversationDetails.hidden = !speechConversationEnabled();
    }
    if (speechConversationHelpText instanceof HTMLElement) {
      speechConversationHelpText.hidden = false;
    }
    if (speechTextInput instanceof HTMLTextAreaElement && speechTextInput.value !== state.speech.text) {
      speechTextInput.value = state.speech.text;
    }
    if (speechTextInput instanceof HTMLTextAreaElement) {
      speechTextInput.disabled = loading;
    }
    if (speechStatus instanceof HTMLElement) {
      speechStatus.textContent = state.speech.status;
      speechStatus.classList.toggle("is-error", state.speech.error);
    }

    setStartSpeechButtonLoading(loading);
    if (startSpeechButton instanceof HTMLButtonElement) {
      startSpeechButton.disabled = loading || !hasTitle || !hasText;
    }
    renderTagEditor("speech");
  }

  function resetSpeechTextComposer() {
    if (speechTitleInput instanceof HTMLInputElement) {
      speechTitleInput.value = "";
    }
    if (speechSourceInput instanceof HTMLInputElement) {
      speechSourceInput.value = "";
    }
    if (speechTagsInput instanceof HTMLInputElement) {
      speechTagsInput.value = "";
    }
    if (speechConversationToggle instanceof HTMLInputElement) {
      speechConversationToggle.checked = false;
    }
    state.speech.text = "";
    setSpeechTags([]);
    setSpeechStatus("");
    syncSpeechComposer();
  }

  async function startSpeechPractice() {
    const title = String(speechTitleInput?.value || "").trim();
    const text = normalizeSpeechScriptText(state.speech.text);
    if (!title) {
      setSpeechStatus("Add a title first.", { error: true });
      syncSpeechComposer();
      return;
    }
    if (!text.trim()) {
      setSpeechStatus("Paste German text first.", { error: true });
      syncSpeechComposer();
      return;
    }

    const requestId = state.speech.requestId + 1;
    state.speech.requestId = requestId;
    state.speech.loading = true;
    setSpeechStatus("Saving speech text...");
    syncSpeechComposer();
    syncSetupViewButtons();

    try {
      const requestedTags = tagEditorValues(state.speechTags, speechTagsInput);
      const requestedSource = normalizeSourceText(speechSourceInput?.value);
      const item = await api.createLibrarySpeechText({
        title,
        text,
        ...(speechConversationEnabled() ? { conversation_enabled: true } : {}),
        ...(requestedTags.length ? { tags: requestedTags } : {}),
        ...(requestedSource ? { source: requestedSource } : {}),
      });
      if (requestId !== state.speech.requestId) {
        return;
      }
      state.savedLibrary.query = "";
      state.savedLibrary.tag = "";
      await refreshLibrary();
      state.savedLibrary.selectedSlug = item.slug;
      renderSavedLibraryList();
      const speechItem = normalizeSavedPreviewItem(item);
      setSavedPreviewItem(speechItem);
      resetSpeechPlaybackState();
      loadItemIntoPractice(speechItem, { sessionType: "speech" });
      resetSpeechTextComposer();
      setSpeechStatus("Speech session ready.");
      setSetupView("library");
      setActiveTab("practice");
    } catch (error) {
      if (requestId !== state.speech.requestId) {
        return;
      }
      setSpeechStatus(error?.message || "Could not start speech mode.", { error: true });
    } finally {
      if (requestId !== state.speech.requestId) {
        return;
      }
      state.speech.loading = false;
      syncSpeechComposer();
      syncSetupViewButtons();
      if (currentSessionIsSpeech()) {
        renderPracticeSidebar();
      }
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (speechTitleInput instanceof HTMLInputElement) {
      speechTitleInput.addEventListener("input", () => {
        if (state.speech.error && state.speech.status) {
          setSpeechStatus("");
        }
        syncSpeechComposer();
      });
    }
    if (speechTextInput instanceof HTMLTextAreaElement) {
      speechTextInput.addEventListener("input", () => {
        state.speech.text = normalizeSpeechScriptText(speechTextInput.value);
        if (state.speech.error && state.speech.status) {
          setSpeechStatus("");
        }
        syncSpeechComposer();
      });
    }
    if (speechConversationToggle instanceof HTMLInputElement) {
      const handleSpeechConversationToggle = () => {
        if (state.speech.error && state.speech.status) {
          setSpeechStatus("");
        }
        syncSpeechComposer();
      };
      speechConversationToggle.addEventListener("input", handleSpeechConversationToggle);
      speechConversationToggle.addEventListener("change", handleSpeechConversationToggle);
    }
    if (startSpeechButton instanceof HTMLButtonElement) {
      startSpeechButton.addEventListener("click", async () => {
        await startSpeechPractice();
      });
    }
    if (speechTagsInput instanceof HTMLInputElement) {
      speechTagsInput.addEventListener("input", () => {
        syncTagAddButtonState(speechTagsInput, speechAddTagButton, state.speech.loading);
      });
      speechTagsInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== ",") {
          return;
        }
        event.preventDefault();
        addTagToEditor("speech");
      });
    }
    if (speechTagSuggestionSelect instanceof HTMLSelectElement) {
      speechTagSuggestionSelect.addEventListener("change", () => {
        syncSelectAddButtonState(speechTagSuggestionSelect, speechAddSuggestedTagButton, state.speech.loading);
      });
    }
    if (speechAddSuggestedTagButton instanceof HTMLButtonElement) {
      speechAddSuggestedTagButton.addEventListener("click", () => {
        addSuggestedTagToEditor("speech");
      });
    }
    if (speechAddTagButton instanceof HTMLButtonElement) {
      speechAddTagButton.addEventListener("click", () => {
        addTagToEditor("speech");
      });
    }
    if (speechTagsList instanceof HTMLElement) {
      speechTagsList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        const button = target.closest("[data-action='remove-speech-tag']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        removeTagFromEditor("speech", button.dataset.tagIndex);
      });
    }
  }

  return {
    bindEvents,
    normalizeSpeechScriptText,
    resetSpeechTextComposer,
    setSpeechStatus,
    startSpeechPractice,
    syncSpeechComposer,
  };
}
