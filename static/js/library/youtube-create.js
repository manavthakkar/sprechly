function noop() {}

function defaultNormalizeUiText(text) {
  return String(text || "").trim();
}

const YOUTUBE_IMPORT_PHASE_LABELS = {
  queued: "Queued",
  validating_url: "Validating URL",
  fetching_transcript: "Fetching German transcript",
  downloading_audio: "Downloading source audio",
  downloading_video: "Downloading video",
  processing_timing: "Processing transcript timing",
  creating_library_item: "Creating library item",
  complete: "Complete",
  error: "Import failed",
};

export function createLibraryYoutubeCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
  viewport = window,
} = {}) {
  const {
    youtubeTitleInput,
    youtubeUrlInput,
    youtubeDownloadVideoSelect,
    youtubeTagsList,
    youtubeTagSuggestionSelect,
    youtubeAddSuggestedTagButton,
    youtubeTagsInput,
    youtubeAddTagButton,
    startYoutubeImportButton,
    youtubeImportProgress,
    youtubeImportProgressFill,
    youtubeImportProgressLabel,
    youtubeImportStatus,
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
    setSavedPreviewItem = noop,
    setSetupView = noop,
    setYouTubeTags = noop,
    syncSelectAddButtonState = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  let pollTimer = 0;
  const startButtonLabel = startYoutubeImportButton?.textContent.trim() || "Start Import";

  function setYouTubeStatus(text, { error = false } = {}) {
    state.youtubeImport.status = normalizeUiText(text);
    state.youtubeImport.error = error && Boolean(state.youtubeImport.status);
  }

  function clearPollTimer() {
    if (pollTimer) {
      viewport.clearTimeout(pollTimer);
      pollTimer = 0;
    }
  }

  function phaseLabel(phase) {
    return YOUTUBE_IMPORT_PHASE_LABELS[String(phase || "").trim()] || "Importing";
  }

  function progressPercent() {
    const total = Math.max(0, Number(state.youtubeImport.total) || 0);
    const current = Math.max(0, Number(state.youtubeImport.current) || 0);
    if (!total) {
      return state.youtubeImport.loading ? 8 : 0;
    }
    return Math.max(0, Math.min(100, Math.round((current / total) * 100)));
  }

  function setStartButtonLoading(loading) {
    if (!(startYoutubeImportButton instanceof HTMLButtonElement)) {
      return;
    }
    startYoutubeImportButton.classList.toggle("button-loading", loading);
    startYoutubeImportButton.setAttribute("aria-busy", loading ? "true" : "false");
    startYoutubeImportButton.textContent = loading ? "Importing" : startButtonLabel;
  }

  function syncYouTubeComposer() {
    const loading = state.youtubeImport.loading;
    const hasTitle = Boolean(String(youtubeTitleInput?.value || "").trim());
    const hasUrl = Boolean(String(youtubeUrlInput?.value || "").trim());

    if (youtubeTitleInput instanceof HTMLInputElement) {
      youtubeTitleInput.disabled = loading;
    }
    if (youtubeUrlInput instanceof HTMLInputElement) {
      youtubeUrlInput.disabled = loading;
    }
    if (youtubeDownloadVideoSelect) {
      youtubeDownloadVideoSelect.disabled = loading;
    }
    if (youtubeImportStatus instanceof HTMLElement) {
      youtubeImportStatus.textContent = state.youtubeImport.status;
      youtubeImportStatus.classList.toggle("is-error", state.youtubeImport.error);
    }
    if (youtubeImportProgress instanceof HTMLElement) {
      const visible = loading || Boolean(state.youtubeImport.phase);
      youtubeImportProgress.hidden = !visible;
      youtubeImportProgress.setAttribute("aria-hidden", visible ? "false" : "true");
    }
    if (youtubeImportProgressFill instanceof HTMLElement) {
      youtubeImportProgressFill.style.width = `${progressPercent()}%`;
    }
    if (youtubeImportProgressLabel instanceof HTMLElement) {
      youtubeImportProgressLabel.textContent = phaseLabel(state.youtubeImport.phase);
    }

    setStartButtonLoading(loading);
    if (startYoutubeImportButton instanceof HTMLButtonElement) {
      startYoutubeImportButton.disabled = loading || !hasTitle || !hasUrl;
    }
    renderTagEditor("youtube");
  }

  function resetYouTubeImportComposer() {
    clearPollTimer();
    state.youtubeImport.requestId += 1;
    state.youtubeImport.title = "";
    state.youtubeImport.url = "";
    state.youtubeImport.loading = false;
    state.youtubeImport.operationId = "";
    state.youtubeImport.phase = "";
    state.youtubeImport.current = 0;
    state.youtubeImport.total = 0;
    setYouTubeStatus("");
    if (youtubeTitleInput instanceof HTMLInputElement) {
      youtubeTitleInput.value = "";
    }
    if (youtubeUrlInput instanceof HTMLInputElement) {
      youtubeUrlInput.value = "";
    }
    if (youtubeDownloadVideoSelect) {
      youtubeDownloadVideoSelect.value = "no";
    }
    if (youtubeTagsInput instanceof HTMLInputElement) {
      youtubeTagsInput.value = "";
    }
    setYouTubeTags([]);
    syncYouTubeComposer();
  }

  function applyImportStatus(status) {
    state.youtubeImport.operationId = String(status?.operation_id || state.youtubeImport.operationId || "").trim();
    state.youtubeImport.phase = String(status?.phase || "").trim();
    state.youtubeImport.current = Math.max(0, Number(status?.current) || 0);
    state.youtubeImport.total = Math.max(0, Number(status?.total) || 0);
    if (status?.error) {
      setYouTubeStatus(status.error, { error: true });
    } else if (state.youtubeImport.phase) {
      setYouTubeStatus(phaseLabel(state.youtubeImport.phase));
    }
  }

  async function completeImport(item, requestId) {
    state.savedLibrary.query = "";
    state.savedLibrary.tag = "";
    await refreshLibrary();
    if (requestId !== state.youtubeImport.requestId) {
      return;
    }
    state.savedLibrary.selectedSlug = item.slug;
    renderSavedLibraryList();
    const speechItem = normalizeSavedPreviewItem(item);
    setSavedPreviewItem(speechItem);
    resetSpeechPlaybackState();
    loadItemIntoPractice(speechItem, { sessionType: "speech" });
    resetYouTubeImportComposer();
    setYouTubeStatus(item.video_download_error
      ? "YouTube speech session ready. Video download failed; playback will use YouTube."
      : "YouTube speech session ready.");
    setSetupView("library");
    setActiveTab("practice");
  }

  async function pollImportStatus(requestId) {
    clearPollTimer();
    const operationId = state.youtubeImport.operationId;
    if (!operationId || requestId !== state.youtubeImport.requestId) {
      return;
    }

    try {
      const status = await api.getLibraryYoutubeImportStatus(operationId);
      if (requestId !== state.youtubeImport.requestId) {
        return;
      }
      applyImportStatus(status);
      syncYouTubeComposer();

      if (status?.active) {
        pollTimer = viewport.setTimeout(() => {
          void pollImportStatus(requestId);
        }, 1000);
        return;
      }

      state.youtubeImport.loading = false;
      if (status?.phase === "complete" && status?.item) {
        await completeImport(status.item, requestId);
        return;
      }

      setYouTubeStatus(status?.error || "YouTube import failed unexpectedly.", { error: true });
    } catch (error) {
      if (requestId !== state.youtubeImport.requestId) {
        return;
      }
      state.youtubeImport.loading = false;
      setYouTubeStatus(error?.message || "Could not check YouTube import progress.", { error: true });
    } finally {
      if (requestId === state.youtubeImport.requestId) {
        syncYouTubeComposer();
        syncSetupViewButtons();
      }
    }
  }

  async function startYouTubeImport() {
    const title = String(youtubeTitleInput?.value || "").trim();
    const youtubeUrl = String(youtubeUrlInput?.value || "").trim();
    const downloadVideo = youtubeDownloadVideoSelect?.value === "yes";
    if (!title) {
      setYouTubeStatus("Add a title first.", { error: true });
      syncYouTubeComposer();
      return;
    }
    if (!youtubeUrl) {
      setYouTubeStatus("Enter a YouTube URL.", { error: true });
      syncYouTubeComposer();
      return;
    }

    const requestId = state.youtubeImport.requestId + 1;
    state.youtubeImport.requestId = requestId;
    state.youtubeImport.loading = true;
    state.youtubeImport.operationId = "";
    state.youtubeImport.phase = "queued";
    state.youtubeImport.current = 0;
    state.youtubeImport.total = downloadVideo ? 7 : 6;
    setYouTubeStatus("Starting YouTube import...");
    syncYouTubeComposer();
    syncSetupViewButtons();

    try {
      const requestedTags = tagEditorValues(state.youtubeTags, youtubeTagsInput);
      const status = await api.startLibraryYoutubeImport({
        title,
        youtube_url: youtubeUrl,
        download_video: downloadVideo,
        ...(requestedTags.length ? { tags: requestedTags } : {}),
      });
      if (requestId !== state.youtubeImport.requestId) {
        return;
      }
      applyImportStatus(status);
      syncYouTubeComposer();
      await pollImportStatus(requestId);
    } catch (error) {
      if (requestId !== state.youtubeImport.requestId) {
        return;
      }
      state.youtubeImport.loading = false;
      setYouTubeStatus(error?.message || "Could not start YouTube import.", { error: true });
    } finally {
      if (requestId !== state.youtubeImport.requestId) {
        return;
      }
      syncYouTubeComposer();
      syncSetupViewButtons();
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (youtubeTitleInput instanceof HTMLInputElement) {
      youtubeTitleInput.addEventListener("input", () => {
        if (state.youtubeImport.error && state.youtubeImport.status) {
          setYouTubeStatus("");
        }
        syncYouTubeComposer();
      });
    }
    if (youtubeUrlInput instanceof HTMLInputElement) {
      youtubeUrlInput.addEventListener("input", () => {
        if (state.youtubeImport.error && state.youtubeImport.status) {
          setYouTubeStatus("");
        }
        syncYouTubeComposer();
      });
    }
    if (youtubeTagsInput instanceof HTMLInputElement) {
      youtubeTagsInput.addEventListener("input", () => {
        syncTagAddButtonState(youtubeTagsInput, youtubeAddTagButton, state.youtubeImport.loading);
      });
      youtubeTagsInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") {
          return;
        }
        event.preventDefault();
        addTagToEditor("youtube");
      });
    }
    if (youtubeTagSuggestionSelect instanceof HTMLSelectElement) {
      youtubeTagSuggestionSelect.addEventListener("change", () => {
        syncSelectAddButtonState(
          youtubeTagSuggestionSelect,
          youtubeAddSuggestedTagButton,
          state.youtubeImport.loading,
        );
      });
    }
    if (youtubeAddSuggestedTagButton instanceof HTMLButtonElement) {
      youtubeAddSuggestedTagButton.addEventListener("click", () => {
        addSuggestedTagToEditor("youtube");
      });
    }
    if (youtubeAddTagButton instanceof HTMLButtonElement) {
      youtubeAddTagButton.addEventListener("click", () => {
        addTagToEditor("youtube");
      });
    }
    if (youtubeTagsList instanceof HTMLElement) {
      youtubeTagsList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const button = target.closest("[data-action='remove-youtube-tag']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        removeTagFromEditor("youtube", button.dataset.tagIndex);
      });
    }
    if (startYoutubeImportButton instanceof HTMLButtonElement) {
      startYoutubeImportButton.addEventListener("click", () => {
        void startYouTubeImport();
      });
    }
  }

  return {
    bindEvents,
    resetYouTubeImportComposer,
    syncYouTubeComposer,
  };
}
