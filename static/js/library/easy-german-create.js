function noop() {}

function defaultNormalizeUiText(text) {
  return String(text || "").trim();
}

export function easyGermanTitleFromHtml(html, parserFactory = null) {
  const source = String(html || "");
  const factory = parserFactory || (() => new DOMParser());
  try {
    const documentNode = factory().parseFromString(source, "text/html");
    return String(documentNode.querySelector("h1#title")?.textContent || "").trim();
  } catch (_error) {
    return "";
  }
}

export function createLibraryEasyGermanCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
} = {}) {
  const {
    easyGermanTitleInput,
    easyGermanAudioInput,
    easyGermanTranscriptInput,
    easyGermanTagsList,
    easyGermanTagSuggestionSelect,
    easyGermanAddSuggestedTagButton,
    easyGermanTagsInput,
    easyGermanAddTagButton,
    startEasyGermanImportButton,
    easyGermanImportStatus,
  } = refs;
  const {
    addSuggestedTagToEditor = noop,
    addTagToEditor = noop,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeUiText = defaultNormalizeUiText,
    refreshLibrary = async () => {},
    removeTagFromEditor = noop,
    renderSavedLibraryList = noop,
    renderTagEditor = noop,
    resetSpeechPlaybackState = noop,
    setActiveTab = noop,
    setEasyGermanTags = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    syncSelectAddButtonState = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  const startButtonLabel = startEasyGermanImportButton?.textContent.trim() || "Start Import";

  function setStatus(text, { error = false } = {}) {
    state.easyGermanImport.status = normalizeUiText(text);
    state.easyGermanImport.error = error && Boolean(state.easyGermanImport.status);
  }

  function selectedFile(input) {
    return input?.files?.[0] || null;
  }

  function syncEasyGermanComposer() {
    const loading = state.easyGermanImport.loading;
    const hasTitle = Boolean(String(easyGermanTitleInput?.value || "").trim());
    const hasAudio = Boolean(selectedFile(easyGermanAudioInput));
    const hasTranscript = Boolean(selectedFile(easyGermanTranscriptInput));
    for (const input of [easyGermanTitleInput, easyGermanAudioInput, easyGermanTranscriptInput]) {
      if (input instanceof HTMLInputElement) {
        input.disabled = loading;
      }
    }
    if (easyGermanImportStatus instanceof HTMLElement) {
      easyGermanImportStatus.textContent = state.easyGermanImport.status;
      easyGermanImportStatus.classList.toggle("is-error", state.easyGermanImport.error);
    }
    if (startEasyGermanImportButton instanceof HTMLButtonElement) {
      startEasyGermanImportButton.disabled = loading || !hasTitle || !hasAudio || !hasTranscript;
      startEasyGermanImportButton.classList.toggle("button-loading", loading);
      startEasyGermanImportButton.setAttribute("aria-busy", loading ? "true" : "false");
      startEasyGermanImportButton.textContent = loading ? "Importing" : startButtonLabel;
    }
    renderTagEditor("easy-german");
  }

  function resetEasyGermanImportComposer() {
    state.easyGermanImport.requestId += 1;
    state.easyGermanImport.loading = false;
    state.easyGermanImport.titleEdited = false;
    setStatus("");
    for (const input of [easyGermanTitleInput, easyGermanAudioInput, easyGermanTranscriptInput, easyGermanTagsInput]) {
      if (input instanceof HTMLInputElement) {
        input.value = "";
      }
    }
    setEasyGermanTags([]);
    syncEasyGermanComposer();
  }

  async function populateTitleFromTranscript() {
    const transcript = selectedFile(easyGermanTranscriptInput);
    const requestId = state.easyGermanImport.requestId + 1;
    state.easyGermanImport.requestId = requestId;
    if (!transcript) {
      syncEasyGermanComposer();
      return;
    }
    try {
      const title = easyGermanTitleFromHtml(await transcript.text());
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      if (title && !state.easyGermanImport.titleEdited && easyGermanTitleInput instanceof HTMLInputElement) {
        easyGermanTitleInput.value = title;
        setStatus("Episode title loaded from the transcript.");
      } else if (!title) {
        setStatus("Could not read the episode title. Enter it manually.", { error: true });
      }
    } catch (_error) {
      if (requestId === state.easyGermanImport.requestId) {
        setStatus("Could not read the HTML transcript.", { error: true });
      }
    }
    syncEasyGermanComposer();
  }

  async function startEasyGermanImport() {
    const title = String(easyGermanTitleInput?.value || "").trim();
    const audio = selectedFile(easyGermanAudioInput);
    const transcript = selectedFile(easyGermanTranscriptInput);
    if (!audio || !transcript || !title) {
      setStatus("Choose the MP3 and HTML transcript, then add a title.", { error: true });
      syncEasyGermanComposer();
      return;
    }

    const requestId = state.easyGermanImport.requestId + 1;
    state.easyGermanImport.requestId = requestId;
    state.easyGermanImport.loading = true;
    setStatus("Uploading and processing the episode...");
    syncEasyGermanComposer();
    syncSetupViewButtons();
    try {
      const formData = new FormData();
      formData.set("title", title);
      formData.set("audio", audio, audio.name);
      formData.set("transcript", transcript, transcript.name);
      const tags = tagEditorValues(state.easyGermanTags, easyGermanTagsInput);
      if (tags.length) {
        formData.set("tags", JSON.stringify(tags));
      }
      const item = await api.createLibraryEasyGermanImport(formData);
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      state.savedLibrary.query = "";
      state.savedLibrary.tag = "";
      await refreshLibrary();
      if (requestId !== state.easyGermanImport.requestId) {
        return;
      }
      state.savedLibrary.selectedSlug = item.slug;
      renderSavedLibraryList();
      const speechItem = normalizeSavedPreviewItem(item);
      setSavedPreviewItem(speechItem);
      resetSpeechPlaybackState();
      loadItemIntoPractice(speechItem, { sessionType: "speech" });
      resetEasyGermanImportComposer();
      setSetupView("library");
      setActiveTab("practice");
    } catch (error) {
      if (requestId === state.easyGermanImport.requestId) {
        state.easyGermanImport.loading = false;
        setStatus(error?.message || "Could not import the Easy German episode.", { error: true });
      }
    } finally {
      if (requestId === state.easyGermanImport.requestId) {
        syncEasyGermanComposer();
        syncSetupViewButtons();
      }
    }
  }

  function bindEvents() {
    if (eventsBound) return;
    eventsBound = true;
    easyGermanTitleInput?.addEventListener("input", () => {
      state.easyGermanImport.titleEdited = true;
      if (state.easyGermanImport.error) setStatus("");
      syncEasyGermanComposer();
    });
    easyGermanAudioInput?.addEventListener("change", syncEasyGermanComposer);
    easyGermanTranscriptInput?.addEventListener("change", () => { void populateTitleFromTranscript(); });
    easyGermanTagsInput?.addEventListener("input", () => {
      syncTagAddButtonState(easyGermanTagsInput, easyGermanAddTagButton, state.easyGermanImport.loading);
    });
    easyGermanTagsInput?.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        addTagToEditor("easy-german");
      }
    });
    easyGermanTagSuggestionSelect?.addEventListener("change", () => {
      syncSelectAddButtonState(
        easyGermanTagSuggestionSelect,
        easyGermanAddSuggestedTagButton,
        state.easyGermanImport.loading,
      );
    });
    easyGermanAddSuggestedTagButton?.addEventListener("click", () => addSuggestedTagToEditor("easy-german"));
    easyGermanAddTagButton?.addEventListener("click", () => addTagToEditor("easy-german"));
    easyGermanTagsList?.addEventListener("click", (event) => {
      const button = event.target instanceof Element
        ? event.target.closest("[data-action='remove-easy-german-tag']")
        : null;
      if (button instanceof HTMLButtonElement) {
        removeTagFromEditor("easy-german", button.dataset.tagIndex);
      }
    });
    startEasyGermanImportButton?.addEventListener("click", () => { void startEasyGermanImport(); });
  }

  return {
    bindEvents,
    populateTitleFromTranscript,
    resetEasyGermanImportComposer,
    startEasyGermanImport,
    syncEasyGermanComposer,
  };
}
