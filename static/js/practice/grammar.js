function noop() {}

function supportsDialogElement(dialog) {
  return typeof HTMLDialogElement !== "undefined" && dialog instanceof HTMLDialogElement;
}

function grammarLineKey(german) {
  return String(german || "").trim().replace(/\s+/gu, " ");
}

function normalizeLookupHints(value) {
  if (!value || typeof value !== "object" || !Array.isArray(value.highlights)) {
    return { tokens: [], highlights: [] };
  }
  return {
    tokens: Array.isArray(value.tokens) ? value.tokens.map((token) => String(token || "")) : [],
    highlights: value.highlights
      .filter((highlight) => highlight && typeof highlight === "object")
      .map((highlight) => ({
        type: String(highlight.type || ""),
        token_index: Number(highlight.token_index),
        surface: String(highlight.surface || ""),
        gender: String(highlight.gender || ""),
        article: String(highlight.article || ""),
        lemma: String(highlight.lemma || ""),
      }))
      .filter((highlight) => (
        highlight.type === "noun_gender"
        && Number.isInteger(highlight.token_index)
        && ["masculine", "feminine", "neuter", "plural"].includes(highlight.gender)
      )),
  };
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
    grammarDictionaryPanel,
    grammarDictionaryMeta,
    grammarDownloadProgress,
    grammarDownloadProgressBar,
    grammarDownloadButton,
    grammarReinstallButton,
    grammarExistingPanel,
    grammarMainToggleButton,
    grammarTranscriptToggleButton,
    sentenceCard,
  } = refs;

  const {
    currentLine = () => null,
    currentLines = () => [],
    currentSessionIsSpeech = () => false,
    pausePlaybackForGrammarDialog = async () => {},
    refreshTranscriptIfVisible = noop,
    setSentenceCardFromLine = noop,
  } = callbacks;

  const {
    GRAMMAR_HINTS_MAIN_STORAGE_KEY = "sprechly-grammar-hints-main",
    GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY = "sprechly-grammar-hints-transcript",
    persistBooleanPreference = noop,
  } = preferences;

  let eventsBound = false;
  let grammarProgressTimer = 0;

  function dictionaryStatus() {
    return state.grammarDictionary?.metadata || {};
  }

  function dictionaryInstalled() {
    return Boolean(dictionaryStatus().installed);
  }

  function dictionaryOperation() {
    const operation = dictionaryStatus().operation;
    return operation && typeof operation === "object" ? operation : {};
  }

  function operationProgressPercent(operation) {
    const percent = Number(operation?.percent);
    if (Number.isFinite(percent)) {
      return Math.max(0, Math.min(100, Math.round(percent)));
    }
    const received = Number(operation?.bytes_received);
    const total = Number(operation?.bytes_total);
    if (Number.isFinite(received) && Number.isFinite(total) && total > 0) {
      return Math.max(0, Math.min(100, Math.round((received / total) * 100)));
    }
    return null;
  }

  function grammarOperationStatusText(operation, fallbackText = "") {
    if (!operation?.active) {
      return fallbackText;
    }

    const phase = String(operation.phase || "");
    const percent = operationProgressPercent(operation);
    if (phase === "downloading") {
      return percent === null ? "Downloading dictionary..." : `Downloading dictionary... ${percent}%`;
    }
    if (phase === "preparing") {
      return "Preparing article hints...";
    }
    if (phase === "finishing" || phase === "installing") {
      return "Finishing setup...";
    }
    return fallbackText || "Setting up dictionary...";
  }

  function setGrammarStatus(text, { error = false } = {}) {
    state.grammarDictionary.status = String(text || "").trim();
    state.grammarDictionary.error = error && Boolean(state.grammarDictionary.status);
  }

  function resetGrammarDictionaryState({ invalidatePending = false } = {}) {
    if (invalidatePending) {
      state.grammarHintPendingKeys.clear();
      if (!state.grammarDictionary.downloading && !dictionaryOperation().active) {
        setGrammarStatus("");
      }
      return;
    }

    stopGrammarProgressPolling();
    setGrammarStatus("");
    state.grammarDictionary.loading = false;
    state.grammarDictionary.downloading = false;
    state.grammarDictionary.requestId += 1;
    state.grammarHintPendingKeys.clear();
  }

  function stopGrammarProgressPolling() {
    if (!grammarProgressTimer) {
      return;
    }
    viewport.clearTimeout(grammarProgressTimer);
    grammarProgressTimer = 0;
  }

  function scheduleGrammarProgressPolling(requestId, fallbackText) {
    stopGrammarProgressPolling();
    if (!api?.getGrammarStatus || !viewport.setTimeout) {
      return;
    }

    grammarProgressTimer = viewport.setTimeout(async () => {
      grammarProgressTimer = 0;
      if (requestId !== state.grammarDictionary.requestId || !state.grammarDictionary.downloading) {
        return;
      }

      try {
        const status = await api.getGrammarStatus();
        if (requestId !== state.grammarDictionary.requestId) {
          return;
        }
        state.grammarDictionary.metadata = status || state.grammarDictionary.metadata;
        setGrammarStatus(grammarOperationStatusText(status?.operation, fallbackText));
        renderGrammarLegendDialog();
      } catch (_error) {
        if (requestId === state.grammarDictionary.requestId) {
          setGrammarStatus(fallbackText);
          renderGrammarLegendDialog();
        }
      }

      if (requestId === state.grammarDictionary.requestId && state.grammarDictionary.downloading) {
        scheduleGrammarProgressPolling(requestId, fallbackText);
      }
    }, 500);
  }

  function lineGrammarKey(line) {
    return grammarLineKey(line?.german);
  }

  function grammarHintsForLine(line) {
    const key = lineGrammarKey(line);
    if (!key) {
      return null;
    }
    return state.grammarHintCache.get(key) || null;
  }

  function lineHasGrammarHints(line) {
    return Boolean(grammarHintsForLine(line)?.highlights?.length);
  }

  function currentItemHasGrammarHints() {
    return currentLines().some((line) => lineHasGrammarHints(line));
  }

  function currentItemSupportsGrammarHints() {
    return Boolean(currentLines().length);
  }

  async function refreshGrammarStatus({ silent = false } = {}) {
    if (!api?.getGrammarStatus) {
      return;
    }
    const requestId = state.grammarDictionary.requestId + 1;
    state.grammarDictionary.requestId = requestId;
    state.grammarDictionary.loading = true;
    if (!silent) {
      setGrammarStatus("");
      renderGrammarLegendDialog();
    }

    try {
      const status = await api.getGrammarStatus();
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.metadata = status || {};
      if (!silent && status?.operation?.active) {
        setGrammarStatus(grammarOperationStatusText(status.operation));
      } else if (!silent && !status?.installed) {
        setGrammarStatus("Download the noun dictionary to enable hints.");
      }
    } catch (error) {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      setGrammarStatus(error?.message || "Could not load dictionary status.", { error: true });
    } finally {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.loading = false;
      renderGrammarLegendDialog();
      renderGrammarLegendButton(currentLine(), sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"));
      if (dictionaryInstalled()) {
        void lookupGrammarHintsForLines(currentLines());
      }
    }
  }

  async function installGrammarDictionary({ reinstall = false } = {}) {
    const action = reinstall ? api?.reinstallGrammarDictionary : api?.downloadGrammarDictionary;
    if (!action || state.grammarDictionary.downloading) {
      return;
    }

    const requestId = state.grammarDictionary.requestId + 1;
    state.grammarDictionary.requestId = requestId;
    state.grammarDictionary.downloading = true;
    const fallbackText = reinstall ? "Reinstalling dictionary..." : "Downloading dictionary...";
    setGrammarStatus(fallbackText);
    renderGrammarLegendDialog();
    scheduleGrammarProgressPolling(requestId, fallbackText);

    try {
      const status = await action();
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      state.grammarDictionary.metadata = status || {};
      state.grammarHintCache.clear();
      state.grammarHintPendingKeys.clear();
      setGrammarStatus(reinstall ? "Dictionary reinstalled." : "Dictionary downloaded.");
      await lookupGrammarHintsForLines(currentLines(), { force: true });
    } catch (error) {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      setGrammarStatus(error?.message || "Could not download the dictionary.", { error: true });
    } finally {
      if (requestId !== state.grammarDictionary.requestId) {
        return;
      }
      stopGrammarProgressPolling();
      state.grammarDictionary.downloading = false;
      renderGrammarLegendDialog();
      renderGrammarLegendButton(currentLine(), sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"));
    }
  }

  async function lookupGrammarHintsForLines(lines = currentLines(), { force = false } = {}) {
    if (!dictionaryInstalled() || !api?.lookupGrammarHints || !Array.isArray(lines) || !lines.length) {
      return;
    }

    const requested = [];
    for (const line of lines) {
      const key = lineGrammarKey(line);
      if (!key || (!force && (state.grammarHintCache.has(key) || state.grammarHintPendingKeys.has(key)))) {
        continue;
      }
      state.grammarHintPendingKeys.add(key);
      requested.push({
        id: Number(line?.id) || requested.length + 1,
        german: String(line?.german || "").trim(),
        key,
      });
    }
    if (!requested.length) {
      return;
    }

    try {
      const payload = await api.lookupGrammarHints({
        lines: requested.map((line) => ({ id: line.id, german: line.german })),
      });
      const keyById = new Map(requested.map((line) => [line.id, line.key]));
      for (const line of payload?.lines || []) {
        const key = keyById.get(Number(line?.id));
        if (!key) {
          continue;
        }
        state.grammarHintCache.set(key, normalizeLookupHints(line.hints));
      }
    } catch (_error) {
      for (const line of requested) {
        state.grammarHintCache.set(line.key, { tokens: [], highlights: [] });
      }
    } finally {
      for (const line of requested) {
        state.grammarHintPendingKeys.delete(line.key);
      }
      const line = currentLine();
      if (line && !(sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"))) {
        setSentenceCardFromLine(line, false, { preserveVocabHelp: true });
      } else {
        renderGrammarLegendButton(line, sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"));
      }
      refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
      renderGrammarLegendDialog();
    }
  }

  function supportsGrammarLegendDialogElement() {
    return supportsDialogElement(grammarLegendDialog);
  }

  function dictionaryMetaText() {
    const status = dictionaryStatus();
    if (!status.installed) {
      return "This one-time download lets Sprechly show der, die, and das hints without sending your text anywhere.";
    }
    return "";
  }

  function renderGrammarHintDialogControls() {
    const installed = dictionaryInstalled();
    const busy = state.grammarDictionary.loading
      || state.grammarDictionary.downloading
      || Boolean(dictionaryOperation().active);
    const hintsAvailable = currentItemHasGrammarHints();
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
      grammarMainToggleButton.disabled = !installed || !hintsAvailable;
      grammarMainToggleButton.title = installed ? "Toggle noun gender hints." : "Download the dictionary first.";
      grammarMainToggleButton.setAttribute("aria-pressed", state.showGrammarHintsMain ? "true" : "false");
    }

    if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
      const transcriptSetting = grammarTranscriptToggleButton.closest(".grammar-dialog-setting");
      if (transcriptSetting instanceof HTMLElement) {
        transcriptSetting.hidden = speechSession;
      }
      grammarTranscriptToggleButton.textContent = state.showGrammarHintsTranscript ? "On" : "Off";
      grammarTranscriptToggleButton.disabled = speechSession || !installed || !hintsAvailable;
      grammarTranscriptToggleButton.title = installed ? "Toggle transcript noun gender hints." : "Download the dictionary first.";
      grammarTranscriptToggleButton.setAttribute("aria-pressed", state.showGrammarHintsTranscript ? "true" : "false");
    }

    if (grammarDownloadButton instanceof HTMLButtonElement) {
      grammarDownloadButton.hidden = installed;
      grammarDownloadButton.disabled = busy;
      grammarDownloadButton.textContent = state.grammarDictionary.downloading && !installed ? "Downloading..." : "Download Dictionary";
    }
    if (grammarReinstallButton instanceof HTMLButtonElement) {
      grammarReinstallButton.hidden = !installed;
      grammarReinstallButton.disabled = busy;
      grammarReinstallButton.textContent = state.grammarDictionary.downloading && installed ? "Reinstalling..." : "Reinstall Dictionary";
    }
  }

  function renderGrammarDownloadProgress() {
    if (!(grammarDownloadProgress instanceof HTMLElement)) {
      return;
    }
    const operation = dictionaryOperation();
    const visible = state.grammarDictionary.downloading || Boolean(operation.active);
    const percent = operationProgressPercent(operation);

    grammarDownloadProgress.hidden = !visible;
    grammarDownloadProgress.setAttribute("aria-hidden", visible ? "false" : "true");
    grammarDownloadProgress.classList.toggle("is-indeterminate", visible && percent === null);
    if (visible) {
      grammarDownloadProgress.setAttribute("role", "progressbar");
      if (percent === null) {
        grammarDownloadProgress.removeAttribute("aria-valuenow");
      } else {
        grammarDownloadProgress.setAttribute("aria-valuemin", "0");
        grammarDownloadProgress.setAttribute("aria-valuemax", "100");
        grammarDownloadProgress.setAttribute("aria-valuenow", String(percent));
      }
    } else {
      grammarDownloadProgress.removeAttribute("role");
      grammarDownloadProgress.removeAttribute("aria-valuenow");
    }

    if (grammarDownloadProgressBar instanceof HTMLElement) {
      grammarDownloadProgressBar.style.width = visible && percent !== null ? `${percent}%` : "";
    }
  }

  function renderGrammarLegendDialog() {
    const installed = dictionaryInstalled();
    const operation = dictionaryOperation();
    const operationActive = state.grammarDictionary.downloading || Boolean(operation.active);
    if (grammarLegendDialogTitle instanceof HTMLElement) {
      grammarLegendDialogTitle.textContent = installed ? "Noun dictionary ready" : "Download noun dictionary";
    }
    if (grammarLegendDialogText instanceof HTMLElement) {
      grammarLegendDialogText.textContent = installed
        ? "Sprechly can now show article hints while you practice."
        : "Download a German noun list so Sprechly can show article hints while you practice.";
    }
    if (grammarDictionaryPanel instanceof HTMLElement) {
      grammarDictionaryPanel.hidden = installed && !operationActive;
    }
    if (grammarDictionaryMeta instanceof HTMLElement) {
      const metaText = dictionaryMetaText();
      grammarDictionaryMeta.textContent = metaText;
      grammarDictionaryMeta.hidden = !metaText;
    }
    renderGrammarDownloadProgress();
    if (grammarExistingPanel instanceof HTMLElement) {
      grammarExistingPanel.hidden = !installed;
    }
    if (grammarDialogStatus instanceof HTMLElement) {
      const status = String(state.grammarDictionary.status || "").trim();
      grammarDialogStatus.textContent = status;
      grammarDialogStatus.hidden = !status;
      grammarDialogStatus.classList.toggle("is-success", Boolean(status) && !state.grammarDictionary.error);
    }
    renderGrammarHintDialogControls();
  }

  function closeGrammarLegendDialog({ restoreFocus = true } = {}) {
    if (supportsGrammarLegendDialogElement() && grammarLegendDialog.open) {
      grammarLegendDialog.close();
    }
    if (!state.grammarDictionary.downloading) {
      setGrammarStatus("");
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
      if (root.contains(grammarLegendButton)) {
        grammarLegendButton.focus();
      }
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
      viewport.alert(dictionaryMetaText());
      return;
    }
    renderGrammarLegendDialog();
    if (!grammarLegendDialog.open) {
      grammarLegendDialog.showModal();
    }
  }

  function renderGrammarLegendButton(_line, muted = false) {
    if (!(grammarLegendButton instanceof HTMLButtonElement)) {
      return;
    }
    const visible = currentItemSupportsGrammarHints();
    grammarLegendButton.hidden = !visible;
    grammarLegendButton.disabled = !visible;
    grammarLegendButton.title = dictionaryInstalled() ? "Grammar dictionary settings" : "Download grammar dictionary";
    grammarLegendButton.setAttribute("aria-label", grammarLegendButton.title);
    if (!visible || muted) {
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
        if (event.target === grammarLegendDialog) {
          closeGrammarLegendDialog();
        }
      });
    }
    if (grammarLegendButton instanceof HTMLButtonElement) {
      grammarLegendButton.addEventListener("click", async () => {
        await pausePlaybackForGrammarDialog();
        openGrammarLegendDialog();
        if (!state.grammarDictionary.metadata && !state.grammarDictionary.loading) {
          await refreshGrammarStatus();
        }
      });
    }
    if (grammarDownloadButton instanceof HTMLButtonElement) {
      grammarDownloadButton.addEventListener("click", async () => {
        await installGrammarDictionary();
      });
    }
    if (grammarReinstallButton instanceof HTMLButtonElement) {
      grammarReinstallButton.addEventListener("click", async () => {
        await installGrammarDictionary({ reinstall: true });
      });
    }
    if (grammarMainToggleButton instanceof HTMLButtonElement) {
      grammarMainToggleButton.addEventListener("click", () => {
        state.showGrammarHintsMain = !state.showGrammarHintsMain;
        persistBooleanPreference(GRAMMAR_HINTS_MAIN_STORAGE_KEY, state.showGrammarHintsMain);
        renderGrammarHintDialogControls();
        const line = currentLine();
        if (line && !(sentenceCard instanceof HTMLElement && sentenceCard.classList.contains("muted"))) {
          setSentenceCardFromLine(line, false, { preserveVocabHelp: true });
        }
      });
    }
    if (grammarTranscriptToggleButton instanceof HTMLButtonElement) {
      grammarTranscriptToggleButton.addEventListener("click", () => {
        state.showGrammarHintsTranscript = !state.showGrammarHintsTranscript;
        persistBooleanPreference(GRAMMAR_HINTS_TRANSCRIPT_STORAGE_KEY, state.showGrammarHintsTranscript);
        renderGrammarHintDialogControls();
        refreshTranscriptIfVisible({ suppressActiveLineScroll: true });
      });
    }
  }

  return {
    bindEvents,
    closeGrammarLegendDialog,
    currentItemHasGrammarHints,
    currentItemSupportsGrammarHints,
    grammarHintsForLine,
    lineHasGrammarHints,
    lookupGrammarHintsForLines,
    refreshGrammarStatus,
    renderGrammarHintDialogControls,
    renderGrammarLegendButton,
    renderGrammarLegendDialog,
    resetGrammarDictionaryState,
    setGrammarDictionaryStatus: setGrammarStatus,
  };
}
