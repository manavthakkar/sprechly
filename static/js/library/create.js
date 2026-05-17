const EMPTY_CREATE_PREVIEW_SUMMARY = "Paste German text to preview the line breaks before generating audio and translations.";
const EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY = "Paste dialogue with speaker-prefixed turns or speaker headers to preview alternating voices.";
const CREATE_PREVIEW_QUEUED_MESSAGE = "Updating preview...";
const CREATE_PREVIEW_DEBOUNCE_MS = 280;
const CREATE_AUDIO_PROGRESS_POLL_MS = 500;

function normalizeCreateComposerText(value) {
  return String(value || "").replace(/\r\n?/gu, "\n");
}

export function normalizeCreatePreviewLines(lines) {
  if (!Array.isArray(lines)) {
    return [];
  }

  return lines
    .map((line) => {
      if (line && typeof line === "object" && !Array.isArray(line)) {
        const text = String(line.text ?? line.german ?? "").trim();
        if (!text) {
          return null;
        }
        const speakerSlot = Number(line.speaker_slot);
        return {
          text,
          speakerSlot: speakerSlot === 0 || speakerSlot === 1 ? speakerSlot : null,
          speakerName: String(line.speaker_name || "").trim(),
        };
      }

      const text = String(line || "").trim();
      if (!text) {
        return null;
      }
      return { text, speakerSlot: null, speakerName: "" };
    })
    .filter(Boolean);
}

export function availableVoiceOptions(source) {
  if (Array.isArray(source)) {
    return source
      .map((option) => String(option || "").trim())
      .filter(Boolean);
  }
  if (!(source instanceof HTMLSelectElement)) {
    return [];
  }
  return Array.from(source.options)
    .map((option) => String(option.value || "").trim())
    .filter(Boolean);
}

export function firstAlternativeVoice(primaryVoice, preferredVoice = "", optionsSource = []) {
  const options = availableVoiceOptions(optionsSource);
  if (!options.length) {
    return "";
  }
  if (preferredVoice && preferredVoice !== primaryVoice && options.includes(preferredVoice)) {
    return preferredVoice;
  }
  return options.find((voice) => voice !== primaryVoice) || options[0];
}

function noop() {}

function defaultNormalizeSourceText(source) {
  return String(source || "").trim();
}

export function createLibraryCreateController({
  state,
  refs = {},
  api,
  callbacks = {},
  root = document,
  viewport = window,
} = {}) {
  const {
    titleInput,
    voiceSelect,
    conversationToggle,
    conversationDetails,
    secondaryVoiceField,
    secondaryVoiceSelect,
    conversationHelpText,
    tagsList,
    tagSuggestionSelect,
    addSuggestedTagButton,
    tagsInput,
    addTagButton,
    sourceInput,
    promptInput,
    textInput,
    createPreviewPanel,
    createPreviewSummary,
    createPreviewUndoButton,
    createPreviewStatus,
    createPreviewList,
    previewLinesButton,
    saveTextButton,
    createAudioProgress,
    createAudioProgressFill,
    createAudioProgressLabel,
  } = refs;

  const {
    addSuggestedTagToEditor = noop,
    addTagToEditor = noop,
    loadItemIntoPractice = noop,
    normalizeSavedPreviewItem = (item) => item,
    normalizeSourceText = defaultNormalizeSourceText,
    refreshLibrary = async () => {},
    removeTagFromEditor = noop,
    renderSavedLibraryList = noop,
    renderSuggestedTagPicker = noop,
    scheduleSavedLibraryLayoutUpdate = noop,
    setActiveTab = noop,
    setCreateTags = noop,
    setSavedPreviewItem = noop,
    setSetupView = noop,
    setSourceStatus = noop,
    syncSelectAddButtonState = noop,
    syncSetupViewButtons = noop,
    syncTagAddButtonState = noop,
    tagEditorValues = (tags) => tags,
  } = callbacks;

  let eventsBound = false;
  let createPreviewDebounceTimer = null;
  let createAudioProgressTimer = 0;

  const previewLinesButtonLabel = previewLinesButton?.textContent.trim() || "Preview lines";
  const generateButtonLabel = saveTextButton?.textContent.trim() || "Generate";

  function createPreviewHasLines() {
    return Array.isArray(state.createPreview.lines) && state.createPreview.lines.length > 0;
  }

  function conversationModeEnabled() {
    return conversationToggle instanceof HTMLInputElement && conversationToggle.checked;
  }

  function createPreviewEmptySummaryText() {
    return conversationModeEnabled()
      ? EMPTY_CREATE_PREVIEW_CONVERSATION_SUMMARY
      : EMPTY_CREATE_PREVIEW_SUMMARY;
  }

  function setGenerateButtonLoading(loading) {
    if (!(saveTextButton instanceof HTMLButtonElement)) {
      return;
    }

    saveTextButton.classList.toggle("button-loading", loading);
    saveTextButton.setAttribute("aria-busy", loading ? "true" : "false");
    saveTextButton.textContent = loading ? "Generating" : generateButtonLabel;
  }

  function setPreviewLinesButtonLoading(loading) {
    if (!(previewLinesButton instanceof HTMLButtonElement)) {
      return;
    }

    previewLinesButton.classList.toggle("button-loading", loading);
    previewLinesButton.setAttribute("aria-busy", loading ? "true" : "false");
    previewLinesButton.textContent = loading ? "Previewing" : previewLinesButtonLabel;
  }

  function createAudioProgressState() {
    if (!state.createAudioProgress || typeof state.createAudioProgress !== "object") {
      state.createAudioProgress = {
        operationId: "",
        active: false,
        phase: "",
        current: 0,
        total: 0,
        requestId: 0,
      };
    }
    return state.createAudioProgress;
  }

  function boundedCreateAudioProgressValue(value, fallback = 0) {
    const number = Number(value);
    if (!Number.isFinite(number)) {
      return fallback;
    }
    return Math.max(0, Math.floor(number));
  }

  function createAudioProgressCountLabel(progress = createAudioProgressState()) {
    const total = boundedCreateAudioProgressValue(progress.total);
    const current = Math.min(boundedCreateAudioProgressValue(progress.current), total || Infinity);
    return total > 0 ? `${current}/${total}` : "Preparing";
  }

  function createAudioProgressStatusText(progress = createAudioProgressState()) {
    const label = createAudioProgressCountLabel(progress);
    const phase = String(progress.phase || "");
    if (phase === "translating") {
      return label === "Preparing"
        ? "Translating text before audio..."
        : `Translating text before audio... ${label}`;
    }
    if (phase === "generating_audio") {
      return label === "Preparing" ? "Generating audio..." : `Generating audio... ${label}`;
    }
    if (phase === "saving") {
      return label === "Preparing" ? "Saving generated audio..." : `Saving generated audio... ${label}`;
    }
    return "Saving text, translating it, and generating audio...";
  }

  function renderCreateAudioProgress() {
    const progress = createAudioProgressState();
    const visible = Boolean(progress.active) || Boolean(state.creatingText);
    const total = boundedCreateAudioProgressValue(progress.total);
    const current = Math.min(boundedCreateAudioProgressValue(progress.current), total || Infinity);
    const percent = total > 0 ? Math.max(0, Math.min(100, (current / total) * 100)) : null;

    if (createAudioProgress instanceof HTMLElement) {
      createAudioProgress.hidden = !visible;
      createAudioProgress.setAttribute("aria-hidden", visible ? "false" : "true");
      createAudioProgress.classList?.toggle("is-indeterminate", visible && percent === null);
      if (visible) {
        createAudioProgress.setAttribute("role", "progressbar");
        if (total > 0) {
          createAudioProgress.setAttribute("aria-valuemin", "0");
          createAudioProgress.setAttribute("aria-valuemax", String(total));
          createAudioProgress.setAttribute("aria-valuenow", String(current));
          createAudioProgress.setAttribute("aria-valuetext", createAudioProgressCountLabel(progress));
        } else {
          createAudioProgress.removeAttribute?.("aria-valuenow");
          createAudioProgress.removeAttribute?.("aria-valuetext");
        }
      } else {
        createAudioProgress.removeAttribute?.("role");
        createAudioProgress.removeAttribute?.("aria-valuenow");
        createAudioProgress.removeAttribute?.("aria-valuetext");
      }
    }

    if (createAudioProgressLabel instanceof HTMLElement) {
      createAudioProgressLabel.textContent = visible ? createAudioProgressCountLabel(progress) : "0/0";
    }

    if (createAudioProgressFill instanceof HTMLElement) {
      createAudioProgressFill.style.width = visible && percent !== null ? `${percent}%` : "";
    }
  }

  function stopCreateAudioProgressPolling() {
    if (!createAudioProgressTimer) {
      return;
    }
    viewport.clearTimeout?.(createAudioProgressTimer);
    createAudioProgressTimer = 0;
  }

  function resetCreateAudioProgress({ invalidate = false } = {}) {
    stopCreateAudioProgressPolling();
    const progress = createAudioProgressState();
    if (invalidate) {
      progress.requestId += 1;
    }
    progress.operationId = "";
    progress.active = false;
    progress.phase = "";
    progress.current = 0;
    progress.total = 0;
    renderCreateAudioProgress();
  }

  function createAudioProgressOperationId() {
    const cryptoSource = viewport.crypto || globalThis.crypto;
    if (typeof cryptoSource?.randomUUID === "function") {
      return cryptoSource.randomUUID();
    }
    const timestamp = Date.now().toString(36);
    const random = Math.random().toString(36).slice(2, 10);
    return `create-${timestamp}-${random}`;
  }

  function applyCreateAudioProgressPayload(payload) {
    if (!payload || typeof payload !== "object") {
      return;
    }
    const progress = createAudioProgressState();
    progress.active = Boolean(payload.active);
    progress.phase = String(payload.phase || progress.phase || "");
    progress.current = boundedCreateAudioProgressValue(payload.current, progress.current);
    progress.total = boundedCreateAudioProgressValue(payload.total, progress.total);
    renderCreateAudioProgress();
  }

  function scheduleCreateAudioProgressPolling(requestId, operationId) {
    stopCreateAudioProgressPolling();
    if (!operationId || !api?.getLibraryTextCreateProgress || !viewport.setTimeout) {
      return;
    }

    createAudioProgressTimer = viewport.setTimeout(async () => {
      createAudioProgressTimer = 0;
      const progress = createAudioProgressState();
      if (requestId !== progress.requestId || !progress.operationId || progress.operationId !== operationId) {
        return;
      }

      try {
        const payload = await api.getLibraryTextCreateProgress(operationId);
        if (requestId !== progress.requestId || progress.operationId !== operationId) {
          return;
        }
        applyCreateAudioProgressPayload(payload);
        setSourceStatus(createAudioProgressStatusText());
      } catch (_error) {
        if (requestId === progress.requestId && progress.operationId === operationId) {
          renderCreateAudioProgress();
        }
      }

      const latestProgress = createAudioProgressState();
      if (
        requestId === latestProgress.requestId
        && latestProgress.operationId === operationId
        && latestProgress.active
      ) {
        scheduleCreateAudioProgressPolling(requestId, operationId);
      }
    }, CREATE_AUDIO_PROGRESS_POLL_MS);
  }

  function startCreateAudioProgress(initialTotal = 0) {
    const progress = createAudioProgressState();
    progress.requestId += 1;
    progress.operationId = createAudioProgressOperationId();
    progress.active = true;
    progress.phase = "starting";
    progress.current = 0;
    progress.total = boundedCreateAudioProgressValue(initialTotal);
    renderCreateAudioProgress();
    scheduleCreateAudioProgressPolling(progress.requestId, progress.operationId);
    return {
      operationId: progress.operationId,
      requestId: progress.requestId,
    };
  }

  function createPreviewCanMergeLines() {
    return !conversationModeEnabled()
      && createPreviewHasLines()
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function createPreviewCanUndoMerge() {
    return !conversationModeEnabled()
      && Array.isArray(state.createPreview.undoStack)
      && state.createPreview.undoStack.length > 0
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function shouldReuseCreatePreviewLines() {
    return !conversationModeEnabled()
      && createPreviewHasLines()
      && !state.createPreview.loading
      && !state.createPreview.stale;
  }

  function clearCreatePreviewUndoHistory() {
    state.createPreview.undoStack = [];
  }

  function clearCreatePreviewDebounce() {
    if (!createPreviewDebounceTimer) {
      return;
    }

    viewport.clearTimeout(createPreviewDebounceTimer);
    createPreviewDebounceTimer = null;
  }

  function createPreviewBadgeLabel(speakerSlot, speakerName = "") {
    const normalizedSpeakerName = String(speakerName || "").trim();
    if (normalizedSpeakerName) {
      return normalizedSpeakerName;
    }
    return speakerSlot === 1 ? "Voice 2" : "Voice 1";
  }

  function renderCreatePreview() {
    if (
      !(createPreviewPanel instanceof HTMLElement)
      || !(createPreviewSummary instanceof HTMLElement)
      || !(createPreviewUndoButton instanceof HTMLButtonElement)
      || !(createPreviewStatus instanceof HTMLElement)
      || !(createPreviewList instanceof HTMLOListElement)
    ) {
      return;
    }

    const hasLines = createPreviewHasLines();
    const lineCount = Math.max(0, Number(state.createPreview.lineCount) || state.createPreview.lines.length);
    createPreviewPanel.classList.toggle("is-stale", state.createPreview.stale && hasLines);
    createPreviewSummary.textContent = hasLines
      ? (conversationModeEnabled()
        ? `${lineCount} ${lineCount === 1 ? "turn" : "turns"} • alternating voices`
        : `${lineCount} ${lineCount === 1 ? "line" : "lines"}`)
      : createPreviewEmptySummaryText();
    createPreviewUndoButton.disabled = !createPreviewCanUndoMerge();
    createPreviewStatus.textContent = String(state.createPreview.message || "").trim();
    createPreviewList.replaceChildren();

    if (hasLines) {
      const mergeEnabled = createPreviewCanMergeLines();
      for (const [index, line] of state.createPreview.lines.entries()) {
        const item = root.createElement("li");
        const lineNumber = root.createElement("span");
        lineNumber.className = "create-preview-line-index";
        lineNumber.textContent = `${index + 1}.`;
        if (conversationModeEnabled() && (line?.speakerSlot === 0 || line?.speakerSlot === 1)) {
          const wrapper = root.createElement("div");
          wrapper.className = "create-preview-line";

          const badge = root.createElement("span");
          badge.className = "create-preview-line-badge";
          if (line.speakerName) {
            badge.classList.add("create-preview-line-badge-name");
          }
          badge.textContent = createPreviewBadgeLabel(line.speakerSlot, line.speakerName);

          const text = root.createElement("span");
          text.className = "create-preview-line-text";
          text.textContent = line.text;

          wrapper.append(lineNumber, badge, text);
          item.append(wrapper);
        } else {
          const wrapper = root.createElement("div");
          wrapper.className = "create-preview-line create-preview-line-mergeable";

          wrapper.append(lineNumber);

          const text = root.createElement("span");
          text.className = "create-preview-line-text";
          text.textContent = line?.text || "";
          wrapper.append(text);

          if (mergeEnabled && index < state.createPreview.lines.length - 1) {
            const button = root.createElement("button");
            button.type = "button";
            button.className = "create-preview-merge-button";
            button.dataset.action = "merge-create-preview-line";
            button.dataset.lineIndex = String(index);
            button.setAttribute("aria-label", `Merge line ${index + 1} with line ${index + 2}`);
            button.title = `Merge line ${index + 1} with line ${index + 2}`;
            button.innerHTML = `
              <span class="create-preview-merge-button-label">Merge</span>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path
                  d="M6.2 8.2h7.4v8.1"
                  fill="none"
                  stroke="currentColor"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="1.8"
                ></path>
                <path
                  d="m10.9 13.5 2.7 2.8 2.8-2.8"
                  fill="none"
                  stroke="currentColor"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="1.8"
                ></path>
              </svg>
            `;
            wrapper.append(button);
          }

          item.append(wrapper);
        }
        createPreviewList.append(item);
      }
    }

    scheduleSavedLibraryLayoutUpdate();
  }

  function resetCreatePreview({ render = true, syncButtons = true } = {}) {
    clearCreatePreviewDebounce();
    state.createPreview.requestId += 1;
    state.createPreview.loading = false;
    state.createPreview.lines = [];
    state.createPreview.lineCount = 0;
    clearCreatePreviewUndoHistory();
    state.createPreview.message = "";
    state.createPreview.stale = false;

    if (render) {
      setPreviewLinesButtonLoading(false);
      renderCreatePreview();
    }
    if (syncButtons) {
      syncCreateButtonState();
    }
  }

  function invalidateCreatePreview() {
    const text = String(textInput?.value || "").trim();
    clearCreatePreviewDebounce();
    if (!text) {
      resetCreatePreview();
      return;
    }

    const hasExistingLines = createPreviewHasLines();
    state.createPreview.requestId += 1;
    state.createPreview.loading = false;
    clearCreatePreviewUndoHistory();
    state.createPreview.stale = hasExistingLines;
    state.createPreview.message = CREATE_PREVIEW_QUEUED_MESSAGE;
    if (!hasExistingLines) {
      state.createPreview.lines = [];
      state.createPreview.lineCount = 0;
    }

    setPreviewLinesButtonLoading(false);
    renderCreatePreview();
    syncCreateButtonState();
    createPreviewDebounceTimer = viewport.setTimeout(() => {
      createPreviewDebounceTimer = null;
      void previewLinesFromText();
    }, CREATE_PREVIEW_DEBOUNCE_MS);
  }

  function createFormIsComplete() {
    return Boolean(
      String(titleInput?.value || "").trim()
      && String(textInput?.value || "").trim(),
    );
  }

  function syncCreateButtonState() {
    if (previewLinesButton instanceof HTMLButtonElement) {
      previewLinesButton.disabled = state.creatingText
        || state.createPreview.loading
        || !String(textInput?.value || "").trim();
      setPreviewLinesButtonLoading(state.createPreview.loading);
    }
    if (saveTextButton instanceof HTMLButtonElement) {
      saveTextButton.disabled = state.creatingText
        || !state.serverStatus?.api_key_present
        || !createFormIsComplete();
    }
    renderSuggestedTagPicker(
      tagSuggestionSelect,
      addSuggestedTagButton,
      state.createTags,
      state.creatingText,
    );
    syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
    syncSetupViewButtons();
  }

  function syncConversationCreateState() {
    const enabled = conversationModeEnabled();

    if (conversationDetails instanceof HTMLElement) {
      conversationDetails.hidden = !enabled;
    }
    if (secondaryVoiceField instanceof HTMLElement) {
      secondaryVoiceField.hidden = false;
    }
    if (conversationHelpText instanceof HTMLElement) {
      conversationHelpText.hidden = false;
    }
    if (secondaryVoiceSelect instanceof HTMLSelectElement) {
      const nextSecondaryVoice = firstAlternativeVoice(
        voiceSelect?.value || "",
        secondaryVoiceSelect.value || state.defaultSecondaryVoice,
        secondaryVoiceSelect,
      );
      if (nextSecondaryVoice) {
        secondaryVoiceSelect.value = nextSecondaryVoice;
      }
      secondaryVoiceSelect.disabled = !enabled || availableVoiceOptions(secondaryVoiceSelect).length <= 1;
    }
  }

  function resetCreateTextComposer() {
    state.createReplaceSlug = "";
    resetCreateAudioProgress({ invalidate: true });
    if (titleInput instanceof HTMLInputElement) {
      titleInput.value = "";
    }
    if (textInput instanceof HTMLTextAreaElement) {
      textInput.value = "";
    }
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.value = "";
    }
    if (sourceInput instanceof HTMLInputElement) {
      sourceInput.value = "";
    }
    setCreateTags([]);
    resetCreatePreview({ render: true, syncButtons: false });
    if (promptInput instanceof HTMLTextAreaElement || promptInput instanceof HTMLInputElement) {
      promptInput.value = state.defaultVoicePrompt;
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.checked = false;
    }

    if (voiceSelect instanceof HTMLSelectElement) {
      if (Array.from(voiceSelect.options).some((option) => option.value === state.defaultVoice)) {
        voiceSelect.value = state.defaultVoice;
      } else if (voiceSelect.options.length) {
        voiceSelect.selectedIndex = 0;
      }
    }
    if (secondaryVoiceSelect instanceof HTMLSelectElement) {
      const nextSecondaryVoice = firstAlternativeVoice(
        voiceSelect?.value || "",
        state.defaultSecondaryVoice,
        secondaryVoiceSelect,
      );
      if (nextSecondaryVoice) {
        secondaryVoiceSelect.value = nextSecondaryVoice;
      }
    }

    syncConversationCreateState();
    setSourceStatus("");
    syncCreateButtonState();
  }

  function savedItemTextForCreatePrefill(item) {
    const content = normalizeCreateComposerText(item?.content || "").trim();
    if (content) {
      return content;
    }
    if (!Array.isArray(item?.lines)) {
      return "";
    }
    return item.lines
      .map((line) => normalizeCreateComposerText(line?.german || "").trim())
      .filter(Boolean)
      .join("\n");
  }

  function prefillCreateFromSavedSpeechItem(item) {
    const slug = String(item?.slug || "").trim();
    state.createReplaceSlug = slug;
    if (titleInput instanceof HTMLInputElement) {
      titleInput.value = String(item?.title || "").trim();
    }
    if (sourceInput instanceof HTMLInputElement) {
      sourceInput.value = normalizeSourceText(item?.source);
    }
    if (textInput instanceof HTMLTextAreaElement) {
      textInput.value = savedItemTextForCreatePrefill(item);
    }
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.value = "";
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.checked = Boolean(item?.conversation_enabled);
    }
    setCreateTags(Array.isArray(item?.tags) ? item.tags : []);
    resetCreatePreview({ render: true, syncButtons: false });
    syncConversationCreateState();
    setSourceStatus("Review settings, preview lines, then generate audio for this saved text.");
    syncCreateButtonState();
  }

  function applyCreatePreviewMerge(index) {
    if (!createPreviewCanMergeLines()) {
      return;
    }

    const mergeIndex = Number(index);
    if (!Number.isInteger(mergeIndex) || mergeIndex < 0) {
      return;
    }

    const current = state.createPreview.lines[mergeIndex];
    const next = state.createPreview.lines[mergeIndex + 1];
    if (!current || !next) {
      return;
    }

    const mergedText = [current.text, next.text]
      .map((value) => String(value || "").trim())
      .filter(Boolean)
      .join(" ");
    if (!mergedText) {
      return;
    }

    state.createPreview.undoStack.push({
      lines: state.createPreview.lines.map((line) => ({
        text: String(line?.text || "").trim(),
        speakerSlot: line?.speakerSlot === 0 || line?.speakerSlot === 1 ? line.speakerSlot : null,
        speakerName: String(line?.speakerName || "").trim(),
      })),
      lineCount: state.createPreview.lineCount || state.createPreview.lines.length,
    });

    const nextLines = [...state.createPreview.lines];
    nextLines.splice(mergeIndex, 2, {
      text: mergedText,
      speakerSlot: null,
      speakerName: "",
    });

    clearCreatePreviewDebounce();
    state.createPreview.lines = nextLines;
    state.createPreview.lineCount = nextLines.length;
    state.createPreview.message = "";
    state.createPreview.stale = false;
    renderCreatePreview();
    syncCreateButtonState();
  }

  function undoCreatePreviewMerge() {
    if (!createPreviewCanUndoMerge()) {
      return;
    }

    const previousState = state.createPreview.undoStack.pop();
    if (!previousState || !Array.isArray(previousState.lines)) {
      clearCreatePreviewUndoHistory();
      renderCreatePreview();
      syncCreateButtonState();
      return;
    }

    clearCreatePreviewDebounce();
    state.createPreview.lines = previousState.lines;
    state.createPreview.lineCount = Math.max(0, Number(previousState.lineCount) || previousState.lines.length);
    state.createPreview.message = "";
    state.createPreview.stale = false;
    renderCreatePreview();
    syncCreateButtonState();
  }

  async function previewLinesFromText() {
    const text = String(textInput?.value || "").trim();
    const conversationEnabled = conversationModeEnabled();
    const shouldReusePreviewLines = shouldReuseCreatePreviewLines();
    if (!text) {
      state.createPreview.lines = [];
      state.createPreview.lineCount = 0;
      state.createPreview.message = "Paste German text first.";
      state.createPreview.stale = false;
      renderCreatePreview();
      syncCreateButtonState();
      return;
    }

    const requestId = state.createPreview.requestId + 1;
    const preserveExistingLinesOnError = !state.createPreview.stale && createPreviewHasLines();
    state.createPreview.requestId = requestId;
    state.createPreview.loading = true;
    state.createPreview.message = conversationEnabled ? "Checking dialogue turns..." : "Checking line breaks...";
    renderCreatePreview();
    syncCreateButtonState();

    try {
      const payload = await api.previewLibraryLines({
        text,
        conversation_enabled: conversationEnabled,
        ...(shouldReusePreviewLines
          ? { line_texts: state.createPreview.lines.map((line) => line.text) }
          : {}),
      });
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      const lines = normalizeCreatePreviewLines(payload?.lines);
      state.createPreview.lines = lines;
      state.createPreview.lineCount = Math.max(0, Number(payload?.line_count) || lines.length);
      clearCreatePreviewUndoHistory();
      state.createPreview.message = "";
      state.createPreview.stale = false;
    } catch (error) {
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      if (!preserveExistingLinesOnError) {
        state.createPreview.lines = [];
        state.createPreview.lineCount = 0;
        state.createPreview.stale = false;
      }
      state.createPreview.message = error?.message || "Could not preview the line breaks.";
    } finally {
      if (requestId !== state.createPreview.requestId) {
        return;
      }

      state.createPreview.loading = false;
      renderCreatePreview();
      syncCreateButtonState();
    }
  }

  async function createFromText() {
    const title = String(titleInput?.value || "").trim();
    const text = String(textInput?.value || "").trim();
    const conversationEnabled = conversationModeEnabled();
    const shouldUsePreviewLines = shouldReuseCreatePreviewLines();
    if (!title) {
      setSourceStatus("Add a title first.");
      return;
    }
    if (!text) {
      setSourceStatus("Paste German text first.");
      return;
    }
    if (!state.serverStatus?.api_key_present) {
      setSourceStatus("OPENAI_API_KEY is required to create new practice.");
      return;
    }

    state.creatingText = true;
    syncCreateButtonState();
    setGenerateButtonLoading(true);
    setSourceStatus("Saving text, translating it, and generating audio...");
    const progressTotal = shouldUsePreviewLines
      ? Math.max(0, Number(state.createPreview.lineCount) || state.createPreview.lines.length)
      : 0;
    const progressOperation = startCreateAudioProgress(progressTotal);

    try {
      const requestedTags = tagEditorValues(state.createTags, tagsInput);
      const requestedSource = normalizeSourceText(sourceInput?.value);
      const payload = {
        title,
        text,
        voice: voiceSelect?.value || "",
        prompt: String(promptInput?.value || "").trim(),
        progress_id: progressOperation.operationId,
      };
      if (state.createReplaceSlug) {
        payload.replace_slug = state.createReplaceSlug;
      }
      if (shouldUsePreviewLines) {
        payload.line_texts = state.createPreview.lines.map((line) => line.text);
      }
      if (conversationEnabled && secondaryVoiceSelect instanceof HTMLSelectElement) {
        payload.conversation_enabled = true;
        payload.secondary_voice = secondaryVoiceSelect.value;
      }
      if (requestedTags.length || state.createReplaceSlug) {
        payload.tags = requestedTags;
      }
      if (requestedSource || state.createReplaceSlug) {
        payload.source = requestedSource;
      }

      const item = await api.createLibraryFromText(payload);
      state.savedLibrary.query = "";
      state.savedLibrary.tag = "";
      await refreshLibrary();
      state.savedLibrary.selectedSlug = item.slug;
      renderSavedLibraryList();
      const savedItem = normalizeSavedPreviewItem(item);
      setSavedPreviewItem(savedItem);
      loadItemIntoPractice(savedItem);
      setSourceStatus(`Saved "${item.title}" • Future practice will use the saved copy`);
      resetCreateTextComposer();
      setSetupView("library");
      setActiveTab("practice");
    } catch (error) {
      setSourceStatus(error?.message || String(error));
    } finally {
      state.creatingText = false;
      resetCreateAudioProgress({ invalidate: true });
      setGenerateButtonLoading(false);
      syncCreateButtonState();
    }
  }

  function bindEvents() {
    if (eventsBound) {
      return;
    }
    eventsBound = true;

    if (previewLinesButton instanceof HTMLButtonElement) {
      previewLinesButton.addEventListener("click", async () => {
        clearCreatePreviewDebounce();
        await previewLinesFromText();
      });
    }
    if (createPreviewUndoButton instanceof HTMLButtonElement) {
      createPreviewUndoButton.addEventListener("click", () => {
        undoCreatePreviewMerge();
      });
    }
    if (saveTextButton instanceof HTMLButtonElement) {
      saveTextButton.addEventListener("click", createFromText);
    }
    if (titleInput instanceof HTMLInputElement) {
      titleInput.addEventListener("input", syncCreateButtonState);
    }
    if (textInput instanceof HTMLTextAreaElement) {
      textInput.addEventListener("input", () => {
        invalidateCreatePreview();
      });
    }
    if (conversationToggle instanceof HTMLInputElement) {
      conversationToggle.addEventListener("input", () => {
        syncConversationCreateState();
        invalidateCreatePreview();
      });
      conversationToggle.addEventListener("change", () => {
        syncConversationCreateState();
        invalidateCreatePreview();
      });
    }
    if (tagsInput instanceof HTMLInputElement) {
      tagsInput.addEventListener("input", () => {
        syncTagAddButtonState(tagsInput, addTagButton, state.creatingText);
      });
      tagsInput.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== ",") {
          return;
        }
        event.preventDefault();
        addTagToEditor("create");
      });
    }
    if (tagSuggestionSelect instanceof HTMLSelectElement) {
      tagSuggestionSelect.addEventListener("change", () => {
        syncSelectAddButtonState(tagSuggestionSelect, addSuggestedTagButton, state.creatingText);
      });
    }
    if (addSuggestedTagButton instanceof HTMLButtonElement) {
      addSuggestedTagButton.addEventListener("click", () => {
        addSuggestedTagToEditor("create");
      });
    }
    if (addTagButton instanceof HTMLButtonElement) {
      addTagButton.addEventListener("click", () => {
        addTagToEditor("create");
      });
    }
    if (tagsList instanceof HTMLElement) {
      tagsList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof HTMLElement)) {
          return;
        }
        const button = target.closest("[data-action='remove-create-tag']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        removeTagFromEditor("create", button.dataset.tagIndex);
      });
    }
    if (createPreviewList instanceof HTMLOListElement) {
      createPreviewList.addEventListener("click", (event) => {
        const target = event.target;
        if (!(target instanceof Element)) {
          return;
        }
        const button = target.closest("[data-action='merge-create-preview-line']");
        if (!(button instanceof HTMLButtonElement)) {
          return;
        }
        applyCreatePreviewMerge(button.dataset.lineIndex);
      });
    }
  }

  return {
    applyCreatePreviewMerge,
    bindEvents,
    clearCreatePreviewDebounce,
    conversationModeEnabled,
    createFromText,
    createPreviewHasLines,
    firstAlternativeVoice,
    invalidateCreatePreview,
    prefillCreateFromSavedSpeechItem,
    previewLinesFromText,
    renderCreatePreview,
    resetCreatePreview,
    resetCreateTextComposer,
    syncConversationCreateState,
    syncCreateButtonState,
    undoCreatePreviewMerge,
  };
}
